"""Fast (LLM-free) heuristic for the intent of input during a session.

Returns one of:
- "answer"   — confidently an answer to the exercise (no LLM classifier needed);
- "question" — confidently a question to the bot (the tutor replies);
- "giveup"   — the learner gave up ("don't remember" etc.) → show the answer;
- "unsure"   — ambiguous → resolve with the LLM classifier.

Safety rule: mark "answer"/"question" only when confident; everything borderline
goes to "unsure" so the LLM decides.
"""

from __future__ import annotations

import re

# Give-up phrases — treated as "show the answer and count as again".
GIVEUP = {
    "не помню", "не знаю", "хз", "не в курсе", "забыл", "забыла",
    "skip", "пропустить", "пропуск", "пас", "дальше",
    "idk", "dunno", "no sé", "no se",
}

# Strong question markers at the start of the line (ru/en + accented es).
STRONG_Q = {
    "почему", "зачем", "отчего", "как", "какой", "какая", "какое", "какие",
    "когда", "куда", "откуда", "разве",
    "why", "how", "what", "when", "where", "which", "explain",
    "cómo", "cuál", "cuáles", "cuándo", "dónde",
}

# Question phrases anywhere in the line.
QUESTION_PHRASES = (
    "не понимаю", "не понял", "не поняла", "объясни", "поясни",
    "в чём разница", "в чем разница", "что значит", "что означает",
    "как будет", "как сказать", "по-русски", "por qué", "no entiendo",
)


def quick_intent(text: str, expected: str) -> str:
    t = text.strip()
    if not t:
        return "answer"
    low = t.lower()
    if low in GIVEUP:
        return "giveup"

    words = re.findall(r"\w+", low, flags=re.UNICODE)
    n = len(words)
    first = words[0] if words else ""
    has_q = "?" in t or "¿" in t
    starts_strong_q = first in STRONG_Q
    has_phrase = any(p in low for p in QUESTION_PHRASES)

    # Confident question.
    if has_phrase:
        return "question"
    if starts_strong_q and n >= 2:
        return "question"
    if has_q and n >= 4:
        return "question"

    # Confident answer: short, no question marks and no question opener.
    if not has_q and not starts_strong_q and n <= 3:
        return "answer"

    # Everything else (e.g. "casa?", a long phrase with no question word) — to the LLM.
    return "unsure"
