"""Tests for the flexible import parser."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from vocab_tutor import importer  # noqa: E402


def test_various_separators():
    text = "mostaza - горчица\nazul; синий\nrojo\tкрасный"
    words = importer.parse(text)
    assert [(w.term, w.translation) for w in words] == [
        ("mostaza", "горчица"),
        ("azul", "синий"),
        ("rojo", "красный"),
    ]


def test_group_headers():
    text = "# Цвета\nazul - синий\n## Семья\nhermano - брат"
    words = importer.parse(text)
    assert words[0].group == "Цвета"
    assert words[1].group == "Семья"


def test_skips_bad_and_blank_lines():
    text = "\nодно_слово_без_перевода\n\nagua - вода\n"
    words = importer.parse(text)
    assert len(words) == 1
    assert words[0].term == "agua"


def test_first_line_group():
    # a first line without a separator → topic for the whole file
    assert importer.first_line_group("Профессии\nmédico - врач\nabogado - юрист") == "Профессии"
    # the first line is already a pair → no header
    assert importer.first_line_group("médico - врач\nabogado - юрист") is None
    # a '#' header is handled by parse(), not treated as a "bare" header
    assert importer.first_line_group("# Профессии\nmédico - врач") is None
    # leading blank lines are skipped
    assert importer.first_line_group("\n\nЕда\npan - хлеб") == "Еда"
    assert importer.first_line_group("") is None


def test_detect_language_hint():
    assert importer.detect_language_hint("es Цвета") == ("es", "Цвета")
    assert importer.detect_language_hint("en") == ("en", None)
    assert importer.detect_language_hint("Просто группа") == (None, "Просто группа")
    assert importer.detect_language_hint(None) == (None, None)
