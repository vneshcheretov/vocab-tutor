"""Схема, подключение и лёгкая миграция SQLite."""

from __future__ import annotations

import sqlite3

SCHEMA = """
CREATE TABLE IF NOT EXISTS words (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id       INTEGER NOT NULL,
    language      TEXT NOT NULL,               -- 'es' | 'en'
    term          TEXT NOT NULL,
    translation   TEXT NOT NULL,
    example       TEXT,
    tags          TEXT,
    group_name    TEXT,                        -- тема/кластер (ручная или от LLM)
    created_at    TEXT NOT NULL,
    due_at        TEXT NOT NULL,
    interval_days REAL NOT NULL DEFAULT 0,
    stability     REAL NOT NULL DEFAULT 0,
    difficulty    REAL NOT NULL DEFAULT 0,
    reps          INTEGER NOT NULL DEFAULT 0,
    lapses        INTEGER NOT NULL DEFAULT 0,
    fsrs_card     TEXT NOT NULL                -- JSON сериализация карточки py-fsrs
);

CREATE INDEX IF NOT EXISTS idx_words_due
    ON words (user_id, language, due_at);
CREATE INDEX IF NOT EXISTS idx_words_group
    ON words (user_id, group_name);

CREATE TABLE IF NOT EXISTS review_log (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    word_id       INTEGER NOT NULL REFERENCES words(id) ON DELETE CASCADE,
    reviewed_at   TEXT NOT NULL,
    grade         INTEGER NOT NULL,            -- 0..3 (again/hard/good/easy)
    response_text TEXT,
    exercise_type TEXT
);

CREATE INDEX IF NOT EXISTS idx_reviewlog_word
    ON review_log (word_id, reviewed_at);

CREATE TABLE IF NOT EXISTS settings (
    user_id          INTEGER PRIMARY KEY,
    base_language    TEXT NOT NULL DEFAULT 'ru',   -- родной язык (перевод/интерфейс)
    default_language TEXT NOT NULL DEFAULT 'es',   -- какой язык учим по умолчанию
    es_direction     TEXT NOT NULL DEFAULT 'recognition',
    en_direction     TEXT NOT NULL DEFAULT 'recognition',
    daily_session_limit INTEGER NOT NULL DEFAULT 25,
    reminder_time    TEXT NOT NULL DEFAULT '09:00',
    timezone         TEXT NOT NULL DEFAULT 'Europe/Madrid',
    authenticated    INTEGER NOT NULL DEFAULT 0,   -- ввёл правильный пароль
    onboarded        INTEGER NOT NULL DEFAULT 0    -- прошёл /start-опрос
);
"""

# (таблица, колонка, определение) — для мягкой миграции старых БД.
_MIGRATIONS = [
    ("words", "group_name", "TEXT"),
    ("settings", "base_language", "TEXT NOT NULL DEFAULT 'ru'"),
    ("settings", "es_direction", "TEXT NOT NULL DEFAULT 'recognition'"),
    ("settings", "en_direction", "TEXT NOT NULL DEFAULT 'recognition'"),
    ("settings", "authenticated", "INTEGER NOT NULL DEFAULT 0"),
    ("settings", "onboarded", "INTEGER NOT NULL DEFAULT 0"),
    ("settings", "daily_session_limit", "INTEGER NOT NULL DEFAULT 25"),
]


def connect(db_path: str) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    return conn


def _columns(conn: sqlite3.Connection, table: str) -> set[str]:
    rows = conn.execute(f"PRAGMA table_info({table})").fetchall()
    return {r[1] for r in rows}


def init_db(conn: sqlite3.Connection) -> None:
    conn.executescript(SCHEMA)
    # Мягкая миграция: добавить недостающие колонки в существующие БД.
    for table, column, definition in _MIGRATIONS:
        if column not in _columns(conn, table):
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")
    conn.commit()
