"""Tests for the frontend-agnostic service (shared by Telegram and the API)."""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from vocab_tutor import db, service  # noqa: E402
from vocab_tutor.backend import Store  # noqa: E402


class FakeProvider:
    async def assign_groups(self, words, base, existing):
        # Without a real LLM: dump everything into the "Разное" (Misc) topic.
        return {w.id: ("Разное", "") for w in words}


def _store() -> Store:
    conn = db.connect(":memory:")
    db.init_db(conn)
    return Store(conn)


def test_import_words_with_header_group():
    store = _store()
    res = asyncio.run(service.import_words(
        store, FakeProvider(), 1, "es", "Цвета\nazul - синий\nrojo - красный"))
    assert res.added == 2 and res.skipped == 0
    assert res.group == "Цвета" and res.language == "es"
    assert dict(store.list_groups(1, "es"))["Цвета"] == 2  # LLM clustering wasn't called


def test_import_words_autocluster_and_dupes():
    store = _store()
    store.add_word(1, "es", "azul", "синий")
    res = asyncio.run(service.import_words(
        store, FakeProvider(), 1, "es", "azul - голубой\nrojo - красный"))
    assert res.added == 1 and res.skipped == 1   # azul — duplicate
    assert res.group is None                     # no topic given → auto-clustering
    assert dict(store.list_groups(1, "es")).get("Разное") == 1


def test_plan_summary():
    store = _store()
    store.add_word(1, "es", "nuevo", "новый")
    p = service.plan_summary(store, 1, "es")
    assert p.language == "es" and p.new_words == 1 and p.done_today is False
