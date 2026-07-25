"""Хендлеры команд Telegram (см. §12.1 спеки)."""

from __future__ import annotations

import io
import logging

from aiogram import Bot, F, Router
from aiogram.filters import Command, StateFilter
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)

from .. import cache, importer
from ..backend import UNGROUPED, Store
from ..config import Config
from ..llm.base import LLMError, LLMProvider
from ..models import DIRECTION_LABELS, DIRECTIONS, LANGUAGES, Word
from .session import SessionManager

log = logging.getLogger(__name__)

AUTOCLUSTER_MAX = 300  # больше — не кластеризуем автоматически (дорого/долго)

HELP = (
    "🧠 <b>Vocab bot</b> — интервальное повторение (EN + ES)\n\n"
    "<b>/add</b> [es|en] слово - перевод — добавить слово\n"
    "<b>/review</b> [es|en] — начать повторение\n"
    "<b>/groups</b> — учить/повторять по группам\n"
    "<b>/stats</b> — прогресс\n"
    "<b>/mode</b> — направление проверки по языкам\n"
    "<b>/import</b> — как загрузить слова пачкой\n\n"
    "💡 Во время повторения просто пиши ответ текстом."
)

IMPORT_HELP = (
    "📥 <b>Импорт слов пачкой</b>\n\n"
    "Способ 1 — <b>пришли .txt файл</b>. В подписи к файлу можно указать язык и "
    "группу, например: <code>es Цвета</code>.\n\n"
    "Способ 2 — <b>вставь текст</b> прямо в чат командой <code>/import</code>, "
    "а следующей строкой — список.\n\n"
    "<b>Формат</b> (одна пара на строку):\n"
    "<code>mostaza - горчица\n"
    "azul - синий\n"
    "# Семья\n"
    "hermano - брат</code>\n\n"
    "• Разделитель: <code> - </code>, <code>;</code> или табуляция.\n"
    "• Строка с <code>#</code> задаёт группу для последующих слов.\n"
    "• Язык — из подписи/первого слова <code>es|en</code>, иначе язык по умолчанию.\n"
    "• Слова без группы бот сам распределит по темам."
)

_GRADE_KB = InlineKeyboardMarkup(inline_keyboard=[[
    InlineKeyboardButton(text="❌ again", callback_data="grade:again"),
    InlineKeyboardButton(text="😖 hard", callback_data="grade:hard"),
    InlineKeyboardButton(text="🙂 good", callback_data="grade:good"),
    InlineKeyboardButton(text="😎 easy", callback_data="grade:easy"),
]])


