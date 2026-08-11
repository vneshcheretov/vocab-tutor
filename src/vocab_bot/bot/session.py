"""Состояние активной сессии повторения (в памяти, один пользователь MVP).

Две разновидности:
- план (`practice=False`) — ежедневное повторение, влияет на FSRS/расписание;
- тренировка (`practice=True`) — по группе из /groups, НЕ трогает расписание.

Петля показа карточки (M1 из плана развития):
- верный ответ → закрыто (FSRS good/easy, только в плане, один раз за сессию);
- первый неверный ответ / молчание T_reveal / «не знаю» → REVEAL: показываем
  слово + перевод + пример, затем шаг закрепления «набери слово» (орфографическое
  кодирование). FSRS-оценка провала = `again`, пишется один раз за сессию.
- после закрепления слово возвращается в очередь не сразу, а через 4–6 карточек
  (извлечение, а не проверка рабочей памяти), и переспрашивается другим типом.

Новое слово (M2) первый раз не тестируется: показывается карточка-знакомство
(слово+перевод+пример+набор), FSRS не пишется, реальная проверка — на след. день.
"""

from __future__ import annotations

import random
import unicodedata
from collections import deque
from statistics import median

from ..models import Exercise, Word

MAX_RETRIES = 2  # сколько раз максимум переспрашивать одно слово в рамках сессии
REQUEUE_OFFSET = (4, 6)  # через сколько карточек вернуть проваленное слово в очередь

# Адаптивный тайм-аут показа ответа при молчании (сек).
REVEAL_MIN, REVEAL_MAX, REVEAL_DEFAULT = 8.0, 20.0, 12.0
LATENCY_MIN_SAMPLES = 5   # пока меньше — используем REVEAL_DEFAULT
LATENCY_WINDOW = 30       # по скольким последним верным ответам считаем медиану


def exercise_type_for(direction: str, attempt: int) -> str:
    """Режим определяет ведущий тип упражнения — чтобы переключение /mode было видно.

    recognition/production ведут переводом (сразу показывает направление),
    immersion ведёт контекстным пропуском; второй тип — для разнообразия и
    для переспроса другим типом после провала.
    """
    if direction == "immersion":
        return "fill_blank" if attempt % 2 == 0 else "translate"
    return "translate" if attempt % 2 == 0 else "fill_blank"


def _deaccent(text: str) -> str:
    """Убрать диакритику для мягкого сравнения при закреплении."""
    return "".join(
        c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c)
    )


def consolidation_ok(user_text: str, target: str) -> bool:
    """Мягкая проверка шага закрепления: совпадение с точностью до диакритики/регистра."""
    return _deaccent(user_text).strip().casefold() == _deaccent(target).strip().casefold()


def reveal_timeout(latencies: deque[float] | None) -> float:
    """T_reveal: медиана латентности верных ответов * 2.5, зажатая в [8, 20] сек."""
    if not latencies or len(latencies) < LATENCY_MIN_SAMPLES:
        return REVEAL_DEFAULT
    return max(REVEAL_MIN, min(REVEAL_MAX, median(latencies) * 2.5))


GRADE_MIN_SAMPLES = 5  # пока меньше замеров — не судим по латентности, ставим good


