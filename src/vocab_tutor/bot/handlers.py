"""Telegram command handlers (see spec §12.1)."""

from __future__ import annotations

import asyncio
import io
import logging
import random
import re
import time

from aiogram import Bot, F, Router
from aiogram.filters import Command, StateFilter
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)

from .. import service
from ..backend import UNGROUPED, Store
from ..config import Config
from ..i18n import t
from ..llm.base import LLMError, LLMProvider
from ..models import (
    DIRECTION_LABELS,
    DIRECTIONS,
    LANGUAGES,
    LEVEL_LABELS,
    LEVELS,
    SKILL_EXERCISE,
    SKILL_SHORT,
    SKILLS,
    CheckResult,
    Word,
    answer_variants,
    lang_flag,
    lang_native,
)
from . import intent
from .session import SessionManager, consolidation_ok, derive_grade

log = logging.getLogger(__name__)

QUIZ_OPTIONS = 4  # options per quiz question (1 correct + distractors)
LIMIT_CHOICES = [10, 15, 20, 25, 30, 40, 50]  # daily-limit presets (/limit)
# Answer timeout presets (/timeout): (label, answer_timeout value).
TIMEOUT_CHOICES = [("⏸ Выключить", -1), ("🤖 Авто", 0),
                   ("30с", 30), ("60с", 60), ("90с", 90)]


def _timeout_desc(lang: str, v: int) -> str:
    if v < 0:
        return t(lang, "Авто-показ ответа по молчанию: <b>выключен</b>.")
    if v == 0:
        return t(lang, "Авто-показ по молчанию: <b>адаптивно</b> (8–20с по твоей скорости).")
    return t(lang, "Авто-показ ответа по молчанию: <b>{v} сек</b>.", v=v)


def _quiz_options(
    correct: str, pool: list[str], preferred: list[str] | None = None
) -> tuple[list[str], int]:
    """Options: the correct one + up to 3 distractors.

    M7: first take the learner's actual confusions (preferred), then fill from pool.
    """
    seen = {correct.strip().lower()}
    distractors: list[str] = []

    def _take(terms: list[str]) -> None:
        for term in terms:
            key = term.strip().lower()
            if key and key not in seen:
                seen.add(key)
                distractors.append(term)
            if len(distractors) >= QUIZ_OPTIONS - 1:
                return

    if preferred:
        _take(preferred)
    if len(distractors) < QUIZ_OPTIONS - 1:
        _take(random.sample(pool, len(pool)))
    options = [correct] + distractors
    random.shuffle(options)
    return options, options.index(correct)


def _skill_bar(stability: float) -> str:
    """R4: a bar by stability (square-root scale: ~21 days ≈ 5 out of 10)."""
    n = max(0, min(10, round((max(0.0, stability)) ** 0.5)))
    return "▰" * n + "▱" * (10 - n)


def _es_only(text: str) -> str:
    """Strip parenthesised native-language inserts from a hint (monolingual delivery, immersion)."""
    return re.sub(r"\s*\([^)]*[А-Яа-яЁё][^)]*\)", "", text or "").strip()


def _exact_answer(answer: str, expected: str | None) -> bool:
    """Match against any equivalent variant of the expected answer (case-insensitive).

    'официант' counts for 'официант/официантка' — we don't require all forms.
    """
    variants = answer_variants(expected)
    return bool(variants) and answer.strip().lower() in variants


HELP = (
    "🧠 <b>Vocab bot</b> — интервальное повторение (EN + ES)\n\n"
    "<b>/lang</b> — активный изучаемый профиль; команды ниже работают с ним\n"
    "<b>/base</b> — основной (родной) язык — на нём переводы/подсказки\n"
    "<b>/review</b> [код] — ежедневный план повторения\n"
    "<b>/continue</b> — вернуться к текущему заданию, если отвлёкся\n"
    "<b>/stop</b> — завершить текущую сессию досрочно\n"
    "<b>/groups</b> — тренировка группы, 🎯 квиз или 📖 текст на словах (бонус, не влияет на план)\n"
    "<b>/words</b> — слова по группам списком, удаление группы\n"
    "<b>/mode</b> — докуда доводить слова со временем (потолок лестницы)\n"
    "<b>/techniques</b> — какие техники включить; переопределяет /mode (меньше = меньше проверок)\n"
    "<b>/level</b> — уровень сложности (для активного профиля)\n"
    "<b>/limit</b> — сколько слов в день выдавать в /review\n"
    "<b>/timeout</b> — тайм-аут авто-показа ответа (или выключить)\n\n"
    "📥 Чтобы добавить слова — пришли <b>.txt файл</b> (формат: «слово - перевод», "
    "первая строка без дефиса = тема на весь файл).\n\n"
    "💡 В сессии пиши ответ текстом. Ошибся или молчишь — сразу покажу слово с "
    "примером и попрошу набрать его для закрепления; позже переспрошу ещё раз.\n"
    "🆕 Новое слово сначала показываю для знакомства (без проверки), реальный "
    "тест по нему — на следующий день.\n"
    "❓ Можно задать вопрос про язык (грамматика, значение, «как будет…») — "
    "прямо в сессии или вне её; бот ответит и вернёт к заданию.\n"
    "🤔 Не помнишь ответ — напиши «не знаю», покажу правильный."
)

