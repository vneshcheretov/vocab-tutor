"""Тесты Этапа 1 плана развития: M1 (reveal-петля), M2 (знакомство), M6 (лог)."""

from __future__ import annotations

import sys
from collections import deque
from datetime import datetime, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from vocab_bot import db  # noqa: E402
from vocab_bot.backend import Store  # noqa: E402
from vocab_bot.bot.session import (  # noqa: E402
    MAX_RETRIES,
    REVEAL_DEFAULT,
    REVEAL_MAX,
    REVEAL_MIN,
    ReviewSession,
    consolidation_ok,
    reveal_timeout,
)
from vocab_bot.models import Word  # noqa: E402


@pytest.fixture()
def store() -> Store:
    conn = db.connect(":memory:")
    db.init_db(conn)
    return Store(conn)


def _word(wid: int) -> Word:
    now = datetime.now(timezone.utc)
    return Word(id=wid, user_id=1, language="es", term="azul", translation="синий",
                example=None, tags=None, group_name=None, created_at=now, due_at=now,
                interval_days=0, stability=0, difficulty=0, reps=0, lapses=0, fsrs_card={})


# -- M1: закрепление, offset-переспрос, T_reveal --------------------------------

def test_consolidation_ok_ignores_case_and_accents():
    assert consolidation_ok("Café", "cafe")
    assert consolidation_ok("  CASA ", "casa")
    assert consolidation_ok("está", "esta")
    assert not consolidation_ok("gato", "perro")


def test_requeue_offset_and_limit():
    w = _word(1)
    fillers = [(_word(i), "recognition") for i in range(2, 8)]  # 6 заполнителей
    s = ReviewSession(1, [(w, "recognition"), *fillers])
    assert s.next_word() is w  # достаём w, в очереди 6 заполнителей
    assert s.requeue() is True
    pos = [it[0] for it in s.queue].index(w)
    assert 4 <= pos <= 6  # вернули не следующим, а через 4–6 карточек
    assert s.requeue() is True
    assert s.requeue() is False  # лимит MAX_RETRIES исчерпан
    assert s.retries[(w.id, "recognition")] == MAX_RETRIES


def test_session_items_track_skill_keys():
    # B: одно слово в очереди на нескольких навыках — FSRS/закрытие по (слово, навык)
    w = _word(1)
    s = ReviewSession(1, [(w, "recognition"), (w, "production")], ladder=True)
    assert s.planned == 2 and s.ladder
    s.next_word()
    assert s.current is w and s.current_skill == "recognition"
    s.mark_scheduled()
    s.mark_completed()
    assert s.is_scheduled()
    s.next_word()
    assert s.current_skill == "production"
    assert not s.is_scheduled()          # другой навык — отдельный ключ
    assert (w.id, "recognition") in s.completed


def test_reveal_timeout_default_and_clamped():
    assert reveal_timeout(None) == REVEAL_DEFAULT
    assert reveal_timeout(deque([5.0] * 3)) == REVEAL_DEFAULT  # мало данных
    # медиана 10 * 2.5 = 25 → зажимается до максимума
    assert reveal_timeout(deque([10.0] * 5)) == REVEAL_MAX
    # медиана 2 * 2.5 = 5 → поднимается до минимума
    assert reveal_timeout(deque([2.0] * 5)) == REVEAL_MIN
    # медиана 4 * 2.5 = 10 → внутри диапазона
    assert reveal_timeout(deque([4.0] * 6)) == 10.0


# -- M2: знакомство и отсрочка --------------------------------------------------

def test_intro_tracking_and_defer(store: Store):
    w = store.add_word(1, "es", "mostaza", "горчица")
    assert store.was_introduced(w.id) is False
    # новое слово доступно сегодня
    assert any(x.id == w.id for x in store.get_due_words(1, session_limit=25))

    store.mark_introduced(w.id)
    store.defer_word(w.id, days=1)
    assert store.was_introduced(w.id) is True
    # после знакомства реальная проверка — не сегодня
    assert all(x.id != w.id for x in store.get_due_words(1, session_limit=25))
    # карточка осталась «новой» (reps не тронут, FSRS не писался)
    assert store.get_word(w.id).reps == 0


def test_mark_introduced_is_idempotent(store: Store):
    w = store.add_word(1, "es", "azul", "синий")
    store.mark_introduced(w.id)
    store.mark_introduced(w.id)  # повторно — без ошибки
    assert store.was_introduced(w.id) is True


# -- M6: журнал неверных ответов ------------------------------------------------

def test_log_wrong_answer(store: Store):
    w = store.add_word(1, "es", "azul", "синий")
    store.log_wrong_answer(w.id, "rojo", "again", 3200, "translate")
    row = store.conn.execute(
        "SELECT user_answer, verdict, latency_ms, exercise_type FROM wrong_answers"
    ).fetchone()
    assert row["user_answer"] == "rojo"
    assert row["verdict"] == "again"
    assert row["latency_ms"] == 3200
    assert row["exercise_type"] == "translate"


def test_wrong_answers_cascade_on_word_delete(store: Store):
    w = store.add_word(1, "es", "azul", "синий")
    store.log_wrong_answer(w.id, "rojo", "again", 100, "translate")
    store.delete_word(w.id)
    cnt = store.conn.execute("SELECT COUNT(*) FROM wrong_answers").fetchone()[0]
    assert cnt == 0  # ON DELETE CASCADE
