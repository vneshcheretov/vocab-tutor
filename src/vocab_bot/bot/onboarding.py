"""Onboarding on /start: password gate and a newcomer survey (FSM).

Steps: password → which language to learn → base (native) language → level → reminder
time → praise + an original compliment from the LLM. The onboarding UI is in the
Telegram client's language (base not chosen yet).
"""

from __future__ import annotations

import logging
import re

from aiogram import F, Router
from aiogram.filters import Command, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)

from ..backend import Store
from ..config import Config
from ..i18n import t
from ..llm.base import LLMError, LLMProvider
from ..models import LANGUAGES_META, LEVEL_LABELS, LEVELS, lang_name

log = logging.getLogger(__name__)

_TIME_RE = re.compile(r"^([01]?\d|2[0-3]):([0-5]\d)$")


def _ui(event) -> str:
    """Onboarding UI language — by the Telegram client's language (before base is chosen)."""
    user = getattr(event, "from_user", None)
    code = (getattr(user, "language_code", None) or "")[:2].lower()
    return code if code in LANGUAGES_META else "ru"


def _lang_choices_kb(prefix: str, exclude: tuple[str, ...] = ()) -> InlineKeyboardMarkup:
    """Language-picker keyboard from the registry (2 per row), with flag and native name."""
    btns = [InlineKeyboardButton(text=f"{m['flag']} {m['native']}",
                                 callback_data=f"{prefix}:{code}")
            for code, m in LANGUAGES_META.items() if code not in exclude]
    rows = [btns[i:i + 2] for i in range(0, len(btns), 2)]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def _level_kb(lang: str) -> InlineKeyboardMarkup:
    btns = [InlineKeyboardButton(text=t(lang, LEVEL_LABELS[lvl]), callback_data=f"ob_lvl:{lvl}")
            for lvl in LEVELS]
    rows = [btns[i:i + 2] for i in range(0, len(btns), 2)]
    return InlineKeyboardMarkup(inline_keyboard=rows)


_REMIND_KB = InlineKeyboardMarkup(inline_keyboard=[[
    InlineKeyboardButton(text="09:00", callback_data="ob_rem:09:00"),
    InlineKeyboardButton(text="13:00", callback_data="ob_rem:13:00"),
    InlineKeyboardButton(text="19:00", callback_data="ob_rem:19:00"),
    InlineKeyboardButton(text="21:00", callback_data="ob_rem:21:00"),
]])


class Onboarding(StatesGroup):
    password = State()
    learn_lang = State()
    base_lang = State()
    level = State()
    reminder = State()


def build_onboarding_router(
    store: Store, provider: LLMProvider, config: Config
) -> Router:
    router = Router()

    async def _finish(message: Message, state: FSMContext, lang: str) -> None:
        settings = store.update_settings(message.chat.id, onboarded=True)
        learn = lang_name(settings.default_language)
        try:
            compliment = await provider.generate_compliment(
                f"Пользователь настроил бота и готов учить {learn}. "
                "Похвали за решимость начать.",
                settings.base_language,
            )
        except LLMError as e:
            log.warning("Compliment not generated: %s", e)
            compliment = t(settings.base_language,
                           "У тебя отличный старт — будущее «я» скажет спасибо. 🌱")
        await state.clear()
        await message.answer(t(
            settings.base_language,
            "🎉 Всё готово! Чтобы добавить слова — пришли <b>.txt-файл</b> «слово - перевод».\n\n"
            "{compliment}\n\nСправка — /help", compliment=compliment))

    @router.message(Command("start"))
    async def cmd_start(message: Message, state: FSMContext) -> None:
        lang = _ui(message)
        settings = store.get_settings(message.from_user.id)
        if not settings.authenticated:
            await state.set_state(Onboarding.password)
            await message.answer(t(lang, "🔒 Введи пароль для доступа к боту:"))
            return
        if not settings.onboarded:
            await state.set_state(Onboarding.learn_lang)
            await message.answer(t(lang, "Какой язык хочешь учить?"),
                                 reply_markup=_lang_choices_kb("ob_learn"))
            return
        await message.answer(t(settings.base_language, "С возвращением! Справка — /help"))

    @router.message(StateFilter(Onboarding.password), F.text)
    async def on_password(message: Message, state: FSMContext) -> None:
        lang = _ui(message)
        if message.text.strip() != config.bot_password:
            await message.answer(t(lang, "Неверный пароль. Попробуй ещё раз:"))
            return
        store.update_settings(message.from_user.id, authenticated=True)
        await state.set_state(Onboarding.learn_lang)
        await message.answer(t(lang, "✅ Доступ открыт!\n\nКакой язык хочешь учить?"),
                             reply_markup=_lang_choices_kb("ob_learn"))

    @router.callback_query(StateFilter(Onboarding.learn_lang),
                           F.data.startswith("ob_learn:"))
    async def on_learn(cb: CallbackQuery, state: FSMContext) -> None:
        choice = cb.data.split(":")[1]
        if choice in LANGUAGES_META:
            store.update_settings(cb.from_user.id, default_language=choice)
        await cb.answer()
        await state.set_state(Onboarding.base_lang)
        await cb.message.edit_text(
            t(_ui(cb), "Какой у тебя основной (родной) язык?"),
            reply_markup=_lang_choices_kb("ob_base", exclude=(choice,)))

    @router.callback_query(StateFilter(Onboarding.base_lang),
                           F.data.startswith("ob_base:"))
    async def on_base(cb: CallbackQuery, state: FSMContext) -> None:
        base = cb.data.split(":")[1]
        store.update_settings(cb.from_user.id, base_language=base)
        await cb.answer()
        await state.set_state(Onboarding.level)
        # from this step the UI is already in the chosen native language
        await cb.message.edit_text(
            t(base, "Какой у тебя уровень? Влияет на сложность примеров и объяснений."),
            reply_markup=_level_kb(base),
        )

    @router.callback_query(StateFilter(Onboarding.level),
                           F.data.startswith("ob_lvl:"))
    async def on_level(cb: CallbackQuery, state: FSMContext) -> None:
        level = cb.data.split(":")[1]
        base = store.get_settings(cb.from_user.id).base_language
        if level in LEVELS:
            lang = store.get_settings(cb.from_user.id).default_language
            store.set_level(cb.from_user.id, lang, level)
        await cb.answer(t(base, "Уровень: {level}", level=level))
        await state.set_state(Onboarding.reminder)
        await cb.message.edit_text(
            t(base, "Во сколько напоминать о повторении?\n"
                    "Выбери или пришли своё время в формате ЧЧ:ММ."),
            reply_markup=_REMIND_KB,
        )

    @router.callback_query(StateFilter(Onboarding.reminder),
                           F.data.startswith("ob_rem:"))
    async def on_reminder_btn(cb: CallbackQuery, state: FSMContext) -> None:
        time_str = cb.data.split(":", 1)[1]
        store.update_settings(cb.from_user.id, reminder_time=time_str)
        base = store.get_settings(cb.from_user.id).base_language
        await cb.answer(t(base, "Напоминание в {time}", time=time_str))
        await cb.message.edit_reply_markup(reply_markup=None)
        await _finish(cb.message, state, base)

    @router.message(StateFilter(Onboarding.reminder), F.text)
    async def on_reminder_text(message: Message, state: FSMContext) -> None:
        base = store.get_settings(message.from_user.id).base_language
        text = message.text.strip()
        if not _TIME_RE.match(text):
            await message.answer(t(base, "Формат времени — ЧЧ:ММ, например 08:30."))
            return
        store.update_settings(message.from_user.id, reminder_time=text)
        await _finish(message, state, base)

    return router
