"""Реализация LLMProvider поверх OpenAI API (structured outputs)."""

from __future__ import annotations

import json

from openai import APIError, AsyncOpenAI

from ..models import LANG_NAMES, CheckResult, Exercise, Word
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
        },
        "required": ["prompt", "expected"],
    },
}

_CHECK_SCHEMA = {
    "name": "answer_check",
    "strict": True,
    "schema": {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "is_correct": {"type": "boolean"},
            "grade": {"type": "string", "enum": ["again", "hard", "good", "easy"]},
            "feedback": {"type": "string"},
        },
        "required": ["is_correct", "grade", "feedback"],
    },
}


def _groups_schema(word_ids: list[int]) -> dict:
    # strict object: ключи — id слов в виде строк, значения — тема.
    props = {str(wid): {"type": "string"} for wid in word_ids}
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


class OpenAIProvider:
    def __init__(self, api_key: str, model_generate: str, model_check: str):
        self._client = AsyncOpenAI(api_key=api_key)
        self._model_generate = model_generate
        self._model_check = model_check

    async def _json(self, model: str, system: str, user: str, schema: dict,
                    temperature: float) -> dict:
        try:
            resp = await self._client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
                response_format={"type": "json_schema", "json_schema": schema},
                temperature=temperature,
            )
            return json.loads(resp.choices[0].message.content or "{}")
        except (APIError, json.JSONDecodeError, KeyError, IndexError) as e:
            raise LLMError(f"{schema['name']} failed: {e}") from e

    def _translate_exercise(self, word: Word, direction: str, base_language: str) -> Exercise:
        """Упражнение-перевод строится детерминированно, без вызова LLM."""
        lang = LANG_NAMES.get(word.language, word.language)
        native = LANG_NAMES.get(base_language, base_language)
        if direction == "production":
            prompt, expected = f"Как будет на {lang}: «{word.translation}»?", word.term
        elif direction == "immersion":
            prompt, expected = (
                f"Объясни своими словами или подбери синоним на {lang}: «{word.term}»",
                word.term,
            )
        else:  # recognition
            prompt, expected = f"Переведи на {native}: «{word.term}»", word.translation
        return Exercise(word_id=word.id, exercise_type="translate",
                        prompt=prompt, expected=expected, meta={"direction": direction})

    async def generate_exercise(
        self, word: Word, direction: str, base_language: str,
        exercise_type: str = "fill_blank",
    ) -> Exercise:
        if exercise_type == "translate":
            return self._translate_exercise(word, direction, base_language)
        lang = LANG_NAMES.get(word.language, word.language)
        native = LANG_NAMES.get(base_language, base_language)
        system = (
            "Ты — генератор упражнений для изучения слов. Составь короткое естественное "
            "предложение на изучаемом языке, где целевое слово заменено на пропуск '___'. "
            "Предложение должно быть новым и однозначно подсказывать нужное слово по контексту. "
            "Поле expected — слово/форма, которое должно стоять на месте пропуска."
        )
        user = (
            f"Изучаемый язык: {lang}. Родной язык ученика: {native}.\n"
            f"Направление: {_DIRECTION_HINT.get(direction, direction)}.\n"
            f"Целевое слово: '{word.term}' (перевод: '{word.translation}').\n"
            "Верни одно предложение с пропуском ___ и ожидаемое слово."
        )
        data = await self._json(self._model_generate, system, user, _EXERCISE_SCHEMA, 0.8)
        prompt = data.get("prompt") or ""
        expected = data.get("expected") or word.term
        if "___" not in prompt:
            raise LLMError("в сгенерированном предложении нет пропуска ___")
        return Exercise(word_id=word.id, exercise_type=exercise_type,
                        prompt=prompt, expected=expected, meta={"direction": direction})

    async def check_answer(
        self, word: Word, exercise: Exercise, user_answer: str,
        direction: str, base_language: str,
    ) -> CheckResult:
        native = LANG_NAMES.get(base_language, base_language)
        system = (
            "Ты проверяешь ответ ученика в упражнении на лексику. Засчитывай синонимы, "
            "прощай опечатки, учитывай словоформы (род, число, спряжение). Оцени по шкале FSRS: "
            "again — не вспомнил/грубо неверно; hard — верно, но с трудом/опечаткой; "
            "good — верно; easy — верно и явно легко. "
            f"feedback — короткий разбор на языке ученика ({native}), 1-2 фразы."
        )
        user = (
            f"Целевое слово: '{word.term}' (перевод: '{word.translation}').\n"
            f"Упражнение: {exercise.prompt}\n"
            f"Ожидаемый ответ: '{exercise.expected}'.\n"
            f"Ответ ученика: '{user_answer}'.\nОцени ответ."
        )
        data = await self._json(self._model_check, system, user, _CHECK_SCHEMA, 0.0)
        return CheckResult(
            is_correct=bool(data["is_correct"]),
            grade=str(data["grade"]),
            feedback=str(data.get("feedback", "")),
        )

    async def assign_groups(
        self, words: list[Word], base_language: str
    ) -> dict[int, str]:
        if not words:
            return {}
        native = LANG_NAMES.get(base_language, base_language)
        listing = "\n".join(f"{w.id}: {w.term} — {w.translation}" for w in words)
        system = (
            "Ты раскладываешь слова по осмысленным тематическим группам "
            f"(короткие названия тем на языке: {native}, например «Цвета», «Еда», «Глаголы движения»). "
            "Для каждого слова верни его группу. Старайся, чтобы групп было немного и они были связными."
        )
        user = f"Слова (id: слово — перевод):\n{listing}"
        schema = _groups_schema([w.id for w in words])
        data = await self._json(self._model_check, system, user, schema, 0.3)
        return {int(k): str(v) for k, v in data.items()}

    async def generate_compliment(self, context: str, base_language: str) -> str:
        native = LANG_NAMES.get(base_language, base_language)
        try:
            resp = await self._client.chat.completions.create(
                model=self._model_check,
                messages=[
                    {"role": "system", "content": (
                        f"Придумай один короткий, тёплый и НЕОЖИДАННЫЙ, оригинальный комплимент "
                        f"на языке: {native}. Без шаблонов вроде «молодец». 1-2 предложения, "
                        "с лёгким юмором или образностью. Только сам комплимент, без кавычек."
                    )},
                    {"role": "user", "content": context},
                ],
                temperature=1.0,
            )
            return (resp.choices[0].message.content or "").strip()
        except (APIError, IndexError) as e:
            raise LLMError(f"compliment failed: {e}") from e
