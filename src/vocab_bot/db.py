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
    emoji         TEXT,                        -- визуальный образ слова (опционально)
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
    exercise_type TEXT,
    is_practice   INTEGER NOT NULL DEFAULT 0   -- 1 = тренировка группы (не влияет на FSRS)
);

CREATE INDEX IF NOT EXISTS idx_reviewlog_word
    ON review_log (word_id, reviewed_at);

-- M3: раздельные FSRS-карточки по «навыкам»-направлениям (у каждого своя
-- stability/расписание). words.* остаётся денормализованным зеркалом для
-- статистики; источник истины для планирования — эта таблица.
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

-- Персистентный кэш сгенерированных упражнений (cloze): переживает рестарт,
-- переиспользуется до N показов (экономия токенов). Ключ — (word_id, вид).
CREATE TABLE IF NOT EXISTS exercise_cache (
    word_id     INTEGER NOT NULL REFERENCES words(id) ON DELETE CASCADE,
    kind        TEXT NOT NULL,               -- 'cloze' и т.п.
    exercise    TEXT NOT NULL,               -- JSON Exercise
    uses        INTEGER NOT NULL DEFAULT 0,  -- сколько раз уже выдали
    created_at  TEXT NOT NULL,
    PRIMARY KEY (word_id, kind)
);

-- M2: слово показано как «знакомство», но ещё не тестировалось.
-- Наличие строки отличает «новое, никогда не виденное» от «представленное,
-- ждёт первой реальной проверки» — не трогая колонки words.
CREATE TABLE IF NOT EXISTS word_intro (
    word_id       INTEGER PRIMARY KEY REFERENCES words(id) ON DELETE CASCADE,
    introduced_at TEXT NOT NULL
);

-- M6: журнал неверных свободных ответов (сырьё для golden set, дистракторов,
-- анализа путаниц). Отдельно от review_log, т.к. нужен текст ответа и латентность.
CREATE TABLE IF NOT EXISTS wrong_answers (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    word_id       INTEGER NOT NULL REFERENCES words(id) ON DELETE CASCADE,
    answered_at   TEXT NOT NULL,
    user_answer   TEXT,
    verdict       TEXT,                        -- грейд/вердикт проверки (again/hard/…)
    latency_ms    INTEGER,                     -- время от показа задания до ответа
    exercise_type TEXT
);

CREATE INDEX IF NOT EXISTS idx_wrong_word
    ON wrong_answers (word_id, answered_at);

CREATE TABLE IF NOT EXISTS settings (
    user_id          INTEGER PRIMARY KEY,
    base_language    TEXT NOT NULL DEFAULT 'ru',   -- родной язык (перевод/фидбэк LLM)
    default_language TEXT NOT NULL DEFAULT 'es',   -- активный изучаемый профиль
    daily_session_limit INTEGER NOT NULL DEFAULT 25,
    answer_timeout   INTEGER NOT NULL DEFAULT 0,    -- 0=адаптивно, -1=выкл, >0=сек
    last_review      TEXT NOT NULL DEFAULT '',      -- дата последнего завершённого /review
    reminder_time    TEXT NOT NULL DEFAULT '09:00',
    timezone         TEXT NOT NULL DEFAULT 'Europe/Madrid',
    authenticated    INTEGER NOT NULL DEFAULT 0,   -- ввёл правильный пароль
    onboarded        INTEGER NOT NULL DEFAULT 0,   -- прошёл /start-опрос
    techniques       TEXT NOT NULL DEFAULT ''      -- выбранные техники лестницы (CSV); '' = по /mode
);

-- Пер-язык настройки (универсально на любой язык): потолок лестницы и уровень CEFR.
CREATE TABLE IF NOT EXISTS language_prefs (
    user_id   INTEGER NOT NULL,
    language  TEXT NOT NULL,
    direction TEXT NOT NULL DEFAULT 'immersion',   -- потолок лестницы (/mode)
    level     TEXT NOT NULL DEFAULT 'A2',          -- уровень CEFR
    PRIMARY KEY (user_id, language)
);
"""

# (таблица, колонка, определение) — для мягкой миграции старых БД.
# Пер-язык настройки (es_direction/en_level/…) переехали в таблицу language_prefs.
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
    ("review_log", "direction", "TEXT"),  # M3: навык, по которому был review
]

_SKILL_FROM_MODE = {  # /mode пользователя → навык, куда переезжает старая карточка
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
    # Мягкая миграция: добавить недостающие колонки в существующие БД.
    added: set[tuple[str, str]] = set()
    for table, column, definition in _MIGRATIONS:
        if column not in _columns(conn, table):
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")
            added.add((table, column))
    conn.commit()
    _migrate_language_prefs(conn)
    _migrate_cards(conn)


def _migrate_language_prefs(conn: sqlite3.Connection) -> None:
    """Перенести старые per-язык колонки settings (es_/en_) в language_prefs."""
    cols = _columns(conn, "settings")
    if not {"es_direction", "en_direction", "es_level", "en_level"} <= cols:
        return  # новая схема — переносить нечего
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
    """M3: перенести существующие words.fsrs_card в fsrs_cards под текущим
    направлением пользователя. Идемпотентно: только для слов без карточек.
    """
    from datetime import datetime, timezone

    # Старое направление берём из language_prefs (или из es_/en_ колонок, если это
    # совсем старая БД). На новой схеме без per-язык колонок — из language_prefs.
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
