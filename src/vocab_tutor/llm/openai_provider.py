"""LLMProvider implementation over the OpenAI API (structured outputs)."""

from __future__ import annotations

import json
import re

from openai import APIError, AsyncOpenAI

from ..models import LANG_NAMES, CheckResult, Exercise, Reading, Word
from .base import LLMError

_DIRECTION_HINT = {
    "recognition": "показываем иностранное слово, ответ ожидается на родном языке",
    "production": "показываем слово на родном языке, ответ — на изучаемом",
    "immersion": "всё на изучаемом языке (подсказка и ответ на нём же)",
}

_EXERCISE_SCHEMA = {
    "name": "exercise",
    "strict": True,
    "schema": {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "prompt": {"type": "string"},
            "expected": {"type": "string"},
            "prompt_translation": {"type": "string"},
            "hint": {"type": "string"},
        },
        "required": ["prompt", "expected", "prompt_translation", "hint"],
    },
}

_INTENT_SCHEMA = {
    "name": "intent",
    "strict": True,
    "schema": {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "intent": {"type": "string", "enum": ["answer", "question"]},
        },
        "required": ["intent"],
    },
}

# M4: the LLM only answers "is it correct" (binary) — how hard it was to recall
# (hard/good/easy) we derive ourselves from latency/signals, not from the model.
_CHECK_SCHEMA = {
    "name": "answer_check",
    "strict": True,
    "schema": {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "is_correct": {"type": "boolean"},
            "feedback": {"type": "string"},
        },
        "required": ["is_correct", "feedback"],
    },
}

# R1: coherent text over a batch of words + comprehension questions.
_READING_SCHEMA = {
    "name": "reading",
    "strict": True,
    "schema": {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "text": {"type": "string"},
            "questions": {
                "type": "array",
                "items": {
                    "type": "object",
                    "additionalProperties": False,
                    "properties": {"q": {"type": "string"}, "a": {"type": "string"}},
                    "required": ["q", "a"],
                },
            },
        },
        "required": ["text", "questions"],
    },
}

# "sentence": native sentence with the target word + reference translation + hints.
_SENTENCE_SCHEMA = {
    "name": "sentence_translation",
    "strict": True,
    "schema": {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "native_sentence": {"type": "string"},
            "reference": {"type": "string"},
            "hints": {
                "type": "array",
                "items": {
                    "type": "object",
                    "additionalProperties": False,
                    "properties": {"word": {"type": "string"},
                                   "translation": {"type": "string"}},
                    "required": ["word", "translation"],
                },
            },
        },
        "required": ["native_sentence", "reference", "hints"],
    },
}

# M5: check that the cloze context unambiguously implies the word.
_CLOZE_CHECK_SCHEMA = {
    "name": "cloze_fill",
    "strict": True,
    "schema": {
        "type": "object",
        "additionalProperties": False,
        "properties": {"word": {"type": "string"}},
        "required": ["word"],
    },
}


def _normalize(text: str) -> str:
    """Casefold + no diacritics — for lenient word comparison."""
    import unicodedata

    stripped = "".join(
        c for c in unicodedata.normalize("NFKD", text or "")
        if not unicodedata.combining(c)
    )
    return stripped.strip().casefold()


def _groups_schema(word_ids: list[int]) -> dict:
    # strict object: keys are word ids, values are {group, emoji}.
    item = {
        "type": "object",
        "additionalProperties": False,
        "properties": {"group": {"type": "string"}, "emoji": {"type": "string"}},
        "required": ["group", "emoji"],
    }
    props = {str(wid): item for wid in word_ids}
    return {
        "name": "groups",
        "strict": True,
        "schema": {
            "type": "object",
            "additionalProperties": False,
            "properties": props,
            "required": [str(wid) for wid in word_ids],
        },
    }


def _batch_exercise_schema(word_ids: list[int]) -> dict:
    # strict object: keys are word ids, values are an exercise (same fields as the single one).
    item = {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "prompt": {"type": "string"},
            "expected": {"type": "string"},
            "prompt_translation": {"type": "string"},
            "hint": {"type": "string"},
        },
        "required": ["prompt", "expected", "prompt_translation", "hint"],
    }
    props = {str(wid): item for wid in word_ids}
    return {
        "name": "exercises",
        "strict": True,
        "schema": {
            "type": "object",
            "additionalProperties": False,
            "properties": props,
            "required": [str(wid) for wid in word_ids],
        },
    }


