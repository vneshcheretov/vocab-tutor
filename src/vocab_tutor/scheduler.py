"""APScheduler: personal reminders + exercise pre-generation (§12.3).

Important (§5): the reminder is NOT an LLM. The tick counts due words and pings
Telegram. The LLM is only involved in pre-generating exercises (cache) before a session.

Tick every 30 minutes: for each user we compare their personal reminder_time
(in their timezone) with the current time and send at most once a day.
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
PREGEN_CAP = 30    # how many words to pre-generate for a session at most
PREGEN_BATCH = 8   # batch size for one generation (amortisation/reliability balance)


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
            # window [target, target+TICK): time to remind
            if not (timedelta(0) <= (local - target) < timedelta(minutes=TICK_MINUTES)):
                continue
            if last_sent.get(user_id) == local.date():
                continue

            items = store.get_due_plan(user_id, session_limit=s.daily_session_limit)
            if not items:
                continue
            last_sent[user_id] = local.date()

            # Pre-generate context (fill_blank) skills in a BATCH: one LLM call per
            # batch of words of one language (amortises the system prompt).
            # Translation (recognition/production) and immersion are generated on the fly.
            pregen: dict[str, list] = {}  # language -> words for a context cloze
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
                        log.warning("Batch pre-generation (%s): %s", lang, e)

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
