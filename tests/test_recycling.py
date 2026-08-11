"""Stage 4 tests: R1 (word selection/highlighting), R4 (profile), M7 (distractors)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from vocab_tutor import db  # noqa: E402
from vocab_tutor.backend import Store  # noqa: E402
from vocab_tutor.bot.handlers import (  # noqa: E402
    QUIZ_OPTIONS,
    _es_only,
    _exact_answer,
    _quiz_options,
    _skill_bar,
)


@pytest.fixture()
def store() -> Store:
    conn = db.connect(":memory:")
    db.init_db(conn)
    return Store(conn)


# -- M7: distractors from real confusions ---------------------------------------

def test_confusions_returns_distinct_recent(store: Store):
    w = store.add_word(1, "es", "azul", "синий")
    store.log_wrong_answer(w.id, "rojo", "again", 100, "translate")
    store.log_wrong_answer(w.id, "Rojo", "again", 120, "translate")  # case-insensitive duplicate
    store.log_wrong_answer(w.id, "verde", "again", 130, "translate")
    conf = store.confusions(w.id, limit=3)
    assert "verde" in conf and any(c.lower() == "rojo" for c in conf)
    assert len(conf) == 2  # rojo/Rojo collapsed


def test_quiz_options_prefers_confusions():
    correct = "azul"
    pool = ["blanco", "negro", "gris", "marrón"]
    preferred = ["rojo", "verde"]  # real confusions
    options, idx = _quiz_options(correct, pool, preferred)
    assert options[idx] == correct
    assert len(options) == QUIZ_OPTIONS
    # confusions made it into the options with priority
    lowered = {o.lower() for o in options}
    assert "rojo" in lowered and "verde" in lowered


def test_quiz_options_backward_compatible_without_preferred():
    options, idx = _quiz_options("azul", ["rojo", "verde", "negro", "gris"])
    assert options[idx] == "azul" and len(options) == QUIZ_OPTIONS


# -- R4: word profile (bars) ----------------------------------------------------

def test_es_only_strips_russian_parenthetical():
    # immersion: strip parenthesised native inserts, Spanish remains
    assert _es_only("un condimento amarillo (жёлтая приправа)") == "un condimento amarillo"
    assert _es_only("casa (дом) grande") == "casa grande"
    assert _es_only("algo para dormir") == "algo para dormir"     # no parentheses — as is
    assert _es_only("nivel (A2) básico") == "nivel (A2) básico"   # non-Cyrillic parentheses untouched


def test_exact_answer_case_insensitive():
    assert _exact_answer("Casa", "casa")
    assert _exact_answer("  MOSTAZA ", "mostaza")
    assert not _exact_answer("café", "cafe")   # diacritics ≠ exact → let the LLM decide
    assert not _exact_answer("perro", "gato")
    assert not _exact_answer("casa", "")        # empty expected
    assert not _exact_answer("casa", None)


def test_skill_bar_monotonic_and_bounded():
    assert _skill_bar(0) == "▱" * 10
    assert _skill_bar(100).count("▰") == 10  # limit
    assert _skill_bar(9).count("▰") == 3     # sqrt scale: 9 → 3
    assert _skill_bar(25).count("▰") == 5
    # monotonicity
    assert _skill_bar(1).count("▰") <= _skill_bar(4).count("▰") <= _skill_bar(16).count("▰")


def test_word_skills_reports_opened(store: Store):
    w = store.add_word(1, "es", "azul", "синий")
    sk = store.word_skills(w.id)
    assert list(sk) == ["recognition"]
    assert sk["recognition"]["reps"] == 0 and sk["recognition"]["stability"] == 0


# -- R1: word selection for text -------------------------------------------------

def test_recycling_words_prefers_in_work(store: Store):
    new = store.add_word(1, "es", "nuevo", "новый")            # reps=0
    work = store.add_word(1, "es", "trabajo", "работа")
    store.record_review(work.id, "good", "translate", direction="recognition")  # reps>0
    words = store.recycling_words(1, "es", limit=10)
    assert words[0].id == work.id  # "in progress" first
    assert {w.id for w in words} == {new.id, work.id}
