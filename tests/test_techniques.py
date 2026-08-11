"""Tests: native multi-form checking and ladder technique selection (/techniques)."""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from vocab_tutor import db  # noqa: E402
from vocab_tutor.backend import Store  # noqa: E402
from vocab_tutor.models import CheckResult, Exercise, Settings, answer_variants  # noqa: E402
from vocab_tutor.session_engine import SessionEngine, _exact  # noqa: E402
from vocab_tutor.session_store import MemorySessionStore  # noqa: E402

run = asyncio.run


class FakeProvider:
    async def assign_groups(self, words, base, existing):
        return {}

    async def generate_exercise(self, word, direction, base, exercise_type="fill_blank",
                                level="A2"):
        if exercise_type == "translate":
            if direction == "recognition":
                return Exercise(word.id, "translate", f"Переведи: {word.term}", word.translation)
            return Exercise(word.id, "translate", f"Как будет: {word.translation}", word.term)
        return Exercise(word.id, "fill_blank", "Вижу ___.", word.term, {})

    async def check_answer(self, word, exercise, answer, direction, base):
        return CheckResult(True, "good", "ok")


def test_answer_variants_splits_forms():
    assert answer_variants("официант/официантка") == {"официант", "официантка"}
    assert answer_variants("el/la camarero") == {"el", "la camarero"}
    assert answer_variants("gato, gata") == {"gato", "gata"}
    assert answer_variants("sí o no") == {"sí", "no"}
    assert answer_variants("") == set()


def test_exact_accepts_any_single_form():
    assert _exact("официант", "официант/официантка") is True
    assert _exact("ОФИЦИАНТКА ", "официант/официантка") is True
    assert _exact("повар", "официант/официантка") is False


def test_skills_for_uses_techniques_override():
    s = Settings(user_id=1, techniques=("recognition", "immersion"))
    # canonical order (recognition before immersion), context/production dropped
    assert s.skills_for("es") == ("recognition", "immersion")


def test_skills_for_defaults_to_mode_ceiling():
    s = Settings(user_id=1, lang_prefs={"es": {"direction": "production"}})
    assert s.skills_for("es") == ("recognition", "production")


def test_engine_review_honors_selected_techniques():
    conn = db.connect(":memory:")
    db.init_db(conn)
    store = Store(conn)
    store.get_settings(1)
    store.set_techniques(1, ["recognition", "context"])
    store.add_word(1, "es", "azul", "синий")

    engine = SessionEngine(store, FakeProvider(), MemorySessionStore())
    view = run(engine.start(1, "review", "es"))
    # a new word is run through only the two selected techniques
    assert view["planned"] == 2
    assert view["card"]["skill"] == "recognition"


def test_graduation_respects_selected_techniques():
    """Leak closed: growth opens only the selected skills and skips unselected ones."""
    conn = db.connect(":memory:")
    db.init_db(conn)
    store = Store(conn)
    store.get_settings(1)

    store.set_techniques(1, ["recognition", "immersion"])
    w = store.add_word(1, "es", "azul", "синий")
    store._maybe_open_next(w.id, "recognition", stability=10.0, difficulty=5.0)
    opened = {r["direction"] for r in
              conn.execute("SELECT direction FROM fsrs_cards WHERE word_id = ?", (w.id,))}
    assert "immersion" in opened          # jumped to the next SELECTED skill
    assert "production" not in opened     # unselected ones didn't open
    assert "context" not in opened


def test_graduation_default_opens_next_contiguous():
    conn = db.connect(":memory:")
    db.init_db(conn)
    store = Store(conn)
    store.get_settings(1)  # no techniques set → /mode ceiling (immersion by default)

    w = store.add_word(1, "es", "rojo", "красный")
    store._maybe_open_next(w.id, "recognition", stability=10.0, difficulty=5.0)
    opened = {r["direction"] for r in
              conn.execute("SELECT direction FROM fsrs_cards WHERE word_id = ?", (w.id,))}
    assert "production" in opened  # without techniques — a normal contiguous ladder


def test_set_techniques_persists_in_canonical_order():
    conn = db.connect(":memory:")
    db.init_db(conn)
    store = Store(conn)
    store.get_settings(1)
    store.set_techniques(1, ["immersion", "recognition"])  # deliberately out of order
    assert store.get_settings(1).techniques == ("recognition", "immersion")
    store.set_techniques(1, [])  # reset
    assert store.get_settings(1).techniques == ()
