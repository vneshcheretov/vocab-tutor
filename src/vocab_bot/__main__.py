"""Точка входа: `python -m vocab_bot`."""

from __future__ import annotations

import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage

from . import db
from .backend import Store
from .bot.handlers import build_router
from .bot.onboarding import build_onboarding_router
from .bot.session import SessionManager
from .config import Config
from .llm.openai_provider import OpenAIProvider
from .scheduler import setup_scheduler

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
log = logging.getLogger("vocab_bot")


async def main() -> None:
    config = Config.from_env()

    conn = db.connect(config.db_path)
    db.init_db(conn)
    store = Store(conn)

    provider = OpenAIProvider(
        api_key=config.openai_api_key,
        model_generate=config.openai_model_generate,
        model_check=config.openai_model_check,
    )
    sessions = SessionManager()

    bot = Bot(
        token=config.telegram_bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dp = Dispatcher(storage=MemoryStorage())
    # Онбординг (FSM) — первым, чтобы его state-хендлеры имели приоритет.
    dp.include_router(build_onboarding_router(store, provider, config))
    dp.include_router(build_router(store, provider, sessions, config))

    scheduler = setup_scheduler(bot, store, provider, config)
    scheduler.start()
    log.info("Планировщик запущен (тик каждые 30 мин, TZ %s)", config.timezone)

    try:
        log.info("Бот запущен (polling)")
        await dp.start_polling(bot)
    finally:
        scheduler.shutdown(wait=False)
        conn.close()


if __name__ == "__main__":
    asyncio.run(main())
