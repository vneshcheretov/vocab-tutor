"""Тесты ядра без LLM: слова, группы, план-сессия, FSRS, статистика, настройки."""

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


def _mature(store: Store, word_id: int, days: int = 1) -> None:
    store.conn.execute(
        "UPDATE words SET due_at = ? WHERE id = ?",
        ((datetime.now(timezone.utc) - timedelta(days=days)).isoformat(), word_id),
    )
    store.conn.commit()


def test_add_word_and_add_many_groups(store: Store):
    w = store.add_word(1, "es", "mostaza", "горчица")
    assert w.term == "mostaza" and w.reps == 0
    created = store.add_many(1, "es", [
        ParsedWord("azul", "синий", "Цвета"),
        ParsedWord("rojo", "красный", "Цвета"),
        ParsedWord("hermano", "брат", "Семья"),
    ])
    assert len(created) == 3
    assert dict(store.list_groups(1, "es"))["Цвета"] == 2


def test_daily_session_limit_caps_total(store: Store):
    # 10 просроченных повторений + 10 новых, лимит 12 → ровно 12 (повторения первыми)
    for i in range(10):
        w = store.add_word(1, "es", f"rev{i}", f"п{i}")
        store.conn.execute("UPDATE words SET reps=1 WHERE id=?", (w.id,))
        _mature(store, w.id)
    for i in range(10):
        w = store.add_word(1, "es", f"new{i}", f"н{i}")
        _mature(store, w.id)
    due = store.get_due_words(1, session_limit=12)
    assert len(due) == 12
    assert sum(1 for w in due if w.reps > 0) == 10  # все повторения вошли
    assert sum(1 for w in due if w.reps == 0) == 2  # добор новыми до лимита


def test_due_by_group(store: Store):
    a = store.add_word(1, "es", "azul", "синий", group_name="Цвета")
    store.add_word(1, "es", "hermano", "брат", group_name="Семья")
    _mature(store, a.id)
    due = store.get_due_words(1, group_name="Цвета", session_limit=25)
    assert len(due) == 1 and due[0].term == "azul"


def test_record_review_advances_and_logs(store: Store):
    w = store.add_word(1, "en", "resilient", "устойчивый")
    u1 = store.record_review(w.id, "good", "fill_blank", "устойчивый")
    assert u1.reps == 1 and u1.lapses == 0 and u1.interval_days >= 0
    assert store.conn.execute("SELECT COUNT(*) FROM review_log").fetchone()[0] == 1
    u2 = store.record_review(w.id, "good", "fill_blank", "устойчивый")
    assert u2.reps == 2 and u2.due_at > u1.due_at  # интервал растёт


def test_again_increments_lapses(store: Store):
    w = store.add_word(1, "en", "cumbersome", "громоздкий")
    assert store.record_review(w.id, "again", "fill_blank", "?").lapses == 1


def test_priority_high_lapses_first(store: Store):
    a = store.add_word(1, "es", "a", "а")
    b = store.add_word(1, "es", "b", "б")
    store.conn.execute("UPDATE words SET reps=1, lapses=5, due_at=? WHERE id=?",
                       ((datetime.now(timezone.utc) - timedelta(days=2)).isoformat(), b.id))
    store.conn.execute("UPDATE words SET reps=1 WHERE id=?", (a.id,))
    _mature(store, a.id)
    due = store.get_due_words(1, language="es", session_limit=25)
    assert due[0].id == b.id


def test_group_stats_and_percent(store: Store):
    store.add_word(1, "es", "azul", "синий", group_name="Цвета")
    learned = store.add_word(1, "es", "rojo", "красный", group_name="Цвета")
    store.conn.execute("UPDATE words SET interval_days=30 WHERE id=?", (learned.id,))
    store.conn.commit()
    gs = {g.group: g for g in store.group_stats(1, "es")}
    assert gs["Цвета"].count == 2 and gs["Цвета"].learned == 1
    assert gs["Цвета"].percent == 50


def test_group_words_and_all_words(store: Store):
    store.add_word(1, "es", "azul", "синий", group_name="Цвета")
    store.add_word(1, "es", "agua", "вода")  # без группы
    assert len(store.get_group_words(1, "Цвета")) == 1
    assert len(store.get_group_words(1, None)) == 1  # ungrouped
    assert len(store.all_words(1)) == 2


def test_upcoming_forecast_buckets(store: Store):
    store.add_word(1, "es", "azul", "синий")  # due завтра
    labels = [b.label for b in store.upcoming_forecast(1)]
    assert labels == ["сегодня", "завтра", "3 дня", "неделя", "позже"]
    total = sum(b.count for b in store.upcoming_forecast(1))
    assert total == 1  # одно слово где-то в прогнозе


def test_settings_defaults_and_direction(store: Store):
    s = store.get_settings(1)
    assert s.base_language == "ru" and s.daily_session_limit == 25
    assert not s.authenticated and not s.onboarded
    store.set_direction(1, "es", "production")
    assert store.get_settings(1).direction_for("es") == "production"


def test_auth_flow(store: Store):
    assert store.is_authenticated(1) is False
    store.update_settings(1, authenticated=True, onboarded=True, daily_session_limit=30)
    s = store.get_settings(1)
    assert s.authenticated and s.onboarded and s.daily_session_limit == 30
