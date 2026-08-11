"""Stage 1 roadmap tests: M1 (reveal loop), M2 (introduction), M6 (log)."""

from __future__ import annotations

import sys
from collections import deque
from datetime import datetime, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from vocab_tutor import db  # noqa: E402
from vocab_tutor.backend import Store  # noqa: E402
from vocab_tutor.bot.session import (  # noqa: E402
    MAX_RETRIES,
    REVEAL_DEFAULT,
    REVEAL_MAX,
    REVEAL_MIN,
    ReviewSession,
    consolidation_ok,
    reveal_timeout,
)
from vocab_tutor.models import Word  # noqa: E402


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


# -- M1: consolidation, offset re-ask, T_reveal ---------------------------------

def test_consolidation_ok_ignores_case_and_accents():
    assert consolidation_ok("Café", "cafe")
    assert consolidation_ok("  CASA ", "casa")
    assert consolidation_ok("está", "esta")
    assert not consolidation_ok("gato", "perro")


def test_requeue_offset_and_limit():
    w = _word(1)
    fillers = [(_word(i), "recognition") for i in range(2, 8)]  # 6 fillers
    s = ReviewSession(1, [(w, "recognition"), *fillers])
    assert s.next_word() is w  # take w, 6 fillers in the queue
    assert s.requeue() is True
    pos = [it[0] for it in s.queue].index(w)
    assert 4 <= pos <= 6  # requeued not next, but 4–6 cards later
    assert s.requeue() is True
    assert s.requeue() is False  # MAX_RETRIES limit exhausted
    assert s.retries[(w.id, "recognition")] == MAX_RETRIES


def test_session_items_track_skill_keys():
    # B: one word queued for multiple skills — FSRS/closing keyed by (word, skill)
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
    assert not s.is_scheduled()          # a different skill — a separate key
    assert (w.id, "recognition") in s.completed


def test_reveal_timeout_default_and_clamped():
    assert reveal_timeout(None) == REVEAL_DEFAULT
    assert reveal_timeout(deque([5.0] * 3)) == REVEAL_DEFAULT  # few samples
    # median 10 * 2.5 = 25 → clamped to the maximum
    assert reveal_timeout(deque([10.0] * 5)) == REVEAL_MAX
    # median 2 * 2.5 = 5 → raised to the minimum
    assert reveal_timeout(deque([2.0] * 5)) == REVEAL_MIN
    # median 4 * 2.5 = 10 → within range
    assert reveal_timeout(deque([4.0] * 6)) == 10.0


# -- M2: introduction and deferral ----------------------------------------------

def test_intro_tracking_and_defer(store: Store):
    w = store.add_word(1, "es", "mostaza", "горчица")
    assert store.was_introduced(w.id) is False
    # a new word is available today
    assert any(x.id == w.id for x in store.get_due_words(1, session_limit=25))

    store.mark_introduced(w.id)
    store.defer_word(w.id, days=1)
    assert store.was_introduced(w.id) is True
    # after the introduction, the real test is not today
    assert all(x.id != w.id for x in store.get_due_words(1, session_limit=25))
    # the card stayed "new" (reps untouched, no FSRS write)
    assert store.get_word(w.id).reps == 0


def test_mark_introduced_is_idempotent(store: Store):
    w = store.add_word(1, "es", "azul", "синий")
    store.mark_introduced(w.id)
    store.mark_introduced(w.id)  # again — no error
    assert store.was_introduced(w.id) is True


# -- M6: wrong-answer log --------------------------------------------------------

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
