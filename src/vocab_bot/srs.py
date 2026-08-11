"""Wrapper over py-fsrs. Isolates the rest of the code from the library version.

We store the FSRS card as JSON (`card.to_dict()`) in the `words.fsrs_card` column,
and keep the "readable" fields (`due_at`, `stability`, `difficulty`, `interval_days`)
denormalised for queries/statistics. `reps`/`lapses` we count ourselves.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any

from fsrs import Card, Rating, Scheduler, State

_scheduler = Scheduler()

_RATING = {
    "again": Rating.Again,
    "hard": Rating.Hard,
    "good": Rating.Good,
    "easy": Rating.Easy,
}

# Numeric code for review_log (0..3), see spec §3.2.
GRADE_CODE = {"again": 0, "hard": 1, "good": 2, "easy": 3}


@dataclass
class ReviewOutcome:
    card: dict[str, Any]
    due_at: datetime
    stability: float
    difficulty: float
    interval_days: float


def new_card() -> dict[str, Any]:
    """JSON of a new card (due = now)."""
    return Card().to_dict()


def seed_card(
    stability: float, difficulty: float | None = None, now: datetime | None = None
) -> dict[str, Any]:
    """Card of a new skill seeded with stability (M3: not from zero, but prev*0.3).

    Created directly in the Review state with the given stability, so the very first
    successful answer yields a long interval instead of restarting the learning steps.
    The skill's first showing is scheduled roughly `stability` days ahead (the interval
    at ~90% retention ≈ stability), not immediately.
    """
    now = now or datetime.now(timezone.utc)
    s = max(0.1, float(stability))
    card = Card(
        state=State.Review, step=None,
        stability=s,
        difficulty=float(difficulty) if difficulty else 5.0,
        due=now + timedelta(days=s), last_review=now,
    )
    return card.to_dict()


def _card_due(card: Card) -> datetime:
    due = card.due
    if isinstance(due, str):
        due = datetime.fromisoformat(due)
    if due.tzinfo is None:
        due = due.replace(tzinfo=timezone.utc)
    return due


def review(card_json: dict[str, Any], grade: str, now: datetime | None = None) -> ReviewOutcome:
    """Run the grade through FSRS and return the card's new state."""
    if grade not in _RATING:
        raise ValueError(f"Unknown grade: {grade}")
    now = now or datetime.now(timezone.utc)
    card = Card.from_dict(card_json)
    card, _log = _scheduler.review_card(card, _RATING[grade], review_datetime=now)

    due_at = _card_due(card)
    interval_days = max(0.0, (due_at - now).total_seconds() / 86400.0)
    return ReviewOutcome(
        card=card.to_dict(),
        due_at=due_at,
        stability=float(getattr(card, "stability", 0.0) or 0.0),
        difficulty=float(getattr(card, "difficulty", 0.0) or 0.0),
        interval_days=interval_days,
    )
