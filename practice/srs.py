"""Spaced Repetition System (SRS) for Skills and Vocabulary.

Implements Leitner / SM-2 spaced repetition scheduling:
- Ratings: Again (1), Hard (2), Good (3), Easy (4)
- Intervals: 1d -> 3d -> 7d -> 14d -> 30d -> 60d
- Ease factor adjustments based on recall quality
- Review queues for skills and contextual vocabulary
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any

# Standard review intervals in days
SRS_INTERVALS = [1, 3, 7, 14, 30, 60]

DEFAULT_EASE = 2.5
MIN_EASE = 1.3


def compute_next_srs_state(
    current_state: dict[str, Any] | None,
    rating: str | int,
    today: date | None = None,
) -> dict[str, Any]:
    """Calculate next review date, interval, and ease factor given a rating.

    Ratings:
      - "again" or 1: Forgot / incorrect (reset interval to 1 day)
      - "hard" or 2: Correct with difficulty (interval * 1.2)
      - "good" or 3: Correct with standard effort (next interval tier)
      - "easy" or 4: Effortless recall (advance tier + ease bonus)
    """
    today = today or date.today()

    state = dict(current_state or {})
    interval_days = int(state.get("interval_days", 1))
    repetitions = int(state.get("repetitions", 0))
    ease_factor = float(state.get("ease_factor", DEFAULT_EASE))
    lapses = int(state.get("lapses", 0))

    rating_normalized = str(rating).strip().lower()

    if rating_normalized in {"1", "again", "fail"}:
        # Reset interval, mark lapse
        new_interval = 1
        new_repetitions = 0
        new_lapses = lapses + 1
        new_ease = max(MIN_EASE, ease_factor - 0.20)
    elif rating_normalized in {"2", "hard"}:
        new_interval = max(1, round(interval_days * 1.2))
        new_repetitions = repetitions + 1
        new_lapses = lapses
        new_ease = max(MIN_EASE, ease_factor - 0.15)
    elif rating_normalized in {"4", "easy"}:
        # Find next interval in ladder or multiply by ease
        if repetitions < len(SRS_INTERVALS):
            next_idx = min(len(SRS_INTERVALS) - 1, repetitions + 1)
            new_interval = SRS_INTERVALS[next_idx]
        else:
            new_interval = round(interval_days * (ease_factor + 0.15))
        new_repetitions = repetitions + 1
        new_lapses = lapses
        new_ease = ease_factor + 0.15
    else:  # "good" / 3 / default
        if repetitions < len(SRS_INTERVALS):
            new_interval = SRS_INTERVALS[repetitions]
        else:
            new_interval = round(interval_days * ease_factor)
        new_repetitions = repetitions + 1
        new_lapses = lapses
        new_ease = ease_factor

    due_date = today + timedelta(days=new_interval)

    return {
        "interval_days": new_interval,
        "repetitions": new_repetitions,
        "lapses": new_lapses,
        "ease_factor": round(new_ease, 2),
        "due_date": due_date.isoformat(),
        "last_reviewed": today.isoformat(),
        "rating": rating_normalized,
    }


def is_due(srs_entry: dict[str, Any], today: date | None = None) -> bool:
    """Check if an SRS entry is due for review today or overdue."""
    today = today or date.today()
    due_str = srs_entry.get("due_date")
    if not due_str:
        return True
    try:
        due_d = date.fromisoformat(due_str)
        return due_d <= today
    except (ValueError, TypeError):
        return True
