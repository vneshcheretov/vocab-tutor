"""SQLite schema, connection and light migration."""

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
    group_name    TEXT,                        -- topic/cluster (manual or from the LLM)
    emoji         TEXT,                        -- visual image of the word (optional)
    created_at    TEXT NOT NULL,
    due_at        TEXT NOT NULL,
    interval_days REAL NOT NULL DEFAULT 0,
    stability     REAL NOT NULL DEFAULT 0,
    difficulty    REAL NOT NULL DEFAULT 0,
    reps          INTEGER NOT NULL DEFAULT 0,
    lapses        INTEGER NOT NULL DEFAULT 0,
    fsrs_card     TEXT NOT NULL                -- JSON serialization of the py-fsrs card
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
    exercise_type TEXT,
    is_practice   INTEGER NOT NULL DEFAULT 0   -- 1 = group practice (does not affect FSRS)
);

CREATE INDEX IF NOT EXISTS idx_reviewlog_word
    ON review_log (word_id, reviewed_at);

-- M3: separate FSRS cards per "skill"/direction (each has its own stability/
-- schedule). words.* stays a denormalised mirror for statistics; the source of
-- truth for scheduling is this table.
CREATE TABLE IF NOT EXISTS fsrs_cards (
    word_id       INTEGER NOT NULL REFERENCES words(id) ON DELETE CASCADE,
    direction     TEXT NOT NULL,               -- recognition|production|context|immersion
    card          TEXT NOT NULL,               -- JSON py-fsrs
    due_at        TEXT NOT NULL,
    interval_days REAL NOT NULL DEFAULT 0,
    stability     REAL NOT NULL DEFAULT 0,
    difficulty    REAL NOT NULL DEFAULT 0,
    reps          INTEGER NOT NULL DEFAULT 0,
    lapses        INTEGER NOT NULL DEFAULT 0,
    opened_at     TEXT NOT NULL,
    PRIMARY KEY (word_id, direction)
);

CREATE INDEX IF NOT EXISTS idx_fsrs_due
    ON fsrs_cards (word_id, due_at);

-- Persistent cache of generated exercises (cloze): survives restarts, reused up
-- to N showings (saves tokens). Key is (word_id, kind).
CREATE TABLE IF NOT EXISTS exercise_cache (
    word_id     INTEGER NOT NULL REFERENCES words(id) ON DELETE CASCADE,
    kind        TEXT NOT NULL,               -- 'cloze' etc.
    exercise    TEXT NOT NULL,               -- JSON Exercise
    uses        INTEGER NOT NULL DEFAULT 0,  -- how many times already served
    created_at  TEXT NOT NULL,
    PRIMARY KEY (word_id, kind)
);

-- M2: word shown as an "acquaintance" but not tested yet.
-- The presence of a row distinguishes "new, never seen" from "introduced, awaiting
-- the first real check" — without touching the words columns.
CREATE TABLE IF NOT EXISTS word_intro (
    word_id       INTEGER PRIMARY KEY REFERENCES words(id) ON DELETE CASCADE,
    introduced_at TEXT NOT NULL
);

-- M6: log of incorrect free answers (raw material for a golden set, distractors,
-- confusion analysis). Separate from review_log because we need the answer text and latency.
CREATE TABLE IF NOT EXISTS wrong_answers (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    word_id       INTEGER NOT NULL REFERENCES words(id) ON DELETE CASCADE,
    answered_at   TEXT NOT NULL,
    user_answer   TEXT,
    verdict       TEXT,                        -- grade/verdict of the check (again/hard/…)
    latency_ms    INTEGER,                     -- time from showing the task to the answer
    exercise_type TEXT
);

CREATE INDEX IF NOT EXISTS idx_wrong_word
    ON wrong_answers (word_id, answered_at);

CREATE TABLE IF NOT EXISTS settings (
    user_id          INTEGER PRIMARY KEY,
    base_language    TEXT NOT NULL DEFAULT 'ru',   -- native language (LLM translation/feedback)
    default_language TEXT NOT NULL DEFAULT 'es',   -- active language being learned
    daily_session_limit INTEGER NOT NULL DEFAULT 25,
    answer_timeout   INTEGER NOT NULL DEFAULT 0,    -- 0=adaptive, -1=off, >0=sec
    last_review      TEXT NOT NULL DEFAULT '',      -- date of the last finished /review
    reminder_time    TEXT NOT NULL DEFAULT '09:00',
    timezone         TEXT NOT NULL DEFAULT 'Europe/Madrid',
    authenticated    INTEGER NOT NULL DEFAULT 0,   -- entered the correct password
    onboarded        INTEGER NOT NULL DEFAULT 0,   -- completed the /start survey
    techniques       TEXT NOT NULL DEFAULT ''      -- selected ladder techniques (CSV); '' = by /mode
);

