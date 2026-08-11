"""Доменные модели (dataclasses)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Optional

# Языки -----------------------------------------------------------------------
# Реестр языков (data-driven): любой можно учить И выбрать как базовый (родной).
# Добавить язык = одна запись здесь.
LANGUAGES_META: dict[str, dict[str, str]] = {
    "ru": {"name": "русский", "flag": "🇷🇺", "native": "Русский"},
    "en": {"name": "английский", "flag": "🇬🇧", "native": "English"},
    "es": {"name": "испанский", "flag": "🇪🇸", "native": "Español"},
    "fr": {"name": "французский", "flag": "🇫🇷", "native": "Français"},
    "de": {"name": "немецкий", "flag": "🇩🇪", "native": "Deutsch"},
    "zh": {"name": "китайский", "flag": "🇨🇳", "native": "中文"},
}
LANGUAGES = tuple(LANGUAGES_META)  # поддерживаемые коды (и для изучения, и как базовый)
LANG_NAMES = {code: m["name"] for code, m in LANGUAGES_META.items()}


def lang_flag(code: str) -> str:
    return LANGUAGES_META.get(code, {}).get("flag", "🌐")


def lang_name(code: str) -> str:
    return LANGUAGES_META.get(code, {}).get("name", code)


def lang_native(code: str) -> str:
    return LANGUAGES_META.get(code, {}).get("native", code)

# Направление проверки. /mode теперь задаёт ПОТОЛОК прогрессии (до какого навыка
# доводить слово), а не фиксированный режим — см. лестницу навыков ниже (M3).
#   recognition — только узнавание (ин.→родной)
#   production  — доводить до воспроизводства (родной→ин.)
#   immersion   — полная лестница, вплоть до погружения (моно)
DIRECTIONS = ("recognition", "production", "immersion")
DIRECTION_LABELS = {
    "recognition": "только узнавание",
    "production": "до воспроизводства",
    "immersion": "полная лестница (до погружения)",
}
DIRECTION_SHORT = {
    "recognition": "узнавание",
    "production": "воспроизводство",
    "immersion": "погружение",
}
DEFAULT_DIRECTION = "immersion"

# --- Лестница навыков (M3) ----------------------------------------------------
# Слово прогрессирует по «навыкам»; у каждого — своя FSRS-карточка и своя
# stability. Тип упражнения определяется навыком карточки, а не номером попытки.
# «sentence» (перевод фразы) — верхний навык-output; опциональный, включается
# только через /techniques (по умолчанию потолок /mode до него не достаёт).
SKILLS = ("recognition", "production", "context", "immersion", "sentence")
SKILL_RANK = {s: i for i, s in enumerate(SKILLS)}
# навык → (тип упражнения, направление генерации/проверки)
SKILL_EXERCISE = {
    "recognition": ("translate", "recognition"),   # перевод ин.→родной
    "production":  ("translate", "production"),     # перевод родной→ин.
    "context":     ("fill_blank", "production"),    # cloze, подсказки на родном
    "immersion":   ("fill_blank", "immersion"),     # cloze монолингвально
    "sentence":    ("sentence", "production"),      # перевод целой фразы родной→ин.
}
SKILL_SHORT = {
    "recognition": "узнавание", "production": "воспроизв.",
    "context": "контекст", "immersion": "погружение", "sentence": "перевод фразы",
}
# stability (в днях), при достижении которой открывается СЛЕДУЮЩИЙ навык
SKILL_GRADUATE_AT = {"recognition": 2.0, "production": 10.0, "context": 21.0,
                     "immersion": 30.0}
SKILL_NEXT = {"recognition": "production", "production": "context",
              "context": "immersion", "immersion": "sentence"}
SEED_FACTOR = 0.3  # посев stability нового навыка = prev_stability * SEED_FACTOR

# /mode-потолок (одно из DIRECTIONS) → максимальный ранг навыка, до которого растим.
CEILING_RANK = {"recognition": 0, "production": 1, "immersion": SKILL_RANK["immersion"]}
DEFAULT_CEILING = "immersion"

# Уровень владения (CEFR) — влияет на сложность генерируемых упражнений и объяснений.
LEVELS = ("A1", "A2", "B1", "B2", "C1", "C2")
DEFAULT_LEVEL = "A2"
LEVEL_LABELS = {
    "A1": "A1 · начальный",
    "A2": "A2 · элементарный",
    "B1": "B1 · средний",
    "B2": "B2 · выше среднего",
    "C1": "C1 · продвинутый",
    "C2": "C2 · свободный",
}

def answer_variants(expected: str | None) -> set[str]:
    """Разбить ожидаемый ответ на равнозначные варианты (нижний регистр).

    Поддерживает несколько форм в одной строке: 'официант/официантка',
    'el/la camarero', 'gato, gata', 'sí; vale'. Любой ОДИН вариант — верный.
    """
    import re

    if not expected:
        return set()
    parts = re.split(r"[\/;,|]| или | or | o ", expected.lower())
    return {p.strip() for p in parts if p.strip()}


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
    emoji: Optional[str] = None  # визуальный образ слова (может отсутствовать)


@dataclass
class Settings:
    user_id: int
    base_language: str = "ru"        # родной язык (перевод/фидбэк LLM)
    default_language: str = "es"     # активный изучаемый профиль
    daily_session_limit: int = 25
    reminder_time: str = "09:00"
    timezone: str = "Europe/Madrid"
    # Тайм-аут молчания до авто-показа ответа (сек): 0 = адаптивный, -1 = выключен, >0 = фикс.
    answer_timeout: int = 0
    last_review: str = ""            # локальная дата (ISO) последнего завершённого /review
    authenticated: bool = False
    onboarded: bool = False
    # Пер-язык настройки (из таблицы language_prefs): язык → {"direction", "level"}.
    lang_prefs: dict[str, dict[str, str]] = field(default_factory=dict)
    # Выбор техник для лестницы (подмножество SKILLS). Пусто = по потолку /mode.
    techniques: tuple[str, ...] = ()

    def direction_for(self, language: str) -> str:
        return self.lang_prefs.get(language, {}).get("direction", DEFAULT_CEILING)

    def level_for(self, language: str) -> str:
        return self.lang_prefs.get(language, {}).get("level", DEFAULT_LEVEL)

    def skills_for(self, language: str) -> tuple[str, ...]:
        """Лестница навыков для нового слова/тренировки.

        Если ученик выбрал техники (`/techniques`) — берём их (в каноническом
        порядке); иначе — префикс лестницы до потолка направления (`/mode`).
        """
        if self.techniques:
            return tuple(s for s in SKILLS if s in self.techniques)
        ceiling = CEILING_RANK.get(self.direction_for(language), SKILL_RANK["immersion"])
        return tuple(s for s in SKILLS if SKILL_RANK[s] <= ceiling)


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
    new: int        # reps == 0 (ещё не повторяли)
    learning: int   # reps > 0 и interval_days <= 21 (в работе)
    mastered: int   # interval_days > 21 (закреплено)
    due_today: int


@dataclass
class TodayActivity:
    """Что сделано сегодня (по локальному дню пользователя)."""

    reviewed: int   # повторений в плане
    correct: int    # из них верно (grade good/easy)
    practiced: int  # упражнений в тренировке групп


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


@dataclass
class Reading:
    """R1: связный текст на пачку слов + вопросы на понимание (рециклинг)."""

    text: str
    questions: list[tuple[str, str]]  # (вопрос, эталонный ответ)
