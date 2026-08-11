"""Tests for the quick intent heuristic (without an LLM)."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from vocab_tutor.bot.intent import quick_intent  # noqa: E402

EXPECTED = "azul"


def test_confident_answer():
    assert quick_intent("azul", EXPECTED) == "answer"
    assert quick_intent("el azul", EXPECTED) == "answer"
    assert quick_intent("azzul", EXPECTED) == "answer"  # опечатка — тоже ответ


def test_confident_question():
    assert quick_intent("почему azul, а не azules?", EXPECTED) == "question"
    assert quick_intent("как будет дом?", EXPECTED) == "question"
    assert quick_intent("объясни разницу ser и estar", EXPECTED) == "question"
    assert quick_intent("что значит camisa", EXPECTED) == "question"


def test_giveup():
    assert quick_intent("не знаю", EXPECTED) == "giveup"
    assert quick_intent("не помню", EXPECTED) == "giveup"
    assert quick_intent("skip", EXPECTED) == "giveup"


def test_ambiguous_goes_to_llm():
    assert quick_intent("casa?", EXPECTED) == "unsure"
    assert quick_intent("это точно так пишется никогда не уверен", EXPECTED) == "unsure"


def test_empty_is_answer():
    assert quick_intent("", EXPECTED) == "answer"
