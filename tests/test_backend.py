"""Тесты ядра без LLM: добавление, группы, очередь, FSRS, статистика, настройки."""

from __future__ import annotations

import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from vocab_bot import db  # noqa: E402
from vocab_bot.backend import Store  # noqa: E402
from vocab_bot.models import ParsedWord  # noqa: E402


@pytest.fixture()
def store() -> Store:
    conn = db.connect(":memory:")
    db.init_db(conn)
    return Store(conn)


def _mature(store: Store, word_id: int) -> None:
    store.conn.execute(
        "UPDATE words SET due_at = ? WHERE id = ?",
        ((datetime.now(timezone.utc) - timedelta(days=1)).isoformat(), word_id),
    )
    store.conn.commit()


def test_add_word_sets_due_tomorrow(store: Store):
    w = store.add_word(1, "es", "mostaza", "горчица")
    assert w.term == "mostaza" and w.language == "es"
    assert w.reps == 0 and w.lapses == 0
    assert w.due_at > datetime.now(timezone.utc)


def test_add_many_and_groups(store: Store):
    items = [
        ParsedWord("azul", "синий", "Цвета"),
        ParsedWord("rojo", "красный", "Цвета"),
        ParsedWord("hermano", "брат", "Семья"),
    ]
    created = store.add_many(1, "es", items)
    assert len(created) == 3
    groups = dict(store.list_groups(1, "es"))
    assert groups["Цвета"] == 2 and groups["Семья"] == 1


def test_due_words_new_limit(store: Store):
    for i in range(20):
        w = store.add_word(1, "es", f"p{i}", f"с{i}")
        _mature(store, w.id)
    assert len(store.get_due_words(1, daily_new_limit=15)) == 15


def test_due_words_by_group(store: Store):
    a = store.add_word(1, "es", "azul", "синий", group_name="Цвета")
    store.add_word(1, "es", "hermano", "брат", group_name="Семья")
    _mature(store, a.id)
    due = store.get_due_words(1, group_name="Цвета", daily_new_limit=15)
    assert len(due) == 1 and due[0].term == "azul"


def test_record_review_advances_and_logs(store: Store):
    w = store.add_word(1, "en", "resilient", "устойчивый")
    updated = store.record_review(w.id, "good", "fill_blank", "устойчивый")
    assert updated.reps == 1 and updated.lapses == 0
    assert updated.due_at > w.due_at
    assert store.conn.execute("SELECT COUNT(*) FROM review_log").fetchone()[0] == 1


def test_again_increments_lapses(store: Store):
    w = store.add_word(1, "en", "cumbersome", "громоздкий")
    assert store.record_review(w.id, "again", "fill_blank", "?").lapses == 1


def test_priority_high_lapses_first(store: Store):
    a = store.add_word(1, "es", "a", "а")
    b = store.add_word(1, "es", "b", "б")
    store.conn.execute(
        "UPDATE words SET reps=1, lapses=5, due_at=? WHERE id=?",
        ((datetime.now(timezone.utc) - timedelta(days=2)).isoformat(), b.id),
    )
    _mature(store, a.id)
    store.conn.execute("UPDATE words SET reps=1 WHERE id=?", (a.id,))
    store.conn.commit()
    due = store.get_due_words(1, language="es", daily_new_limit=0)
    assert due[0].id == b.id  # проблемное слово (lapses=5) первым


def test_settings_defaults_and_direction(store: Store):
    s = store.get_settings(1)
    assert s.base_language == "ru" and s.default_language == "es"
    assert not s.authenticated and not s.onboarded
    store.set_direction(1, "es", "production")
    assert store.get_settings(1).direction_for("es") == "production"


def test_auth_flow(store: Store):
    assert store.is_authenticated(1) is False
    store.update_settings(1, authenticated=True, onboarded=True, base_language="en")
    s = store.get_settings(1)
    assert s.authenticated and s.onboarded and s.base_language == "en"
