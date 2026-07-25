"""Простой in-memory кэш предгенерированных упражнений (см. §9.2 спеки).

Ключ — word_id. Наполняется ночным job'ом (scheduler.pregenerate_exercises),
потребляется сессией повторения, чтобы не ждать LLM на каждом слове.
Для MVP достаточно памяти процесса; при рестарте просто перегенерируется.
"""

from __future__ import annotations

from .models import Exercise

_cache: dict[int, Exercise] = {}


def put(word_id: int, exercise: Exercise) -> None:
    _cache[word_id] = exercise


def pop(word_id: int) -> Exercise | None:
    """Достаёт и удаляет упражнение (одноразовое использование)."""
    return _cache.pop(word_id, None)


def clear() -> None:
    _cache.clear()
