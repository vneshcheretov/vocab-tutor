"""Тесты frontend-agnostic сервиса (общего для Telegram и API)."""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from vocab_bot import db, service  # noqa: E402
from vocab_bot.backend import Store  # noqa: E402


class FakeProvider:
    async def assign_groups(self, words, base, existing):
        # Без реального LLM: раскидываем всё в тему «Разное».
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
    assert dict(store.list_groups(1, "es"))["Цвета"] == 2  # LLM-кластеризацию не звали


def test_import_words_autocluster_and_dupes():
    store = _store()
    store.add_word(1, "es", "azul", "синий")
    res = asyncio.run(service.import_words(
        store, FakeProvider(), 1, "es", "azul - голубой\nrojo - красный"))
    assert res.added == 1 and res.skipped == 1   # azul — дубль
    assert res.group is None                     # тему не задавали → авто-кластеризация
    assert dict(store.list_groups(1, "es")).get("Разное") == 1


def test_plan_summary():
    store = _store()
    store.add_word(1, "es", "nuevo", "новый")
    p = service.plan_summary(store, 1, "es")
    assert p.language == "es" and p.new_words == 1 and p.done_today is False
