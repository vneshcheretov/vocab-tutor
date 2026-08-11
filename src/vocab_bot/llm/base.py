"""Интерфейс LLM-провайдера (см. §5.1 спеки).

Вся работа с моделью — за этим интерфейсом, чтобы менять провайдера/модель через
конфиг, мокать в тестах и аккуратно уходить в fallback (§9.1) при сбоях.
"""

from __future__ import annotations

from typing import Protocol

from ..models import CheckResult, Exercise, Reading, Word


class LLMError(RuntimeError):
    """Любой сбой обращения к LLM — генерация/проверка недоступны."""


class LLMProvider(Protocol):
    async def generate_exercise(
        self, word: Word, direction: str, base_language: str,
        exercise_type: str = "fill_blank", level: str = "A2",
    ) -> Exercise:
        """Сгенерировать упражнение по слову с учётом направления и родного языка."""
        ...

    async def generate_exercises_batch(
        self, words: list[Word], direction: str, base_language: str, level: str = "A2",
    ) -> dict[int, Exercise]:
        """Батч-генерация cloze за одно обращение (слова одного языка). {word_id: Exercise}."""
        ...

    async def check_answer(
        self, word: Word, exercise: Exercise, user_answer: str,
        direction: str, base_language: str,
    ) -> CheckResult:
        """Проверить свободный ответ: верно/неверно (бинарно) + разбор (M4)."""
        ...

    async def check_translation(
        self, word: Word, exercise: Exercise, user_answer: str, base_language: str,
    ) -> CheckResult:
        """Проверить перевод целой фразы: смысловая эквивалентность + целевое слово."""
        ...

    async def verify_cloze(
        self, exercise: Exercise, learning_language: str, base_language: str,
    ) -> bool:
        """Проверить, что контекст cloze однозначно подсказывает целевое слово (M5)."""
        ...

    async def generate_reading(
        self, words: list[Word], learning_language: str, base_language: str,
        level: str = "A2",
    ) -> Reading:
        """Связный текст, где естественно встречаются слова, + вопросы (R1)."""
        ...

    async def assign_groups(
        self, words: list[Word], base_language: str,
        existing_groups: list[str] | None = None,
    ) -> dict[int, tuple[str, str]]:
        """Распределить слова по темам (word_id → (тема, эмодзи)), переиспользуя группы."""
        ...

    async def generate_compliment(self, context: str, base_language: str) -> str:
        """Короткий оригинальный комплимент/похвала (для онбординга и завершений)."""
        ...

    async def classify_intent(
        self, word: Word, exercise: Exercise, text: str, base_language: str
    ) -> str:
        """Разрешить спорный ввод в сессии: 'answer' (попытка ответа) или 'question'."""
        ...

    async def answer_question(
        self, question: str, learning_language: str, base_language: str,
        context: Exercise | None = None, level: str = "A2",
    ) -> str:
        """Ответ репетитора на вопрос ученика (строго в рамках изучения языка)."""
        ...
