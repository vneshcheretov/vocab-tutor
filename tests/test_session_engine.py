"""Tests for the learning loop over the core (SessionEngine + in-memory SessionStore)."""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from vocab_tutor import db  # noqa: E402
from vocab_tutor.backend import Store  # noqa: E402
from vocab_tutor.models import CheckResult, Exercise  # noqa: E402
from vocab_tutor.session_engine import SessionEngine  # noqa: E402
from vocab_tutor.session_store import MemorySessionStore  # noqa: E402

run = asyncio.run


class FakeProvider:
    """Deterministic provider: translate/cloze by template, checking against expected."""

    async def assign_groups(self, words, base, existing):
        return {}

    async def generate_exercise(self, word, direction, base, exercise_type="fill_blank",
                                level="A2"):
        if exercise_type == "translate":
            if direction == "recognition":
                return Exercise(word.id, "translate", f"Переведи: {word.term}", word.translation)
            return Exercise(word.id, "translate", f"Как будет: {word.translation}", word.term)
        return Exercise(word.id, "fill_blank", f"Вижу ___ ({word.translation}).", word.term,
                        {"translation": f"[{word.term}]", "hint": word.translation})

    async def check_answer(self, word, exercise, answer, direction, base):
        ok = answer.strip().lower() == (exercise.expected or "").strip().lower()
        return CheckResult(is_correct=ok, grade="good" if ok else "again",
                           feedback="верно" if ok else "мимо")


def _engine():
    conn = db.connect(":memory:")
    db.init_db(conn)
    store = Store(conn)
    return store, SessionEngine(store, FakeProvider(), MemorySessionStore())


def _expected_for(store, card):
    """The correct answer for the current card: recognition — translation, else — the term."""
    w = store.get_word(card["word_id"])
    return w.translation if card["skill"] == "recognition" else w.term


def test_full_review_walk_completes():
    store, engine = _engine()
    store.add_word(1, "es", "azul", "синий", group_name="Цвета")

    view = run(engine.start(1, "review", "es"))
    assert view["phase"] == "question"
    assert view["planned"] == 4  # a new word in /review goes through the full ladder

    steps = 0
    while view["phase"] == "question":
        view = run(engine.answer(1, _expected_for(store, view["card"]), 1500))
        steps += 1
        assert steps <= 6

    assert view["phase"] == "finished"
    assert view["summary"]["done"] == 4 and view["summary"]["planned"] == 4
    assert store.review_done_today(1) is True


def test_wrong_answer_reveals_then_consolidates():
    store, engine = _engine()
    store.add_word(1, "es", "rojo", "красный")

    run(engine.start(1, "review", "es"))
    view = run(engine.answer(1, "неверно", 3000))
    assert view["phase"] == "consolidation"
    assert view["card"]["kind"] == "reveal"
    assert view["card"]["target"]
    assert view["result"]["correct"] is False

    view = run(engine.answer(1, view["card"]["target"]))
    assert view["result"]["consolidation_ok"] is True
    assert view["phase"] in ("question", "finished")


def test_reveal_endpoint_on_giveup():
    store, engine = _engine()
    store.add_word(1, "es", "verde", "зелёный")
    run(engine.start(1, "review", "es"))

    view = run(engine.reveal(1))
    assert view["phase"] == "consolidation"
    assert view["card"]["reason"] == "giveup"


def test_practice_does_not_touch_schedule():
    store, engine = _engine()
    w = store.add_word(1, "es", "casa", "дом", group_name="Дом")
    before = store.get_word(w.id).reps

    view = run(engine.start(1, "practice", "es", group="Дом"))
    assert view["phase"] == "question" and view["practice"] is True
    while view["phase"] == "question":
        view = run(engine.answer(1, _expected_for(store, view["card"]), 1000))

    assert store.get_word(w.id).reps == before
    assert store.review_done_today(1) is False


def test_empty_review_when_nothing_due():
    store, engine = _engine()
    view = run(engine.start(1, "review", "es"))
    assert view["phase"] == "empty" and view["reason"] == "nothing_due"
