"""Учебная петля повторения как frontend-agnostic движок (то же ядро, что и в
Telegram, но client-driven и с сериализуемым состоянием в `SessionStore`).

Отличие от Telegram-петли: тайминг ведёт клиент. Нет серверных таймеров показа —
клиент сам решает, когда истекло время, и зовёт `reveal` (или шлёт ответ с
`latency_ms`). Семантика та же: верный ответ → закрыто; неверный/сдался →
показ слова + шаг закрепления (набрать слово), затем переспрос позже; новое
слово сперва показывается для знакомства (M2), FSRS при этом не пишется.

Фазы (`phase`):
- `question`      — показано задание, ждём ответ (`answer`);
- `consolidation` — показали слово (reveal/знакомство), ждём, что клиент наберёт
                    его для закрепления (`answer`);
- `finished`      — очередь пуста (в `summary` — итог);
- `empty`         — стартовать было нечего (на сегодня плана нет / пустая группа).
"""

from __future__ import annotations

import logging
import random

from .backend import UNGROUPED, Store
from .bot.session import consolidation_ok, derive_grade
from .i18n import t
from .llm.base import LLMError, LLMProvider
from .models import (
    SKILL_EXERCISE,
    SKILL_SHORT,
    Exercise,
    Word,
    answer_variants,
)

log = logging.getLogger(__name__)

MAX_RETRIES = 2
REQUEUE_OFFSET = (4, 6)


class SessionError(Exception):
    """Нет активной сессии / некорректный переход."""


def _exact(answer: str, expected: str | None) -> bool:
    variants = answer_variants(expected)
    return bool(variants) and answer.strip().lower() in variants


def _es_only(text: str) -> str:
    import re

    return re.sub(r"\s*\([^)]*[А-Яа-яЁё][^)]*\)", "", text or "").strip()


def _ex_to_dict(ex: Exercise) -> dict:
    return {"word_id": ex.word_id, "exercise_type": ex.exercise_type,
            "prompt": ex.prompt, "expected": ex.expected, "meta": ex.meta}


def _ex_from_dict(d: dict) -> Exercise:
    return Exercise(word_id=d["word_id"], exercise_type=d["exercise_type"],
                    prompt=d["prompt"], expected=d["expected"], meta=d.get("meta") or {})


