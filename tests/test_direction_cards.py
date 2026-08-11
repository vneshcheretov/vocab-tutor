"""M3 tests: separate FSRS cards per skill, the ladder, seeding, migration."""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from vocab_tutor import db, srs  # noqa: E402
from vocab_tutor.backend import Store  # noqa: E402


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


# -- basics ----------------------------------------------------------------------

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
    # the mirror in words reflects the summed reps
    assert store.get_word(w.id).reps == 1


# -- ladder and seeding ----------------------------------------------------------

def test_graduation_opens_next_skill_seeded(store: Store):
    w = store.add_word(1, "es", "azul", "синий")
    assert _grade_until_open(store, w.id, "production"), "production didn't open"
    rec = _card(store, w.id, "recognition")
    prod = _card(store, w.id, "production")
    from vocab_tutor.models import SEED_FACTOR
    assert prod["reps"] == 0                          # the new skill isn't tested yet
    assert 0 < prod["stability"] < rec["stability"]   # the seed is smaller than the source
    # seed = recognition stability at the moment of opening * SEED_FACTOR
    assert prod["stability"] == pytest.approx(rec["stability"] * SEED_FACTOR, rel=1e-6)


def test_ceiling_blocks_progression(store: Store):
    store.set_direction(1, "es", "recognition")  # ceiling — recognition only
    w = store.add_word(1, "es", "azul", "синий")
    opened = _grade_until_open(store, w.id, "production", tries=8)
    assert opened is False
    assert store.opened_skills(w.id) == ["recognition"]


def test_production_ceiling_allows_production_not_context(store: Store):
    store.set_direction(1, "es", "production")
    w = store.add_word(1, "es", "azul", "синий")
    assert _grade_until_open(store, w.id, "production", tries=8)
    # push production up — context must not open (production ceiling)
    for _ in range(8):
        store.record_review(w.id, "easy", "translate", direction="production")
    assert _card(store, w.id, "context") is None


# -- plan and skills -------------------------------------------------------------

def test_get_due_plan_returns_skill_and_dedups(store: Store):
    w = store.add_word(1, "es", "azul", "синий")
    # a new word — in the plan as (word, recognition)
    plan = store.get_due_plan(1, session_limit=25)
    assert len(plan) == 1
    word, skill = plan[0]
    assert word.id == w.id and skill == "recognition"

    # open production; still at most one item per word in the plan
    assert _grade_until_open(store, w.id, "production")
    # make both cards overdue
    past = (datetime.now(timezone.utc)).replace(year=2000).isoformat()
    store.conn.execute("UPDATE fsrs_cards SET due_at = ? WHERE word_id = ?", (past, w.id))
    store.conn.commit()
    plan2 = store.get_due_plan(1, session_limit=25)
    assert len([p for p in plan2 if p[0].id == w.id]) == 1  # dedup by word


def test_seeded_skill_surfaces_in_plan_when_due(store: Store):
    w = store.add_word(1, "es", "azul", "синий")
    assert _grade_until_open(store, w.id, "production")
    now = datetime.now(timezone.utc).isoformat()
    future = datetime(2999, 1, 1, tzinfo=timezone.utc).isoformat()
    # production is due, recognition is far in the future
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
    # new_words: only the new word
    assert [w.term for w in store.new_words(1, "es", 25)] == ["nuevo"]
    # due_reviews: only the overdue existing one (by skill), no new words
    assert [(w.term, s) for w, s in store.due_reviews(1, "es", 25)] == [("viejo", "recognition")]


def test_top_skills(store: Store):
    w = store.add_word(1, "es", "azul", "синий")
    assert store.top_skills([w.id]) == {w.id: "recognition"}
    assert _grade_until_open(store, w.id, "production")
    assert store.top_skills([w.id])[w.id] == "production"  # the most advanced


def test_defer_word_defers_recognition_card(store: Store):
    w = store.add_word(1, "es", "azul", "синий")
    assert len(store.get_due_plan(1, session_limit=25)) == 1
    store.mark_introduced(w.id)
    store.defer_word(w.id, days=1)
    assert store.get_due_plan(1, session_limit=25) == []  # moved to tomorrow
    assert store.get_word(w.id).reps == 0


# -- migration -------------------------------------------------------------------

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
    assert store.opened_skills(wid) == []  # the legacy word has no cards

    db.init_db(store.conn)  # re-initialization triggers the migration
    assert store.opened_skills(wid) == ["production"]  # moved to the mode's direction
    row = _card(store, wid, "production")
    assert row["reps"] == 3  # accumulated reps are preserved
