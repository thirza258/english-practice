"""Server-authoritative examination timing.

The browser only receives a countdown derived from a UTC deadline stored in the
database. Refreshing, changing the system clock, or reopening a tab cannot
extend a section.
"""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from django.utils import timezone


def server_now():
    return timezone.now()


def section_deadline(started_at, duration_minutes: int):
    return started_at + timedelta(minutes=max(1, int(duration_minutes)))


def remaining_seconds(section_attempt) -> int | None:
    if not section_attempt.deadline_at:
        return None
    return max(0, int((section_attempt.deadline_at - timezone.now()).total_seconds()))


def is_overdue(section_attempt) -> bool:
    return bool(
        section_attempt.deadline_at
        and section_attempt.status == "in_progress"
        and timezone.now() >= section_attempt.deadline_at
    )


def attempt_deadline(started_at, total_minutes: int):
    if total_minutes <= 0:
        return None
    # Transition time between sections is included in the attempt deadline.
    return started_at + timedelta(minutes=int(total_minutes) + 10)


def timer_payload(attempt) -> dict[str, Any]:
    section_attempt = attempt.section_attempts.filter(
        section_key=attempt.current_section_key
    ).first()
    if section_attempt is None:
        section_attempt = (
            attempt.section_attempts.filter(status="in_progress").first()
            or attempt.section_attempts.order_by("order").first()
        )
    remaining = remaining_seconds(section_attempt) if section_attempt else None
    attempt_remaining = (
        max(0, int((attempt.deadline_at - timezone.now()).total_seconds()))
        if attempt.deadline_at
        else None
    )
    return {
        "server_time": timezone.now().isoformat(),
        "attempt_status": attempt.status,
        "attempt_deadline_at": (
            attempt.deadline_at.isoformat() if attempt.deadline_at else None
        ),
        "attempt_remaining_seconds": attempt_remaining,
        "current_section_key": (
            section_attempt.section_key if section_attempt else ""
        ),
        "current_section_status": section_attempt.status if section_attempt else "",
        "section_deadline_at": (
            section_attempt.deadline_at.isoformat()
            if section_attempt and section_attempt.deadline_at
            else None
        ),
        "section_remaining_seconds": remaining,
        "expired": remaining == 0 and section_attempt is not None,
    }