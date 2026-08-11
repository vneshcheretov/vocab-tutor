"""Гибкий парсер пар «слово - перевод» из текста/файла.

Правила формата (описаны также в /help и README):
  * одна пара на строку;
  * разделитель между словом и переводом — любой из: ' - ', ' — ', ' – ', ';', таб;
  * строка вида '# Цвета' или '## Семья' задаёт группу для последующих строк;
  * пустые строки игнорируются;
  * если в переводе несколько вариантов, оставляем как есть (через запятую).
"""

from __future__ import annotations

import re

from .models import ParsedWord

# Разделители в порядке приоритета (сначала явные с пробелами, потом символы).
_SEPARATORS = [" - ", " — ", " – ", "\t", ";", " -", "- ", "—", "–"]


def _split_pair(line: str) -> tuple[str, str] | None:
    for sep in _SEPARATORS:
        if sep in line:
            left, right = line.split(sep, 1)
            left, right = left.strip(), right.strip()
            if left and right:
                return left, right
    return None


def parse(text: str) -> list[ParsedWord]:
    """Разбирает текст в список ParsedWord. Некорректные строки пропускаются."""
    result: list[ParsedWord] = []
    current_group: str | None = None
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith("#"):
            current_group = line.lstrip("#").strip() or None
            continue
        pair = _split_pair(line)
        if pair is None:
            continue
        term, translation = pair
        result.append(ParsedWord(term=term, translation=translation, group=current_group))
    return result


def first_line_group(text: str) -> str | None:
    """Первая непустая строка без разделителя (и без '#') — тема на весь файл.

    Позволяет вручную задать ОДНУ тему для всех слов вместо мелкой
    LLM-кластеризации. Если первая строка — это уже пара «слово - перевод»
    или '#'-заголовок, возвращаем None (обрабатывается как раньше).
    """
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith("#"):
            return None
        return line if _split_pair(line) is None else None
    return None


def detect_language_hint(caption: str | None) -> tuple[str | None, str | None]:
    """Из подписи к файлу вытаскивает язык и группу, если заданы.

    Примеры подписи: 'es', 'en Цвета', 'es: Семья'. Возвращает (lang, group).
    """
    if not caption:
        return None, None
    m = re.match(r"^\s*(es|en)\b[:\s]*(.*)$", caption.strip(), re.IGNORECASE)
    if not m:
        return None, caption.strip() or None
    lang = m.group(1).lower()
    group = m.group(2).strip() or None
    return lang, group
