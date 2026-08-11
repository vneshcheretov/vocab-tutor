"""Core tests without an LLM: words, groups, plan session, FSRS, statistics, settings."""

from __future__ import annotations

import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from vocab_tutor import db  # noqa: E402
from vocab_tutor.backend import DuplicateWordError, Store  # noqa: E402
from vocab_tutor.models import ParsedWord  # noqa: E402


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


def test_add_word_rejects_duplicate_term_same_user_language(store: Store):
    first = store.add_word(1, "es", "Azul", "синий")
    with pytest.raises(DuplicateWordError) as err:
        store.add_word(1, "es", " azul ", "голубой")
    assert err.value.existing.id == first.id
    assert len(store.all_words(1, "es")) == 1
    # A different language and a different user don't count as a duplicate.
    store.add_word(1, "en", "azul", "blue")
    store.add_word(2, "es", "azul", "синий")


def test_add_many_skips_duplicates(store: Store):
    store.add_word(1, "es", "azul", "синий")
    created = store.add_many(1, "es", [
        ParsedWord("azul", "голубой", "Цвета"),
        ParsedWord("rojo", "красный", "Цвета"),
        ParsedWord("Rojo", "алый", "Цвета"),
    ])
    assert [w.term for w in created] == ["rojo"]
    assert len(store.all_words(1, "es")) == 2


def test_daily_session_limit_caps_total(store: Store):
    # 10 overdue reviews + 10 new, limit 12 → exactly 12 (reviews first)
    for i in range(10):
        w = store.add_word(1, "es", f"rev{i}", f"п{i}")
        store.conn.execute("UPDATE words SET reps=1 WHERE id=?", (w.id,))
        _mature(store, w.id)
    for i in range(10):
        w = store.add_word(1, "es", f"new{i}", f"н{i}")
        _mature(store, w.id)
    due = store.get_due_words(1, session_limit=12)
    assert len(due) == 12
    assert sum(1 for w in due if w.reps > 0) == 10  # all reviews included
    assert sum(1 for w in due if w.reps == 0) == 2  # topped up with new words to the limit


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
    assert u2.reps == 2 and u2.due_at > u1.due_at  # the interval grows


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
    store.add_word(1, "es", "agua", "вода")  # ungrouped
    assert len(store.get_group_words(1, "Цвета")) == 1
    assert len(store.get_group_words(1, None)) == 1  # ungrouped
    assert len(store.all_words(1)) == 2


def test_group_words_scoped_by_language(store: Store):
    store.add_word(1, "es", "azul", "синий", group_name="Цвета")
    store.add_word(1, "en", "blue", "синий", group_name="Цвета")
    # profile practice doesn't mix languages
    assert len(store.get_group_words(1, "Цвета", "es")) == 1
    assert len(store.get_group_words(1, "Цвета", "en")) == 1
    assert len(store.all_words(1, "es")) == 1
    assert len(store.all_words(1, "en")) == 1
    assert len(store.all_words(1)) == 2  # no language filter — both


def test_words_in_group_and_delete(store: Store):
    store.add_word(1, "es", "azul", "синий", group_name="Цвета")
    store.add_word(1, "es", "rojo", "красный", group_name="Цвета")
    store.add_word(1, "es", "agua", "вода")  # ungrouped
    assert {w.term for w in store.words_in_group(1, "Цвета", "es")} == {"azul", "rojo"}
    assert [w.term for w in store.words_in_group(1, None, "es")] == ["agua"]
    assert store.delete_group(1, "Цвета", "es") == 2
    assert store.words_in_group(1, "Цвета", "es") == []
    assert len(store.all_words(1, "es")) == 1  # agua remains


def test_delete_group_cascades_cards_and_logs(store: Store):
    w = store.add_word(1, "es", "azul", "синий", group_name="Цвета")
    store.record_review(w.id, "good", "translate")     # review_log + skill card
    store.log_wrong_answer(w.id, "rojo", "again", 100, "translate")
    store.delete_group(1, "Цвета", "es")
    for tbl in ("fsrs_cards", "review_log", "wrong_answers", "words"):
        assert store.conn.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0] == 0


def test_emoji_default_and_set(store: Store):
    w = store.add_word(1, "es", "casa", "дом")
    assert w.emoji is None  # no emoji by default
    store.set_emoji(w.id, "🏠")
    assert store.get_word(w.id).emoji == "🏠"


def test_per_language_level(store: Store):
    store.set_level(1, "es", "A2")
    store.set_level(1, "en", "B1")
    store.set_level(1, "fr", "C1")   # any language
    s = store.get_settings(1)
    assert s.level_for("es") == "A2" and s.level_for("en") == "B1"
    assert s.level_for("fr") == "C1"
    assert s.level_for("de") == "A2"  # unset → default


def test_stats_tiers(store: Store):
    store.add_word(1, "es", "azul", "синий")             # reps=0 → new
    w_learn = store.add_word(1, "es", "rojo", "красный")
    store.record_review(w_learn.id, "good", "translate")  # reps>0, small interval → learning
    w_mast = store.add_word(1, "es", "verde", "зелёный")
    store.conn.execute("UPDATE words SET reps = 3, interval_days = 40 WHERE id = ?",
                       (w_mast.id,))
    store.conn.commit()
    s = next(x for x in store.get_stats(1) if x.language == "es")
    assert s.total == 3 and s.new == 1 and s.learning == 1 and s.mastered == 1


