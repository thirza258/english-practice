"""Attempt creation, access control, section navigation and recovery."""

from __future__ import annotations

from typing import Any

from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from ..content.selection import (
    build_custom_version,
    ensure_seed_content,
    latest_published_version,
)
from ..engines.scoring import iter_section_questions
from ..models import (
    ExamAttempt,
    ExamDefinition,
    ExamSection,
    ExamSectionAttempt,
    ExamVersion,
)
from . import timer as timer_service


MODES = {"practice", "exam_simulation", "strict_simulation", "diagnostic"}


def section_question_total(section: dict) -> int:
    skill = section.get("skill")
    if skill == "writing":
        return len((section.get("content") or {}).get("tasks") or [])
    if skill == "speaking":
        return 1
    return sum(1 for _ in iter_section_questions(section))


def strict_navigation(attempt: ExamAttempt) -> bool:
    configured = attempt.metadata.get(
        "strict_navigation", attempt.definition.strict_navigation
    )
    return bool(configured and attempt.mode in {"exam_simulation", "strict_simulation"})


def timing_enforced(attempt: ExamAttempt) -> bool:
    configured = attempt.metadata.get(
        "timing_enforced", attempt.definition.timing_enforced
    )
    if not configured:
        return False
    return attempt.mode in {"exam_simulation", "strict_simulation", "diagnostic"}


def _owner_attempts(definition: ExamDefinition, *, user, session_key: str):
    if user is not None and user.is_authenticated:
        return ExamAttempt.objects.filter(definition=definition, user=user)
    return ExamAttempt.objects.filter(
        definition=definition, user__isnull=True, session_key=session_key
    )


@transaction.atomic
def create_attempt(
    definition: ExamDefinition,
    *,
    user=None,
    session_key: str = "",
    mode: str | None = None,
    difficulty: str | None = None,
    speaking_mode: str | None = None,
    custom_config: dict[str, Any] | None = None,
) -> ExamAttempt:
    """Create a new attempt from an immutable published version."""

    if not definition.is_published:
        raise ValueError("This examination is not currently available.")
    mode = mode or definition.mode
    if mode not in MODES:
        raise ValueError("Unknown examination mode.")
    difficulty = difficulty or definition.difficulty
    if difficulty not in {"beginner", "intermediate", "advanced"}:
        difficulty = "intermediate"
    speaking_mode = speaking_mode or definition.speaking_mode
    if speaking_mode not in {"recorded", "live"}:
        speaking_mode = "recorded"

    version: ExamVersion | None = None
    metadata: dict[str, Any] = {}
    if custom_config:
        version = build_custom_version(
            definition=definition,
            variant=custom_config.get("variant", "academic"),
            skills=custom_config.get("skills") or definition.skills,
            difficulty=difficulty,
            counts=custom_config.get("counts") or {},
            durations=custom_config.get("durations") or {},
            strict_navigation=bool(custom_config.get("strict_navigation", False)),
            timing_enforced=bool(custom_config.get("timing_enforced", True)),
            notes="Custom examination created by learner configuration.",
        )
        metadata["custom_config"] = custom_config
    else:
        version = latest_published_version(definition)
        if version is None:
            ensure_seed_content()
            definition.refresh_from_db()
            version = latest_published_version(definition)
    if version is None:
        raise ValueError("No published version is available for this examination.")

    snapshot = version.content_snapshot or {}
    sections = snapshot.get("sections") or []
    if not sections:
        raise ValueError("This examination has no sections.")
    snapshot_definition = snapshot.get("definition") or {}
    configured_strict = bool(
        snapshot_definition.get("strict_navigation", definition.strict_navigation)
    )
    configured_timing = bool(
        snapshot_definition.get("timing_enforced", definition.timing_enforced)
    )

    started_at = timezone.now()
    total_minutes = sum(int(section.get("duration_minutes") or 0) for section in sections)
    attempt_deadline_at = (
        timer_service.attempt_deadline(started_at, total_minutes)
        if mode in {"exam_simulation", "strict_simulation", "diagnostic"}
        and configured_timing
        else None
    )
    attempt_number = (
        _owner_attempts(
            definition,
            user=user,
            session_key=session_key,
        ).count()
        + 1
    )

    attempt = ExamAttempt.objects.create(
        definition=definition,
        version=version,
        user=user if getattr(user, "is_authenticated", False) else None,
        session_key=session_key,
        attempt_number=attempt_number,
        status="in_progress",
        mode=mode,
        difficulty=difficulty,
        started_at=started_at,
        deadline_at=attempt_deadline_at,
        scoring_status="pending",
        metadata={
            **metadata,
            "speaking_mode": speaking_mode,
            "strict_navigation": bool(
                configured_strict
                and mode in {"exam_simulation", "strict_simulation"}
            ),
            "timing_enforced": bool(
                configured_timing
                and mode in {"exam_simulation", "strict_simulation", "diagnostic"}
            ),
        },
    )

    strict = bool(attempt.metadata.get("strict_navigation"))
    for index, section in enumerate(sorted(sections, key=lambda item: item.get("order", 0))):
        db_section = ExamSection.objects.filter(pk=section.get("id")).first()
        if db_section is None:
            continue
        ExamSectionAttempt.objects.create(
            attempt=attempt,
            section=db_section,
            section_key=section["key"],
            skill=section.get("skill"),
            order=section.get("order", index + 1),
            status="available" if (not strict or index == 0) else "locked",
            total_questions=section_question_total(section),
        )
    first = attempt.section_attempts.order_by("order").first()
    if first:
        attempt.current_section_key = first.section_key
        attempt.save(update_fields=["current_section_key", "updated_at"])
    return attempt