class SessionEngine:
    def __init__(self, store: Store, provider: LLMProvider, sessions) -> None:
        self.store = store
        self.provider = provider
        self.sessions = sessions

    # -- построение очереди --------------------------------------------------

    def _review_items(self, user_id: int, language: str, settings) -> tuple[list[list], dict]:
        limit = settings.daily_session_limit
        due = self.store.due_reviews(user_id, language, limit)
        new_words = self.store.new_words(user_id, language, limit)
        ladder = settings.skills_for(language)
        ladder_items = [(w, skill) for skill in ladder for w in new_words]
        items = [[w.id, skill] for w, skill in (due + ladder_items)]
        return items, {"due": len(due), "new": len(new_words), "techniques": len(ladder)}

    def _practice_items(self, user_id: int, group: str, language: str,
                        settings) -> tuple[list[list], dict]:
        limit = settings.daily_session_limit
        if group == "*":
            words = self.store.all_words(user_id, language, limit)
        else:
            gname = None if group == UNGROUPED else group
            words = self.store.get_group_words(user_id, gname, language, limit)
        ladder = settings.skills_for(language)
        items = [[w.id, skill] for skill in ladder for w in words]
        return items, {"words": len(words), "techniques": len(ladder)}

    # -- жизненный цикл ------------------------------------------------------

    async def start(self, user_id: int, mode: str = "review",
                    language: str | None = None, group: str | None = None) -> dict:
        settings = self.store.get_settings(user_id)
        language = language or settings.default_language
        if mode == "practice":
            if not group:
                raise SessionError("для тренировки нужна группа (group)")
            items, meta = self._practice_items(user_id, group, language, settings)
            practice, ladder = True, True
        else:
            if self.store.review_done_today(user_id):
                return {"phase": "empty", "reason": "done_today", "language": language,
                        "card": None, "result": None, "summary": None}
            items, meta = self._review_items(user_id, language, settings)
            practice = False
            ladder = meta["new"] > 0
        if not items:
            return {"phase": "empty", "reason": "nothing_due", "language": language,
                    "card": None, "result": None, "summary": None}

        state = {
            "user_id": user_id, "language": language, "practice": practice, "ladder": ladder,
            "queue": items, "planned": len(items), "meta": meta,
            "scheduled": [], "completed": [], "retries": {},
            "current": None, "skill": "recognition", "exercise": None, "monolingual": False,
            "phase": "question",
            "consolidation_kind": None, "consolidation_target": None,
            "reveal_reason": None, "reveal_example": None, "acq_sentence": None,
        }
        await self._advance(state)
        return await self._render(state, result=None)

    async def current(self, user_id: int) -> dict:
        state = await self.sessions.load(user_id)
        if state is None:
            raise SessionError("нет активной сессии")
        return self._view(state, result=None)

    async def answer(self, user_id: int, text: str, latency_ms: int | None = None) -> dict:
        state = await self.sessions.load(user_id)
        if state is None or state["phase"] in ("finished", "empty"):
            raise SessionError("нет активной сессии")
        if state["phase"] == "consolidation":
            return await self._consolidate(state, text)
        return await self._answer_question(state, text, latency_ms)

    async def reveal(self, user_id: int) -> dict:
        """Клиент сдался / истёк тайм-аут показа: раскрыть слово и перейти к закреплению."""
        state = await self.sessions.load(user_id)
        if state is None:
            raise SessionError("нет активной сессии")
        if state["phase"] != "question":
            return self._view(state, result=None)
        return await self._reveal(state, reason="giveup", feedback=None)

    async def end(self, user_id: int) -> dict:
        state = await self.sessions.load(user_id)
        await self.sessions.clear(user_id)
        if state is None:
            return {"phase": "empty", "reason": "no_session", "summary": None,
                    "card": None, "result": None}
        return {"phase": "stopped", "card": None, "result": None,
                "summary": {"done": len(set(state["completed"])),
                            "planned": state["planned"], "practice": state["practice"]}}

    # -- переходы ------------------------------------------------------------

    async def _advance(self, state: dict) -> None:
        state.update(exercise=None, monolingual=False, consolidation_kind=None,
                     consolidation_target=None, reveal_reason=None,
                     reveal_example=None, acq_sentence=None)
        if not state["queue"]:
            state.update(current=None, skill="recognition", phase="finished")
            return
        wid, skill = state["queue"].pop(0)
        state["current"], state["skill"] = wid, skill
        word = self.store.get_word(wid)
        settings = self.store.get_settings(state["user_id"])
        if (not state["practice"] and not state["ladder"]
                and word.reps == 0 and not self.store.was_introduced(wid)):
            await self._to_acquaintance(state, word, settings)
        else:
            await self._to_question(state, word, skill, settings)

    async def _to_question(self, state: dict, word: Word, skill: str, settings) -> None:
        ex_type, gen_dir = SKILL_EXERCISE.get(skill, ("translate", "recognition"))
        base, level = settings.base_language, settings.level_for(word.language)
        if ex_type == "sentence":
            exercise = await self.provider.generate_exercise(
                word, "production", base, "sentence", level)
        elif ex_type == "translate":
            exercise = await self.provider.generate_exercise(
                word, gen_dir, base, "translate", level)
        else:
            exercise = self.store.take_cached_exercise(word.id)
            if exercise is None:
                try:
                    exercise = await self.provider.generate_exercise(
                        word, "production", base, "fill_blank", level)
                    self.store.cache_exercise(word.id, exercise)
                except LLMError as e:
                    log.warning("fill_blank недоступен, деградация в перевод: %s", e)
                    exercise = await self.provider.generate_exercise(
                        word, gen_dir, base, "translate", level)
        state["exercise"] = _ex_to_dict(exercise)
        state["monolingual"] = skill == "immersion"
        state["phase"] = "question"

    async def _to_acquaintance(self, state: dict, word: Word, settings) -> None:
        sentence = word.example
        if not sentence:
            try:
                ex = await self.provider.generate_exercise(
                    word, "production", settings.base_language, "fill_blank",
                    settings.level_for(word.language))
                if "___" in ex.prompt:
                    sentence = ex.prompt.replace("___", ex.expected or word.term)
            except LLMError as e:
                log.warning("Пример для знакомства недоступен: %s", e)
        state.update(phase="consolidation", consolidation_kind="intro",
                     consolidation_target=word.term, acq_sentence=sentence)

    async def _answer_question(self, state: dict, text: str, latency_ms: int | None) -> dict:
        user_id = state["user_id"]
        word = self.store.get_word(state["current"])
        settings = self.store.get_settings(user_id)
        base = settings.base_language
        skill = state["skill"]
        ex = _ex_from_dict(state["exercise"])
        latency = (latency_ms / 1000.0) if latency_ms is not None else None
        ex_type = ex.exercise_type

        # «Перевод фразы» — свободная продукция: только LLM-грейдер, без точного
        # совпадения (эталон — целая фраза), оценка снисходительная (good/again).
        forced_grade: str | None = None
        if ex_type == "sentence":
            try:
                cr = await self.provider.check_translation(word, ex, text, base)
                is_correct, feedback = cr.is_correct, cr.feedback
            except LLMError as e:
                log.warning("LLM-проверка перевода недоступна: %s", e)
                is_correct, feedback = False, ""
            forced_grade = "good" if is_correct else "again"
        elif _exact(text, ex.expected):
            is_correct, feedback = True, t(base, "Верно!")
        else:
            _, gen_dir = SKILL_EXERCISE.get(skill, ("translate", "recognition"))
            try:
                cr = await self.provider.check_answer(word, ex, text, gen_dir, base)
                is_correct, feedback = cr.is_correct, cr.feedback
            except LLMError as e:  # деградация: офлайн-сравнение по написанию
                log.warning("LLM-проверка недоступна, офлайн-сравнение: %s", e)
                is_correct = consolidation_ok(text, ex.expected)
                feedback = ""

        if is_correct:
            if forced_grade is not None:
                grade = forced_grade
            else:
                exact = consolidation_ok(text, ex.expected)
                lat_hist = await self.sessions.latencies(user_id)
                grade = derive_grade(True, exact=exact, explain_used=False,
                                     latency=latency, latencies=lat_hist)
            self._record(state, word.id, grade, ex_type, text)
            if latency is not None:
                await self.sessions.add_latency(user_id, latency)
            self._complete(state)
            await self._advance(state)
            return await self._render(state, result={
                "correct": True, "grade": grade, "feedback": feedback})

        self.store.log_wrong_answer(word.id, text, "again",
                                    int((latency or 0) * 1000), ex_type)
        return await self._reveal(state, reason="wrong", feedback=feedback)

    async def _reveal(self, state: dict, reason: str, feedback: str | None) -> dict:
        word = self.store.get_word(state["current"])
        ex = _ex_from_dict(state["exercise"]) if state["exercise"] else None
        ex_type = ex.exercise_type if ex else "reveal"
        # Провал = FSRS again, один раз за (слово, навык).
        self._record(state, word.id, "again", ex_type, None, only_grade=True)
        target = word.term
        example = None
        if ex and ex.exercise_type == "fill_blank" and ex.expected:
            target = ex.expected
            if "___" in ex.prompt:
                example = ex.prompt.replace("___", target)
        elif ex and ex.exercise_type == "sentence":
            # показываем эталонный перевод; набираем для закрепления само слово
            example = (ex.meta or {}).get("reference") or ex.expected
        state.update(phase="consolidation", consolidation_kind="reveal",
                     consolidation_target=target, reveal_reason=reason,
                     reveal_example=example)
        return await self._render(state, result=(
            {"correct": False, "feedback": feedback} if feedback is not None else None))

    async def _consolidate(self, state: dict, text: str) -> dict:
        word = self.store.get_word(state["current"])
        target = state["consolidation_target"] or word.term
        kind = state["consolidation_kind"]
        ok = consolidation_ok(text, target)
        if kind == "intro":  # знакомство закрыто, реальная проверка — завтра
            self.store.mark_introduced(word.id)
            self.store.defer_word(word.id, days=1.0)
            self._complete(state)
        else:  # reveal: вернуть слово на переспрос позже
            self._requeue(state)
        await self._advance(state)
        return await self._render(state, result={
            "consolidation_ok": ok, "correct_spelling": target})

    # -- учёт FSRS/прогресса -------------------------------------------------

    def _key(self, state: dict) -> str:
        return f"{state['current']}:{state['skill']}"

    def _record(self, state: dict, word_id: int, grade: str, ex_type: str,
                response: str | None, only_grade: bool = False) -> None:
        """Записать оценку один раз за (слово, навык). only_grade — путь reveal."""
        if state["practice"]:
            self.store.log_practice(word_id, grade, ex_type, response)
            return
        key = self._key(state)
        if key in state["scheduled"]:
            return
        self.store.record_review(word_id, grade, ex_type, response, direction=state["skill"])
        state["scheduled"].append(key)

    def _complete(self, state: dict) -> None:
        key = self._key(state)
        if key not in state["completed"]:
            state["completed"].append(key)

    def _requeue(self, state: dict) -> bool:
        key = self._key(state)
        n = state["retries"].get(key, 0)
        if n >= MAX_RETRIES:
            return False
        state["retries"][key] = n + 1
        pos = random.randint(*REQUEUE_OFFSET)
        state["queue"].insert(min(pos, len(state["queue"])),
                              [state["current"], state["skill"]])
        return True

    # -- сохранение и отрисовка ---------------------------------------------

    async def _render(self, state: dict, result: dict | None) -> dict:
        if state["phase"] == "finished":
            if not state["practice"]:
                self.store.mark_review_done(state["user_id"])
            await self.sessions.clear(state["user_id"])
        else:
            await self.sessions.save(state["user_id"], state)
        return self._view(state, result)

    def _remaining(self, state: dict) -> int:
        return len(state["queue"]) + (1 if state["current"] else 0)

    def _view(self, state: dict, result: dict | None) -> dict:
        base = self.store.get_settings(state["user_id"]).base_language
        common = {
            "phase": state["phase"],
            "planned": state["planned"],
            "completed": len(set(state["completed"])),
            "remaining": self._remaining(state),
            "language": state["language"],
            "practice": state["practice"],
            "result": result,
            "card": None,
            "summary": None,
        }
        if state["phase"] == "finished":
            common["summary"] = {"done": len(set(state["completed"])),
                                 "planned": state["planned"], "practice": state["practice"]}
            return common
        word = self.store.get_word(state["current"]) if state["current"] else None
        if word is None:
            return common
        if state["phase"] == "question":
            common["card"] = self._question_card(state, word, base)
        elif state["phase"] == "consolidation":
            common["card"] = self._consolidation_card(state, word, base)
        return common

    def _question_card(self, state: dict, word: Word, base: str) -> dict:
        ex = state["exercise"]
        monolingual = state["monolingual"]
        card = {
            "type": "question",
            "word_id": word.id,
            "skill": state["skill"],
            "skill_label": t(base, SKILL_SHORT.get(state["skill"], state["skill"])),
            "exercise_type": ex["exercise_type"],
            "prompt": ex["prompt"],
            "language": word.language,
            "emoji": word.emoji,
            "monolingual": monolingual,
        }
        if ex["exercise_type"] == "fill_blank":  # подсказки только для cloze (перевод не палим)
            hint = (ex.get("meta") or {}).get("hint") or word.translation
            card["hint"] = _es_only(hint) or hint if monolingual else hint
            translation = (ex.get("meta") or {}).get("translation")
            if translation and not monolingual:
                card["translation"] = translation
        elif ex["exercise_type"] == "sentence":  # переведи фразу; целевое слово НЕ раскрываем
            meta = ex.get("meta") or {}
            variants = answer_variants(meta.get("target") or word.term)
            card["hints"] = [h for h in (meta.get("hints") or [])  # без целевого и без эталона
                             if (h.get("word") or "").strip().lower() not in variants]
            card["instruction"] = t(base, "Переведи фразу на изучаемый язык")
        return card

    def _consolidation_card(self, state: dict, word: Word, base: str) -> dict:
        kind = state["consolidation_kind"]
        return {
            "type": "consolidation",
            "kind": kind,
            "word_id": word.id,
            "term": word.term,
            "translation": word.translation,
            "language": word.language,
            "emoji": word.emoji,
            "target": state["consolidation_target"] or word.term,
            "example": state["acq_sentence"] if kind == "intro" else state["reveal_example"],
            "reason": state["reveal_reason"],
            "instruction": t(base, "Набери это слово, чтобы закрепить написание"),
        }
