"""State of an active review session (in memory, single user for the MVP).

Two kinds:
- plan (`practice=False`) — the daily review, affects FSRS/scheduling;
- practice (`practice=True`) — over a group from /groups, does NOT touch the schedule.

Card-showing loop (M1 from the development plan):
- correct answer → closed (FSRS good/easy, only in the plan, once per session);
- first wrong answer / silence T_reveal / "don't know" → REVEAL: show the
  word + translation + example, then a consolidation step "type the word" (orthographic
  encoding). FSRS grade for a failure = `again`, written once per session.
- after consolidation the word returns to the queue not immediately, but after 4–6 cards
  (retrieval, not a working-memory check), and is re-asked with a different type.

A new word (M2) is not tested the first time: an acquaintance card is shown
(word+translation+example+typing), FSRS is not written, the real check is the next day.
"""

from __future__ import annotations

import random
import unicodedata
from collections import deque
from statistics import median

from ..models import Exercise, Word

MAX_RETRIES = 2  # how many times at most to re-ask one word within a session
REQUEUE_OFFSET = (4, 6)  # after how many cards to return a failed word to the queue

# Adaptive timeout for revealing the answer on silence (sec).
REVEAL_MIN, REVEAL_MAX, REVEAL_DEFAULT = 8.0, 20.0, 12.0
LATENCY_MIN_SAMPLES = 5   # below this — use REVEAL_DEFAULT
LATENCY_WINDOW = 30       # over how many recent correct answers we compute the median


def exercise_type_for(direction: str, attempt: int) -> str:
    """The mode determines the leading exercise type — so a /mode switch is visible.

    recognition/production lead with translation (immediately shows the direction),
    immersion leads with a context blank; the second type is for variety and for
    re-asking with a different type after a failure.
    """
    if direction == "immersion":
        return "fill_blank" if attempt % 2 == 0 else "translate"
    return "translate" if attempt % 2 == 0 else "fill_blank"


def _deaccent(text: str) -> str:
    """Strip diacritics for a soft comparison during consolidation."""
    return "".join(
        c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c)
    )


def consolidation_ok(user_text: str, target: str) -> bool:
    """Soft check of the consolidation step: match up to diacritics/case."""
    return _deaccent(user_text).strip().casefold() == _deaccent(target).strip().casefold()


def reveal_timeout(latencies: deque[float] | None) -> float:
    """T_reveal: median latency of correct answers * 2.5, clamped to [8, 20] sec."""
    if not latencies or len(latencies) < LATENCY_MIN_SAMPLES:
        return REVEAL_DEFAULT
    return max(REVEAL_MIN, min(REVEAL_MAX, median(latencies) * 2.5))


GRADE_MIN_SAMPLES = 5  # below this many samples — don't judge by latency, give good


