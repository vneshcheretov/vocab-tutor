"""Тесты логики сессии (пере-опрос) и детерминированного translate-упражнения."""

from __future__ import annotations

import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from vocab_bot.bot.session import MAX_RETRIES, ReviewSession  # noqa: E402
from vocab_bot.llm.openai_provider import OpenAIProvider  # noqa: E402
from vocab_bot.models import Word  # noqa: E402


def _word(wid: int) -> Word:
    now = datetime.now(timezone.utc)
    return Word(id=wid, user_id=1, language="es", term="azul", translation="синий",
                example=None, tags=None, group_name=None, created_at=now, due_at=now,
                interval_days=0, stability=0, difficulty=0, reps=0, lapses=0, fsrs_card={})


def test_requeue_until_limit():
    w = _word(1)
    s = ReviewSession(1, [w])
    assert s.next_word() is w
    # можно вернуть слово в очередь не больше MAX_RETRIES раз
    for _ in range(MAX_RETRIES):
        assert s.requeue(w) is True
    assert s.requeue(w) is False  # лимит исчерпан
    assert len(s.queue) == MAX_RETRIES


def test_attempt_index_alternates_types():
    w = _word(1)
    s = ReviewSession(1, [w])
    idxs = [s.next_attempt_index(w) for _ in range(4)]
    assert idxs == [0, 1, 2, 3]
    types = ["fill_blank" if i % 2 == 0 else "translate" for i in idxs]
    assert types == ["fill_blank", "translate", "fill_blank", "translate"]


def test_translate_exercise_directions():
    p = OpenAIProvider(api_key="sk-test", model_generate="m", model_check="m")
    w = _word(1)
    rec = p._translate_exercise(w, "recognition", "ru")
    assert rec.expected == "синий" and "азул" not in rec.prompt.lower()
    prod = p._translate_exercise(w, "production", "ru")
    assert prod.expected == "azul" and "синий" in prod.prompt
    imm = p._translate_exercise(w, "immersion", "ru")
    assert imm.expected == "azul" and imm.exercise_type == "translate"
