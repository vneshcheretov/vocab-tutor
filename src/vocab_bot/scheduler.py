"""APScheduler: персональные напоминания + предгенерация упражнений (§12.3).

Важно (§5): напоминание — НЕ LLM. Тик считает due-слова и стучится в Telegram.
LLM участвует лишь в предгенерации упражнений (кэш) перед сессией.

Тик раз в 30 минут: для каждого пользователя сверяем его личное reminder_time
(в его таймзоне) с текущим временем и шлём не чаще одного раза в день.
"""

from __future__ import annotations

import logging
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from aiogram import Bot
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger

from . import cache
from .backend import Store
from .config import Config
from .llm.base import LLMError, LLMProvider

log = logging.getLogger(__name__)

TICK_MINUTES = 30
PREGEN_CAP = 30  # сколько упражнений максимум предгенерировать к сессии


def setup_scheduler(
    bot: Bot, store: Store, provider: LLMProvider, config: Config
) -> AsyncIOScheduler:
    scheduler = AsyncIOScheduler(timezone=config.timezone)
    last_sent: dict[int, date] = {}

    def _tz(name: str) -> ZoneInfo:
        try:
            return ZoneInfo(name)
        except (ZoneInfoNotFoundError, ValueError):
            return ZoneInfo(config.timezone)

    async def tick() -> None:
        now_utc = datetime.now(timezone.utc)
        for user_id in store.all_user_ids():
            s = store.get_settings(user_id)
            local = now_utc.astimezone(_tz(s.timezone))
            try:
                hh, mm = (int(x) for x in s.reminder_time.split(":"))
            except ValueError:
                continue
            target = local.replace(hour=hh, minute=mm, second=0, microsecond=0)
            # окно [target, target+TICK): пора напомнить
            if not (timedelta(0) <= (local - target) < timedelta(minutes=TICK_MINUTES)):
                continue
            if last_sent.get(user_id) == local.date():
                continue

            words = store.get_due_words(user_id, session_limit=s.daily_session_limit)
            if not words:
                continue
            last_sent[user_id] = local.date()

            for w in words[:PREGEN_CAP]:
                try:
                    ex = await provider.generate_exercise(
                        w, s.direction_for(w.language), s.base_language
                    )
                    cache.put(w.id, ex)
                except LLMError as e:
                    log.warning("Предгенерация word %s: %s", w.id, e)

            es = sum(1 for w in words if w.language == "es")
            en = len(words) - es
            await bot.send_message(
                user_id,
                f"⏰ Пора повторить {len(words)} слов (🇪🇸 {es} + 🇬🇧 {en}). /review",
            )

    scheduler.add_job(tick, IntervalTrigger(minutes=TICK_MINUTES), id="reminder_tick")
    return scheduler