def latency_grade(latency: float | None, latencies: deque[float] | None) -> str:
    """easy/good/hard по перцентилям латентности САМОГО пользователя (M4).

    Быстрее своей нижней трети → easy; в середине → good; в верхней трети → hard.
    """
    samples = sorted(latencies or [])
    if latency is None or len(samples) < GRADE_MIN_SAMPLES:
        return "good"
    p33 = samples[len(samples) // 3]
    p66 = samples[(2 * len(samples)) // 3]
    if latency <= p33:
        return "easy"
    if latency <= p66:
        return "good"
    return "hard"


def derive_grade(
    is_correct: bool, *, exact: bool, explain_used: bool,
    latency: float | None, latencies: deque[float] | None,
) -> str:
    """FSRS-оценка из сигналов (M4). LLM даёт только is_correct.

    Неверно → again. Понадобился разбор или ответ неточен (опечатка/иная форма)
    → hard. Иначе — по латентности.
    """
    if not is_correct:
        return "again"
    if explain_used or not exact:
        return "hard"
    return latency_grade(latency, latencies)


Item = tuple[Word, str]  # (слово, навык) — элемент очереди сессии


class ReviewSession:
    """Очередь пар (слово, навык). Одно слово может встречаться несколько раз
    с разными навыками — так строится «полная лестница» за одну тренировку (B).
    FSRS и переспрос ведём по ключу (word_id, навык).
    """

    def __init__(self, user_id: int, items: list[Item], practice: bool = False,
                 ladder: bool = False):
        self.user_id = user_id
        self.queue: list[Item] = list(items)
        self.practice = practice
        self.ladder = ladder                    # режим полной лестницы (без M2-знакомства)
        self.current: Word | None = None
        self.current_skill: str = "recognition"
        self.current_exercise: Exercise | None = None
        self.awaiting_self_grade = False
        self.planned = len(self.queue)
        self.scheduled: set[tuple[int, str]] = set()  # (word_id, навык) с записанным FSRS
        self.retries: dict[tuple[int, str], int] = {}
        self.completed: set[tuple[int, str]] = set()  # закрытые верно (по навыку)

        # Петля reveal / знакомство (M1/M2) + сигналы для оценки (M4).
        self.asked_at: float | None = None
        self.explain_used = False
        self.awaiting_consolidation = False
        self.consolidation_target: str | None = None
        self.consolidation_kind: str | None = None
        self.reveal_task = None

    @property
    def key(self) -> tuple[int, str] | None:
        return (self.current.id, self.current_skill) if self.current else None

    def next_word(self) -> Word | None:
        if self.queue:
            self.current, self.current_skill = self.queue.pop(0)
        else:
            self.current, self.current_skill = None, "recognition"
        self.explain_used = False
        self.current_exercise = None
        self.awaiting_self_grade = False
        self.awaiting_consolidation = False
        self.consolidation_target = None
        self.consolidation_kind = None
        self.asked_at = None
        return self.current

    def is_scheduled(self) -> bool:
        return self.key in self.scheduled

    def mark_scheduled(self) -> None:
        if self.key is not None:
            self.scheduled.add(self.key)

    def mark_completed(self) -> None:
        if self.key is not None:
            self.completed.add(self.key)

    def requeue(self) -> bool:
        """Вернуть текущий (слово, навык) в очередь через 4–6 карточек."""
        k = self.key
        if k is None:
            return False
        n = self.retries.get(k, 0)
        if n >= MAX_RETRIES:
            return False
        self.retries[k] = n + 1
        pos = random.randint(*REQUEUE_OFFSET)
        self.queue.insert(min(pos, len(self.queue)), (self.current, self.current_skill))
        return True

    @property
    def remaining(self) -> int:
        return len(self.queue) + (1 if self.current else 0)


class QuizSession:
    """Квиз с выбором варианта (тест по группе). Не влияет на FSRS."""

    def __init__(self, user_id: int, words: list[Word], pool: list[str]):
        self.user_id = user_id
        self.words = list(words)
        self.pool = pool          # запас слов-дистракторов (термины)
        self.idx = 0              # индекс текущего вопроса
        self.score = 0
        self.total = len(words)
        self.options: list[str] = []  # варианты текущего вопроса
        self.correct = 0              # индекс верного варианта в options

    @property
    def current(self) -> Word | None:
        return self.words[self.idx] if self.idx < len(self.words) else None

    def advance(self) -> None:
        self.idx += 1


class SessionManager:
    def __init__(self) -> None:
        self._sessions: dict[int, ReviewSession] = {}
        self._quizzes: dict[int, QuizSession] = {}
        # Латентности верных ответов по пользователю — для адаптивного T_reveal.
        self._latencies: dict[int, deque[float]] = {}

    def start(self, user_id: int, items: list[Item], practice: bool = False,
              ladder: bool = False) -> ReviewSession:
        session = ReviewSession(user_id, items, practice=practice, ladder=ladder)
        self._sessions[user_id] = session
        return session

    def get(self, user_id: int) -> ReviewSession | None:
        return self._sessions.get(user_id)

    def end(self, user_id: int) -> None:
        self._sessions.pop(user_id, None)

    def record_latency(self, user_id: int, seconds: float) -> None:
        dq = self._latencies.setdefault(user_id, deque(maxlen=LATENCY_WINDOW))
        dq.append(seconds)

    def latencies(self, user_id: int) -> deque[float] | None:
        return self._latencies.get(user_id)

    def reveal_timeout(self, user_id: int) -> float:
        return reveal_timeout(self._latencies.get(user_id))

    def start_quiz(self, user_id: int, words: list[Word], pool: list[str]) -> QuizSession:
        quiz = QuizSession(user_id, words, pool)
        self._quizzes[user_id] = quiz
        return quiz

    def get_quiz(self, user_id: int) -> QuizSession | None:
        return self._quizzes.get(user_id)

    def end_quiz(self, user_id: int) -> None:
        self._quizzes.pop(user_id, None)
