"""LLM provider interface (see spec §5.1).

All work with the model sits behind this interface, so the provider/model can be
swapped via config, mocked in tests, and gracefully fall back (§9.1) on failures.
"""

from __future__ import annotations

from typing import Protocol

from ..models import CheckResult, Exercise, Reading, Word


class LLMError(RuntimeError):
    """Any failure talking to the LLM — generation/checking unavailable."""


class LLMProvider(Protocol):
    async def generate_exercise(
        self, word: Word, direction: str, base_language: str,
        exercise_type: str = "fill_blank", level: str = "A2",
    ) -> Exercise:
        """Generate an exercise for a word, honouring the direction and native language."""
        ...

    async def generate_exercises_batch(
        self, words: list[Word], direction: str, base_language: str, level: str = "A2",
    ) -> dict[int, Exercise]:
        """Batch-generate cloze in one call (words of one language). {word_id: Exercise}."""
        ...

    async def check_answer(
        self, word: Word, exercise: Exercise, user_answer: str,
        direction: str, base_language: str,
    ) -> CheckResult:
        """Check a free answer: correct/incorrect (binary) + breakdown (M4)."""
        ...

    async def check_translation(
        self, word: Word, exercise: Exercise, user_answer: str, base_language: str,
    ) -> CheckResult:
        """Check a whole-sentence translation: meaning equivalence + the target word."""
        ...

    async def verify_cloze(
        self, exercise: Exercise, learning_language: str, base_language: str,
    ) -> bool:
        """Verify that the cloze context unambiguously cues the target word (M5)."""
        ...

    async def generate_reading(
        self, words: list[Word], learning_language: str, base_language: str,
        level: str = "A2",
    ) -> Reading:
        """A coherent text where the words occur naturally, + questions (R1)."""
        ...

    async def assign_groups(
        self, words: list[Word], base_language: str,
        existing_groups: list[str] | None = None,
    ) -> dict[int, tuple[str, str]]:
        """Assign words to topics (word_id → (topic, emoji)), reusing existing groups."""
        ...

    async def generate_compliment(self, context: str, base_language: str) -> str:
        """A short original compliment/praise (for onboarding and completions)."""
        ...

    async def classify_intent(
        self, word: Word, exercise: Exercise, text: str, base_language: str
    ) -> str:
        """Resolve ambiguous input in a session: 'answer' (an answer attempt) or 'question'."""
        ...

    async def answer_question(
        self, question: str, learning_language: str, base_language: str,
        context: Exercise | None = None, level: str = "A2",
    ) -> str:
        """Tutor's reply to the learner's question (strictly within language learning)."""
        ...
