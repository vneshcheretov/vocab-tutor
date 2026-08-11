"""UI localisation: the Russian text is the source, the translation comes from a catalog.

`t(lang, text, **kw)` returns the text in language `lang`. No translation → the Russian
source. `format(**kw)` is applied on top (placeholders {name} are preserved in the
translations). The function NEVER raises: on a broken translation it formats the Russian
source, and in the worst case returns the source as-is.

The `TRANSLATIONS` catalog (ru string → {lang: translation}) lives in `locales.py`.
"""

from __future__ import annotations

from .locales import TRANSLATIONS

DEFAULT_LANG = "ru"  # language of the source strings in the code


def t(lang: str, text: str, **kw) -> str:
    tpl = text
    if lang and lang != DEFAULT_LANG:
        tpl = TRANSLATIONS.get(text, {}).get(lang, text)
    if not kw:
        return tpl
    try:
        return tpl.format(**kw)
    except Exception:              # inconsistent placeholders in the translation
        try:
            return text.format(**kw)  # fall back to the Russian source
        except Exception:
            return text
