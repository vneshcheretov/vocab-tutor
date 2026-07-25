"""Доменные модели (dataclasses)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Optional

# Языки -----------------------------------------------------------------------

LANGUAGES = ("es", "en")
LANG_NAMES = {"es": "испанский", "en": "английский", "ru": "русский"}

# Направление проверки (обобщение прежних режимов, не завязано на родной язык).
#   recognition — показываем иностранное слово, ответ на родном (узнавание)
#   production  — показываем родное слово, ответ на иностранном (воспроизводство)
#   immersion   — всё на изучаемом языке (погружение)
DIRECTIONS = ("recognition", "production", "immersion")
DIRECTION_LABELS = {
    "recognition": "узнавание (ин.→родной)",
    "production": "воспроизводство (родной→ин.)",
    "immersion": "погружение (моно)",
}
DEFAULT_DIRECTION = "recognition"

# Оценки FSRS
GRADES = ("again", "hard", "good", "easy")

# Типы упражнений (для разнообразия в сессии).
EXERCISE_TYPES = ("fill_blank", "translate")


@dataclass
class Word:
    id: int
    user_id: int
    language: str
    term: str
    translation: str
    example: Optional[str]
    tags: Optional[str]
    group_name: Optional[str]
    created_at: datetime
    due_at: datetime
    interval_days: float
    stability: float
    difficulty: float
    reps: int
    lapses: int
    fsrs_card: dict[str, Any]


@dataclass
class Settings:
    user_id: int
    base_language: str = "ru"        # родной язык (перевод/интерфейс)
    default_language: str = "es"     # какой язык учим по умолчанию (для /add без префикса)
    es_direction: str = "recognition"
    en_direction: str = "recognition"
    daily_session_limit: int = 25
    reminder_time: str = "09:00"
    timezone: str = "Europe/Madrid"
    authenticated: bool = False
    onboarded: bool = False

    def direction_for(self, language: str) -> str:
        return self.es_direction if language == "es" else self.en_direction


@dataclass
class Exercise:
    word_id: int
    exercise_type: str  # "fill_blank" в MVP
    prompt: str         # текст с пропуском ___
    expected: str       # что считается верным ответом
    meta: dict[str, Any] = field(default_factory=dict)


@dataclass
class CheckResult:
    is_correct: bool
    grade: str  # один из GRADES
    feedback: str


@dataclass
class Stats:
    language: str
    total: int
    learned: int  # interval_days > 21
    due_today: int


@dataclass
class GroupStat:
    group: str
    count: int
    learned: int  # слов с interval_days > 21

    @property
    def percent(self) -> int:
        return round(100 * self.learned / self.count) if self.count else 0


@dataclass
class ForecastBucket:
    label: str  # "сегодня", "завтра", "3 дня", "неделя", "позже"
    count: int


@dataclass
class ParsedWord:
    """Строка из импортируемого файла/пачки."""

    term: str
    translation: str
    group: Optional[str] = None