def attempt_for_request(request, attempt_id) -> ExamAttempt:
    attempt = (
        ExamAttempt.objects.select_related("definition", "version")
        .filter(pk=attempt_id)
        .first()
    )
    if attempt is None:
        raise PermissionDenied("Examination attempt not found.")
    user = getattr(request, "user", None)
    if user is not None and user.is_authenticated:
        if attempt.user_id == user.pk:
            return attempt
        if attempt.user_id is None and attempt.session_key == request.session.session_key:
            # Claim the anonymous attempt for the signed-in learner.
            attempt.user = user
            attempt.save(update_fields=["user", "updated_at"])
            return attempt
        raise PermissionDenied("This attempt belongs to another learner.")
    if attempt.session_key != request.session.session_key:
        raise PermissionDenied("This attempt belongs to another session.")
    return attempt


def get_section(attempt: ExamAttempt, section_key: str) -> tuple[dict, ExamSectionAttempt]:
    section = next(
        (
            item
            for item in (attempt.version.content_snapshot or {}).get("sections", [])
            if item["key"] == section_key
        ),
        None,
    )
    if section is None:
        raise ValueError("Unknown examination section.")
    section_attempt = attempt.section_attempts.filter(section_key=section_key).first()
    if section_attempt is None:
        raise ValueError("This section is not part of the attempt.")
    return section, section_attempt


def _ensure_not_expired(attempt: ExamAttempt) -> None:
    from .submission import expire_overdue

    expire_overdue(attempt)
    attempt.refresh_from_db()
    if attempt.status in {"completed", "expired", "abandoned"}:
        raise ValueError("This examination is no longer in progress.")


def start_section(attempt: ExamAttempt, section_key: str) -> ExamSectionAttempt:
    """Open a section and start its server-authoritative deadline."""

    _ensure_not_expired(attempt)
    section, section_attempt = get_section(attempt, section_key)
    if section_attempt.status in {"submitted", "expired"}:
        return section_attempt
    if attempt.status != "in_progress":
        raise ValueError("This examination is no longer in progress.")
    if strict_navigation(attempt):
        previous = attempt.section_attempts.filter(order__lt=section_attempt.order)
        if previous.exclude(status__in={"submitted", "expired"}).exists():
            raise PermissionError("Complete the earlier section before moving on.")
        section_attempt.status = "available"
    if section_attempt.status not in {"available", "in_progress"}:
        raise PermissionError("This section is locked.")

    now = timezone.now()
    update_fields = ["status", "started_at", "deadline_at"]
    if section_attempt.status != "in_progress":
        section_attempt.status = "in_progress"
    if section_attempt.started_at is None:
        section_attempt.started_at = now
    if timing_enforced(attempt) and section_attempt.deadline_at is None:
        section_attempt.deadline_at = timer_service.section_deadline(
            section_attempt.started_at,
            int(section.get("duration_minutes") or 30),
        )
        update_fields.append("deadline_at")
    section_attempt.save(update_fields=list(dict.fromkeys(update_fields)))
    if attempt.current_section_key != section_key:
        attempt.current_section_key = section_key
        attempt.save(update_fields=["current_section_key", "updated_at"])
    return section_attempt


def unlock_next_section(attempt: ExamAttempt, current: ExamSectionAttempt) -> ExamSectionAttempt | None:
    next_section = attempt.section_attempts.filter(order__gt=current.order).order_by("order").first()
    if next_section and next_section.status == "locked":
        next_section.status = "available"
        next_section.save(update_fields=["status"])
        attempt.current_section_key = next_section.section_key
        attempt.save(update_fields=["current_section_key", "updated_at"])
    return next_section


def claim_anonymous_attempts(user, session_key: str) -> int:
    """Attach attempts made before sign-in to the now-authenticated learner."""

    if not user.is_authenticated or not session_key:
        return 0
    return ExamAttempt.objects.filter(
        user__isnull=True, session_key=session_key
    ).update(user=user)


def resumable_attempt(user, session_key: str) -> ExamAttempt | None:
    if user is not None and user.is_authenticated:
        return (
            ExamAttempt.objects.filter(user=user, status="in_progress")
            .select_related("definition", "version")
            .order_by("-started_at")
            .first()
        )
    return (
        ExamAttempt.objects.filter(
            user__isnull=True,
            session_key=session_key,
            status="in_progress",
        )
        .select_related("definition", "version")
        .order_by("-started_at")
        .first()
    )