"""Frontend-agnostic сценарии (use-cases) над ядром.

Работают с `Store` и `LLMProvider`, возвращают ДАННЫЕ (dataclass/dict), не
привязаны к Telegram. Общие для Telegram-адаптера и HTTP-API — «одно ядро,
несколько фронтов». Презентацию (тексты/кнопки) делает уже адаптер.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

from . import importer
from .backend import UNGROUPED, Store
from .llm.base import LLMError, LLMProvider

log = logging.getLogger(__name__)

AUTOCLUSTER_MAX = 300  # больше — не гоняем LLM-кластеризацию (дорого)


@dataclass
class ImportResult:
    language: str            # итоговый язык (учтён hint из подписи)
    added: int               # добавлено слов
    skipped: int             # пропущено дубликатов
    group: str | None        # если задана единая тема (заголовком/подписью)
    groups: list[tuple[str, int]]  # текущие группы языка (имя, кол-во)


async def import_words(
    store: Store, provider: LLMProvider, user_id: int, default_language: str,
    text: str, caption: str | None = None,
) -> ImportResult:
    """Разобрать пачку «слово - перевод», добавить, при необходимости разложить по
    темам LLM (если тема не задана вручную). Возвращает сводку — без сообщений."""
    lang_hint, group_hint = importer.detect_language_hint(caption)
    language = lang_hint or default_language

    # Заголовок из первой строки без разделителя = тема на весь файл (приоритетнее).
    header_group = importer.first_line_group(text)
    default_group = header_group or group_hint

    parsed = importer.parse(text)
    if default_group:
        for p in parsed:
            if p.group is None:
                p.group = default_group

    created = store.add_many(user_id, language, parsed)

    # Авто-кластеризация — только если тему не задали вручную.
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
                log.warning("Авто-кластеризация не удалась: %s", e)

    return ImportResult(
        language=language, added=len(created), skipped=len(parsed) - len(created),
        group=default_group, groups=store.list_groups(user_id, language),
    )


@dataclass
class PlanSummary:
    language: str
    due_reviews: int   # просроченных повторений (по навыкам)
    new_words: int     # новых слов, доступных к изучению
    done_today: bool   # дневной /review уже завершён


def plan_summary(store: Store, user_id: int, language: str | None = None) -> PlanSummary:
    """Сводка по дневному плану (без запуска сессии) — для API/статистики."""
    s = store.get_settings(user_id)
    lang = language or s.default_language
    return PlanSummary(
        language=lang,
        due_reviews=len(store.due_reviews(user_id, lang, s.daily_session_limit)),
        new_words=len(store.new_words(user_id, lang, s.daily_session_limit)),
        done_today=store.review_done_today(user_id),
    )
