"""Entry point: `python -m vocab_tutor`."""

from __future__ import annotations

import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import BotCommand, BotCommandScopeDefault

from . import db
from .backend import Store
from .bot.handlers import build_router
from .bot.onboarding import build_onboarding_router
from .bot.session import SessionManager
from .config import Config
from .i18n import t
from .llm.openai_provider import OpenAIProvider
from .models import LANGUAGES
from .scheduler import setup_scheduler

# (command, ru description) — descriptions are localised via the translation catalog.
MENU_COMMANDS = [
    ("review", "Ежедневный план повторения"),
    ("continue", "Продолжить текущую сессию"),
    ("groups", "Тренировка · квиз · текст"),
    ("stop", "Завершить сессию"),
    ("words", "Слова по группам"),
    ("lang", "Активный изучаемый язык"),
    ("base", "Основной (родной) язык"),
    ("mode", "Уровень лестницы навыков"),
    ("techniques", "Выбрать техники (меньше проверок)"),
    ("level", "Сложность (CEFR)"),
    ("limit", "Слов в день"),
    ("timeout", "Тайм-аут показа ответа"),
    ("help", "Справка"),
]


async def _set_menu(bot: Bot) -> None:
    """Native Telegram menu — per language scope (the client picks by its language)."""
    def cmds(lang: str) -> list[BotCommand]:
        return [BotCommand(command=c, description=t(lang, d)) for c, d in MENU_COMMANDS]
    # Default (languages outside the list) — English; plus each supported language explicitly.
    await bot.set_my_commands(cmds("en"), scope=BotCommandScopeDefault())
    for lang in LANGUAGES:
        await bot.set_my_commands(cmds(lang), scope=BotCommandScopeDefault(),
                                  language_code=lang)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
log = logging.getLogger("vocab_tutor")


async def main() -> None:
    config = Config.from_env()

    conn = db.connect(config.db_path)
    db.init_db(conn)
    store = Store(conn)

    provider = OpenAIProvider(
        api_key=config.openai_api_key,
        model_generate=config.openai_model_generate,
        model_check=config.openai_model_check,
        model_pregen=config.openai_model_pregen,
    )
    sessions = SessionManager()

    bot = Bot(
        token=config.telegram_bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dp = Dispatcher(storage=MemoryStorage())
    # Onboarding (FSM) first, so its state handlers take priority.
    dp.include_router(build_onboarding_router(store, provider, config))
    dp.include_router(build_router(store, provider, sessions, config))

    scheduler = setup_scheduler(bot, store, provider, config)
    scheduler.start()
    log.info("Scheduler started (tick every 30 min, TZ %s)", config.timezone)

    await _set_menu(bot)

    try:
        log.info("Bot started (polling)")
        await dp.start_polling(bot)
    finally:
        scheduler.shutdown(wait=False)
        conn.close()


if __name__ == "__main__":
    asyncio.run(main())
