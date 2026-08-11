"""Tests for the "phrase translation" technique (sentence) — an optional output skill."""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from vocab_tutor import db  # noqa: E402
from vocab_tutor.backend import Store  # noqa: E402
from vocab_tutor.models import CheckResult, Exercise, Settings  # noqa: E402
from vocab_tutor.session_engine import SessionEngine  # noqa: E402
from vocab_tutor.session_store import MemorySessionStore  # noqa: E402

run = asyncio.run


class FakeProvider:
    async def assign_groups(self, words, base, existing):
        return {}

    async def generate_exercise(self, word, direction, base, exercise_type="fill_blank",
                                level="A2"):
        if exercise_type == "sentence":
            return Exercise(
                word.id, "sentence", f"Я вижу {word.translation}.", f"Veo {word.term}.",
                {"target": word.term, "reference": f"Veo {word.term}.",
                 "hints": [{"word": "veo", "translation": "вижу"}]})
        if exercise_type == "translate":
            return Exercise(word.id, "translate", "?", word.term)
        return Exercise(word.id, "fill_blank", "___.", word.term, {})

    async def check_translation(self, word, exercise, answer, base):
        ok = word.term.lower() in answer.lower()
        return CheckResult(ok, "good" if ok else "again", "ok" if ok else "нет слова")


def _engine():
    conn = db.connect(":memory:")
    db.init_db(conn)
    store = Store(conn)
    return store, SessionEngine(store, FakeProvider(), MemorySessionStore())


def test_sentence_is_opt_in_only():
    # By default (no techniques), the top sentence skill isn't part of the ladder.
    s = Settings(user_id=1)
    assert "sentence" not in s.skills_for("es")
    # Selected via /techniques — it appeared.
    s2 = Settings(user_id=1, techniques=("recognition", "sentence"))
    assert s2.skills_for("es") == ("recognition", "sentence")


def test_sentence_card_hides_reference_and_shows_hints():
    store, engine = _engine()
    store.get_settings(1)
    store.set_techniques(1, ["sentence"])
    store.add_word(1, "es", "azul", "синий")

    view = run(engine.start(1, "review", "es"))
    assert view["planned"] == 1
    card = view["card"]
    assert card["exercise_type"] == "sentence" and card["skill"] == "sentence"
    assert card["hints"] and card["hints"][0]["word"] == "veo"
    # neither the target word nor the reference translation leaks into the question card
    assert "target" not in card
    assert "azul" not in str(card)          # the target word isn't revealed
    assert "Veo azul." not in str(card)     # the reference isn't revealed
    assert card["prompt"] == "Я вижу синий."


def test_sentence_correct_answer_grades_good_and_completes():
    store, engine = _engine()
    store.get_settings(1)
    store.set_techniques(1, ["sentence"])
    w = store.add_word(1, "es", "azul", "синий")

    run(engine.start(1, "review", "es"))
    view = run(engine.answer(1, "Veo azul.", 2000))
    assert view["result"]["correct"] is True and view["result"]["grade"] == "good"
    assert view["phase"] == "finished"
    # the sentence skill's FSRS card is written.
    row = store.conn.execute(
        "SELECT reps FROM fsrs_cards WHERE word_id = ? AND direction = 'sentence'", (w.id,)
    ).fetchone()
    assert row and row["reps"] == 1


def test_sentence_wrong_answer_reveals_reference():
    store, engine = _engine()
    store.get_settings(1)
    store.set_techniques(1, ["sentence"])
    store.add_word(1, "es", "azul", "синий")

    run(engine.start(1, "review", "es"))
    view = run(engine.answer(1, "не знаю как", 5000))
    assert view["phase"] == "consolidation" and view["card"]["kind"] == "reveal"
    assert view["card"]["example"] == "Veo azul."   # showed the reference translation
    assert view["card"]["target"] == "azul"         # we consolidate the word itself
