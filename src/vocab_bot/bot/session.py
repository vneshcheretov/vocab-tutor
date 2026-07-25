"""Состояние активной сессии повторения (в памяти, один пользователь MVP).

Две разновидности:
- план (`practice=False`) — ежедневное повторение, влияет на FSRS/расписание;
- тренировка (`practice=True`) — по группе из /groups, НЕ трогает расписание.

В обоих случаях неверно отвеченные слова возвращаются в очередь и переспрашиваются
(другим типом упражнения), пока ученик не закроет их — урок завершается «без ошибок».
В режиме плана FSRS-оценка записывается ровно один раз за сессию (по первой попытке),
чтобы многократный переспрос не искажал расписание.
"""

from __future__ import annotations

from ..models import Exercise, Word

MAX_RETRIES = 3  # сколько раз максимум переспрашивать одно слово в рамках сессии


class ReviewSession:
    def __init__(self, user_id: int, words: list[Word], practice: bool = False):
        self.user_id = user_id
        self.queue: list[Word] = list(words)
        self.practice = practice
        self.current: Word | None = None
        self.current_exercise: Exercise | None = None
        self.awaiting_self_grade = False
        self.planned = len(words)
        self.scheduled: set[int] = set()   # по каким словам уже записан FSRS-review
        self.retries: dict[int, int] = {}  # word_id -> число переспросов
        self.attempts: dict[int, int] = {} # word_id -> индекс попытки (для типа упр.)
        self.completed: set[int] = set()   # закрытые верно

    def next_word(self) -> Word | None:
        self.current = self.queue.pop(0) if self.queue else None
        self.current_exercise = None
        self.awaiting_self_grade = False
        return self.current

    def requeue(self, word: Word) -> bool:
        """Вернуть слово в очередь для повторной попытки. False, если исчерпан лимит."""
        n = self.retries.get(word.id, 0)
        if n >= MAX_RETRIES:
            return False
        self.retries[word.id] = n + 1
        self.queue.append(word)
        return True

    def next_attempt_index(self, word: Word) -> int:
        i = self.attempts.get(word.id, 0)
        self.attempts[word.id] = i + 1
        return i

    @property
    def remaining(self) -> int:
        return len(self.queue) + (1 if self.current else 0)


class SessionManager:
    def __init__(self) -> None:
        self._sessions: dict[int, ReviewSession] = {}

    def start(self, user_id: int, words: list[Word], practice: bool = False) -> ReviewSession:
        session = ReviewSession(user_id, words, practice=practice)
        self._sessions[user_id] = session
        return session

    def get(self, user_id: int) -> ReviewSession | None:
        return self._sessions.get(user_id)

    def end(self, user_id: int) -> None:
        self._sessions.pop(user_id, None)
