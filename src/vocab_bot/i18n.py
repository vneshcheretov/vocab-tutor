"""Локализация UI: русский текст — источник, перевод берётся из каталога.

`t(lang, text, **kw)` — вернуть текст на языке `lang`. Нет перевода → русский
исходник. `format(**kw)` применяется поверх (плейсхолдеры {name} сохраняются в
переводах). Функция НИКОГДА не бросает исключение: при кривом переводе форматирует
русский исходник, в худшем случае возвращает исходник как есть.

Каталог `TRANSLATIONS` (ru-строка → {lang: перевод}) — в `locales.py`.
"""

from __future__ import annotations

from .locales import TRANSLATIONS

DEFAULT_LANG = "ru"  # язык исходных строк в коде


def t(lang: str, text: str, **kw) -> str:
    tpl = text
    if lang and lang != DEFAULT_LANG:
        tpl = TRANSLATIONS.get(text, {}).get(lang, text)
    if not kw:
        return tpl
    try:
        return tpl.format(**kw)
    except Exception:              # несогласованные плейсхолдеры в переводе
        try:
            return text.format(**kw)  # откат на русский исходник
        except Exception:
            return text
