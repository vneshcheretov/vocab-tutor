"""Состояние активной сессии повторения (в памяти, один пользователь MVP).

Одна сессия на пользователя: очередь слов, текущее слово и упражнение.
Для fill_blank-упражнений кэш предгенерации переиспользуется, если есть.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from ..models import Exercise, Word


@dataclass
class ReviewSession:
    user_id: int
    queue: list[Word] = field(default_factory=list)
    current: Word | None = None
    current_exercise: Exercise | None = None
    awaiting_self_grade: bool = False  # fallback без LLM: ждём кнопку самооценки
    done: int = 0

    def next_word(self) -> Word | None:
        self.current = self.queue.pop(0) if self.queue else None
        self.current_exercise = None
        self.awaiting_self_grade = False
        return self.current

    @property
    def remaining(self) -> int:
        return len(self.queue) + (1 if self.current else 0)


class SessionManager:
    def __init__(self) -> None:
        self._sessions: dict[int, ReviewSession] = {}

    def start(self, user_id: int, words: list[Word]) -> ReviewSession:
        session = ReviewSession(user_id=user_id, queue=list(words))
        self._sessions[user_id] = session
        return session

    def get(self, user_id: int) -> ReviewSession | None:
        return self._sessions.get(user_id)

    def end(self, user_id: int) -> None:
        self._sessions.pop(user_id, None)
