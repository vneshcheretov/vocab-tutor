"""Domain models (dataclasses)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Optional

# Languages -------------------------------------------------------------------
# Language registry (data-driven): any language can be learned AND chosen as the
# base (native) one. Adding a language = one entry here.
LANGUAGES_META: dict[str, dict[str, str]] = {
    "ru": {"name": "русский", "flag": "🇷🇺", "native": "Русский"},
    "en": {"name": "английский", "flag": "🇬🇧", "native": "English"},
    "es": {"name": "испанский", "flag": "🇪🇸", "native": "Español"},
    "fr": {"name": "французский", "flag": "🇫🇷", "native": "Français"},
    "de": {"name": "немецкий", "flag": "🇩🇪", "native": "Deutsch"},
    "zh": {"name": "китайский", "flag": "🇨🇳", "native": "中文"},
}
LANGUAGES = tuple(LANGUAGES_META)  # supported codes (both for learning and as base)
LANG_NAMES = {code: m["name"] for code, m in LANGUAGES_META.items()}


def lang_flag(code: str) -> str:
    return LANGUAGES_META.get(code, {}).get("flag", "🌐")


def lang_name(code: str) -> str:
    return LANGUAGES_META.get(code, {}).get("name", code)


def lang_native(code: str) -> str:
    return LANGUAGES_META.get(code, {}).get("native", code)

# Checking direction. /mode now sets the CEILING of progression (how far a word is
# grown), not a fixed mode — see the skill ladder below (M3).
#   recognition — recognition only (foreign→native)
#   production  — grow up to production (native→foreign)
#   immersion   — full ladder, up to immersion (monolingual)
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

# --- Skill ladder (M3) --------------------------------------------------------
# A word progresses through "skills"; each has its own FSRS card and its own
# stability. The exercise type is determined by the card's skill, not the attempt.
# "sentence" (sentence translation) is the top output skill; optional, enabled only
# via /techniques (by default the /mode ceiling does not reach it).
SKILLS = ("recognition", "production", "context", "immersion", "sentence")
SKILL_RANK = {s: i for i, s in enumerate(SKILLS)}
# skill → (exercise type, generation/checking direction)
SKILL_EXERCISE = {
    "recognition": ("translate", "recognition"),   # translate foreign→native
    "production":  ("translate", "production"),     # translate native→foreign
    "context":     ("fill_blank", "production"),    # cloze, hints in the native language
    "immersion":   ("fill_blank", "immersion"),     # cloze, monolingual
    "sentence":    ("sentence", "production"),      # translate a whole sentence native→foreign
}
SKILL_SHORT = {
    "recognition": "узнавание", "production": "воспроизв.",
    "context": "контекст", "immersion": "погружение", "sentence": "перевод фразы",
}
# stability (in days) at which the NEXT skill opens
SKILL_GRADUATE_AT = {"recognition": 2.0, "production": 10.0, "context": 21.0,
                     "immersion": 30.0}
SKILL_NEXT = {"recognition": "production", "production": "context",
              "context": "immersion", "immersion": "sentence"}
SEED_FACTOR = 0.3  # seed stability of a new skill = prev_stability * SEED_FACTOR

# /mode ceiling (one of DIRECTIONS) → the max skill rank we grow up to.
CEILING_RANK = {"recognition": 0, "production": 1, "immersion": SKILL_RANK["immersion"]}
DEFAULT_CEILING = "immersion"

# CEFR proficiency level — affects the difficulty of generated exercises and explanations.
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
    """Split the expected answer into equivalent variants (lowercased).

    Supports several forms on one line: 'официант/официантка', 'el/la camarero',
    'gato, gata', 'sí; vale'. ANY single variant counts as correct.
    """
    import re

    if not expected:
        return set()
    parts = re.split(r"[\/;,|]| или | or | o ", expected.lower())
    return {p.strip() for p in parts if p.strip()}


# FSRS grades
GRADES = ("again", "hard", "good", "easy")

# Exercise types (for variety within a session).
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
    emoji: Optional[str] = None  # a visual image of the word (may be absent)


@dataclass
class Settings:
    user_id: int
    base_language: str = "ru"        # native language (LLM translation/feedback)
    default_language: str = "es"     # active language being learned
    daily_session_limit: int = 25
    reminder_time: str = "09:00"
    timezone: str = "Europe/Madrid"
    # Silence timeout before auto-revealing the answer (sec): 0 = adaptive, -1 = off, >0 = fixed.
    answer_timeout: int = 0
    last_review: str = ""            # local date (ISO) of the last finished /review
    authenticated: bool = False
    onboarded: bool = False
    # Per-language settings (from the language_prefs table): lang → {"direction", "level"}.
    lang_prefs: dict[str, dict[str, str]] = field(default_factory=dict)
    # Techniques chosen for the ladder (a subset of SKILLS). Empty = by the /mode ceiling.
    techniques: tuple[str, ...] = ()

    def direction_for(self, language: str) -> str:
        return self.lang_prefs.get(language, {}).get("direction", DEFAULT_CEILING)

    def level_for(self, language: str) -> str:
        return self.lang_prefs.get(language, {}).get("level", DEFAULT_LEVEL)

    def skills_for(self, language: str) -> tuple[str, ...]:
        """The skill ladder for a new word / practice.

        If the learner selected techniques (`/techniques`) — use them (in canonical
        order); otherwise — the ladder prefix up to the direction ceiling (`/mode`).
        """
        if self.techniques:
            return tuple(s for s in SKILLS if s in self.techniques)
        ceiling = CEILING_RANK.get(self.direction_for(language), SKILL_RANK["immersion"])
        return tuple(s for s in SKILLS if SKILL_RANK[s] <= ceiling)


@dataclass
class Exercise:
    word_id: int
    exercise_type: str  # "fill_blank" in the MVP
    prompt: str         # text with a ___ blank
    expected: str       # what counts as a correct answer
    meta: dict[str, Any] = field(default_factory=dict)


@dataclass
class CheckResult:
    is_correct: bool
    grade: str  # one of GRADES
    feedback: str


@dataclass
class Stats:
    language: str
    total: int
    new: int        # reps == 0 (not reviewed yet)
    learning: int   # reps > 0 and interval_days <= 21 (in progress)
    mastered: int   # interval_days > 21 (consolidated)
    due_today: int


@dataclass
class TodayActivity:
    """What was done today (by the user's local day)."""

    reviewed: int   # plan repetitions
    correct: int    # of those, correct (grade good/easy)
    practiced: int  # exercises in group practice


@dataclass
class GroupStat:
    group: str
    count: int
    learned: int  # words with interval_days > 21

    @property
    def percent(self) -> int:
        return round(100 * self.learned / self.count) if self.count else 0


@dataclass
class ForecastBucket:
    label: str  # i18n source label, e.g. "сегодня"/"завтра"/"3 дня"/"неделя"/"позже"
    count: int


@dataclass
class ParsedWord:
    """A line from an imported file/batch."""

    term: str
    translation: str
    group: Optional[str] = None


@dataclass
class Reading:
    """R1: a coherent text over a batch of words + comprehension questions (recycling)."""

    text: str
    questions: list[tuple[str, str]]  # (question, reference answer)
