"""Backend methods over the DB (see spec §12.2)."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timedelta, timezone
from typing import Iterable, Optional
from zoneinfo import ZoneInfo

from . import srs
from .models import (
    SEED_FACTOR,
    SKILL_GRADUATE_AT,
    SKILL_RANK,
    SKILLS,
    Exercise,
    ForecastBucket,
    GroupStat,
    ParsedWord,
    Settings,
    Stats,
    TodayActivity,
    Word,
)

LEARNED_INTERVAL_DAYS = 21.0
UNGROUPED = "Без группы"
EXERCISE_REUSE = 3  # how many times to reuse a cached cloze before regenerating


class DuplicateWordError(ValueError):
    """Word with the same term already exists for this user/language."""

    def __init__(self, existing: Word):
        super().__init__(f"Duplicate word: {existing.term}")
        self.existing = existing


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
        emoji=row["emoji"],
    )


class Store:
    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn

    # -- words --------------------------------------------------------------

    def find_word(self, user_id: int, language: str, term: str) -> Optional[Word]:
        """Find an existing word by term for duplicate prevention."""
        normalized = term.strip().casefold()
        if not normalized:
            return None
        rows = self.conn.execute(
            """
            SELECT * FROM words
            WHERE user_id = ? AND language = ?
            """,
            (user_id, language),
        ).fetchall()
        for row in rows:
            if str(row["term"]).strip().casefold() == normalized:
                return _row_to_word(row)
        return None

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
        existing = self.find_word(user_id, language, term)
        if existing is not None:
            raise DuplicateWordError(existing)

        now = _now()
        due = now  # available for study immediately on the day it's added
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
        word_id = cur.lastrowid
        # M3: the ladder's first skill — the "recognition" card, due immediately.
        self._insert_card(word_id, "recognition", card, now, 0.0, 0.0, 0.0, 0, 0, now)
        self.conn.commit()
        return self.get_word(word_id)  # type: ignore[arg-type]

    def add_many(
        self, user_id: int, language: str, items: Iterable[ParsedWord]
    ) -> list[Word]:
        """Batch add (file/bulk import). Returns the created words."""
        created: list[Word] = []
        for it in items:
            if not it.term or not it.translation:
                continue
            try:
                created.append(
                    self.add_word(user_id, language, it.term, it.translation, group_name=it.group)
                )
            except DuplicateWordError:
                continue
        return created

    def get_word(self, word_id: int) -> Word:
        row = self.conn.execute("SELECT * FROM words WHERE id = ?", (word_id,)).fetchone()
        if row is None:
            raise KeyError(f"No word with id={word_id}")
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

    def set_emoji(self, word_id: int, emoji: Optional[str]) -> None:
        self.conn.execute(
            "UPDATE words SET emoji = ? WHERE id = ?",
            ((emoji.strip() or None) if emoji else None, word_id),
        )
        self.conn.commit()

    # -- skill cards (M3) ---------------------------------------------------

    def _card_row(self, word_id: int, direction: str) -> Optional[sqlite3.Row]:
        return self.conn.execute(
            "SELECT * FROM fsrs_cards WHERE word_id = ? AND direction = ?",
            (word_id, direction),
        ).fetchone()

    def _insert_card(
        self, word_id: int, direction: str, card_json: dict,
        due: datetime, interval: float, stability: float, difficulty: float,
        reps: int, lapses: int, opened: datetime,
    ) -> None:
        self.conn.execute(
            """
            INSERT OR IGNORE INTO fsrs_cards
                (word_id, direction, card, due_at, interval_days, stability,
                 difficulty, reps, lapses, opened_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (word_id, direction, json.dumps(card_json), _iso(due), interval,
             stability, difficulty, reps, lapses, _iso(opened)),
        )

    def opened_skills(self, word_id: int) -> list[str]:
        rows = self.conn.execute(
            "SELECT direction FROM fsrs_cards WHERE word_id = ?", (word_id,)
        ).fetchall()
        return sorted((r["direction"] for r in rows),
                      key=lambda d: SKILL_RANK.get(d, 0))

    def top_skills(self, word_ids: Iterable[int]) -> dict[int, str]:
        """The most advanced opened skill of each word (for practice/quiz)."""
        ids = list(word_ids)
        if not ids:
            return {}
        q = ",".join("?" * len(ids))
        rows = self.conn.execute(
            f"SELECT word_id, direction FROM fsrs_cards WHERE word_id IN ({q})", ids
        ).fetchall()
        top: dict[int, str] = {}
        for r in rows:
            wid, d = r["word_id"], r["direction"]
            if wid not in top or SKILL_RANK.get(d, 0) > SKILL_RANK.get(top[wid], 0):
                top[wid] = d
        return top

    def _maybe_open_next(
        self, word_id: int, direction: str, stability: float, difficulty: float
    ) -> None:
        """Open the next skill if stability has crossed the threshold.

        "Next" is the closest skill on the canonical ladder from the ACTIVE set
        (`skills_for`: those chosen via /techniques, otherwise the prefix up to the
        /mode ceiling). This way growth respects the technique choice: unselected
        skills don't open, and continuity isn't required (e.g. recognition → straight
        to immersion).
        """
        if stability < SKILL_GRADUATE_AT.get(direction, 1e12):
            return
        wr = self.conn.execute(
            "SELECT user_id, language FROM words WHERE id = ?", (word_id,)
        ).fetchone()
        active = self.get_settings(wr["user_id"]).skills_for(wr["language"])
        cur_rank = SKILL_RANK.get(direction, -1)
        nxt = next((s for s in active if SKILL_RANK[s] > cur_rank), None)
        if nxt is None or self._card_row(word_id, nxt) is not None:
            return  # nowhere further to grow / already opened
        seed = stability * SEED_FACTOR
        card_json = srs.seed_card(seed, difficulty)
        due = _parse_dt(card_json["due"])
        interval = max(0.0, (due - _now()).total_seconds() / 86400.0)
        self._insert_card(word_id, nxt, card_json, due, interval, seed,
                          float(difficulty or 5.0), 0, 0, _now())

    def _refresh_mirror(self, word_id: int) -> None:
        """Fold skill cards into the denormalised `words` fields (for statistics)."""
        rows = self.conn.execute(
            "SELECT due_at, interval_days, stability, difficulty, reps, lapses "
            "FROM fsrs_cards WHERE word_id = ?", (word_id,)
        ).fetchall()
        if not rows:
            return
        due = min(_parse_dt(r["due_at"]) for r in rows)
        self.conn.execute(
            """
            UPDATE words SET due_at = ?, interval_days = ?, stability = ?,
                             difficulty = ?, reps = ?, lapses = ?
             WHERE id = ?
            """,
            (_iso(due),
             max(r["interval_days"] for r in rows),
             max(r["stability"] for r in rows),
             max(r["difficulty"] for r in rows),
             sum(r["reps"] for r in rows),
             sum(r["lapses"] for r in rows),
             word_id),
        )

    def get_due_plan(
        self,
        user_id: int,
        language: Optional[str] = None,
        session_limit: int = 25,
        group_name: Optional[str] = None,
    ) -> list[tuple[Word, str]]:
        """Daily plan as a list of (word, skill) — M3.

        Priority: overdue skill cards (problematic first), then new words (the
        "recognition" card, reps=0) fill up to the limit. At most one skill per word
        makes it into the plan (the highest-priority one).
        """
        now = _iso(_now())
        conds = ["w.user_id = ?"]
        params: list = [user_id]
        if language:
            conds.append("w.language = ?")
            params.append(language)
        if group_name:
            conds.append("w.group_name = ?")
            params.append(group_name)
        where = " AND ".join(conds)

        # reviews: everything already tested, PLUS seeded cards of new skills
        # (reps=0 but not "recognition" — these are opened-but-not-yet-tested skills,
        # not new words).
        reviews = self.conn.execute(
            f"""
            SELECT w.*, fc.direction AS _skill
            FROM fsrs_cards fc JOIN words w ON w.id = fc.word_id
            WHERE {where} AND fc.due_at <= ?
                  AND (fc.reps > 0 OR fc.direction != 'recognition')
            ORDER BY fc.lapses DESC, fc.due_at ASC
            """,
            params + [now],
        ).fetchall()
        # news: new words — the "recognition" card, not yet tested (→ M2).
        news = self.conn.execute(
            f"""
            SELECT w.*, fc.direction AS _skill
            FROM fsrs_cards fc JOIN words w ON w.id = fc.word_id
            WHERE {where} AND fc.reps = 0 AND fc.due_at <= ? AND fc.direction = 'recognition'
            ORDER BY w.created_at ASC
            """,
            params + [now],
        ).fetchall()

        items: list[tuple[Word, str]] = []
        seen: set[int] = set()
        for r in list(reviews) + list(news):
            if r["id"] in seen:
                continue
            seen.add(r["id"])
            items.append((_row_to_word(r), r["_skill"]))
            if len(items) >= session_limit:
                break
        return items

    def new_words(
        self, user_id: int, language: Optional[str] = None, limit: int = 25
    ) -> list[Word]:
        """New words (the "recognition" card, not yet tested) available today.

        For the full-ladder mode (B): we run them through all skills within a session.
        """
        now = _iso(_now())
        conds = ["w.user_id = ?", "fc.direction = 'recognition'", "fc.reps = 0",
                 "fc.due_at <= ?"]
        params: list = [user_id, now]
        if language:
            conds.append("w.language = ?")
            params.append(language)
        rows = self.conn.execute(
            f"""
            SELECT w.* FROM fsrs_cards fc JOIN words w ON w.id = fc.word_id
            WHERE {' AND '.join(conds)}
            ORDER BY w.created_at ASC LIMIT ?
            """,
            params + [limit],
        ).fetchall()
        return [_row_to_word(r) for r in rows]

    def due_reviews(
        self, user_id: int, language: Optional[str] = None, limit: int = 25,
        skills: Optional[tuple[str, ...]] = None,
    ) -> list[tuple[Word, str]]:
        """Overdue reviews of existing words (reps>0 or seeded skills), one skill per
        word (the highest-priority one). New words are NOT included here.

        If `skills` is provided, only cards for those directions are returned — so
        technique changes take effect immediately in the next session.
        """
        now = _iso(_now())
        conds = ["w.user_id = ?", "fc.due_at <= ?",
                 "(fc.reps > 0 OR fc.direction != 'recognition')"]
        params: list = [user_id, now]
        if language:
            conds.append("w.language = ?")
            params.append(language)
        if skills:
            placeholders = ",".join("?" * len(skills))
            conds.append(f"fc.direction IN ({placeholders})")
            params.extend(skills)
        rows = self.conn.execute(
            f"""
            SELECT w.*, fc.direction AS _skill
            FROM fsrs_cards fc JOIN words w ON w.id = fc.word_id
            WHERE {' AND '.join(conds)}
            ORDER BY fc.lapses DESC, fc.due_at ASC
            """,
            params,
        ).fetchall()
        items: list[tuple[Word, str]] = []
        seen: set[int] = set()
        for r in rows:
            if r["id"] in seen:
                continue
            seen.add(r["id"])
            items.append((_row_to_word(r), r["_skill"]))
            if len(items) >= limit:
                break
        return items

    def get_due_words(
        self,
        user_id: int,
        language: Optional[str] = None,
        session_limit: int = 25,
        group_name: Optional[str] = None,
    ) -> list[Word]:
        """Daily plan: up to session_limit words.

        Priority: overdue reviews (problematic first), then new words fill up to the
        limit. This keeps the daily load normalised regardless of how many words were
        added (be it 50 or 500).
        """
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
        result = [_row_to_word(r) for r in reviews][:session_limit]

        remaining = session_limit - len(result)
        if remaining > 0:
            new_cards = self.conn.execute(
                f"""
                SELECT * FROM words
                WHERE {where} AND reps = 0 AND due_at <= ?
                ORDER BY created_at ASC
                LIMIT ?
                """,
                params + [now, remaining],
            ).fetchall()
            result += [_row_to_word(r) for r in new_cards]
        return result

    def get_group_words(
        self, user_id: int, group_name: Optional[str],
        language: Optional[str] = None, limit: int = 30,
    ) -> list[Word]:
        """Words of a group for practice (any due date), weak ones (lapses) first.

        Used in practice mode (/groups) — does NOT touch the schedule/plan.
        group_name=None means ungrouped words.
        """
        conds = ["user_id = ?"]
        params: list = [user_id]
        conds.append("group_name IS NULL" if group_name is None else "group_name = ?")
        if group_name is not None:
            params.append(group_name)
        if language:
            conds.append("language = ?")
            params.append(language)
        rows = self.conn.execute(
            f"""
            SELECT * FROM words
            WHERE {' AND '.join(conds)}
            ORDER BY lapses DESC, reps ASC, created_at ASC
            LIMIT ?
            """,
            params + [limit],
        ).fetchall()
        return [_row_to_word(r) for r in rows]

    def all_words(
        self, user_id: int, language: Optional[str] = None, limit: int = 30
    ) -> list[Word]:
        """All of the user's words for mixed practice (weak ones first)."""
        conds = ["user_id = ?"]
        params: list = [user_id]
        if language:
            conds.append("language = ?")
            params.append(language)
        rows = self.conn.execute(
            f"""
            SELECT * FROM words WHERE {' AND '.join(conds)}
            ORDER BY lapses DESC, reps ASC, created_at ASC LIMIT ?
            """,
            params + [limit],
        ).fetchall()
        return [_row_to_word(r) for r in rows]

    def record_review(
        self,
        word_id: int,
        grade: str,
        exercise_type: str,
        response_text: Optional[str] = None,
        *,
        direction: str = "recognition",
    ) -> Word:
        """Run the grade through the FSRS card of a specific skill (M3).

        Updates the skill card; when the stability threshold is crossed it opens the
        next skill (seeding prev*0.3) and refreshes the denormalised mirror in `words`
        for statistics.
        """
        row = self._card_row(word_id, direction)
        if row is None:  # skill card not opened yet — create from scratch
            self._insert_card(word_id, direction, srs.new_card(),
                              _now(), 0.0, 0.0, 0.0, 0, 0, _now())
            row = self._card_row(word_id, direction)

        outcome = srs.review(json.loads(row["card"]), grade)
        reps = row["reps"] + 1
        lapses = row["lapses"] + (1 if grade == "again" else 0)
        self.conn.execute(
            """
            UPDATE fsrs_cards
               SET card = ?, due_at = ?, interval_days = ?, stability = ?,
                   difficulty = ?, reps = ?, lapses = ?
             WHERE word_id = ? AND direction = ?
            """,
            (json.dumps(outcome.card), _iso(outcome.due_at), outcome.interval_days,
             outcome.stability, outcome.difficulty, reps, lapses, word_id, direction),
        )
        self.conn.execute(
            """
            INSERT INTO review_log
                (word_id, reviewed_at, grade, response_text, exercise_type, is_practice, direction)
            VALUES (?, ?, ?, ?, ?, 0, ?)
            """,
            (word_id, _iso(_now()), srs.GRADE_CODE[grade], response_text,
             exercise_type, direction),
        )
        self._maybe_open_next(word_id, direction, outcome.stability, outcome.difficulty)
        self._refresh_mirror(word_id)
        self.conn.commit()
        return self.get_word(word_id)

    def log_practice(
        self, word_id: int, grade: str, exercise_type: str,
        response_text: Optional[str] = None,
    ) -> None:
        """Log a practice attempt (does not touch the word's FSRS/schedule)."""
        self.conn.execute(
            """
            INSERT INTO review_log
                (word_id, reviewed_at, grade, response_text, exercise_type, is_practice)
            VALUES (?, ?, ?, ?, ?, 1)
            """,
            (word_id, _iso(_now()), srs.GRADE_CODE[grade], response_text, exercise_type),
        )
        self.conn.commit()

    # -- introduction (M2) and mistake log (M6) -----------------------------

    def mark_introduced(self, word_id: int) -> None:
        """Mark that a word was shown as an "introduction" (M2)."""
        self.conn.execute(
            "INSERT OR IGNORE INTO word_intro (word_id, introduced_at) VALUES (?, ?)",
            (word_id, _iso(_now())),
        )
        self.conn.commit()

    def was_introduced(self, word_id: int) -> bool:
        """Whether the word was shown as an "introduction" (then it's time to really test)."""
        return self.conn.execute(
            "SELECT 1 FROM word_intro WHERE word_id = ?", (word_id,)
        ).fetchone() is not None

    def defer_word(self, word_id: int, days: float = 1.0) -> None:
        """Defer a word (M2: after the introduction, the real test is the next day).

        We change only the `due_at` of the "recognition" card; `reps` stays 0 (the
        card is still "new"), FSRS is untouched. The mirror in `words` is refreshed.
        """
        due = _now() + timedelta(days=days)
        self.conn.execute(
            "UPDATE fsrs_cards SET due_at = ? WHERE word_id = ? AND direction = 'recognition'",
            (_iso(due), word_id),
        )
        self._refresh_mirror(word_id)
        self.conn.commit()

    def log_wrong_answer(
        self, word_id: int, user_answer: str, verdict: str,
        latency_ms: Optional[int], exercise_type: str,
    ) -> None:
        """Log an incorrect free-form answer (M6)."""
        self.conn.execute(
            """
            INSERT INTO wrong_answers
                (word_id, answered_at, user_answer, verdict, latency_ms, exercise_type)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (word_id, _iso(_now()), user_answer, verdict, latency_ms, exercise_type),
        )
        self.conn.commit()

    # -- persistent exercise cache ------------------------------------------

    def cache_exercise(self, word_id: int, exercise: Exercise, kind: str = "cloze") -> None:
        """Save a generated exercise (survives a restart)."""
        payload = json.dumps({
            "exercise_type": exercise.exercise_type,
            "prompt": exercise.prompt,
            "expected": exercise.expected,
            "meta": exercise.meta,
        })
        self.conn.execute(
            """
            INSERT INTO exercise_cache (word_id, kind, exercise, uses, created_at)
            VALUES (?, ?, ?, 0, ?)
            ON CONFLICT(word_id, kind)
            DO UPDATE SET exercise = excluded.exercise, uses = 0, created_at = excluded.created_at
            """,
            (word_id, kind, payload, _iso(_now())),
        )
        self.conn.commit()

    def take_cached_exercise(
        self, word_id: int, kind: str = "cloze", reuse_limit: int = EXERCISE_REUSE
    ) -> Optional[Exercise]:
        """Fetch a cached exercise. Counts uses; after reuse_limit it deletes it
        (so next time a fresh one is generated for variety)."""
        row = self.conn.execute(
            "SELECT exercise, uses FROM exercise_cache WHERE word_id = ? AND kind = ?",
            (word_id, kind),
        ).fetchone()
        if row is None:
            return None
        d = json.loads(row["exercise"])
        ex = Exercise(
            word_id=word_id, exercise_type=d["exercise_type"],
            prompt=d["prompt"], expected=d["expected"], meta=d.get("meta") or {},
        )
        if row["uses"] + 1 >= reuse_limit:
            self.conn.execute(
                "DELETE FROM exercise_cache WHERE word_id = ? AND kind = ?", (word_id, kind))
        else:
            self.conn.execute(
                "UPDATE exercise_cache SET uses = uses + 1 WHERE word_id = ? AND kind = ?",
                (word_id, kind))
        self.conn.commit()
        return ex

    def confusions(self, word_id: int, limit: int = 3) -> list[str]:
        """The learner's actual wrong answers to this word — quiz distractors (M7)."""
        rows = self.conn.execute(
            """
            SELECT user_answer, MAX(answered_at) AS last
            FROM wrong_answers
            WHERE word_id = ? AND user_answer IS NOT NULL AND TRIM(user_answer) != ''
            GROUP BY LOWER(TRIM(user_answer))
            ORDER BY last DESC
            LIMIT ?
            """,
            (word_id, limit),
        ).fetchall()
        return [r["user_answer"].strip() for r in rows]

    def word_skills(self, word_id: int) -> dict[str, dict]:
        """The word's skill cards (R4: profile). direction → {stability, reps, due_at}."""
        rows = self.conn.execute(
            "SELECT direction, stability, reps, lapses, due_at FROM fsrs_cards WHERE word_id = ?",
            (word_id,),
        ).fetchall()
        return {
            r["direction"]: {
                "stability": r["stability"], "reps": r["reps"],
                "lapses": r["lapses"], "due_at": _parse_dt(r["due_at"]),
            }
            for r in rows
        }

    def recycling_words(
        self, user_id: int, language: Optional[str] = None, limit: int = 10
    ) -> list[Word]:
        """Words for generative text (R1): those in progress first, by due date."""
        conds = ["user_id = ?"]
        params: list = [user_id]
        if language:
            conds.append("language = ?")
            params.append(language)
        rows = self.conn.execute(
            f"""
            SELECT * FROM words WHERE {' AND '.join(conds)}
            ORDER BY (reps > 0) DESC, due_at ASC LIMIT ?
            """,
            params + [limit],
        ).fetchall()
        return [_row_to_word(r) for r in rows]

    # -- groups -------------------------------------------------------------

    def list_groups(
        self, user_id: int, language: Optional[str] = None
    ) -> list[tuple[str, int]]:
        """List of groups with word counts. The None group is shown as UNGROUPED."""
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

    def words_in_group(
        self, user_id: int, group_name: Optional[str], language: Optional[str] = None
    ) -> list[Word]:
        """All words of a group (for list view). group_name=None — ungrouped."""
        conds = ["user_id = ?", "group_name IS NULL" if group_name is None else "group_name = ?"]
        params: list = [user_id]
        if group_name is not None:
            params.append(group_name)
        if language:
            conds.append("language = ?")
            params.append(language)
        rows = self.conn.execute(
            f"SELECT * FROM words WHERE {' AND '.join(conds)} ORDER BY created_at ASC",
            params,
        ).fetchall()
        return [_row_to_word(r) for r in rows]

    def delete_group(
        self, user_id: int, group_name: Optional[str], language: Optional[str] = None
    ) -> int:
        """Delete all words of a group (cascades to cards/logs). Returns the count."""
        conds = ["user_id = ?", "group_name IS NULL" if group_name is None else "group_name = ?"]
        params: list = [user_id]
        if group_name is not None:
            params.append(group_name)
        if language:
            conds.append("language = ?")
            params.append(language)
        cur = self.conn.execute(
            f"DELETE FROM words WHERE {' AND '.join(conds)}", params
        )
        self.conn.commit()
        return cur.rowcount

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

    # -- statistics ---------------------------------------------------------

    def get_stats(self, user_id: int, language: Optional[str] = None) -> list[Stats]:
        langs = [language] if language else ["es", "en"]
        now = _iso(_now())
        result: list[Stats] = []
        for lang in langs:
            row = self.conn.execute(
                """
                SELECT
                    COUNT(*) AS total,
                    SUM(CASE WHEN reps = 0 THEN 1 ELSE 0 END) AS new_cnt,
                    SUM(CASE WHEN reps > 0 AND interval_days <= ? THEN 1 ELSE 0 END) AS learning,
                    SUM(CASE WHEN interval_days > ? THEN 1 ELSE 0 END) AS mastered,
                    SUM(CASE WHEN due_at <= ? THEN 1 ELSE 0 END) AS due
                FROM words WHERE user_id = ? AND language = ?
                """,
                (LEARNED_INTERVAL_DAYS, LEARNED_INTERVAL_DAYS, now, user_id, lang),
            ).fetchone()
            result.append(Stats(
                language=lang, total=row["total"],
                new=row["new_cnt"] or 0, learning=row["learning"] or 0,
                mastered=row["mastered"] or 0, due_today=row["due"] or 0,
            ))
        return result

    def today_activity(self, user_id: int) -> TodayActivity:
        """Today's activity (by the user's local day)."""
        try:
            tz = ZoneInfo(self.get_settings(user_id).timezone)
        except Exception:  # invalid zone — must not crash
            tz = timezone.utc
        day_start = datetime.now(tz).replace(hour=0, minute=0, second=0, microsecond=0)
        since = _iso(day_start)
        row = self.conn.execute(
            """
            SELECT
                SUM(CASE WHEN is_practice = 0 THEN 1 ELSE 0 END) AS reviewed,
                SUM(CASE WHEN is_practice = 0 AND grade >= 2 THEN 1 ELSE 0 END) AS correct,
                SUM(CASE WHEN is_practice = 1 THEN 1 ELSE 0 END) AS practiced
            FROM review_log r
            JOIN words w ON w.id = r.word_id
            WHERE w.user_id = ? AND r.reviewed_at >= ?
            """,
            (user_id, since),
        ).fetchone()
        return TodayActivity(
            reviewed=row["reviewed"] or 0,
            correct=row["correct"] or 0,
            practiced=row["practiced"] or 0,
        )

    def group_stats(
        self, user_id: int, language: Optional[str] = None
    ) -> list[GroupStat]:
        """Per group: how many words and how many learned (% readiness)."""
        lang_clause = "AND language = ?" if language else ""
        params = [UNGROUPED, LEARNED_INTERVAL_DAYS, user_id]
        if language:
            params.append(language)
        rows = self.conn.execute(
            f"""
            SELECT COALESCE(group_name, ?) AS g,
                   COUNT(*) AS n,
                   SUM(CASE WHEN interval_days > ? THEN 1 ELSE 0 END) AS learned
            FROM words WHERE user_id = ? {lang_clause}
            GROUP BY g ORDER BY n DESC
            """,
            params,
        ).fetchall()
        return [GroupStat(group=r["g"], count=r["n"], learned=r["learned"] or 0)
                for r in rows]

    def upcoming_forecast(self, user_id: int, language: Optional[str] = None
                          ) -> list[ForecastBucket]:
        """Review forecast: today / tomorrow / 3 days / week / later."""
        now = _now()
        edges = [
            ("сегодня", now.replace(hour=23, minute=59, second=59)),
            ("завтра", now + timedelta(days=1)),
            ("3 дня", now + timedelta(days=3)),
            ("неделя", now + timedelta(days=7)),
        ]
        lang_clause = "AND language = ?" if language else ""

        def _count(lo_iso: str | None, hi_iso: str | None) -> int:
            # lo_iso=None → no lower bound (the first bucket catches overdue/current).
            params = [user_id] + ([language] if language else [])
            conds = [f"user_id = ? {lang_clause}"]
            if lo_iso is not None:
                conds.append("due_at > ?")
                params.append(lo_iso)
            if hi_iso is not None:
                conds.append("due_at <= ?")
                params.append(hi_iso)
            sql = "SELECT COUNT(*) FROM words WHERE " + " AND ".join(conds)
            return self.conn.execute(sql, params).fetchone()[0]

        buckets: list[ForecastBucket] = []
        prev_iso: str | None = None  # "today" includes overdue/current words
        for label, edge in edges:
            buckets.append(ForecastBucket(label=label, count=_count(prev_iso, _iso(edge))))
            prev_iso = _iso(edge)
        buckets.append(ForecastBucket(label="позже", count=_count(prev_iso, None)))
        return buckets

    # -- settings / authorization -------------------------------------------

    def _lang_prefs(self, user_id: int) -> dict[str, dict[str, str]]:
        rows = self.conn.execute(
            "SELECT language, direction, level FROM language_prefs WHERE user_id = ?",
            (user_id,),
        ).fetchall()
        return {r["language"]: {"direction": r["direction"], "level": r["level"]}
                for r in rows}

    def get_settings(self, user_id: int) -> Settings:
        row = self.conn.execute(
            "SELECT * FROM settings WHERE user_id = ?", (user_id,)
        ).fetchone()
        if row is None:
            s = Settings(user_id=user_id, lang_prefs=self._lang_prefs(user_id))
            self.conn.execute(
                """
                INSERT INTO settings (user_id, base_language, default_language,
                    daily_session_limit, answer_timeout, last_review, reminder_time,
                    timezone, authenticated, onboarded)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0, 0)
                """,
                (user_id, s.base_language, s.default_language, s.daily_session_limit,
                 s.answer_timeout, s.last_review, s.reminder_time, s.timezone),
            )
            self.conn.commit()
            return s
        return Settings(
            user_id=row["user_id"],
            base_language=row["base_language"],
            default_language=row["default_language"],
            daily_session_limit=row["daily_session_limit"],
            answer_timeout=row["answer_timeout"],
            last_review=row["last_review"],
            reminder_time=row["reminder_time"],
            timezone=row["timezone"],
            authenticated=bool(row["authenticated"]),
            onboarded=bool(row["onboarded"]),
            lang_prefs=self._lang_prefs(user_id),
            techniques=tuple(s for s in (row["techniques"] or "").split(",") if s),
        )

    def update_settings(self, user_id: int, **fields) -> Settings:
        self.get_settings(user_id)  # ensure the row exists
        allowed = {"base_language", "default_language", "daily_session_limit",
                   "answer_timeout", "last_review", "reminder_time", "timezone",
                   "authenticated", "onboarded", "techniques"}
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

    def _local_today(self, user_id: int) -> str:
        try:
            tz = ZoneInfo(self.get_settings(user_id).timezone)
        except Exception:
            tz = timezone.utc
        return datetime.now(tz).date().isoformat()

    def mark_review_done(self, user_id: int) -> None:
        """Mark the daily /review as done (by the user's local date)."""
        self.update_settings(user_id, last_review=self._local_today(user_id))

    def review_done_today(self, user_id: int) -> bool:
        return self.get_settings(user_id).last_review == self._local_today(user_id)

    def _set_lang_pref(self, user_id: int, language: str, field: str, value: str) -> None:
        """Upsert a single per-language setting (direction/level) into language_prefs."""
        self.conn.execute(
            f"""
            INSERT INTO language_prefs (user_id, language, {field}) VALUES (?, ?, ?)
            ON CONFLICT(user_id, language) DO UPDATE SET {field} = excluded.{field}
            """,
            (user_id, language, value),
        )
        self.conn.commit()

    def set_direction(self, user_id: int, language: str, direction: str) -> None:
        self._set_lang_pref(user_id, language, "direction", direction)

    def set_level(self, user_id: int, language: str, level: str) -> None:
        self._set_lang_pref(user_id, language, "level", level)

    def set_techniques(self, user_id: int, skills: list[str]) -> None:
        """Ladder technique selection (in canonical SKILLS order). Empty = per /mode."""
        ordered = [s for s in SKILLS if s in set(skills)]
        self.update_settings(user_id, techniques=",".join(ordered))

    def is_authenticated(self, user_id: int) -> bool:
        return self.get_settings(user_id).authenticated

    def all_user_ids(self) -> list[int]:
        rows = self.conn.execute("SELECT DISTINCT user_id FROM words").fetchall()
        return [r[0] for r in rows]
