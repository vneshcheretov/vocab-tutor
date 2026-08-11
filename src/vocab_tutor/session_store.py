"""Storage for active review-session state — extracted out of memory so the review
loop can run over HTTP (without Telegram) and survive restarts/scaling of the frontend.

A `SessionStore` port + two adapters:
- `MemorySessionStore` — default (local development, tests, a single process);
- `RedisSessionStore` — when `REDIS_URL` is set (multiple workers/instances).

Session state is stored as a JSON blob keyed by user; separately we keep a window
of latencies of correct answers (for adaptive grading, as in the Telegram loop).
"""

from __future__ import annotations

import json
from typing import Optional, Protocol

LATENCY_WINDOW = 30          # how many recent correct answers gauge speed
SESSION_TTL = 60 * 60 * 12   # a session lives up to 12 hours of inactivity


class SessionStore(Protocol):
    async def load(self, user_id: int) -> Optional[dict]: ...
    async def save(self, user_id: int, state: dict) -> None: ...
    async def clear(self, user_id: int) -> None: ...
    async def latencies(self, user_id: int) -> list[float]: ...
    async def add_latency(self, user_id: int, seconds: float) -> None: ...


class MemorySessionStore:
    """In-process store. Enough for a single worker, tests and local dev."""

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
    """Redis adapter (redis.asyncio). State is a JSON string with a TTL; latencies
    are a list (LPUSH + LTRIM windowed)."""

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
    """Build the store: Redis if `redis_url` is set, otherwise in-memory.

    The redis import is lazy — the package is only needed when Redis is actually used.
    """
    if redis_url:
        import redis.asyncio as aioredis  # noqa: PLC0415 (optional dependency)

        return RedisSessionStore(aioredis.from_url(redis_url, decode_responses=True))
    return MemorySessionStore()
