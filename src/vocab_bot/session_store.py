"""Хранилище состояния учебной сессии — вынесено из памяти, чтобы петля повторения
работала поверх HTTP (без Telegram) и переживала рестарт/масштабирование фронта.

Порт `SessionStore` + два адаптера:
- `MemorySessionStore` — по умолчанию (локальная разработка, тесты, один процесс);
- `RedisSessionStore` — когда задан `REDIS_URL` (несколько воркеров/инстансов).

Состояние сессии храним как JSON-блоб по ключу пользователя; отдельно — окно
латентностей верных ответов (для адаптивной оценки, как в Telegram-петле).
"""

from __future__ import annotations

import json
from typing import Optional, Protocol

LATENCY_WINDOW = 30          # по скольким последним верным ответам судим о скорости
SESSION_TTL = 60 * 60 * 12   # сессия живёт до 12 часов простоя


class SessionStore(Protocol):
    async def load(self, user_id: int) -> Optional[dict]: ...
    async def save(self, user_id: int, state: dict) -> None: ...
    async def clear(self, user_id: int) -> None: ...
    async def latencies(self, user_id: int) -> list[float]: ...
    async def add_latency(self, user_id: int, seconds: float) -> None: ...


class MemorySessionStore:
    """In-process хранилище. Достаточно для одного воркера, тестов и локалки."""

    def __init__(self) -> None:
        self._states: dict[int, dict] = {}
        self._latencies: dict[int, list[float]] = {}

    async def load(self, user_id: int) -> Optional[dict]:
        return self._states.get(user_id)

    async def save(self, user_id: int, state: dict) -> None:
        self._states[user_id] = state

    async def clear(self, user_id: int) -> None:
        self._states.pop(user_id, None)

    async def latencies(self, user_id: int) -> list[float]:
        return list(self._latencies.get(user_id, []))

    async def add_latency(self, user_id: int, seconds: float) -> None:
        dq = self._latencies.setdefault(user_id, [])
        dq.append(seconds)
        del dq[:-LATENCY_WINDOW]


class RedisSessionStore:
    """Redis-адаптер (redis.asyncio). Состояние — JSON-строка с TTL; латентности —
    список (LPUSH + LTRIM окном)."""

    def __init__(self, redis) -> None:  # redis: redis.asyncio.Redis
        self._r = redis

    @staticmethod
    def _skey(user_id: int) -> str:
        return f"vocab:session:{user_id}"

    @staticmethod
    def _lkey(user_id: int) -> str:
        return f"vocab:latency:{user_id}"

    async def load(self, user_id: int) -> Optional[dict]:
        raw = await self._r.get(self._skey(user_id))
        return json.loads(raw) if raw else None

    async def save(self, user_id: int, state: dict) -> None:
        await self._r.set(self._skey(user_id), json.dumps(state), ex=SESSION_TTL)

    async def clear(self, user_id: int) -> None:
        await self._r.delete(self._skey(user_id))

    async def latencies(self, user_id: int) -> list[float]:
        vals = await self._r.lrange(self._lkey(user_id), 0, -1)
        return [float(v) for v in vals]

    async def add_latency(self, user_id: int, seconds: float) -> None:
        key = self._lkey(user_id)
        await self._r.lpush(key, seconds)
        await self._r.ltrim(key, 0, LATENCY_WINDOW - 1)


def create_session_store(redis_url: str = "") -> SessionStore:
    """Собрать хранилище: Redis, если задан `redis_url`, иначе — in-memory.

    Импорт redis ленивый — пакет нужен только когда реально используется Redis.
    """
    if redis_url:
        import redis.asyncio as aioredis  # noqa: PLC0415 (опциональная зависимость)

        return RedisSessionStore(aioredis.from_url(redis_url, decode_responses=True))
    return MemorySessionStore()
