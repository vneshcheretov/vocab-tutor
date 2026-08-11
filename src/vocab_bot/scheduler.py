"""APScheduler: персональные напоминания + предгенерация упражнений (§12.3).

Важно (§5): напоминание — НЕ LLM. Тик считает due-слова и стучится в Telegram.
LLM участвует лишь в предгенерации упражнений (кэш) перед сессией.

Тик раз в 30 минут: для каждого пользователя сверяем его личное reminder_time
(в его таймзоне) с текущим временем и шлём не чаще одного раза в день.
"""

from __future__ import annotations

import logging
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from aiogram import Bot
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger

from .backend import Store
from .config import Config
from .i18n import t
from .llm.base import LLMError, LLMProvider
from .models import SKILL_EXERCISE, lang_flag

log = logging.getLogger(__name__)

TICK_MINUTES = 30
PREGEN_CAP = 30    # сколько слов максимум предгенерировать к сессии
PREGEN_BATCH = 8   # размер батча для одной генерации (баланс амортизации/надёжности)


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

            items = store.get_due_plan(user_id, session_limit=s.daily_session_limit)
            if not items:
                continue
            last_sent[user_id] = local.date()

            # Предгенерируем контекстные (fill_blank) навыки БАТЧЕМ: одно обращение
            # к LLM на пачку слов одного языка (амортизирует системный промпт).
            # Перевод (recognition/production) и immersion генерятся без кэша/на месте.
            pregen: dict[str, list] = {}  # язык -> слова под контекстный cloze
            for w, skill in items[:PREGEN_CAP]:
                ex_type, gen_dir = SKILL_EXERCISE.get(skill, ("translate", "recognition"))
                if ex_type == "fill_blank" and gen_dir != "immersion":
                    pregen.setdefault(w.language, []).append(w)
            for lang, ws in pregen.items():
                for i in range(0, len(ws), PREGEN_BATCH):
                    chunk = ws[i:i + PREGEN_BATCH]
                    try:
                        exmap = await provider.generate_exercises_batch(
                            chunk, "production", s.base_language, s.level_for(lang)
                        )
                        for wid, ex in exmap.items():
                            store.cache_exercise(wid, ex)
                    except LLMError as e:
                        log.warning("Батч-предгенерация (%s): %s", lang, e)

            words = [w for w, _ in items]
            by_lang = Counter(w.language for w in words)
            breakdown = " · ".join(f"{lang_flag(code)} {n}" for code, n in by_lang.most_common())
            await bot.send_message(
                user_id,
                t(s.base_language, "⏰ Пора повторить {n} слов ({breakdown}). /review",
                  n=len(words), breakdown=breakdown),
            )

    scheduler.add_job(tick, IntervalTrigger(minutes=TICK_MINUTES), id="reminder_tick")
    return scheduler