def latency_grade(latency: float | None, latencies: deque[float] | None) -> str:
    """easy/good/hard by percentiles of the user's OWN latency (M4).

    Faster than one's lower third → easy; in the middle → good; in the upper third → hard.
    """
    samples = sorted(latencies or [])
    if latency is None or len(samples) < GRADE_MIN_SAMPLES:
        return "good"
    p33 = samples[len(samples) // 3]
    p66 = samples[(2 * len(samples)) // 3]
    if latency <= p33:
        return "easy"
    if latency <= p66:
        return "good"
    return "hard"


def derive_grade(
    is_correct: bool, *, exact: bool, explain_used: bool,
    latency: float | None, latencies: deque[float] | None,
) -> str:
    """FSRS grade from signals (M4). The LLM only gives is_correct.

    Incorrect → again. A breakdown was needed or the answer is inexact (typo/other form)
    → hard. Otherwise — by latency.
    """
    if not is_correct:
        return "again"
    if explain_used or not exact:
        return "hard"
    return latency_grade(latency, latencies)


Item = tuple[Word, str]  # (word, skill) — an element of the session queue


class ReviewSession:
    """A queue of (word, skill) pairs. One word can appear several times with
    different skills — this builds the "full ladder" in one practice run (B).
    FSRS and re-asking are keyed by (word_id, skill).
    """

    def __init__(self, user_id: int, items: list[Item], practice: bool = False,
                 ladder: bool = False):
        self.user_id = user_id
        self.queue: list[Item] = list(items)
        self.practice = practice
        self.ladder = ladder                    # full-ladder mode (without the M2 acquaintance)
        self.current: Word | None = None
        self.current_skill: str = "recognition"
        self.current_exercise: Exercise | None = None
        self.awaiting_self_grade = False
        self.planned = len(self.queue)
        self.scheduled: set[tuple[int, str]] = set()  # (word_id, skill) with FSRS written
        self.retries: dict[tuple[int, str], int] = {}
        self.completed: set[tuple[int, str]] = set()  # closed correctly (per skill)

        # Reveal / acquaintance loop (M1/M2) + signals for grading (M4).
        self.asked_at: float | None = None
        self.explain_used = False
        self.awaiting_consolidation = False
        self.consolidation_target: str | None = None
        self.consolidation_kind: str | None = None
        self.reveal_task = None

    @property
    def key(self) -> tuple[int, str] | None:
        return (self.current.id, self.current_skill) if self.current else None

    def next_word(self) -> Word | None:
        if self.queue:
            self.current, self.current_skill = self.queue.pop(0)
        else:
            self.current, self.current_skill = None, "recognition"
        self.explain_used = False
        self.current_exercise = None
        self.awaiting_self_grade = False
        self.awaiting_consolidation = False
        self.consolidation_target = None
        self.consolidation_kind = None
        self.asked_at = None
        return self.current

    def is_scheduled(self) -> bool:
        return self.key in self.scheduled

    def mark_scheduled(self) -> None:
        if self.key is not None:
            self.scheduled.add(self.key)

    def mark_completed(self) -> None:
        if self.key is not None:
            self.completed.add(self.key)

    def requeue(self) -> bool:
        """Return the current (word, skill) to the queue after 4–6 cards."""
        k = self.key
        if k is None:
            return False
        n = self.retries.get(k, 0)
        if n >= MAX_RETRIES:
            return False
        self.retries[k] = n + 1
        pos = random.randint(*REQUEUE_OFFSET)
        self.queue.insert(min(pos, len(self.queue)), (self.current, self.current_skill))
        return True

    @property
    def remaining(self) -> int:
        return len(self.queue) + (1 if self.current else 0)


class QuizSession:
    """Multiple-choice quiz (a test over a group). Does not affect FSRS."""

    def __init__(self, user_id: int, words: list[Word], pool: list[str]):
        self.user_id = user_id
        self.words = list(words)
        self.pool = pool          # pool of distractor words (terms)
        self.idx = 0              # index of the current question
        self.score = 0
        self.total = len(words)
        self.options: list[str] = []  # options for the current question
        self.correct = 0              # index of the correct option in options

    @property
    def current(self) -> Word | None:
        return self.words[self.idx] if self.idx < len(self.words) else None

    def advance(self) -> None:
        self.idx += 1


class SessionManager:
    def __init__(self) -> None:
        self._sessions: dict[int, ReviewSession] = {}
        self._quizzes: dict[int, QuizSession] = {}
        # Latencies of correct answers per user — for the adaptive T_reveal.
        self._latencies: dict[int, deque[float]] = {}

    def start(self, user_id: int, items: list[Item], practice: bool = False,
              ladder: bool = False) -> ReviewSession:
        session = ReviewSession(user_id, items, practice=practice, ladder=ladder)
        self._sessions[user_id] = session
        return session

    def get(self, user_id: int) -> ReviewSession | None:
        return self._sessions.get(user_id)

    def end(self, user_id: int) -> None:
        self._sessions.pop(user_id, None)

    def record_latency(self, user_id: int, seconds: float) -> None:
        dq = self._latencies.setdefault(user_id, deque(maxlen=LATENCY_WINDOW))
        dq.append(seconds)

    def latencies(self, user_id: int) -> deque[float] | None:
        return self._latencies.get(user_id)

    def reveal_timeout(self, user_id: int) -> float:
        return reveal_timeout(self._latencies.get(user_id))

    def start_quiz(self, user_id: int, words: list[Word], pool: list[str]) -> QuizSession:
        quiz = QuizSession(user_id, words, pool)
        self._quizzes[user_id] = quiz
        return quiz

    def get_quiz(self, user_id: int) -> QuizSession | None:
        return self._quizzes.get(user_id)

    def end_quiz(self, user_id: int) -> None:
        self._quizzes.pop(user_id, None)