-- Per-language settings (universal for any language): ladder ceiling and CEFR level.
CREATE TABLE IF NOT EXISTS language_prefs (
    user_id   INTEGER NOT NULL,
    language  TEXT NOT NULL,
    direction TEXT NOT NULL DEFAULT 'immersion',   -- ladder ceiling (/mode)
    level     TEXT NOT NULL DEFAULT 'A2',          -- CEFR level
    PRIMARY KEY (user_id, language)
);
"""

# (table, column, definition) — for soft migration of old DBs.
# Per-language settings (es_direction/en_level/…) moved to the language_prefs table.
_MIGRATIONS = [
    ("words", "group_name", "TEXT"),
    ("words", "emoji", "TEXT"),
    ("settings", "base_language", "TEXT NOT NULL DEFAULT 'ru'"),
    ("settings", "authenticated", "INTEGER NOT NULL DEFAULT 0"),
    ("settings", "onboarded", "INTEGER NOT NULL DEFAULT 0"),
    ("settings", "daily_session_limit", "INTEGER NOT NULL DEFAULT 25"),
    ("settings", "answer_timeout", "INTEGER NOT NULL DEFAULT 0"),
    ("settings", "last_review", "TEXT NOT NULL DEFAULT ''"),
    ("settings", "techniques", "TEXT NOT NULL DEFAULT ''"),
    ("review_log", "is_practice", "INTEGER NOT NULL DEFAULT 0"),
    ("review_log", "direction", "TEXT"),  # M3: the skill the review was for
]

_SKILL_FROM_MODE = {  # user's /mode → skill the old card migrates into
    "recognition": "recognition",
    "production": "production",
    "immersion": "immersion",
}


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
    # Soft migration: add missing columns to existing DBs.
    added: set[tuple[str, str]] = set()
    for table, column, definition in _MIGRATIONS:
        if column not in _columns(conn, table):
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")
            added.add((table, column))
    conn.commit()
    _migrate_language_prefs(conn)
    _migrate_cards(conn)


def _migrate_language_prefs(conn: sqlite3.Connection) -> None:
    """Move old per-language settings columns (es_/en_) into language_prefs."""
    cols = _columns(conn, "settings")
    if not {"es_direction", "en_direction", "es_level", "en_level"} <= cols:
        return  # new schema — nothing to move
    rows = conn.execute(
        "SELECT user_id, es_direction, en_direction, es_level, en_level FROM settings"
    ).fetchall()
    for r in rows:
        for lang, direction, level in (
            ("es", r["es_direction"], r["es_level"]),
            ("en", r["en_direction"], r["en_level"]),
        ):
            conn.execute(
                "INSERT OR IGNORE INTO language_prefs (user_id, language, direction, level) "
                "VALUES (?, ?, ?, ?)",
                (r["user_id"], lang, direction, level),
            )
    if rows:
        conn.commit()


def _migrate_cards(conn: sqlite3.Connection) -> None:
    """M3: move existing words.fsrs_card into fsrs_cards under the user's current
    direction. Idempotent: only for words that have no cards yet.
    """
    from datetime import datetime, timezone

    # The old direction comes from language_prefs (or from es_/en_ columns on a very
    # old DB). On the new schema without per-language columns — from language_prefs.
    now = datetime.now(timezone.utc).isoformat()
    rows = conn.execute(
        """
        SELECT w.id, w.user_id, w.language, w.fsrs_card, w.due_at, w.interval_days,
               w.stability, w.difficulty, w.reps, w.lapses,
               COALESCE(lp.direction, 'recognition') AS pref_dir
        FROM words w
        LEFT JOIN language_prefs lp
               ON lp.user_id = w.user_id AND lp.language = w.language
        WHERE NOT EXISTS (SELECT 1 FROM fsrs_cards fc WHERE fc.word_id = w.id)
        """
    ).fetchall()
    for r in rows:
        direction = _SKILL_FROM_MODE.get(r["pref_dir"], "recognition")
        conn.execute(
            """
            INSERT INTO fsrs_cards (word_id, direction, card, due_at, interval_days,
                                    stability, difficulty, reps, lapses, opened_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (r["id"], direction, r["fsrs_card"], r["due_at"], r["interval_days"],
             r["stability"], r["difficulty"], r["reps"], r["lapses"], now),
        )
    if rows:
        conn.commit()