class OpenAIProvider:
    def __init__(self, api_key: str, model_generate: str, model_check: str,
                 model_pregen: str | None = None):
        self._client = AsyncOpenAI(api_key=api_key)
        self._model_generate = model_generate
        self._model_check = model_check
        # Cold path (batch pre-generation): may be cheaper/slower. Defaults to generate.
        self._model_pregen = model_pregen or model_generate
        # Models that don't accept a custom temperature (e.g. gpt-5-nano) —
        # we don't send the parameter for them (learned from the first 400 error and cached).
        self._no_temp_models: set[str] = set()

    async def _create(self, *, model: str, temperature: float, **kwargs):
        """chat.completions.create with auto-fallback if the model doesn't support temperature."""
        if model not in self._no_temp_models:
            try:
                return await self._client.chat.completions.create(
                    model=model, temperature=temperature, **kwargs)
            except APIError as e:
                if "temperature" not in str(e).lower():
                    raise
                self._no_temp_models.add(model)
        return await self._client.chat.completions.create(model=model, **kwargs)

    async def _json(self, model: str, system: str, user: str, schema: dict,
                    temperature: float) -> dict:
        try:
            resp = await self._create(
                model=model,
                temperature=temperature,
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
                response_format={"type": "json_schema", "json_schema": schema},
            )
            return json.loads(resp.choices[0].message.content or "{}")
        except (APIError, json.JSONDecodeError, KeyError, IndexError) as e:
            raise LLMError(f"{schema['name']} failed: {e}") from e

    def _mask_answer(self, text: str, word: Word, expected: str) -> str:
        """Mask accidental answer leaks in model-generated helper text."""
        for value in (expected, word.term):
            value = value.strip()
            if value:
                text = re.sub(re.escape(value), "___", text, flags=re.IGNORECASE)
        return text

    def _prompt_translation(self, raw: str, word: Word, expected: str) -> str:
        """Return a prompt translation that keeps the answer hidden behind ___."""
        text = (raw or "").strip()
        if "___" in text:
            return text

        # Best-effort masking for accidental leaks in the learning language.
        text = self._mask_answer(text, word, expected)
        if "___" in text:
            return text

        # If the model omitted the blank entirely, do not show a potentially leaky translation.
        return ""

    def _hint(self, raw: str, word: Word, expected: str) -> str:
        """Keep the hint useful without revealing the target word."""
        text = (raw or word.translation).strip()
        return self._mask_answer(text, word, expected)

    def _translate_exercise(self, word: Word, direction: str, base_language: str) -> Exercise:
        """The translation exercise is built deterministically, without an LLM call."""
        lang = LANG_NAMES.get(word.language, word.language)
        native = LANG_NAMES.get(base_language, base_language)
        e = f"{word.emoji} " if word.emoji else ""
        if direction == "production":
            prompt, expected = f"Как будет на {lang}: {e}«{word.translation}»?", word.term
        elif direction == "immersion":
            prompt, expected = (
                f"Скажи иначе на {lang} — синонимом или коротким определением: {e}«{word.term}»",
                word.term,
            )
        else:  # recognition
            prompt, expected = f"Переведи на {native}: {e}«{word.term}»", word.translation
        return Exercise(word_id=word.id, exercise_type="translate",
                        prompt=prompt, expected=expected, meta={"direction": direction})

    def _fill_blank_system(self, level: str, native: str, batch: bool) -> str:
        """Shared cloze-generation rules (for single and batch generation)."""
        lead = (
            "Ты — методист. Для КАЖДОГО слова из списка составь ОДНО естественное "
            f"предложение на изучаемом языке для уровня {level} (CEFR), где целевое "
            "слово заменено пропуском «___».\n"
        ) if batch else (
            "Ты — методист и составитель упражнений по лексике. Составь ОДНО естественное "
            f"предложение на изучаемом языке для ученика уровня {level} (CEFR), где целевое "
            "слово заменено пропуском «___».\n"
        )
        return lead + (
            "Требования (к каждому предложению):\n"
            "• контекст ОДНОЗНАЧНО подсказывает нужное слово по смыслу (не наугад);\n"
            f"• лексика и грамматика простые и уместные для уровня {level}; тема жизненная и близкая;\n"
            "• ровно один пропуск «___»; ни целевое слово, ни его перевод не встречаются "
            "в предложении в другом месте (не выдавай ответ);\n"
            "• соблюдай орфографию и пунктуацию языка (для испанского — ¿ ¡ и диакритику);\n"
            "• предложение живое и осмысленное, не шаблонное.\n"
            "Поле expected — точная форма слова для пропуска (с верным согласованием "
            "по роду/числу/спряжению).\n"
            f"Поле prompt_translation — перевод предложения на язык ученика ({native}), "
            "СОХРАНИВ пропуск «___» на месте (не подставляй само слово в перевод).\n"
            "Поле hint — подсказка к пропуску (ученик открывает её, если не может вспомнить): "
            "одно краткое определение целевого слова на изучаемом языке, что оно означает, "
            f"и в скобках перевод этого определения на {native}. "
            "Определение пиши простыми словами уровня A1–A2, без однокоренных "
            "и легко путаемых слов, чтобы не раскрывать ответ напрямую. "
            "Не начинай hint с одиночного синонима или слова, которое само можно подставить "
            "в пропуск; пиши описательную фразу через значение/ситуацию. "
            "Никогда не упоминай целевое слово, его форму, однокоренные формы или "
            "пары сравнения с ним в hint. "
            "Не добавляй отдельный пример употребления в hint: само задание уже является примером."
        )

    def _build_fill_blank(self, word: Word, direction: str, data: dict) -> Exercise | None:
        """Build an Exercise from the model's answer (with leak masking). None if no ___."""
        prompt = data.get("prompt") or ""
        expected = data.get("expected") or word.term
        if "___" not in prompt:
            return None
        return Exercise(
            word_id=word.id, exercise_type="fill_blank", prompt=prompt, expected=expected,
            meta={
                "direction": direction,
                "translation": self._prompt_translation(
                    data.get("prompt_translation") or "", word, expected),
                "hint": self._hint(data.get("hint") or "", word, expected),
            },
        )

    async def _sentence_exercise(
        self, word: Word, base_language: str, level: str
    ) -> Exercise:
        """"Phrase translation": native sentence with the target word + reference + hints."""
        lang = LANG_NAMES.get(word.language, word.language)
        native = LANG_NAMES.get(base_language, base_language)
        system = (
            "Ты — методист. Составь ОДНО естественное, жизненное предложение на "
            f"РОДНОМ языке ученика ({native}) для уровня {level} (CEFR), которое ученик "
            f"затем переведёт на изучаемый язык ({lang}).\n"
            "Предложение должно по смыслу ОДНОЗНАЧНО подводить к целевому слову "
            "(чтобы ученик сам понял, какое слово нужно), но задание НЕ будет называть "
            "целевое слово ученику — вся подсказка идёт только через смысл фразы.\n"
            "Верни:\n"
            f"• native_sentence — предложение на {native} (короткое, уровня {level}), "
            "естественно выражающее значение целевого слова;\n"
            f"• reference — эталонный перевод на {lang}, ОБЯЗАТЕЛЬНО содержащий целевое "
            "слово в правильной форме; орфография/пунктуация языка (для испанского ¿¡ и диакритика);\n"
            "• hints — 0–3 слова из эталона, которые ученику этого уровня могут быть "
            f"незнакомы: word на {lang} и его перевод на {native}. НИКОГДА не включай в "
            "hints целевое слово, его формы или перевод. Служебные и очевидные слова тоже не включай."
        )
        user = (
            f"Целевое слово ({lang}): '{word.term}' (перевод: '{word.translation}').\n"
            f"Уровень: {level}. Составь задание."
        )
        data = await self._json(self._model_generate, system, user, _SENTENCE_SCHEMA, 0.8)
        native_sentence = (data.get("native_sentence") or "").strip()
        reference = (data.get("reference") or "").strip()
        if not native_sentence or not reference:
            raise LLMError("empty sentence/reference for phrase translation")
        hints = [{"word": h.get("word", ""), "translation": h.get("translation", "")}
                 for h in (data.get("hints") or []) if h.get("word")]
        return Exercise(
            word_id=word.id, exercise_type="sentence", prompt=native_sentence,
            expected=reference,
            meta={"direction": "production", "target": word.term,
                  "reference": reference, "hints": hints},
        )

    async def check_translation(
        self, word: Word, exercise: Exercise, user_answer: str, base_language: str,
    ) -> CheckResult:
        """Check a phrase translation: semantic equivalence to the reference + target word."""
        native = LANG_NAMES.get(base_language, base_language)
        system = (
            "Ты — доброжелательный преподаватель. Ученик переводит фразу с родного языка "
            "на изучаемый. Реши ТОЛЬКО, приемлем ли перевод (да/нет).\n"
            "Засчитывай верным, если смысл передан эквивалентно эталону И использовано "
            "целевое слово (или его корректная форма/уместный синоним). Будь снисходителен "
            "к стилю, порядку слов, синонимам, мелким опечаткам, артиклям и диакритике — "
            "оценивай смысл, а не побуквенное совпадение с эталоном.\n"
            "Считай неверным: искажён смысл; целевое слово не использовано; пустой/"
            "бессмысленный ответ; перевод не на изучаемый язык.\n"
            f"feedback — на языке ученика ({native}):\n"
            "• если ВЕРНО — короткое одобрение (1 фраза); при желании отметь удачный оборот;\n"
            "• если НЕВЕРНО — дай пояснительный разбор (2–4 фразы): назови КОНКРЕТНУЮ "
            "ошибку (какое слово/форма/время/род/предлог/порядок слов не так), КОРОТКО "
            "объясни ПОЧЕМУ (правило простыми словами), и приведи корректный вариант "
            "(эталон). Тон поддерживающий, по делу, без воды и без общих фраз вроде "
            "«попробуй ещё». Если ошибок несколько — разбери 1–2 самые важные."
        )
        user = (
            f"Целевое слово: '{word.term}' (перевод: '{word.translation}').\n"
            f"Исходная фраза (родной): {exercise.prompt}\n"
            f"Эталонный перевод: {exercise.meta.get('reference', exercise.expected)}\n"
            f"Перевод ученика: '{user_answer}'.\nПриемлем ли перевод?"
        )
        data = await self._json(self._model_check, system, user, _CHECK_SCHEMA, 0.0)
        is_correct = bool(data["is_correct"])
        return CheckResult(is_correct=is_correct,
                           grade=("good" if is_correct else "again"),
                           feedback=str(data.get("feedback", "")))

    async def generate_exercise(
        self, word: Word, direction: str, base_language: str,
        exercise_type: str = "fill_blank", level: str = "A2",
    ) -> Exercise:
        if exercise_type == "translate":
            return self._translate_exercise(word, direction, base_language)
        if exercise_type == "sentence":
            return await self._sentence_exercise(word, base_language, level)
        lang = LANG_NAMES.get(word.language, word.language)
        native = LANG_NAMES.get(base_language, base_language)
        system = self._fill_blank_system(level, native, batch=False)
        user = (
            f"Изучаемый язык: {lang}. Родной язык ученика: {native}.\n"
            f"Направление: {_DIRECTION_HINT.get(direction, direction)}.\n"
            f"Целевое слово: '{word.term}' (перевод: '{word.translation}')."
        )
        if word.example:
            user += (
                f"\nПример употребления от ученика (можешь опереться на эту "
                f"коллокацию/ситуацию, но НЕ копируй дословно): '{word.example}'."
            )
        user += (
            "\nВерни предложение с пропуском ___, ожидаемое слово, перевод предложения и подсказку."
        )
        data = await self._json(self._model_generate, system, user, _EXERCISE_SCHEMA, 0.8)
        exercise = self._build_fill_blank(word, direction, data)
        if exercise is None:
            raise LLMError("the generated sentence has no ___ blank")
        return exercise

    async def generate_exercises_batch(
        self, words: list[Word], direction: str, base_language: str, level: str = "A2",
    ) -> dict[int, Exercise]:
        """Batch cloze generation: one LLM call per batch of words (amortises the
        system prompt). Words must be of the SAME learning language. Returns
        {word_id: Exercise}; words without a valid blank are silently skipped.
        """
        if not words:
            return {}
        lang = LANG_NAMES.get(words[0].language, words[0].language)
        native = LANG_NAMES.get(base_language, base_language)
        system = self._fill_blank_system(level, native, batch=True)
        lines = []
        for w in words:
            line = f"{w.id}: '{w.term}' (перевод: '{w.translation}')"
            if w.example:
                line += f" [пример: {w.example}]"
            lines.append(line)
        user = (
            f"Изучаемый язык: {lang}. Родной язык ученика: {native}.\n"
            f"Направление: {_DIRECTION_HINT.get(direction, direction)}.\n"
            "Слова (id: слово — перевод):\n" + "\n".join(lines) +
            "\nДля КАЖДОГО id верни объект с полями prompt/expected/prompt_translation/hint."
        )
        schema = _batch_exercise_schema([w.id for w in words])
        # Cold path — can use a cheaper/slower model (doesn't affect the session).
        data = await self._json(self._model_pregen, system, user, schema, 0.8)
        result: dict[int, Exercise] = {}
        for w in words:
            ex = self._build_fill_blank(w, direction, data.get(str(w.id)) or {})
            if ex is not None:
                result[w.id] = ex
        return result

    async def check_answer(
        self, word: Word, exercise: Exercise, user_answer: str,
        direction: str, base_language: str,
    ) -> CheckResult:
        native = LANG_NAMES.get(base_language, base_language)
        system = (
            "Ты — доброжелательный, но аккуратный преподаватель. Реши ТОЛЬКО, верен ли "
            "ответ ученика в упражнении на лексику (да/нет).\n"
            "Засчитывай верным: синонимы и равнозначные формулировки; мелкие опечатки; "
            "пропущенную диакритику и регистр; наличие/отсутствие артикля, если смысл ясен; "
            "допустимые словоформы.\n"
            "ВАЖНО, будь как живой преподаватель, а не буквоед: если ожидаемый ответ "
            "содержит несколько вариантов (через '/', ',', ';', 'или', скобки, разные "
            "род/число, муж./жен. формы, синонимы) — засчитывай, когда ученик привёл "
            "ЛЮБОЙ ОДИН корректный вариант. НЕ требуй перечислять все формы: для "
            "'официант/официантка' ответ 'официант' — ВЕРНО; для 'el/la camarero' "
            "достаточно 'camarero'. Не придирайся из-за неполноты перечня.\n"
            "Считай неверным: другое значение, не то слово, пустой/бессмысленный ответ.\n"
            "Если направление — «погружение» (immersion) и задание просит синоним или "
            "объяснение: засчитывай ЛЮБОЙ корректный ответ на изучаемом языке, верно "
            "передающий смысл слова; не требуй совпадения с ожидаемым словом.\n"
            f"feedback — 1–2 фразы на языке ученика ({native}): если ответ неверный — "
            "ОБЯЗАТЕЛЬНО назови правильный ответ; если верный — короткое одобрение или "
            "уточнение. Тон поддерживающий, без воды. Оценку сложности не давай."
        )
        user = (
            f"Направление проверки: {direction}.\n"
            f"Целевое слово: '{word.term}' (перевод: '{word.translation}').\n"
            f"Упражнение: {exercise.prompt}\n"
            f"Ожидаемый ответ: '{exercise.expected}'.\n"
            f"Ответ ученика: '{user_answer}'.\nВерен ли ответ?"
        )
        data = await self._json(self._model_check, system, user, _CHECK_SCHEMA, 0.0)
        is_correct = bool(data["is_correct"])
        return CheckResult(
            is_correct=is_correct,
            grade=("good" if is_correct else "again"),  # fallback; handlers computes the final one (M4)
            feedback=str(data.get("feedback", "")),
        )

    async def verify_cloze(
        self, exercise: Exercise, learning_language: str, base_language: str,
    ) -> bool:
        """M5: does the cloze context unambiguously imply the target word?

        We ask the model to fill the blank WITHOUT showing the target word. If it
        confidently gives the same word, the context is unambiguous. Otherwise
        (ambiguous, or a cognate "leaks" nearby) the sentence should be regenerated.
        """
        if "___" not in (exercise.prompt or ""):
            return False
        lang = LANG_NAMES.get(learning_language, learning_language)
        system = (
            f"Дано предложение на языке ({lang}) с пропуском «___». Назови РОВНО ОДНО "
            "слово в правильной форме, которое однозначно подходит в пропуск по смыслу "
            "контекста. Верни только это слово, без пояснений."
        )
        user = f"Предложение: {exercise.prompt}"
        try:
            data = await self._json(self._model_check, system, user, _CLOZE_CHECK_SCHEMA, 0.0)
        except LLMError:
            return True  # a check failure must not block pre-generation
        return _normalize(str(data.get("word", ""))) == _normalize(exercise.expected)

    async def generate_reading(
        self, words: list[Word], learning_language: str, base_language: str,
        level: str = "A2",
    ) -> Reading:
        lang = LANG_NAMES.get(learning_language, learning_language)
        native = LANG_NAMES.get(base_language, base_language)
        terms = ", ".join(f"«{w.term}»" for w in words)
        system = (
            f"Ты — методист. Напиши СВЯЗНЫЙ, естественный и осмысленный текст на "
            f"языке ({lang}) для уровня {level} (CEFR), 120–150 слов, в котором "
            "ЕСТЕСТВЕННО и по смыслу встречаются все заданные слова (можно склонять/"
            "спрягать). Это должна быть цельная история или заметка, а не список "
            "предложений; лексика и грамматика — под уровень. Соблюдай орфографию и "
            f"пунктуацию языка (для испанского — ¿ ¡ и диакритику).\n"
            f"Затем составь 2–3 коротких вопроса на понимание (на {lang}) с краткими "
            f"эталонными ответами (тоже на {lang}). Не нумеруй вопросы внутри текста."
        )
        user = (
            f"Родной язык ученика: {native}.\nСлова, которые должны встретиться: {terms}."
        )
        data = await self._json(self._model_generate, system, user, _READING_SCHEMA, 0.8)
        questions = [
            (str(q.get("q", "")).strip(), str(q.get("a", "")).strip())
            for q in (data.get("questions") or [])
            if q.get("q")
        ]
        return Reading(text=str(data.get("text", "")).strip(), questions=questions)

    async def classify_intent(
        self, word: Word, exercise: Exercise, text: str, base_language: str
    ) -> str:
        """Ambiguous input in a session: an answer to the exercise or a question to the bot."""
        system = (
            "Ученику дано языковое упражнение. Определи, что он прислал: "
            "'answer' — это попытка ответить на задание (слово/форма/перевод), даже "
            "неуверенная или с ошибкой; 'question' — это вопрос, просьба объяснить, "
            "подсказать или уточнить (грамматика, значение, «как будет…», «почему…»). "
            "Если сомневаешься между коротким словом-ответом и вопросом — выбирай 'answer'."
        )
        user = (
            f"Задание: {exercise.prompt}\n"
            f"Ожидаемый ответ: '{exercise.expected}'.\n"
            f"Сообщение ученика: '{text}'."
        )
        data = await self._json(self._model_check, system, user, _INTENT_SCHEMA, 0.0)
        return str(data.get("intent", "answer"))

    async def answer_question(
        self, question: str, learning_language: str, base_language: str,
        context: Exercise | None = None, level: str = "A2",
    ) -> str:
        """A language tutor's answer. Strictly within the scope of language learning."""
        lang = LANG_NAMES.get(learning_language, learning_language)
        system = (
            f"Ты — дружелюбный и точный репетитор по языку ({lang}) для ученика уровня "
            f"{level} (CEFR). Отвечай на любые вопросы про изучение языка: грамматика, "
            "лексика, перевод, произношение, правописание, употребление, стиль, "
            "варианты формулировок, ошибки, примеры и различия между похожими словами. "
            f"Вопрос может быть не связан с текущим упражнением — это нормально. Если "
            "вопрос относится к языку, помоги по сути; не отказывай только потому, что "
            "тема не совпадает с текущей карточкой. Если вопрос не про язык — вежливо "
            "откажись и предложи вернуться к занятию, ничего больше не объясняя. "
            "Объясняй простыми словами, коротко и по делу (1–4 предложения); "
            f"приводи короткий пример на {lang} с переводом, где уместно — мнемонику, "
            "сравнение с родным языком или естественный вариант фразы. Отвечай на том же "
            "языке, на котором задан вопрос."
        )
        prefix = ""
        if context is not None:
            prefix = (
                f"Контекст: ученик сейчас выполняет упражнение «{context.prompt}» "
                f"(ожидаемый ответ: «{context.expected}»). Контекст нужен только если "
                "вопрос явно о текущем упражнении; не ограничивай ответ этим контекстом, "
                "если ученик спрашивает о другой языковой теме. "
            )
        try:
            resp = await self._create(
                model=self._model_check,
                temperature=0.4,
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": f"{prefix}Вопрос: {question}"},
                ],
            )
            return (resp.choices[0].message.content or "").strip()
        except (APIError, IndexError) as e:
            raise LLMError(f"answer_question failed: {e}") from e

    async def assign_groups(
        self, words: list[Word], base_language: str,
        existing_groups: list[str] | None = None,
    ) -> dict[int, tuple[str, str]]:
        if not words:
            return {}
        native = LANG_NAMES.get(base_language, base_language)
        listing = "\n".join(f"{w.id}: {w.term} — {w.translation}" for w in words)
        reuse = ""
        if existing_groups:
            names = ", ".join(f"«{g}»" for g in existing_groups)
            reuse = (
                f"\n• у ученика УЖЕ ЕСТЬ группы: {names}. Сначала пытайся отнести слово "
                "к одной из них — если подходит по смыслу, используй её название ТОЧНО "
                "как написано (буква в букву). Новую тему заводи, только если ни одна "
                "существующая не подходит."
            )
        system = (
            "Ты раскладываешь слова по осмысленным тематическим группам для словаря-тренажёра.\n"
            f"• имена групп — короткие ёмкие существительные на языке ({native}) с заглавной буквы "
            "(напр. «Цвета», «Еда и напитки», «Семья», «Глаголы движения»);\n"
            "• группируй по смыслу и держи близкие понятия вместе: оттенки — в «Цвета», "
            "родство и брак — в «Семья»; не дроби на слишком мелкие темы;\n"
            "• групп немного и они связные; избегай свалки «Разное», если есть осмысленная тема;\n"
            "• для каждого слова также подбери ОДИН подходящий эмодзи-образ (поле emoji); "
            "если очевидного эмодзи нет (абстрактное слово) — верни пустую строку;\n"
            f"• каждому слову назначь ровно одну группу.{reuse}"
        )
        user = f"Слова (id: слово — перевод):\n{listing}"
        schema = _groups_schema([w.id for w in words])
        data = await self._json(self._model_check, system, user, schema, 0.3)
        return {int(k): (str(v["group"]), str(v.get("emoji", ""))) for k, v in data.items()}

    async def generate_compliment(self, context: str, base_language: str) -> str:
        native = LANG_NAMES.get(base_language, base_language)
        try:
            resp = await self._create(
                model=self._model_check,
                temperature=1.0,
                messages=[
                    {"role": "system", "content": (
                        f"Придумай один короткий, тёплый и НЕОЖИДАННЫЙ, оригинальный комплимент "
                        f"на языке: {native}. Без шаблонов вроде «молодец». 1-2 предложения, "
                        "с лёгким юмором или образностью. Только сам комплимент, без кавычек."
                    )},
                    {"role": "user", "content": context},
                ],
            )
            return (resp.choices[0].message.content or "").strip()
        except (APIError, IndexError) as e:
            raise LLMError(f"compliment failed: {e}") from e