def test_today_activity_counts_plan_and_practice(store: Store):
    w1 = store.add_word(1, "es", "azul", "синий")
    w2 = store.add_word(1, "es", "rojo", "красный")
    store.record_review(w1.id, "good", "translate")   # plan, correct
    store.record_review(w2.id, "again", "translate")  # plan, incorrect
    store.log_practice(w1.id, "good", "fill_blank")   # practice (not FSRS)
    act = store.today_activity(1)
    assert act.reviewed == 2 and act.correct == 1 and act.practiced == 1
    # practice doesn't touch the word's schedule/reps
    assert store.get_word(w1.id).reps == 1  # only the plan review bumped reps


def test_new_word_due_immediately(store: Store):
    w = store.add_word(1, "es", "azul", "синий")
    due = store.get_due_words(1, session_limit=25)
    assert any(x.id == w.id for x in due)  # available on the day it's added


def test_upcoming_forecast_buckets(store: Store):
    store.add_word(1, "es", "azul", "синий")  # due today (available immediately)
    labels = [b.label for b in store.upcoming_forecast(1)]
    assert labels == ["сегодня", "завтра", "3 дня", "неделя", "позже"]
    total = sum(b.count for b in store.upcoming_forecast(1))
    assert total == 1  # one word somewhere in the forecast


def test_settings_defaults_and_direction(store: Store):
    s = store.get_settings(1)
    assert s.base_language == "ru" and s.daily_session_limit == 25
    assert not s.authenticated and not s.onboarded
    store.set_direction(1, "es", "production")
    assert store.get_settings(1).direction_for("es") == "production"


def test_exercise_cache_persist_and_reuse(store: Store):
    from vocab_tutor.models import Exercise
    w = store.add_word(1, "es", "casa", "дом")
    ex = Exercise(word_id=w.id, exercise_type="fill_blank", prompt="Vivo en una ___.",
                  expected="casa", meta={"translation": "Я живу в ___.", "hint": "жильё"})
    assert store.take_cached_exercise(w.id) is None       # empty
    store.cache_exercise(w.id, ex)
    # reused reuse_limit times, then disappears (regeneration)
    for _ in range(3):
        got = store.take_cached_exercise(w.id, reuse_limit=3)
        assert got is not None and got.prompt == "Vivo en una ___." and got.expected == "casa"
        assert got.meta["translation"] == "Я живу в ___."
    assert store.take_cached_exercise(w.id, reuse_limit=3) is None  # exhausted → deleted

    # put resets the use counter
    store.cache_exercise(w.id, ex)
    store.take_cached_exercise(w.id, reuse_limit=2)
    store.cache_exercise(w.id, ex)  # update → uses=0
    assert store.take_cached_exercise(w.id, reuse_limit=2) is not None


def test_exercise_cache_cascades_on_word_delete(store: Store):
    from vocab_tutor.models import Exercise
    w = store.add_word(1, "es", "casa", "дом")
    store.cache_exercise(w.id, Exercise(word_id=w.id, exercise_type="fill_blank",
                                        prompt="___", expected="casa", meta={}))
    store.delete_word(w.id)
    assert store.conn.execute("SELECT COUNT(*) FROM exercise_cache").fetchone()[0] == 0


def test_migrate_language_prefs_from_old_columns():
    conn = db.connect(":memory:")
    # old settings schema with per-language columns + a user row
    conn.executescript(
        """
        CREATE TABLE settings (
            user_id INTEGER PRIMARY KEY,
            base_language TEXT DEFAULT 'ru', default_language TEXT DEFAULT 'es',
            es_direction TEXT DEFAULT 'recognition', en_direction TEXT DEFAULT 'production',
            es_level TEXT DEFAULT 'A2', en_level TEXT DEFAULT 'B1',
            daily_session_limit INTEGER DEFAULT 25,
            reminder_time TEXT DEFAULT '09:00', timezone TEXT DEFAULT 'Europe/Madrid',
            authenticated INTEGER DEFAULT 1, onboarded INTEGER DEFAULT 1);
        INSERT INTO settings (user_id) VALUES (1);
        """
    )
    db.init_db(conn)  # creates language_prefs and migrates es_/en_
    rows = {r["language"]: (r["direction"], r["level"])
            for r in conn.execute("SELECT * FROM language_prefs")}
    assert rows["es"] == ("recognition", "A2")
    assert rows["en"] == ("production", "B1")


def test_review_done_today(store: Store):
    assert store.review_done_today(1) is False
    store.mark_review_done(1)
    assert store.review_done_today(1) is True          # marked today
    store.update_settings(1, last_review="2000-01-01")  # past date
    assert store.review_done_today(1) is False


def test_answer_timeout_setting(store: Store):
    assert store.get_settings(1).answer_timeout == 0        # adaptive by default
    assert store.update_settings(1, answer_timeout=-1).answer_timeout == -1  # disabled
    assert store.update_settings(1, answer_timeout=45).answer_timeout == 45  # fixed seconds


def test_auth_flow(store: Store):
    assert store.is_authenticated(1) is False
    store.update_settings(1, authenticated=True, onboarded=True, daily_session_limit=30)
    s = store.get_settings(1)
    assert s.authenticated and s.onboarded and s.daily_session_limit == 30
