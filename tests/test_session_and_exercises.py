"""Tests for session logic (re-asking) and the deterministic translate exercise."""

from __future__ import annotations

import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from vocab_tutor.bot.session import (  # noqa: E402
    MAX_RETRIES,
    ReviewSession,
    exercise_type_for,
)
from vocab_tutor.llm.openai_provider import OpenAIProvider  # noqa: E402
from vocab_tutor.models import Word  # noqa: E402


def _word(wid: int) -> Word:
    now = datetime.now(timezone.utc)
    return Word(id=wid, user_id=1, language="es", term="azul", translation="синий",
                example=None, tags=None, group_name=None, created_at=now, due_at=now,
                interval_days=0, stability=0, difficulty=0, reps=0, lapses=0, fsrs_card={})


def test_requeue_until_limit():
    w = _word(1)
    s = ReviewSession(1, [(w, "recognition")])
    assert s.next_word() is w
    # the current (word, skill) can be requeued at most MAX_RETRIES times
    for _ in range(MAX_RETRIES):
        assert s.requeue() is True
    assert s.requeue() is False  # limit exhausted
    assert len(s.queue) == MAX_RETRIES


def test_exercise_type_follows_direction():
    # recognition/production lead with translation (mode visible from the first card)
    assert exercise_type_for("recognition", 0) == "translate"
    assert exercise_type_for("recognition", 1) == "fill_blank"
    assert exercise_type_for("production", 0) == "translate"
    # immersion leads with a context cloze
    assert exercise_type_for("immersion", 0) == "fill_blank"
    assert exercise_type_for("immersion", 1) == "translate"


def test_translate_exercise_directions():
    p = OpenAIProvider(api_key="sk-test", model_generate="m", model_check="m")
    w = _word(1)
    rec = p._translate_exercise(w, "recognition", "ru")
    assert rec.expected == "синий" and "азул" not in rec.prompt.lower()
    prod = p._translate_exercise(w, "production", "ru")
    assert prod.expected == "azul" and "синий" in prod.prompt
    imm = p._translate_exercise(w, "immersion", "ru")
    assert imm.expected == "azul" and imm.exercise_type == "translate"


def test_hint_masks_target_word():
    p = OpenAIProvider(api_key="sk-test", model_generate="m", model_check="m")
    w = _word(1)
    hint = p._hint("azul es un color (синий цвет)", w, "azul")
    assert "azul" not in hint.lower()
    assert "___" in hint
