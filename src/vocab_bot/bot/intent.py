"""Быстрая (без LLM) эвристика намерения ввода в сессии.

Возвращает одно из:
- "answer"   — уверенно ответ на упражнение (LLM-классификатор не нужен);
- "question" — уверенно вопрос к боту (repетитор отвечает);
- "giveup"   — ученик сдался («не помню» и т.п.) → показать ответ;
- "unsure"   — неоднозначно → добить LLM-классификатором.

Правило безопасности: помечаем "answer"/"question" только при уверенности,
всё пограничное отдаём в "unsure", чтобы решил LLM.
"""

from __future__ import annotations

import re

# Фразы сдачи — трактуем как «показать ответ и засчитать again».
GIVEUP = {
    "не помню", "не знаю", "хз", "не в курсе", "забыл", "забыла",
    "skip", "пропустить", "пропуск", "пас", "дальше",
    "idk", "dunno", "no sé", "no se",
}

# Сильные маркеры вопроса в начале строки (ru/en + акцентированные es).
STRONG_Q = {
    "почему", "зачем", "отчего", "как", "какой", "какая", "какое", "какие",
    "когда", "куда", "откуда", "разве",
    "why", "how", "what", "when", "where", "which", "explain",
    "cómo", "cuál", "cuáles", "cuándo", "dónde",
}

# Фразы-вопросы в любом месте строки.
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

    # Уверенный вопрос.
    if has_phrase:
        return "question"
    if starts_strong_q and n >= 2:
        return "question"
    if has_q and n >= 4:
        return "question"

    # Уверенный ответ: коротко, без вопросительных знаков и вопросного зачина.
    if not has_q and not starts_strong_q and n <= 3:
        return "answer"

    # Всё остальное (напр. «casa?», длинная фраза без вопросного слова) — на LLM.
    return "unsure"