IMPORT_HELP = (
    "📥 <b>Загрузка слов</b> — пришли <b>.txt файл</b>. В подписи можно указать "
    "язык и группу, например: <code>es Цвета</code>.\n\n"
    "<b>Формат</b> (одна пара на строку):\n"
    "<code>mostaza - горчица\n"
    "azul - синий\n"
    "# Семья\n"
    "hermano - брат</code>\n\n"
    "• Разделитель: <code> - </code>, <code>;</code> или табуляция.\n"
    "• <b>Первая строка без дефиса</b> = тема на весь файл (тогда не дроблю по темам сам).\n"
    "• Строка с <code>#</code> задаёт группу для последующих слов.\n"
    "• Язык — из подписи/первого токена <code>es|en</code>, иначе язык по умолчанию.\n"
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
        await message.answer(_tr(message.from_user.id, "Сначала пройди /start 🙂"))
        return False

    def _flag(lang: str) -> str:
        return lang_flag(lang)

    def _tr(user_id: int, text: str, **kw) -> str:
        """Translate a UI string into the user's language (base_language)."""
        return t(store.get_settings(user_id).base_language, text, **kw)

    # -- review session -----------------------------------------------------

    def _cancel_timer(session) -> None:
        task = getattr(session, "reveal_task", None)
        if task is not None and not task.done():
            task.cancel()
        session.reveal_task = None

    def _reveal_delay(user_id: int) -> float | None:
        """Silence timeout before auto-reveal (sec) per the user's setting.

        answer_timeout: -1 → disabled (None), >0 → fixed, 0 → adaptive.
        """
        val = store.get_settings(user_id).answer_timeout
        if val < 0:
            return None
        if val > 0:
            return float(val)
        return sessions.reveal_timeout(user_id)

    def _start_reveal_timer(bot: Bot, chat_id: int, user_id: int,
                            word_id: int, delay: float | None) -> None:
        """Reveal the answer if the learner is silent for delay seconds (M1). delay=None — off."""
        session = sessions.get(user_id)
        if session is None:
            return
        _cancel_timer(session)
        if delay is None:
            return

        async def _run() -> None:
            try:
                await asyncio.sleep(delay)
            except asyncio.CancelledError:
                return
            s = sessions.get(user_id)
            if (s is None or s.current is None or s.current.id != word_id
                    or s.current_exercise is None
                    or s.awaiting_consolidation or s.awaiting_self_grade):
                return
            await _reveal(bot, chat_id, s, s.current, s.current_exercise, reason="silence")

        session.reveal_task = asyncio.create_task(_run())

    async def send_next(bot: Bot, chat_id: int, user_id: int) -> None:
        session = sessions.get(user_id)
        if session is None:
            return
        word = session.next_word()
        if word is None:
            done, planned, practice = len(session.completed), session.planned, session.practice
            sessions.end(user_id)
            lang = store.get_settings(user_id).base_language
            if practice:
                await bot.send_message(chat_id, t(
                    lang, "🏁 Тренировка окончена! Отработано: {done}/{planned}.",
                    done=done, planned=planned))
            else:
                # Daily plan finished: mark the day and praise with an original compliment.
                store.mark_review_done(user_id)
                tail = t(lang, " Все ошибки исправлены 💪") if done == planned else ""
                msg = t(lang, "✅ Урок пройден! Верно: {done}/{planned}.",
                        done=done, planned=planned) + tail
                try:
                    compliment = await provider.generate_compliment(
                        f"Ученик завершил дневное повторение слов: верно {done} из {planned}. "
                        "Похвали за сегодняшнюю работу.", lang)
                    if compliment:
                        msg += f"\n\n{compliment}"
                except LLMError as e:
                    log.warning("Completion compliment not generated: %s", e)
                await bot.send_message(chat_id, msg)
            return

        settings = store.get_settings(user_id)

        # M2: first encounter with a new word — not a test, but an introduction card.
        # In full-ladder mode (B) we skip the introduction: the "recognition" round
        # with its reveal loop itself serves as the first introduction.
        if (not session.practice and not session.ladder
                and word.reps == 0 and not store.was_introduced(word.id)):
            await _send_acquaintance(bot, chat_id, session, word, settings)
            return

        # M3: the exercise type and direction are set by the card's skill, not the attempt number.
        skill = session.current_skill
        ex_type, gen_dir = SKILL_EXERCISE.get(skill, ("translate", "recognition"))
        monolingual = skill == "immersion"  # immersion — same sentence, but without the native language

        if ex_type == "sentence":
            # "phrase translation": native sentence + reference (not cached — optional technique)
            try:
                exercise = await provider.generate_exercise(
                    word, "production", settings.base_language, "sentence",
                    settings.level_for(word.language))
            except LLMError as e:
                log.warning("Phrase-translation generation unavailable: %s", e)
                await _fallback_card(bot, chat_id, session, word)
                return
        elif ex_type == "translate":
            # deterministic translation, without an LLM
            exercise = await provider.generate_exercise(
                word, gen_dir, settings.base_language, "translate",
                settings.level_for(word.language))
        else:
            # A SINGLE cloze for context and immersion: take from cache, else generate
            # (always "bilingual", gen_dir=production) and cache it — so immersion
            # reuses THE SAME sentence, just hiding the native language.
            exercise = store.take_cached_exercise(word.id)
            if exercise is None:
                try:
                    exercise = await provider.generate_exercise(
                        word, "production", settings.base_language, "fill_blank",
                        settings.level_for(word.language))
                    store.cache_exercise(word.id, exercise)
                except LLMError as e:
                    log.warning("fill_blank generation unavailable: %s", e)
                    try:  # degrade: translation without an LLM
                        exercise = await provider.generate_exercise(
                            word, gen_dir, settings.base_language, "translate",
                            settings.level_for(word.language))
                    except LLMError:
                        await _fallback_card(bot, chat_id, session, word)
                        return

        session.current_exercise = exercise
        text = (f"{_progress_line(session, skill)}\n\n"
                f"{_format_exercise(word, exercise, settings.base_language, monolingual=monolingual)}")
        await bot.send_message(chat_id, text, reply_markup=_exercise_markup(exercise))
        session.asked_at = time.monotonic()
        _start_reveal_timer(bot, chat_id, user_id, word.id, _reveal_delay(user_id))

    async def _send_acquaintance(bot: Bot, chat_id: int, session, word: Word,
                                 settings) -> None:
        """M2: introduction card. Not a test, no FSRS write — only display + typing."""
        lang = settings.base_language
        emoji = f"{word.emoji} " if word.emoji else ""
        lines = [
            f"{_progress_line(session, 'recognition')}",
            "\n" + t(lang, "🆕 Новое слово: {emoji}<b>{term}</b> — {tr}",
                     emoji=emoji, term=word.term, tr=word.translation),
        ]
        sentence = word.example
        if not sentence:  # no author's example — ask the LLM for a short context
            try:
                ex = await provider.generate_exercise(
                    word, "production", settings.base_language, "fill_blank",
                    settings.level_for(word.language),
                )
                if "___" in ex.prompt:
                    sentence = ex.prompt.replace("___", ex.expected or word.term)
            except LLMError as e:
                log.warning("Introduction example unavailable: %s", e)
        if sentence:
            lines.append(f"\n<i>{sentence}</i>")
        lines.append("\n" + t(lang, "✍️ Набери это слово, чтобы запомнить написание:"))
        session.awaiting_consolidation = True
        session.consolidation_target = word.term
        session.consolidation_kind = "intro"
        await bot.send_message(chat_id, "\n".join(lines))

    async def _reveal(bot: Bot, chat_id: int, session, word: Word, exercise,
                      reason: str = "wrong") -> None:
        """M1: show the word + example, then move to the "type the word" consolidation step.

        A failure (mistake/silence/gave up) = FSRS `again`, written once per session.
        """
        _cancel_timer(session)
        ex_type = exercise.exercise_type if exercise else "reveal"
        if session.practice:
            store.log_practice(word.id, "again", ex_type, None)
        elif not session.is_scheduled():
            store.record_review(word.id, "again", ex_type, None,
                                direction=session.current_skill)
            session.mark_scheduled()

        lang = store.get_settings(session.user_id).base_language
        target = word.term
        if exercise and exercise.exercise_type == "fill_blank" and exercise.expected:
            target = exercise.expected

        lead = t(lang, {
            "silence": "⌛ Время вышло — вот слово:",
            "giveup": "👀 Ок, показываю:",
            "wrong": "👀 Правильно так:",
        }.get(reason, "👀"))
        emoji = f"{word.emoji} " if word.emoji else ""
        text = lead + "\n" + t(lang, "{emoji}<b>{term}</b> — {tr}",
                               emoji=emoji, term=word.term, tr=word.translation)
        if exercise and exercise.exercise_type == "fill_blank" and "___" in exercise.prompt:
            text += "\n\n<i>" + exercise.prompt.replace("___", f"<b>{target}</b>") + "</i>"
        elif exercise and exercise.exercise_type == "sentence":
            reference = (exercise.meta or {}).get("reference") or exercise.expected
            text += "\n\n" + t(lang, "Перевод фразы") + f":\n<i>{reference}</i>"
        text += "\n\n" + t(lang, "✍️ Набери это слово, чтобы закрепить написание:")

        session.awaiting_consolidation = True
        session.consolidation_target = target
        session.consolidation_kind = "reveal"
        await bot.send_message(chat_id, text)

    async def _handle_consolidation(message: Message, session, answer: str) -> None:
        """Consolidation step (M1/M2): the learner types the word, then it depends on the card type."""
        word = session.current
        target = session.consolidation_target or (word.term if word else "")
        kind = session.consolidation_kind
        session.awaiting_consolidation = False
        session.consolidation_target = None
        session.consolidation_kind = None

        lang = store.get_settings(session.user_id).base_language
        if consolidation_ok(answer, target):
            await message.answer(t(lang, "✅ Записал верно."))
        else:
            await message.answer(t(lang, "Правильное написание: <b>{target}</b>", target=target))

        if kind == "intro":  # M2: introduction done, the real test is tomorrow
            store.mark_introduced(word.id)
            store.defer_word(word.id, days=1)
            session.mark_completed()
        else:  # reveal: requeue the word to ask again later (if the limit isn't spent)
            session.requeue()
        await send_next(message.bot, message.chat.id, session.user_id)

    def _progress_line(session, skill: str) -> str:
        lang = store.get_settings(session.user_id).base_language
        done, total = len(session.completed), session.planned
        return t(lang, "📍 {done}/{total} · осталось {rem} · 🧭 {skill}",
                 done=done, total=total, rem=session.remaining,
                 skill=t(lang, SKILL_SHORT.get(skill, skill)))

    def _format_exercise(word: Word, exercise, lang: str, monolingual: bool = False) -> str:
        if exercise.exercise_type == "sentence":
            # We do NOT name the target word — only the sentence's meaning leads to it.
            header = t(lang, "Переведи фразу на {flag}", flag=_flag(word.language))
            text = f"{header}:\n\n<i>{exercise.prompt}</i>"
            variants = answer_variants(exercise.meta.get("target") or word.term)
            hints = [h for h in (exercise.meta.get("hints") or [])
                     if h.get("word") and h["word"].strip().lower() not in variants]
            if hints:  # only OTHER possibly-unknown words (not the target; reference hidden)
                pairs = ", ".join(f"{h['word']} — {h.get('translation','')}" for h in hints)
                text += f"\n\n<tg-spoiler>{t(lang, 'слова')}: {pairs}</tg-spoiler>"
            return text
        if exercise.exercise_type != "fill_blank":
            return f"{_flag(word.language)} {exercise.prompt}"
        hint = exercise.meta.get("hint") or word.translation
        if monolingual:  # immersion: hint only in the learning language
            hint = _es_only(hint) or hint
        if word.emoji:
            hint = f"{word.emoji} {hint}"
        header = t(lang, "Заполни пропуск (без перевода)") if monolingual \
            else t(lang, "Заполни пропуск")
        text = f"{_flag(word.language)} {header}:\n\n<i>{exercise.prompt}</i>"
        spoilers = []
        # M6: the sentence translation goes under a spoiler; in immersion we don't show it at all.
        translation = exercise.meta.get("translation")
        if translation and not monolingual:
            spoilers.append(f"<tg-spoiler>{t(lang, 'перевод')}: {translation}</tg-spoiler>")
        spoilers.append(f"<tg-spoiler>{t(lang, 'подсказка')}: {hint}</tg-spoiler>")
        return text + "\n\n" + "\n".join(spoilers)

    def _exercise_markup(exercise) -> InlineKeyboardMarkup | None:
        return None  # "Word breakdown" removed — the example translation is already under a spoiler

    async def _fallback_card(bot: Bot, chat_id: int, session, word: Word) -> None:
        _cancel_timer(session)
        session.awaiting_self_grade = True
        lang = store.get_settings(session.user_id).base_language
        await bot.send_message(
            chat_id,
            f"{_progress_line(session, session.current_skill)}\n\n"
            f"{_flag(word.language)} <b>{word.term}</b> — {word.translation}\n\n"
            + t(lang, "LLM недоступен — оцени сам, насколько вспомнил:"),
            reply_markup=_GRADE_KB,
        )

    async def _grade_word(bot: Bot, chat_id: int, session, word: Word,
                          grade: str, is_correct: bool, exercise_type: str,
                          feedback: str, response: str | None) -> None:
        """Record a self-grade (LLM unavailable): the answer is already shown on the card."""
        if not session.practice:
            if not session.is_scheduled():
                store.record_review(word.id, grade, exercise_type, response,
                                    direction=session.current_skill)
                session.mark_scheduled()
        else:
            store.log_practice(word.id, grade, exercise_type, response)
        if is_correct:
            session.mark_completed()
        if feedback:
            await bot.send_message(chat_id, f"{feedback}".strip())
        await send_next(bot, chat_id, session.user_id)

    async def _answer_question(message: Message, question: str) -> None:
        """A tutor's answer. Inside a session we keep the current card and re-show it."""
        user_id = message.from_user.id
        settings = store.get_settings(user_id)
        session = sessions.get(user_id)
        current = session.current if session else None
        exercise = session.current_exercise if session else None
        learning = current.language if current else settings.default_language
        try:
            reply = await provider.answer_question(
                question, learning, settings.base_language, context=exercise,
                level=settings.level_for(learning),
            )
        except LLMError as e:
            log.warning("Question answering unavailable: %s", e)
            await message.answer(t(settings.base_language,
                                   "Не смог ответить сейчас, попробуй чуть позже 🙈"))
            return
        await message.answer(f"💬 {reply}".strip())
        # Return to the task only if this is an active question (not a consolidation step).
        if (current is not None and exercise is not None and session is not None
                and not session.awaiting_consolidation):
            await message.answer(
                t(settings.base_language, "↩️ Возвращаемся к заданию:") + "\n\n"
                + _format_exercise(current, exercise, settings.base_language,
                                   monolingual=session.current_skill == "immersion"),
                reply_markup=_exercise_markup(exercise))
            session.asked_at = time.monotonic()
            _start_reveal_timer(message.bot, message.chat.id, user_id, current.id,
                                _reveal_delay(user_id))

    # -- quiz (multiple-choice test over a group) ---------------------------

    async def send_quiz_question(bot: Bot, chat_id: int, user_id: int,
                                 message: Message | None = None) -> None:
        quiz = sessions.get_quiz(user_id)
        if quiz is None:
            return
        settings = store.get_settings(user_id)
        lang = settings.base_language
        word = quiz.current
        if word is None:  # quiz finished
            sessions.end_quiz(user_id)
            text = t(lang, "🎯 Квиз окончен! Счёт: <b>{score}/{total}</b>",
                     score=quiz.score, total=quiz.total)
            if message is not None:
                await message.edit_text(text)
            else:
                await bot.send_message(chat_id, text)
            return

        try:
            ex = await provider.generate_exercise(
                word, "production", settings.base_language, "fill_blank",
                settings.level_for(word.language),
            )
            sentence, correct = ex.prompt, ex.expected
            translation = ex.meta.get("translation") or ""
        except LLMError as e:
            log.warning("Quiz question without context (LLM): %s", e)
            sentence = t(lang, "Какое слово означает «{tr}»?", tr=word.translation)
            correct = word.term
            translation = ""

        # M7: the learner's actual confusions for this word go first among distractors.
        options, correct_idx = _quiz_options(correct, quiz.pool, store.confusions(word.id))
        quiz.options, quiz.correct = options, correct_idx
        header = t(lang, "🎯 {n}/{total} · счёт {score}",
                   n=quiz.idx + 1, total=quiz.total, score=quiz.score)
        text = f"{header}\n\n{_flag(word.language)} <i>{sentence}</i>"
        if translation:
            text += "\n" + t(lang, "Перевод: <i>{tr}</i>", tr=translation)
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text=opt, callback_data=f"qz:{quiz.idx}:{i}")]
            for i, opt in enumerate(options)
        ])
        if message is not None:
            await message.edit_text(text, reply_markup=kb)
        else:
            await bot.send_message(chat_id, text, reply_markup=kb)

    @router.callback_query(F.data.startswith("qz:"))
    async def cb_quiz(cb: CallbackQuery) -> None:
        lang = store.get_settings(cb.from_user.id).base_language
        quiz = sessions.get_quiz(cb.from_user.id)
        if quiz is None or quiz.current is None:
            await cb.answer(t(lang, "Квиз уже завершён"))
            return
        _, qidx, opt = cb.data.split(":")
        if int(qidx) != quiz.idx:  # stale button
            await cb.answer()
            return
        word = quiz.current
        is_correct = int(opt) == quiz.correct
        store.log_practice(word.id, "good" if is_correct else "again", "quiz", None)
        emoji = f"{word.emoji} " if word.emoji else ""
        if is_correct:
            quiz.score += 1
            await cb.answer(t(lang, "✅ Верно! {emoji}", emoji=emoji).strip())
        else:
            await cb.answer(t(lang, "❌ Верно: {emoji}{ans}",
                              emoji=emoji, ans=quiz.options[quiz.correct]), show_alert=False)
        quiz.advance()
        await send_quiz_question(cb.bot, cb.message.chat.id, cb.from_user.id, cb.message)

    # -- help / import ------------------------------------------------------

    @router.message(Command("help"))
    async def cmd_help(message: Message) -> None:
        if await _guard(message):
            await message.answer(_tr(message.from_user.id, HELP))

    # -- adding words: send a .txt file -------------------------------------

    @router.message(F.document)
    async def on_document(message: Message) -> None:
        if not await _guard(message):
            return
        doc = message.document
        if not (doc.file_name or "").lower().endswith(".txt"):
            uid = message.from_user.id
            await message.answer(_tr(uid, "Пришли текстовый файл <b>.txt</b> со словами.")
                                 + "\n\n" + _tr(uid, IMPORT_HELP))
            return
        buf = io.BytesIO()
        await message.bot.download(doc, destination=buf)
        text = buf.getvalue().decode("utf-8", errors="replace")
        await _bulk_import(message, text, caption=message.caption)

    async def _bulk_import(message: Message, text: str, caption: str | None) -> None:
        user_id = message.from_user.id
        settings = store.get_settings(user_id)
        ui = settings.base_language
        # All logic lives in the frontend-agnostic service; here it's just presentation.
        res = await service.import_words(
            store, provider, user_id, settings.default_language, text, caption)
        if res.added == 0 and res.skipped == 0:
            await message.answer(t(ui,
                "Не нашёл ни одной пары «слово - перевод». Проверь формат файла."))
            return
        skipped_line = t(ui, " · дубликатов пропущено {n}", n=res.skipped) if res.skipped else ""
        tail = (t(ui, " → тема <b>{group}</b>.", group=res.group) if res.group
                else t(ui, ". Разбираю по темам…"))
        await message.answer(
            t(ui, "✅ Добавил {n} слов ({flag} {code})",
              n=res.added, flag=_flag(res.language), code=res.language) + skipped_line + tail
        )
        lines = "\n".join(f"• {g} — {n}" for g, n in res.groups[:15])
        await message.answer(t(ui, "📚 Группы ({flag}):\n{lines}\n\n/review — начать план",
                               flag=_flag(res.language), lines=lines))

    # -- profile (active language) ------------------------------------------

    def _lang_kb(user_id: int) -> InlineKeyboardMarkup:
        s = store.get_settings(user_id)
        # The active learning profile — any language except the native one (that isn't "learned").
        langs = [lang for lang in LANGUAGES if lang != s.base_language]
        btns = [InlineKeyboardButton(
            text=f"{'●' if lang == s.default_language else '○'} {_flag(lang)} {lang_native(lang)}",
            callback_data=f"prof:{lang}") for lang in langs]
        rows = [btns[i:i + 2] for i in range(0, len(btns), 2)]
        return InlineKeyboardMarkup(inline_keyboard=rows)

    @router.message(Command("lang"))
    async def cmd_lang(message: Message) -> None:
        if not await _guard(message):
            return
        await message.answer(
            _tr(message.from_user.id,
                "Активный профиль — с ним работают /review, /groups, /words, /mode, /level:"),
            reply_markup=_lang_kb(message.from_user.id),
        )

    @router.callback_query(F.data.startswith("prof:"))
    async def cb_profile(cb: CallbackQuery) -> None:
        lang = cb.data.split(":")[1]
        if lang in LANGUAGES:
            store.update_settings(cb.from_user.id, default_language=lang)
        await cb.answer(lang_native(lang))
        await cb.message.edit_reply_markup(reply_markup=_lang_kb(cb.from_user.id))

    # -- base (native) language ---------------------------------------------

    def _base_kb(user_id: int) -> InlineKeyboardMarkup:
        cur = store.get_settings(user_id).base_language
        btns = [InlineKeyboardButton(
            text=f"{'●' if code == cur else '○'} {_flag(code)} {lang_native(code)}",
            callback_data=f"base:{code}") for code in LANGUAGES]
        rows = [btns[i:i + 2] for i in range(0, len(btns), 2)]
        return InlineKeyboardMarkup(inline_keyboard=rows)

    @router.message(Command("base"))
    async def cmd_base(message: Message) -> None:
        if not await _guard(message):
            return
        await message.answer(
            _tr(message.from_user.id,
                "Твой основной (родной) язык — на нём бот даёт переводы, подсказки и фидбэк:"),
            reply_markup=_base_kb(message.from_user.id))

    @router.callback_query(F.data.startswith("base:"))
    async def cb_base(cb: CallbackQuery) -> None:
        code = cb.data.split(":")[1]
        if code in LANGUAGES:
            store.update_settings(cb.from_user.id, base_language=code)
        await cb.answer(lang_native(code))
        await cb.message.edit_reply_markup(reply_markup=_base_kb(cb.from_user.id))

    # -- check direction ----------------------------------------------------

    def _mode_kb(user_id: int) -> InlineKeyboardMarkup:
        settings = store.get_settings(user_id)
        ui, lang = settings.base_language, settings.default_language
        current = settings.direction_for(lang)
        rows = [[InlineKeyboardButton(
            text=f"{'●' if current == d else '○'} {t(ui, DIRECTION_LABELS[d])}",
            callback_data=f"dir:{lang}:{d}",
        )] for d in DIRECTIONS]
        return InlineKeyboardMarkup(inline_keyboard=rows)

    @router.message(Command("mode"))
    async def cmd_mode(message: Message) -> None:
        if not await _guard(message):
            return
        s = store.get_settings(message.from_user.id)
        await message.answer(
            t(s.base_language, "До какого навыка доводить слова {flag} (потолок лестницы: "
              "узнавание → воспроизводство → контекст → погружение):",
              flag=_flag(s.default_language)),
            reply_markup=_mode_kb(message.from_user.id))

    @router.callback_query(F.data.startswith("dir:"))
    async def cb_dir(cb: CallbackQuery) -> None:
        _, lang, direction = cb.data.split(":")
        store.set_direction(cb.from_user.id, lang, direction)
        await cb.answer(f"{lang}: {direction}")
        await cb.message.edit_reply_markup(reply_markup=_mode_kb(cb.from_user.id))

    # -- level (CEFR) -------------------------------------------------------

    def _level_kb(user_id: int) -> InlineKeyboardMarkup:
        settings = store.get_settings(user_id)
        ui, lang = settings.base_language, settings.default_language
        current = settings.level_for(lang)
        buttons = [
            InlineKeyboardButton(
                text=f"{'●' if lvl == current else '○'} {t(ui, LEVEL_LABELS[lvl])}",
                callback_data=f"lvl:{lang}:{lvl}",
            )
            for lvl in LEVELS
        ]
        rows = [buttons[i:i + 2] for i in range(0, len(buttons), 2)]
        return InlineKeyboardMarkup(inline_keyboard=rows)

    @router.message(Command("level"))
    async def cmd_level(message: Message) -> None:
        if not await _guard(message):
            return
        s = store.get_settings(message.from_user.id)
        await message.answer(
            t(s.base_language,
              "Уровень для профиля {flag} (влияет на сложность примеров и объяснений):",
              flag=_flag(s.default_language)),
            reply_markup=_level_kb(message.from_user.id),
        )

    @router.callback_query(F.data.startswith("lvl:"))
    async def cb_level(cb: CallbackQuery) -> None:
        _, lang, level = cb.data.split(":")
        if level in LEVELS and lang in LANGUAGES:
            store.set_level(cb.from_user.id, lang, level)
        await cb.answer(f"{lang}: {level}")
        await cb.message.edit_reply_markup(reply_markup=_level_kb(cb.from_user.id))

    # -- ladder technique selection -----------------------------------------

    def _tech_kb(user_id: int) -> InlineKeyboardMarkup:
        s = store.get_settings(user_id)
        ui = s.base_language
        current = set(s.techniques) if s.techniques else set(s.skills_for(s.default_language))
        rows = [[InlineKeyboardButton(
            text=f"{'☑️' if sk in current else '⬜️'} {t(ui, SKILL_SHORT[sk])}",
            callback_data=f"tech:{sk}")] for sk in SKILLS]
        rows.append([InlineKeyboardButton(
            text=t(ui, "↩️ По умолчанию (по /mode)"), callback_data="tech:reset")])
        return InlineKeyboardMarkup(inline_keyboard=rows)

    @router.message(Command("techniques"))
    async def cmd_techniques(message: Message) -> None:
        if not await _guard(message):
            return
        ui = store.get_settings(message.from_user.id).base_language
        await message.answer(
            t(ui, "🧭 Выбери техники — можно меньше, чтобы проверок было не так много. "
              "Отмеченные применяются и в сессии, и при «дорастании» слов, переопределяя "
              "потолок /mode. «По умолчанию» — вернуть управление к /mode:"),
            reply_markup=_tech_kb(message.from_user.id))

    @router.callback_query(F.data.startswith("tech:"))
    async def cb_tech(cb: CallbackQuery) -> None:
        action = cb.data.split(":", 1)[1]
        user_id = cb.from_user.id
        s = store.get_settings(user_id)
        ui = s.base_language
        if action == "reset":
            store.set_techniques(user_id, [])
            await cb.answer(t(ui, "По умолчанию (по /mode)"))
        elif action in SKILLS:
            current = set(s.techniques) if s.techniques else set(s.skills_for(s.default_language))
            current.symmetric_difference_update({action})
            if not current:  # at least one technique must remain
                await cb.answer(t(ui, "Оставь хотя бы одну технику"), show_alert=True)
                return
            store.set_techniques(user_id, list(current))
            await cb.answer()
        else:
            await cb.answer()
            return
        await cb.message.edit_reply_markup(reply_markup=_tech_kb(user_id))

    # -- daily limit (D) ----------------------------------------------------

    def _limit_kb(user_id: int) -> InlineKeyboardMarkup:
        cur = store.get_settings(user_id).daily_session_limit
        btns = [InlineKeyboardButton(text=f"{'●' if n == cur else '○'} {n}",
                                     callback_data=f"lim:{n}") for n in LIMIT_CHOICES]
        rows = [btns[i:i + 4] for i in range(0, len(btns), 4)]
        return InlineKeyboardMarkup(inline_keyboard=rows)

    @router.message(Command("limit"))
    async def cmd_limit(message: Message, command: Command) -> None:
        if not await _guard(message):
            return
        uid = message.from_user.id
        arg = (command.args or "").strip()
        if arg.isdigit():
            n = max(1, min(200, int(arg)))
            store.update_settings(uid, daily_session_limit=n)
            await message.answer(_tr(uid, "✅ Дневной лимит: <b>{n}</b> слов в /review.", n=n))
            return
        cur = store.get_settings(uid).daily_session_limit
        await message.answer(
            _tr(uid, "Сколько слов в день выдавать в /review (сейчас <b>{cur}</b>)?\n"
                     "Выбери или задай числом: <code>/limit 30</code>", cur=cur),
            reply_markup=_limit_kb(uid),
        )

    @router.callback_query(F.data.startswith("lim:"))
    async def cb_limit(cb: CallbackQuery) -> None:
        n = int(cb.data.split(":")[1])
        store.update_settings(cb.from_user.id, daily_session_limit=n)
        await cb.answer(f"Лимит: {n}")
        await cb.message.edit_reply_markup(reply_markup=_limit_kb(cb.from_user.id))

    # -- answer timeout (auto-reveal on silence) ----------------------------

    def _timeout_kb(user_id: int) -> InlineKeyboardMarkup:
        s = store.get_settings(user_id)
        cur = s.answer_timeout
        btns = [InlineKeyboardButton(text=f"{'●' if v == cur else '○'} {t(s.base_language, label)}",
                                     callback_data=f"to:{v}") for label, v in TIMEOUT_CHOICES]
        rows = [btns[i:i + 3] for i in range(0, len(btns), 3)]
        return InlineKeyboardMarkup(inline_keyboard=rows)

    @router.message(Command("timeout"))
    async def cmd_timeout(message: Message, command: Command) -> None:
        if not await _guard(message):
            return
        uid = message.from_user.id
        lang = store.get_settings(uid).base_language
        arg = (command.args or "").strip().lower()
        v: int | None = None
        if arg in ("off", "выкл", "0"):
            v = -1
        elif arg in ("auto", "авто"):
            v = 0
        elif arg.isdigit():
            v = min(600, int(arg))
        if v is not None:
            store.update_settings(uid, answer_timeout=v)
            await message.answer("✅ " + _timeout_desc(lang, v))
            return
        cur = store.get_settings(uid).answer_timeout
        await message.answer(
            t(lang, "⏱ Через сколько секунд молчания бот сам показывает ответ (и засчитывает "
                    "как «не вспомнил»).") + "\n" + _timeout_desc(lang, cur) + "\n\n" +
            t(lang, "Выбери кнопкой или числом: <code>/timeout 45</code>, "
                    "<code>/timeout off</code>, <code>/timeout auto</code>."),
            reply_markup=_timeout_kb(uid),
        )

    @router.callback_query(F.data.startswith("to:"))
    async def cb_timeout(cb: CallbackQuery) -> None:
        lang = store.get_settings(cb.from_user.id).base_language
        v = int(cb.data.split(":")[1])
        store.update_settings(cb.from_user.id, answer_timeout=v)
        await cb.answer(t(lang, "Готово"))
        await cb.message.edit_text(
            "⏱ " + _timeout_desc(lang, v), reply_markup=_timeout_kb(cb.from_user.id))

    # -- viewing words by group + deleting a group (E) ----------------------

    def _group_from_cb(val: str) -> str | None:
        return None if val == UNGROUPED else val

    def _words_menu(user_id: int):
        s = store.get_settings(user_id)
        groups = store.group_stats(user_id, s.default_language)
        if not groups:
            return None, None
        rows = [[InlineKeyboardButton(text=f"{g.group} · {g.count}",
                                      callback_data=f"wl:{g.group}")]
                for g in groups[:40]]
        return (t(s.base_language, "📂 Слова по группам {flag} — выбери группу:",
                  flag=_flag(s.default_language)),
                InlineKeyboardMarkup(inline_keyboard=rows))

    @router.message(Command("words"))
    async def cmd_words(message: Message) -> None:
        if not await _guard(message):
            return
        text, kb = _words_menu(message.from_user.id)
        if text is None:
            await message.answer(_tr(message.from_user.id,
                                     "Слов пока нет. Пришли .txt файл со словами."))
            return
        await message.answer(text, reply_markup=kb)

    @router.callback_query(F.data == "wmenu")
    async def cb_words_menu(cb: CallbackQuery) -> None:
        text, kb = _words_menu(cb.from_user.id)
        await cb.answer()
        await cb.message.edit_text(text or _tr(cb.from_user.id, "Слов больше нет."),
                                   reply_markup=kb)

    @router.callback_query(F.data.startswith("wl:"))
    async def cb_words_list(cb: CallbackQuery) -> None:
        group = cb.data.split(":", 1)[1]
        s = store.get_settings(cb.from_user.id)
        words = store.words_in_group(cb.from_user.id, _group_from_cb(group), s.default_language)
        await cb.answer()
        lines = [f"📂 <b>{group}</b> ({len(words)} {_flag(s.default_language)}):", ""]
        for w in words[:60]:
            e = f"{w.emoji} " if w.emoji else ""
            lines.append(f"• {e}{w.term} — {w.translation}")
        if len(words) > 60:
            lines.append(t(s.base_language, "…и ещё {n}", n=len(words) - 60))
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text=t(s.base_language, "🗑 Удалить группу"),
                                  callback_data=f"wdel:{group}")],
            [InlineKeyboardButton(text=t(s.base_language, "◀️ К группам"), callback_data="wmenu")],
        ])
        await cb.message.edit_text("\n".join(lines), reply_markup=kb)

    @router.callback_query(F.data.startswith("wdel:"))
    async def cb_words_del_confirm(cb: CallbackQuery) -> None:
        group = cb.data.split(":", 1)[1]
        s = store.get_settings(cb.from_user.id)
        n = len(store.words_in_group(cb.from_user.id, _group_from_cb(group), s.default_language))
        await cb.answer()
        kb = InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(text=t(s.base_language, "🗑 Да, удалить {n}", n=n),
                                 callback_data=f"wdelc:{group}"),
            InlineKeyboardButton(text=t(s.base_language, "◀️ Отмена"), callback_data=f"wl:{group}"),
        ]])
        await cb.message.edit_text(
            t(s.base_language, "Удалить группу <b>{group}</b> и все её слова ({n})? "
              "Действие необратимо.", group=group, n=n),
            reply_markup=kb)

    @router.callback_query(F.data.startswith("wdelc:"))
    async def cb_words_del(cb: CallbackQuery) -> None:
        group = cb.data.split(":", 1)[1]
        s = store.get_settings(cb.from_user.id)
        n = store.delete_group(cb.from_user.id, _group_from_cb(group), s.default_language)
        await cb.answer(t(s.base_language, "Удалено: {n}", n=n))
        text, kb = _words_menu(cb.from_user.id)
        if text is None:
            await cb.message.edit_text(t(s.base_language, "🗑 Удалено {n} слов. Групп больше нет.", n=n))
        else:
            await cb.message.edit_text(
                t(s.base_language, "🗑 Удалено {n} слов группы «{group}».", n=n, group=group)
                + "\n\n" + text, reply_markup=kb)

    # -- groups (practice, doesn't affect the plan) -------------------------

    def _group_rows(groups, prefix: str, ui: str) -> list[list[InlineKeyboardButton]]:
        rows = [[InlineKeyboardButton(text=f"{g.group} · {g.count} ({g.percent}%)",
                                      callback_data=f"{prefix}:{g.group}")]
                for g in groups[:30]]
        rows.append([InlineKeyboardButton(text=t(ui, "🔀 Все вперемешку"),
                                          callback_data=f"{prefix}:*")])
        return rows

    def _select_group_words(user_id: int, group: str, lang: str, limit: int) -> list[Word]:
        if group == "*":
            return store.all_words(user_id, lang, limit)
        if group == UNGROUPED:
            return store.get_group_words(user_id, None, lang, limit)
        return store.get_group_words(user_id, group, lang, limit)

    def _training_menu(user_id: int):
        s = store.get_settings(user_id)
        ui = s.base_language
        groups = store.group_stats(user_id, s.default_language)
        rows = _group_rows(groups, "grp", ui)
        rows.append([InlineKeyboardButton(text=t(ui, "🎯 Квиз (тест с вариантами)"),
                                          callback_data="qmenu")])
        rows.append([InlineKeyboardButton(text=t(ui, "📖 Текст на слова (рециклинг)"),
                                          callback_data="reading")])
        text = t(ui, "🏋️ Тренировка группы {flag} (не влияет на план и напоминания):",
                 flag=_flag(s.default_language))
        return text, InlineKeyboardMarkup(inline_keyboard=rows), bool(groups)

    def _quiz_menu(user_id: int):
        s = store.get_settings(user_id)
        ui, limit = s.base_language, s.daily_session_limit
        groups = store.group_stats(user_id, s.default_language)
        rows = _group_rows(groups, "qgrp", ui)
        rows.append([InlineKeyboardButton(text=t(ui, "◀️ Обычная тренировка"),
                                          callback_data="gmenu")])
        text = t(ui, "🎯 Квиз {flag}: выбери группу — вопросы с контекстом и "
                 "вариантами ответа (до {limit}).", flag=_flag(s.default_language), limit=limit)
        return text, InlineKeyboardMarkup(inline_keyboard=rows), bool(groups)

    @router.message(Command("groups"))
    async def cmd_groups(message: Message) -> None:
        if not await _guard(message):
            return
        text, kb, ok = _training_menu(message.from_user.id)
        if not ok:
            await message.answer(_tr(message.from_user.id,
                                     "Групп пока нет. Пришли .txt файл со словами."))
            return
        await message.answer(text, reply_markup=kb)

    @router.callback_query(F.data == "qmenu")
    async def cb_quiz_menu(cb: CallbackQuery) -> None:
        text, kb, _ = _quiz_menu(cb.from_user.id)
        await cb.answer()
        await cb.message.edit_text(text, reply_markup=kb)

    @router.callback_query(F.data == "gmenu")
    async def cb_training_menu(cb: CallbackQuery) -> None:
        text, kb, _ = _training_menu(cb.from_user.id)
        await cb.answer()
        await cb.message.edit_text(text, reply_markup=kb)

    # -- generative text over a batch of words (R1, recycling) --------------

    def _highlight(text: str, words: list[Word]) -> str:
        """Bold the target words in the text (by exact form, best-effort)."""
        for w in sorted(words, key=lambda x: len(x.term), reverse=True):
            term = w.term.strip()
            if len(term) < 3:
                continue
            text = re.sub(re.escape(term), lambda m: f"<b>{m.group(0)}</b>",
                          text, flags=re.IGNORECASE)
        return text

    @router.callback_query(F.data == "reading")
    async def cb_reading(cb: CallbackQuery) -> None:
        user_id = cb.from_user.id
        settings = store.get_settings(user_id)
        lang = settings.default_language
        ui = settings.base_language
        words = store.recycling_words(user_id, lang, 10)
        await cb.answer()
        if len(words) < 3:
            await cb.message.answer(t(ui,
                "Для текста нужно хотя бы 3 слова в этом профиле. Пришли .txt файл."))
            return
        await cb.message.answer(t(ui, "📖 Готовлю текст на твоих словах…"))
        try:
            reading = await provider.generate_reading(
                words, lang, settings.base_language, settings.level_for(lang))
        except LLMError as e:
            log.warning("Text generation failed: %s", e)
            await cb.message.answer(t(ui, "Не удалось сгенерировать текст, попробуй позже 🙈"))
            return
        if not reading.text:
            await cb.message.answer(t(ui, "Текст получился пустым, попробуй ещё раз."))
            return
        # Recycling: doesn't touch FSRS/schedule, we just mark it as practice.
        for w in words:
            store.log_practice(w.id, "good", "reading", None)
        body = t(ui, "📖 <b>Текст</b> ({flag}):", flag=_flag(lang)) + \
            f"\n\n{_highlight(reading.text, words)}"
        if reading.questions:
            body += "\n\n" + t(ui, "<b>Вопросы</b> (ответ — под спойлером):")
            for i, (q, a) in enumerate(reading.questions, 1):
                body += f"\n{i}. {q}\n<tg-spoiler>{a}</tg-spoiler>"
        await cb.message.answer(body)

    @router.callback_query(F.data.startswith("grp:"))
    async def cb_group(cb: CallbackQuery) -> None:
        group = cb.data.split(":", 1)[1]
        user_id = cb.from_user.id
        settings = store.get_settings(user_id)
        words = _select_group_words(user_id, group, settings.default_language,
                                    settings.daily_session_limit)
        await cb.answer()
        if not words:
            await cb.message.answer(_tr(user_id, "В этой группе нет слов."))
            return
        # Full ladder, as in /review, but practice (we don't touch FSRS): each
        # word is run through all skills up to the /mode ceiling.
        ladder = settings.skills_for(settings.default_language)
        items = [(w, skill) for skill in ladder for w in words]
        sessions.start(user_id, items, practice=True, ladder=True)
        await cb.message.answer(t(
            settings.base_language,
            "🏋️ Тренировка: {n} слов × {k} техник ({m} заданий). Поехали!\n"
            "Завершить досрочно — /stop", n=len(words), k=len(ladder), m=len(items)))
        await send_next(cb.bot, cb.message.chat.id, user_id)

    @router.callback_query(F.data.startswith("qgrp:"))
    async def cb_quiz_start(cb: CallbackQuery) -> None:
        group = cb.data.split(":", 1)[1]
        user_id = cb.from_user.id
        settings = store.get_settings(user_id)
        lang, limit = settings.default_language, settings.daily_session_limit
        words = _select_group_words(user_id, group, lang, limit)
        await cb.answer()
        if not words:
            await cb.message.answer(_tr(user_id, "В этой группе нет слов."))
            return
        pool = [w.term for w in words]
        if len(set(t.lower() for t in pool)) < QUIZ_OPTIONS:  # few words — top up distractors
            pool += [w.term for w in store.all_words(user_id, lang, 50)]
        sessions.start_quiz(user_id, words, pool)
        # the menu turns into the first question — from here the message is edited in place.
        await send_quiz_question(cb.bot, cb.message.chat.id, user_id, cb.message)

    # -- daily plan ---------------------------------------------------------

    @router.message(Command("review"))
    async def cmd_review(message: Message, command: Command) -> None:
        if not await _guard(message):
            return
        user_id = message.from_user.id
        settings = store.get_settings(user_id)
        ui = settings.base_language
        args = (command.args or "").strip().lower()
        language = args if args in LANGUAGES else settings.default_language

        # Don't start over: if a session is running — offer to continue;
        # if the plan is already done today — say so (don't run it again).
        if sessions.get(user_id) is not None:
            await message.answer(t(ui,
                "У тебя уже идёт сессия. Продолжить — /continue, завершить — /stop."))
            return
        if store.review_done_today(user_id):
            await message.answer(t(ui,
                "{flag} На сегодня всё 🎉 План уже пройден. Можно потренироваться: /groups",
                flag=_flag(language)))
            return
        limit = settings.daily_session_limit

        # Reviews of existing words (one skill each) + new words, which we run
        # through the FULL SKILL LADDER within a single session (B).
        ladder = settings.skills_for(language)
        due = store.due_reviews(user_id, language, limit, skills=ladder)
        new_words = store.new_words(user_id, language, limit)
        ladder_items = [(w, skill) for skill in ladder for w in new_words]
        items = due + ladder_items
        if not items:
            await message.answer(t(ui,
                "{flag} На сегодня план выполнен 🎉 "
                "Можно потренировать группу: /groups или сменить профиль: /lang",
                flag=_flag(language)))
            return
        sessions.start(user_id, items, practice=False, ladder=bool(ladder_items))
        parts = []
        if due:
            parts.append(t(ui, "{n} повторений", n=len(due)))
        if new_words:
            parts.append(t(ui, "{n} новых × {k} техник", n=len(new_words), k=len(ladder)))
        await message.answer(t(ui,
            "🗓️ План {flag}: {parts} ({m} заданий). Начинаем!\nЗавершить досрочно — /stop",
            flag=_flag(language), parts=" + ".join(parts), m=len(items)))
        await send_next(message.bot, message.chat.id, user_id)

    @router.message(Command("continue"))
    async def cmd_continue(message: Message) -> None:
        """Return to the current task if the session wasn't finished (got distracted/asked the bot)."""
        if not await _guard(message):
            return
        user_id = message.from_user.id
        ui = store.get_settings(user_id).base_language
        session = sessions.get(user_id)
        if session is None or session.current is None:
            await message.answer(t(ui, "Активной сессии нет. Начать: /review или /groups"))
            return
        word = session.current
        if session.awaiting_self_grade:  # we were waiting for a self-grade (LLM was unavailable)
            await message.answer(
                f"{_progress_line(session, session.current_skill)}\n\n"
                f"{_flag(word.language)} <b>{word.term}</b> — {word.translation}\n\n"
                + t(ui, "Оцени, насколько вспомнил:"), reply_markup=_GRADE_KB)
            return
        if session.awaiting_consolidation:  # we were waiting for the word to be typed for consolidation
            await message.answer(t(ui,
                "✍️ Продолжаем. Набери слово, чтобы закрепить написание: <b>{target}</b>",
                target=session.consolidation_target))
            return
        if session.current_exercise is None:  # the task didn't finish generating — recreate it
            session.queue.insert(0, (word, session.current_skill))
            await send_next(message.bot, message.chat.id, user_id)
            return
        skill = session.current_skill
        text = (t(ui, "↩️ Продолжаем.") + f"\n{_progress_line(session, skill)}\n\n"
                + _format_exercise(word, session.current_exercise, ui,
                                   monolingual=skill == 'immersion'))
        await message.answer(text, reply_markup=_exercise_markup(session.current_exercise))
        session.asked_at = time.monotonic()
        _start_reveal_timer(message.bot, message.chat.id, user_id, word.id, _reveal_delay(user_id))

    @router.message(Command("stop"))
    async def cmd_stop(message: Message) -> None:
        if not await _guard(message):
            return
        ui = store.get_settings(message.from_user.id).base_language
        session = sessions.get(message.from_user.id)
        if session is None:
            await message.answer(t(ui, "Сейчас нет активной сессии."))
            return
        _cancel_timer(session)
        done, planned, practice = len(session.completed), session.planned, session.practice
        sessions.end(message.from_user.id)
        kind = t(ui, "Тренировка") if practice else t(ui, "Повторение")
        tail = "" if practice else t(ui,
            " Прогресс сохранён, остальное вернётся в следующий план.")
        await message.answer(t(ui, "⏹ {kind} остановлено. Закрыто: {done}/{planned}.",
                               kind=kind, done=done, planned=planned) + tail)

    # -- answer within a session --------------------------------------------

    @router.message(StateFilter(None), F.text & ~F.text.startswith("/"))
    async def on_answer(message: Message) -> None:
        if not _ready(message.from_user.id):
            return
        user_id = message.from_user.id
        session = sessions.get(user_id)
        answer = message.text.strip()

        # Outside a session, any text is treated as a question to the tutor.
        if session is None or session.current is None:
            await _answer_question(message, answer)
            return

        _cancel_timer(session)  # the learner replied — the silence timer is no longer needed

        # Consolidation step (M1/M2): we expect the learner to type the word (or ask a question).
        if session.awaiting_consolidation:
            if intent.quick_intent(answer, session.consolidation_target or "") == "question":
                await _answer_question(message, answer)  # stay in consolidation
                return
            await _handle_consolidation(message, session, answer)
            return

        if session.awaiting_self_grade:
            await message.answer(_tr(user_id, "Оцени кнопкой выше 👆"))
            return
        if session.current_exercise is None:
            return

        word = session.current
        settings = store.get_settings(user_id)
        latency = None
        if session.asked_at is not None:
            latency = max(0.0, time.monotonic() - session.asked_at)

        # Intent router: heuristic → LLM on ambiguous cases.
        guess = intent.quick_intent(answer, session.current_exercise.expected)
        if guess == "unsure":
            try:
                guess = await provider.classify_intent(
                    word, session.current_exercise, answer, settings.base_language
                )
            except LLMError as e:
                log.warning("Intent classification unavailable, treating as an answer: %s", e)
                guess = "answer"
        if guess == "question":
            await _answer_question(message, answer)
            return
        if guess == "giveup":
            await _reveal(message.bot, message.chat.id, session, word,
                          session.current_exercise, reason="giveup")
            return

        ex_type = session.current_exercise.exercise_type
        forced_grade = None
        if ex_type == "sentence":
            # "phrase translation": free production — LLM grader only, good/again grade.
            try:
                result = await provider.check_translation(
                    word, session.current_exercise, answer, settings.base_language)
            except LLMError as e:
                log.warning("LLM translation check unavailable, fallback: %s", e)
                await _fallback_card(message.bot, message.chat.id, session, word)
                return
            forced_grade = "good" if result.is_correct else "again"
        # Exact match (case-insensitive) — certainly correct, we skip the LLM (saving cost).
        elif _exact_answer(answer, session.current_exercise.expected):
            result = CheckResult(is_correct=True, grade="good",
                                 feedback=t(settings.base_language, "Верно!"))
        else:
            # M3: the check direction comes from the card's skill.
            _, gen_dir = SKILL_EXERCISE.get(session.current_skill, ("translate", "recognition"))
            try:
                result = await provider.check_answer(
                    word, session.current_exercise, answer, gen_dir, settings.base_language
                )
            except LLMError as e:
                log.warning("LLM check unavailable, fallback: %s", e)
                await _fallback_card(message.bot, message.chat.id, session, word)
                return

        if result.is_correct:
            # M4: difficulty (hard/good/easy) is derived from signals, not from the LLM.
            if forced_grade is not None:
                grade = forced_grade
            else:
                exact = consolidation_ok(answer, session.current_exercise.expected)
                grade = derive_grade(
                    True, exact=exact, explain_used=session.explain_used,
                    latency=latency, latencies=sessions.latencies(user_id),
                )
            if session.practice:
                store.log_practice(word.id, grade, ex_type, answer)
            elif not session.is_scheduled():
                store.record_review(word.id, grade, ex_type, answer,
                                    direction=session.current_skill)
                session.mark_scheduled()
            if latency is not None:
                sessions.record_latency(user_id, latency)
            session.mark_completed()
            await message.answer(f"✅ {result.feedback}".strip())
            await send_next(message.bot, message.chat.id, user_id)
        else:  # M1: first wrong answer → reveal immediately (no "try again")
            store.log_wrong_answer(word.id, answer, "again",
                                   int((latency or 0) * 1000), ex_type)
            if result.feedback:
                await message.answer(f"❌ {result.feedback}".strip())
            await _reveal(message.bot, message.chat.id, session, word,
                          session.current_exercise, reason="wrong")

    @router.callback_query(F.data.startswith("grade:"))
    async def cb_grade(cb: CallbackQuery) -> None:
        user_id = cb.from_user.id
        session = sessions.get(user_id)
        if session is None or session.current is None or not session.awaiting_self_grade:
            await cb.answer()
            return
        grade = cb.data.split(":")[1]
        word = session.current
        await cb.answer(t(store.get_settings(user_id).base_language, "Записал: {grade}", grade=grade))
        await cb.message.edit_reply_markup(reply_markup=None)
        await _grade_word(cb.bot, cb.message.chat.id, session, word,
                          grade, grade in ("good", "easy"), "card", "", None)

    return router