def build_router(
    store: Store,
    provider: LLMProvider,
    sessions: SessionManager,
    config: Config,
) -> Router:
    router = Router()

    def _ready(user_id: int) -> bool:
        s = store.get_settings(user_id)
        return s.authenticated and s.onboarded

    async def _guard(message: Message) -> bool:
        if _ready(message.from_user.id):
            return True
        await message.answer("Сначала пройди /start 🙂")
        return False

    def _flag(lang: str) -> str:
        return "🇪🇸" if lang == "es" else "🇬🇧"

    # -- сессия повторения --------------------------------------------------

    async def send_next(bot: Bot, chat_id: int, user_id: int) -> None:
        session = sessions.get(user_id)
        if session is None:
            return
        word = session.next_word()
        if word is None:
            n = session.done
            sessions.end(user_id)
            await bot.send_message(chat_id, f"✅ Готово! Повторено слов: {n}.")
            return

        settings = store.get_settings(user_id)
        direction = settings.direction_for(word.language)

        exercise = cache.pop(word.id)
        if exercise is None:
            try:
                exercise = await provider.generate_exercise(
                    word, direction, settings.base_language
                )
            except LLMError as e:
                log.warning("LLM недоступен, fallback на карточку: %s", e)
                await _fallback_card(bot, chat_id, session, word)
                return

        session.current_exercise = exercise
        await bot.send_message(
            chat_id,
            f"{_flag(word.language)} Заполни пропуск:\n\n<i>{exercise.prompt}</i>\n\n"
            f"<tg-spoiler>подсказка: {word.translation}</tg-spoiler>",
        )

    async def _fallback_card(bot: Bot, chat_id: int, session, word: Word) -> None:
        session.awaiting_self_grade = True
        await bot.send_message(
            chat_id,
            f"{_flag(word.language)} <b>{word.term}</b> — {word.translation}\n\n"
            "LLM недоступен — оцени сам, насколько вспомнил:",
            reply_markup=_GRADE_KB,
        )

    # -- справка ------------------------------------------------------------

    @router.message(Command("help"))
    async def cmd_help(message: Message) -> None:
        if await _guard(message):
            await message.answer(HELP)

    @router.message(Command("import"))
    async def cmd_import(message: Message, command: Command) -> None:
        if not await _guard(message):
            return
        body = (command.args or "").strip()
        if not body:
            await message.answer(IMPORT_HELP)
            return
        await _bulk_import(message, body, caption=None)

    # -- добавление слов ----------------------------------------------------

    @router.message(Command("add"))
    async def cmd_add(message: Message, command: Command) -> None:
        if not await _guard(message):
            return
        args = (command.args or "").strip()
        if not args:
            await message.answer("Формат: <code>/add [es|en] слово - перевод</code>")
            return
        # Многострочный /add — это пачка.
        if "\n" in args:
            await _bulk_import(message, args, caption=None)
            return

        settings = store.get_settings(message.from_user.id)
        language = settings.default_language
        tokens = args.split(maxsplit=1)
        if tokens and tokens[0].lower() in LANGUAGES:
            language = tokens[0].lower()
            args = tokens[1] if len(tokens) > 1 else ""

        parsed = importer.parse(args)
        if not parsed:
            await message.answer(
                "Не вижу разделителя. Формат: <code>/add слово - перевод</code>"
            )
            return
        p = parsed[0]
        word = store.add_word(message.from_user.id, language, p.term, p.translation)
        await message.answer(
            f"Добавил ({_flag(language)} {language}): <b>{word.term}</b> → "
            f"{word.translation}. Первое повторение — завтра."
        )

    @router.message(F.document)
    async def on_document(message: Message) -> None:
        if not await _guard(message):
            return
        doc = message.document
        if not (doc.file_name or "").lower().endswith(".txt"):
            await message.answer("Пришли текстовый файл .txt (см. /import).")
            return
        buf = io.BytesIO()
        await message.bot.download(doc, destination=buf)
        try:
            text = buf.getvalue().decode("utf-8")
        except UnicodeDecodeError:
            text = buf.getvalue().decode("utf-8", errors="replace")
        await _bulk_import(message, text, caption=message.caption)

    async def _bulk_import(message: Message, text: str, caption: str | None) -> None:
        user_id = message.from_user.id
        settings = store.get_settings(user_id)
        lang_hint, group_hint = importer.detect_language_hint(caption)
        language = lang_hint or settings.default_language

        parsed = importer.parse(text)
        if group_hint:  # группа из подписи применяется к строкам без своей группы
            for p in parsed:
                if p.group is None:
                    p.group = group_hint
        if not parsed:
            await message.answer("Не нашёл ни одной пары «слово - перевод». См. /import.")
            return

        created = store.add_many(user_id, language, parsed)
        await message.answer(
            f"✅ Добавил {len(created)} слов ({_flag(language)} {language}). "
            "Разбираю по темам…"
        )

        # Авто-кластеризация слов без явной группы.
        ungrouped = [w for w in created if w.group_name is None]
        if ungrouped and len(ungrouped) <= AUTOCLUSTER_MAX:
            try:
                mapping = await provider.assign_groups(ungrouped, settings.base_language)
                for wid, grp in mapping.items():
                    store.set_group(wid, grp)
            except LLMError as e:
                log.warning("Авто-кластеризация не удалась: %s", e)

        groups = store.list_groups(user_id, language)
        lines = "\n".join(f"• {g} — {n}" for g, n in groups[:15])
        await message.answer(f"📚 Группы ({_flag(language)}):\n{lines}\n\n/review — начать")

    # -- статистика ---------------------------------------------------------

    @router.message(Command("stats"))
    async def cmd_stats(message: Message) -> None:
        if not await _guard(message):
            return
        stats = store.get_stats(message.from_user.id)
        lines = [
            f"{_flag(s.language)} {s.total} слов, изучено {s.learned}, на сегодня {s.due_today}"
            for s in stats
        ]
        await message.answer("\n".join(lines) if lines else "Пока пусто.")

    # -- направление проверки ----------------------------------------------

    def _mode_kb(user_id: int) -> InlineKeyboardMarkup:
        settings = store.get_settings(user_id)
        rows = []
        for lang in LANGUAGES:
            current = settings.direction_for(lang)
            rows.append([InlineKeyboardButton(
                text=f"{'●' if current == d else '○'} {_flag(lang)} {DIRECTION_LABELS[d]}",
                callback_data=f"dir:{lang}:{d}",
            ) for d in DIRECTIONS])
        return InlineKeyboardMarkup(inline_keyboard=rows)

    @router.message(Command("mode"))
    async def cmd_mode(message: Message) -> None:
        if not await _guard(message):
            return
        await message.answer("Направление проверки по языкам:",
                             reply_markup=_mode_kb(message.from_user.id))

    @router.callback_query(F.data.startswith("dir:"))
    async def cb_dir(cb: CallbackQuery) -> None:
        _, lang, direction = cb.data.split(":")
        store.set_direction(cb.from_user.id, lang, direction)
        await cb.answer(f"{lang}: {direction}")
        await cb.message.edit_reply_markup(reply_markup=_mode_kb(cb.from_user.id))

    # -- группы -------------------------------------------------------------

    @router.message(Command("groups"))
    async def cmd_groups(message: Message) -> None:
        if not await _guard(message):
            return
        groups = store.list_groups(message.from_user.id)
        if not groups:
            await message.answer("Групп пока нет. Добавь слова: /add или /import")
            return
        rows = [[InlineKeyboardButton(text=f"{g} ({n})", callback_data=f"grp:{g}")]
                for g, n in groups[:30]]
        rows.append([InlineKeyboardButton(text="🔀 Вперемешку", callback_data="grp:*")])
        await message.answer(
            "Что повторяем?", reply_markup=InlineKeyboardMarkup(inline_keyboard=rows)
        )

    @router.callback_query(F.data.startswith("grp:"))
    async def cb_group(cb: CallbackQuery) -> None:
        group = cb.data.split(":", 1)[1]
        user_id = cb.from_user.id
        settings = store.get_settings(user_id)
        if group == "*":
            words = store.get_due_words(user_id, daily_new_limit=settings.daily_new_limit)
        else:
            gn = None if group == UNGROUPED else group
            words = store.get_due_words(
                user_id, daily_new_limit=settings.daily_new_limit, group_name=gn
            )
        await cb.answer()
        if not words:
            await cb.message.answer("В этой группе сейчас нечего повторять 🎉")
            return
        sessions.start(user_id, words)
        await cb.message.answer(f"Начинаем! К повторению: {len(words)}.")
        await send_next(cb.bot, cb.message.chat.id, user_id)

    # -- повторение ---------------------------------------------------------

    @router.message(Command("review"))
    async def cmd_review(message: Message, command: Command) -> None:
        if not await _guard(message):
            return
        user_id = message.from_user.id
        args = (command.args or "").strip().lower()
        language = args if args in LANGUAGES else None
        group_name = None
        if args.startswith("group="):
            group_name = args[6:].strip() or None

        settings = store.get_settings(user_id)
        words = store.get_due_words(
            user_id, language=language, daily_new_limit=settings.daily_new_limit,
            group_name=group_name,
        )
        if not words:
            await message.answer("На сейчас нечего повторять 🎉")
            return
        sessions.start(user_id, words)
        await message.answer(f"Начинаем! К повторению: {len(words)}.")
        await send_next(message.bot, message.chat.id, user_id)

    # -- ответ в сессии -----------------------------------------------------

    @router.message(StateFilter(None), F.text & ~F.text.startswith("/"))
    async def on_answer(message: Message) -> None:
        if not _ready(message.from_user.id):
            return
        user_id = message.from_user.id
        session = sessions.get(user_id)
        if session is None or session.current is None:
            await message.answer("Нет активной сессии. Начни: /review")
            return
        if session.awaiting_self_grade:
            await message.answer("Оцени кнопкой выше 👆")
            return
        if session.current_exercise is None:
            return

        word = session.current
        settings = store.get_settings(user_id)
        direction = settings.direction_for(word.language)
        try:
            result = await provider.check_answer(
                word, session.current_exercise, message.text.strip(),
                direction, settings.base_language,
            )
        except LLMError as e:
            log.warning("LLM проверка недоступна, fallback: %s", e)
            await _fallback_card(message.bot, message.chat.id, session, word)
            return

        store.record_review(word.id, result.grade,
                            session.current_exercise.exercise_type, message.text.strip())
        session.done += 1
        mark = "✅" if result.is_correct else "❌"
        await message.answer(f"{mark} {result.feedback}".strip())
        await send_next(message.bot, message.chat.id, user_id)

    @router.callback_query(F.data.startswith("grade:"))
    async def cb_grade(cb: CallbackQuery) -> None:
        user_id = cb.from_user.id
        session = sessions.get(user_id)
        if session is None or session.current is None or not session.awaiting_self_grade:
            await cb.answer()
            return
        grade = cb.data.split(":")[1]
        store.record_review(session.current.id, grade, "card")
        session.done += 1
        await cb.answer(f"Записал: {grade}")
        await cb.message.edit_reply_markup(reply_markup=None)
        await send_next(cb.bot, cb.message.chat.id, user_id)

    return router
