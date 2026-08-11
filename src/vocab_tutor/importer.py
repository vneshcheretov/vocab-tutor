"""Flexible parser of "term - translation" pairs from text/file.

Format rules (also described in /help and the README):
  * one pair per line;
  * separator between term and translation — any of: ' - ', ' — ', ' – ', ';', tab;
  * a line like '# Colores' or '## Familia' sets a group for the following lines;
  * empty lines are ignored;
  * if the translation has several variants, we keep them as-is (comma-separated).
"""

from __future__ import annotations

import re

from .models import ParsedWord

# Separators in priority order (explicit ones with spaces first, then symbols).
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
    """Parse text into a list of ParsedWord. Malformed lines are skipped."""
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
    """The first non-empty line without a separator (and without '#') — theme for the file.

    Lets you set ONE theme for all words manually instead of fine-grained LLM
    clustering. If the first line is already a "term - translation" pair or a
    '#' header, returns None (handled as before).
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
    """Extract the language and group from a file caption, if provided.

    Example captions: 'es', 'en Colores', 'es: Familia'. Returns (lang, group).
    """
    if not caption:
        return None, None
    m = re.match(r"^\s*(es|en)\b[:\s]*(.*)$", caption.strip(), re.IGNORECASE)
    if not m:
        return None, caption.strip() or None
    lang = m.group(1).lower()
    group = m.group(2).strip() or None
    return lang, group
