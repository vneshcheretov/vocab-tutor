"""Методы бэкенда над БД (см. §12.2 спеки)."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timedelta, timezone
from typing import Iterable, Optional

from . import srs
from .models import ParsedWord, Settings, Stats, Word

LEARNED_INTERVAL_DAYS = 21.0
UNGROUPED = "Без группы"


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).isoformat()


def _parse_dt(s: str) -> datetime:
    dt = datetime.fromisoformat(s)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def _row_to_word(row: sqlite3.Row) -> Word:
    return Word(
        id=row["id"],
        user_id=row["user_id"],
        language=row["language"],
        term=row["term"],
        translation=row["translation"],
        example=row["example"],
        tags=row["tags"],
        group_name=row["group_name"],
        created_at=_parse_dt(row["created_at"]),
        due_at=_parse_dt(row["due_at"]),
        interval_days=row["interval_days"],
        stability=row["stability"],
        difficulty=row["difficulty"],
        reps=row["reps"],
        lapses=row["lapses"],
        fsrs_card=json.loads(row["fsrs_card"]),
    )


class Store:
    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn

    # -- слова --------------------------------------------------------------

    def add_word(
        self,
        user_id: int,
        language: str,
        term: str,
        translation: str,
        group_name: Optional[str] = None,
        tags: Optional[str] = None,
        example: Optional[str] = None,
    ) -> Word:
        now = _now()
        due = now + timedelta(days=1)  # первое повторение — завтра
        card = srs.new_card()
        cur = self.conn.execute(
            """
            INSERT INTO words (user_id, language, term, translation, example, tags,
                               group_name, created_at, due_at, interval_days, stability,
                               difficulty, reps, lapses, fsrs_card)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0, 0, 0, 0, 0, ?)
            """,
            (
                user_id, language, term.strip(), translation.strip(), example, tags,
                (group_name.strip() if group_name else None),
                _iso(now), _iso(due), json.dumps(card),
            ),
        )
        self.conn.commit()
        return self.get_word(cur.lastrowid)  # type: ignore[arg-type]

    def add_many(
        self, user_id: int, language: str, items: Iterable[ParsedWord]
    ) -> list[Word]:
        """Пакетное добавление (импорт файла/пачки). Возвращает созданные слова."""
        created: list[Word] = []
        for it in items:
            if not it.term or not it.translation:
                continue
            created.append(
                self.add_word(user_id, language, it.term, it.translation, group_name=it.group)
            )
        return created

    def get_word(self, word_id: int) -> Word:
        row = self.conn.execute("SELECT * FROM words WHERE id = ?", (word_id,)).fetchone()
        if row is None:
            raise KeyError(f"Нет слова с id={word_id}")
        return _row_to_word(row)

    def delete_word(self, word_id: int) -> None:
        self.conn.execute("DELETE FROM words WHERE id = ?", (word_id,))
        self.conn.commit()

    def set_group(self, word_id: int, group_name: Optional[str]) -> None:
        self.conn.execute(
            "UPDATE words SET group_name = ? WHERE id = ?",
            (group_name.strip() if group_name else None, word_id),
        )
        self.conn.commit()

    def get_due_words(
        self,
        user_id: int,
        language: Optional[str] = None,
        daily_new_limit: int = 15,
        group_name: Optional[str] = None,
    ) -> list[Word]:
        """Просроченные повторения (проблемные первыми) + новые карточки до лимита."""
        now = _iso(_now())
        clauses = ["user_id = ?"]
        params: list = [user_id]
        if language:
            clauses.append("language = ?")
            params.append(language)
        if group_name:
            clauses.append("group_name = ?")
            params.append(group_name)
        where = " AND ".join(clauses)

        reviews = self.conn.execute(
            f"""
            SELECT * FROM words
            WHERE {where} AND reps > 0 AND due_at <= ?
            ORDER BY lapses DESC, due_at ASC
            """,
            params + [now],
        ).fetchall()
        new_cards = self.conn.execute(
            f"""
            SELECT * FROM words
            WHERE {where} AND reps = 0 AND due_at <= ?
            ORDER BY created_at ASC
            LIMIT ?
            """,
            params + [now, daily_new_limit],
        ).fetchall()
        return [_row_to_word(r) for r in reviews] + [_row_to_word(r) for r in new_cards]

    def record_review(
        self,
        word_id: int,
        grade: str,
        exercise_type: str,
        response_text: Optional[str] = None,
    ) -> Word:
        word = self.get_word(word_id)
        outcome = srs.review(word.fsrs_card, grade)
        reps = word.reps + 1
        lapses = word.lapses + (1 if grade == "again" else 0)
        self.conn.execute(
            """
            UPDATE words
               SET due_at = ?, interval_days = ?, stability = ?, difficulty = ?,
                   reps = ?, lapses = ?, fsrs_card = ?
             WHERE id = ?
            """,
            (_iso(outcome.due_at), outcome.interval_days, outcome.stability,
             outcome.difficulty, reps, lapses, json.dumps(outcome.card), word_id),
        )
        self.conn.execute(
            """
            INSERT INTO review_log (word_id, reviewed_at, grade, response_text, exercise_type)
            VALUES (?, ?, ?, ?, ?)
            """,
            (word_id, _iso(_now()), srs.GRADE_CODE[grade], response_text, exercise_type),
        )
        self.conn.commit()
        return self.get_word(word_id)

    # -- группы -------------------------------------------------------------

    def list_groups(
        self, user_id: int, language: Optional[str] = None
    ) -> list[tuple[str, int]]:
        """Список групп с количеством слов. None-группа отображается как UNGROUPED."""
        clauses = ["user_id = ?"]
        params: list = [user_id]
        if language:
            clauses.append("language = ?")
            params.append(language)
        where = " AND ".join(clauses)
        rows = self.conn.execute(
            f"""
            SELECT COALESCE(group_name, ?) AS g, COUNT(*) AS n
            FROM words WHERE {where}
            GROUP BY g ORDER BY n DESC
            """,
            [UNGROUPED] + params,
        ).fetchall()
        return [(r["g"], r["n"]) for r in rows]

    def ungrouped_words(self, user_id: int, language: Optional[str] = None) -> list[Word]:
        clauses = ["user_id = ?", "group_name IS NULL"]
        params: list = [user_id]
        if language:
            clauses.append("language = ?")
            params.append(language)
        rows = self.conn.execute(
            f"SELECT * FROM words WHERE {' AND '.join(clauses)}", params
        ).fetchall()
        return [_row_to_word(r) for r in rows]

    # -- статистика ---------------------------------------------------------

    def get_stats(self, user_id: int, language: Optional[str] = None) -> list[Stats]:
        langs = [language] if language else ["es", "en"]
        now = _iso(_now())
        result: list[Stats] = []
        for lang in langs:
            total = self.conn.execute(
                "SELECT COUNT(*) FROM words WHERE user_id = ? AND language = ?",
                (user_id, lang),
            ).fetchone()[0]
            learned = self.conn.execute(
                "SELECT COUNT(*) FROM words WHERE user_id = ? AND language = ? AND interval_days > ?",
                (user_id, lang, LEARNED_INTERVAL_DAYS),
            ).fetchone()[0]
            due = self.conn.execute(
                "SELECT COUNT(*) FROM words WHERE user_id = ? AND language = ? AND due_at <= ?",
                (user_id, lang, now),
            ).fetchone()[0]
            result.append(Stats(language=lang, total=total, learned=learned, due_today=due))
        return result

    # -- настройки / авторизация -------------------------------------------

    def get_settings(self, user_id: int) -> Settings:
        row = self.conn.execute(
            "SELECT * FROM settings WHERE user_id = ?", (user_id,)
        ).fetchone()
        if row is None:
            s = Settings(user_id=user_id)
            self.conn.execute(
                """
                INSERT INTO settings (user_id, base_language, default_language,
                    es_direction, en_direction, daily_new_limit, reminder_time,
                    timezone, authenticated, onboarded)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0, 0)
                """,
                (user_id, s.base_language, s.default_language, s.es_direction,
                 s.en_direction, s.daily_new_limit, s.reminder_time, s.timezone),
            )
            self.conn.commit()
            return s
        return Settings(
            user_id=row["user_id"],
            base_language=row["base_language"],
            default_language=row["default_language"],
            es_direction=row["es_direction"],
            en_direction=row["en_direction"],
            daily_new_limit=row["daily_new_limit"],
            reminder_time=row["reminder_time"],
            timezone=row["timezone"],
            authenticated=bool(row["authenticated"]),
            onboarded=bool(row["onboarded"]),
        )

    def update_settings(self, user_id: int, **fields) -> Settings:
        self.get_settings(user_id)  # гарантируем строку
        allowed = {"base_language", "default_language", "es_direction", "en_direction",
                   "daily_new_limit", "reminder_time", "timezone", "authenticated",
                   "onboarded"}
        sets = {k: (int(v) if k in ("authenticated", "onboarded") else v)
                for k, v in fields.items() if k in allowed}
        if sets:
            cols = ", ".join(f"{k} = ?" for k in sets)
            self.conn.execute(
                f"UPDATE settings SET {cols} WHERE user_id = ?",
                list(sets.values()) + [user_id],
            )
            self.conn.commit()
        return self.get_settings(user_id)

    def set_direction(self, user_id: int, language: str, direction: str) -> None:
        self.get_settings(user_id)
        column = "es_direction" if language == "es" else "en_direction"
        self.conn.execute(
            f"UPDATE settings SET {column} = ? WHERE user_id = ?", (direction, user_id)
        )
        self.conn.commit()

    def is_authenticated(self, user_id: int) -> bool:
        return self.get_settings(user_id).authenticated

    def all_user_ids(self) -> list[int]:
        rows = self.conn.execute("SELECT DISTINCT user_id FROM words").fetchall()
        return [r[0] for r in rows]
