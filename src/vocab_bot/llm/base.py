"""Интерфейс LLM-провайдера (см. §5.1 спеки).

Вся работа с моделью — за этим интерфейсом, чтобы менять провайдера/модель через
конфиг, мокать в тестах и аккуратно уходить в fallback (§9.1) при сбоях.
"""

from __future__ import annotations

from typing import Protocol

from ..models import CheckResult, Exercise, Word


class LLMError(RuntimeError):
    """Любой сбой обращения к LLM — генерация/проверка недоступны."""


class LLMProvider(Protocol):
    async def generate_exercise(
        self, word: Word, direction: str, base_language: str,
        exercise_type: str = "fill_blank",
    ) -> Exercise:
        """Сгенерировать упражнение по слову с учётом направления и родного языка."""
        ...

    async def check_answer(
        self, word: Word, exercise: Exercise, user_answer: str,
        direction: str, base_language: str,
    ) -> CheckResult:
        """Проверить свободный ответ, вернуть оценку FSRS + разбор."""
        ...

    async def assign_groups(
        self, words: list[Word], base_language: str
    ) -> dict[int, str]:
        """Автоматически распределить слова по тематическим группам (word_id → тема)."""
        ...

    async def generate_compliment(self, context: str, base_language: str) -> str:
        """Короткий оригинальный комплимент/похвала (для онбординга и завершений)."""
        ...
