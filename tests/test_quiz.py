"""Tests for quiz option assembly and QuizSession state."""

from __future__ import annotations

import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from vocab_tutor.bot.handlers import QUIZ_OPTIONS, _quiz_options  # noqa: E402
from vocab_tutor.bot.session import QuizSession  # noqa: E402
from vocab_tutor.models import Word  # noqa: E402


def _word(wid: int, term: str) -> Word:
    now = datetime.now(timezone.utc)
    return Word(id=wid, user_id=1, language="es", term=term, translation="x",
                example=None, tags=None, group_name=None, created_at=now, due_at=now,
                interval_days=0, stability=0, difficulty=0, reps=0, lapses=0, fsrs_card={})


def test_quiz_options_include_correct_and_are_unique():
    pool = ["azul", "rojo", "verde", "amarillo", "negro"]
    options, idx = _quiz_options("azul", pool)
    assert options[idx] == "azul"           # the correct one in its place
    assert len(options) == QUIZ_OPTIONS      # 1 correct + 3 distractors
    assert len(set(o.lower() for o in options)) == len(options)  # no duplicates
    assert "azul" not in [o for i, o in enumerate(options) if i != idx]


def test_quiz_options_small_pool():
    options, idx = _quiz_options("azul", ["azul", "rojo"])
    assert options[idx] == "azul"
    assert len(options) == 2  # few distractors — as many as there are


def test_quiz_session_flow():
    q = QuizSession(1, [_word(1, "azul"), _word(2, "rojo")], pool=["azul", "rojo"])
    assert q.total == 2 and q.current.term == "azul"
    q.advance()
    assert q.current.term == "rojo"
    q.advance()
    assert q.current is None  # quiz finished
