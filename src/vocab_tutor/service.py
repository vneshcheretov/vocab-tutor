"""Frontend-agnostic use-cases over the core.

They work with `Store` and `LLMProvider` and return DATA (dataclass/dict), not tied
to Telegram. Shared between the Telegram adapter and the HTTP API — "one core, several
frontends". Presentation (texts/buttons) is left to the adapter.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

from . import importer
from .backend import UNGROUPED, Store
from .llm.base import LLMError, LLMProvider

log = logging.getLogger(__name__)

AUTOCLUSTER_MAX = 300  # above this — skip LLM clustering (too expensive)


@dataclass
class ImportResult:
    language: str            # resulting language (caption hint taken into account)
    added: int               # words added
    skipped: int             # duplicates skipped
    group: str | None        # if a single theme was set (by header/caption)
    groups: list[tuple[str, int]]  # current groups of the language (name, count)


async def import_words(
    store: Store, provider: LLMProvider, user_id: int, default_language: str,
    text: str, caption: str | None = None,
) -> ImportResult:
    """Parse a batch of "term - translation", add it, and if needed split into topics
    via the LLM (when a theme was not set manually). Returns a summary — no messages."""
    lang_hint, group_hint = importer.detect_language_hint(caption)
    language = lang_hint or default_language

    # A header from the first line without a separator = theme for the whole file (wins).
    header_group = importer.first_line_group(text)
    default_group = header_group or group_hint

    parsed = importer.parse(text)
    if default_group:
        for p in parsed:
            if p.group is None:
                p.group = default_group

    created = store.add_many(user_id, language, parsed)

    # Auto-clustering — only if no theme was set manually.
    if not default_group:
        ungrouped = [w for w in created if w.group_name is None]
        if ungrouped and len(ungrouped) <= AUTOCLUSTER_MAX:
            existing = [g for g, _ in store.list_groups(user_id, language) if g != UNGROUPED]
            try:
                base = store.get_settings(user_id).base_language
                mapping = await provider.assign_groups(ungrouped, base, existing)
                for wid, (grp, emoji) in mapping.items():
                    store.set_group(wid, grp)
                    if emoji:
                        store.set_emoji(wid, emoji)
            except LLMError as e:
                log.warning("Auto-clustering failed: %s", e)

    return ImportResult(
        language=language, added=len(created), skipped=len(parsed) - len(created),
        group=default_group, groups=store.list_groups(user_id, language),
    )


@dataclass
class PlanSummary:
    language: str
    due_reviews: int   # overdue repetitions (per skill)
    new_words: int     # new words available to learn
    done_today: bool   # today's /review already finished


def plan_summary(store: Store, user_id: int, language: str | None = None) -> PlanSummary:
    """Summary of the daily plan (without starting a session) — for API/statistics."""
    s = store.get_settings(user_id)
    lang = language or s.default_language
    ladder = s.skills_for(lang)
    return PlanSummary(
        language=lang,
        due_reviews=len(store.due_reviews(user_id, lang, s.daily_session_limit, skills=ladder)),
        new_words=len(store.new_words(user_id, lang, s.daily_session_limit)),
        done_today=store.review_done_today(user_id),
    )
