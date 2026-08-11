"""Тесты M3: раздельные FSRS-карточки по навыкам, лестница, посев, миграция."""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from vocab_bot import db, srs  # noqa: E402
from vocab_bot.backend import Store  # noqa: E402


@pytest.fixture()
def store() -> Store:
    conn = db.connect(":memory:")
    db.init_db(conn)
    return Store(conn)


def _card(store: Store, word_id: int, direction: str):
    return store.conn.execute(
        "SELECT * FROM fsrs_cards WHERE word_id = ? AND direction = ?",
        (word_id, direction),
    ).fetchone()


def _grade_until_open(store: Store, word_id: int, nxt: str, tries: int = 6) -> bool:
    for _ in range(tries):
        store.record_review(word_id, "good", "translate", direction="recognition")
        if _card(store, word_id, nxt) is not None:
            return True
    return False


# -- базовое ---------------------------------------------------------------------

def test_add_word_creates_recognition_card(store: Store):
    w = store.add_word(1, "es", "azul", "синий")
    assert store.opened_skills(w.id) == ["recognition"]
    row = _card(store, w.id, "recognition")
    assert row["reps"] == 0 and row["direction"] == "recognition"


def test_record_review_updates_only_its_skill(store: Store):
    w = store.add_word(1, "es", "azul", "синий")
    store.record_review(w.id, "good", "translate", direction="recognition")
    rec = _card(store, w.id, "recognition")
    assert rec["reps"] == 1
    # зеркало в words отражает суммарные reps
    assert store.get_word(w.id).reps == 1


# -- лестница и посев ------------------------------------------------------------

def test_graduation_opens_next_skill_seeded(store: Store):
    w = store.add_word(1, "es", "azul", "синий")
    assert _grade_until_open(store, w.id, "production"), "production не открылся"
    rec = _card(store, w.id, "recognition")
    prod = _card(store, w.id, "production")
    from vocab_bot.models import SEED_FACTOR
    assert prod["reps"] == 0                          # новый навык ещё не тестировался
    assert 0 < prod["stability"] < rec["stability"]   # посев меньше исходного
    # посев = stability узнавания на момент открытия * SEED_FACTOR
    assert prod["stability"] == pytest.approx(rec["stability"] * SEED_FACTOR, rel=1e-6)


def test_ceiling_blocks_progression(store: Store):
    store.set_direction(1, "es", "recognition")  # потолок — только узнавание
    w = store.add_word(1, "es", "azul", "синий")
    opened = _grade_until_open(store, w.id, "production", tries=8)
    assert opened is False
    assert store.opened_skills(w.id) == ["recognition"]


def test_production_ceiling_allows_production_not_context(store: Store):
    store.set_direction(1, "es", "production")
    w = store.add_word(1, "es", "azul", "синий")
    assert _grade_until_open(store, w.id, "production", tries=8)
    # доводим production вверх — context открыться не должен (потолок production)
    for _ in range(8):
        store.record_review(w.id, "easy", "translate", direction="production")
    assert _card(store, w.id, "context") is None


# -- план и навыки ---------------------------------------------------------------

def test_get_due_plan_returns_skill_and_dedups(store: Store):
    w = store.add_word(1, "es", "azul", "синий")
    # новое слово — в плане как (word, recognition)
    plan = store.get_due_plan(1, session_limit=25)
    assert len(plan) == 1
    word, skill = plan[0]
    assert word.id == w.id and skill == "recognition"

    # открываем production; в плане всё равно не больше одного пункта на слово
    assert _grade_until_open(store, w.id, "production")
    # сделаем обе карточки просроченными
    past = (datetime.now(timezone.utc)).replace(year=2000).isoformat()
    store.conn.execute("UPDATE fsrs_cards SET due_at = ? WHERE word_id = ?", (past, w.id))
    store.conn.commit()
    plan2 = store.get_due_plan(1, session_limit=25)
    assert len([p for p in plan2 if p[0].id == w.id]) == 1  # дедуп по слову


def test_seeded_skill_surfaces_in_plan_when_due(store: Store):
    w = store.add_word(1, "es", "azul", "синий")
    assert _grade_until_open(store, w.id, "production")
    now = datetime.now(timezone.utc).isoformat()
    future = datetime(2999, 1, 1, tzinfo=timezone.utc).isoformat()
    # production наступил, recognition — далеко в будущем
    store.conn.execute(
        "UPDATE fsrs_cards SET due_at=? WHERE word_id=? AND direction='production'",
        (now, w.id))
    store.conn.execute(
        "UPDATE fsrs_cards SET due_at=? WHERE word_id=? AND direction='recognition'",
        (future, w.id))
    store.conn.commit()
    plan = store.get_due_plan(1, session_limit=25)
    assert plan and plan[0][0].id == w.id and plan[0][1] == "production"


def test_new_words_and_due_reviews_split(store: Store):
    past = datetime(2000, 1, 1, tzinfo=timezone.utc).isoformat()
    store.add_word(1, "es", "nuevo", "новый")            # reps=0 → новое
    viejo = store.add_word(1, "es", "viejo", "старый")
    store.record_review(viejo.id, "good", "translate", direction="recognition")
    store.conn.execute(
        "UPDATE fsrs_cards SET due_at=? WHERE word_id=? AND direction='recognition'",
        (past, viejo.id))
    store.conn.commit()
    # new_words: только новое слово
    assert [w.term for w in store.new_words(1, "es", 25)] == ["nuevo"]
    # due_reviews: только просроченное существующее (по навыку), без новых
    assert [(w.term, s) for w, s in store.due_reviews(1, "es", 25)] == [("viejo", "recognition")]


def test_top_skills(store: Store):
    w = store.add_word(1, "es", "azul", "синий")
    assert store.top_skills([w.id]) == {w.id: "recognition"}
    assert _grade_until_open(store, w.id, "production")
    assert store.top_skills([w.id])[w.id] == "production"  # самый продвинутый


def test_defer_word_defers_recognition_card(store: Store):
    w = store.add_word(1, "es", "azul", "синий")
    assert len(store.get_due_plan(1, session_limit=25)) == 1
    store.mark_introduced(w.id)
    store.defer_word(w.id, days=1)
    assert store.get_due_plan(1, session_limit=25) == []  # ушло на завтра
    assert store.get_word(w.id).reps == 0


# -- миграция --------------------------------------------------------------------

def test_migration_moves_legacy_card_to_user_direction(store: Store):
    store.set_direction(1, "es", "production")
    now = datetime.now(timezone.utc).isoformat()
    card = json.dumps(srs.new_card())
    store.conn.execute(
        """INSERT INTO words (user_id, language, term, translation, example, tags,
             group_name, created_at, due_at, interval_days, stability, difficulty,
             reps, lapses, fsrs_card)
           VALUES (1,'es','legacy','старое',NULL,NULL,NULL,?,?,5,4,5,3,1,?)""",
        (now, now, card),
    )
    store.conn.commit()
    wid = store.conn.execute("SELECT id FROM words WHERE term='legacy'").fetchone()[0]
    assert store.opened_skills(wid) == []  # у легаси-слова нет карточек

    db.init_db(store.conn)  # повторная инициализация запускает миграцию
    assert store.opened_skills(wid) == ["production"]  # переехало в направление режима
    row = _card(store, wid, "production")
    assert row["reps"] == 3  # сохранились накопленные reps
