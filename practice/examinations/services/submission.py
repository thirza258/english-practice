"""Answer saving, objective grading, section submission and finalisation.

All mutating operations are transactional and idempotent. Once a section is
submitted its responses can no longer change; once an attempt is completed its
submission cannot be repeated or altered.
"""

from __future__ import annotations

from typing import Any

from django.db import transaction
from django.utils import timezone

from ..engines import scoring
from ..engines.reading import validate_response_value
from ..engines.speaking import assess_speaking_section
from ..engines.writing import assess_writing_section, save_writing_submission
from ..models import (
    ExamAttempt,
    ExamMistake,
    ExamResponse,
    ExamSectionAttempt,
    ExamWritingSubmission,
)
from . import session as session_service
from . import timer as timer_service


class SubmissionError(ValueError):
    """Raised when a submission violates examination rules."""


class SectionClosed(PermissionError):
    """Raised when a section is already submitted or has expired."""


def _snapshot_section(attempt: ExamAttempt, section_key: str) -> tuple[dict, ExamSectionAttempt]:
    return session_service.get_section(attempt, section_key)


def _find_question(section: dict, question_id: str) -> dict | None:
    for question in scoring.iter_section_questions(section):
        if str(question.get("id")) == str(question_id):
            return question
    return None


def _objective_question_count(section: dict) -> int:
    return sum(1 for _ in scoring.iter_section_questions(section))


def _answered_count(section_attempt: ExamSectionAttempt) -> int:
    return sum(
        1
        for response in ExamResponse.objects.filter(section_attempt=section_attempt)
        if scoring.question_answer_value(response.value)
    )


def _close_if_overdue(attempt: ExamAttempt, section_attempt: ExamSectionAttempt) -> None:
    if timer_service.is_overdue(section_attempt):
        submit_section(attempt, section_attempt.section_key, expired=True)


def save_response(
    attempt: ExamAttempt,
    section_key: str,
    question_id: str,
    value: Any,
    *,
    marked_for_review: bool | None = None,
    time_spent_seconds: int = 0,
) -> dict[str, Any]:
    """Check the deadline outside the write transaction, then save atomically.

    Submitting an expired section must be committed even though the caller's
    save request is rejected, so the expiry check cannot live inside the same
    atomic block as the rejected write.
    """

    attempt = ExamAttempt.objects.get(pk=attempt.pk)
    if attempt.status == "in_progress":
        _, section_attempt = _snapshot_section(attempt, section_key)
        if (
            section_attempt.status == "in_progress"
            and section_attempt.deadline_at
            and timezone.now() >= section_attempt.deadline_at
        ):
            submit_section(attempt, section_key, expired=True)
            raise SectionClosed(
                "Time has expired for this section; it was submitted automatically."
            )
    return _save_response_locked(
        attempt,
        section_key,
        question_id,
        value,
        marked_for_review=marked_for_review,
        time_spent_seconds=time_spent_seconds,
    )


@transaction.atomic
def _save_response_locked(
    attempt: ExamAttempt,
    section_key: str,
    question_id: str,
    value: Any,
    *,
    marked_for_review: bool | None = None,
    time_spent_seconds: int = 0,
) -> dict[str, Any]:
    attempt = ExamAttempt.objects.select_for_update().get(pk=attempt.pk)
    if attempt.status != "in_progress":
        raise SectionClosed("This examination is no longer accepting answers.")
    section, section_attempt = _snapshot_section(attempt, section_key)
    section_attempt = ExamSectionAttempt.objects.select_for_update().get(
        pk=section_attempt.pk
    )
    if section_attempt.status in {"submitted", "expired"}:
        raise SectionClosed("This section has already been submitted.")
    if section_attempt.status == "locked":
        raise SectionClosed("This section is locked.")
    if section_attempt.status == "available":
        section_attempt = session_service.start_section(attempt, section_key)
        section_attempt = ExamSectionAttempt.objects.select_for_update().get(
            pk=section_attempt.pk
        )
    if section_attempt.deadline_at and timezone.now() >= section_attempt.deadline_at:
        raise SectionClosed("Time has expired for this section.")

    question = _find_question(section, question_id)
    if question is None:
        raise SubmissionError("This question does not belong to the active section.")
    cleaned = validate_response_value(question, value)
    response, _ = ExamResponse.objects.update_or_create(
        section_attempt=section_attempt,
        question_id=question["id"],
        defaults={
            "value": {"text": cleaned} if cleaned else {},
            "answered_at": timezone.now(),
            "time_spent_seconds": max(0, int(time_spent_seconds or 0)),
        },
    )
    if marked_for_review is not None:
        response.marked_for_review = bool(marked_for_review)
        response.save(update_fields=["marked_for_review", "updated_at"])
    section_attempt.current_question_id = str(question_id)
    section_attempt.save(update_fields=["current_question_id"])
    if attempt.current_section_key != section_key:
        attempt.current_section_key = section_key
        attempt.save(update_fields=["current_section_key", "updated_at"])

    return {
        "saved_at": timezone.now().isoformat(),
        "question_id": str(question_id),
        "value": response.value,
        "marked_for_review": response.marked_for_review,
        "answered_count": _answered_count(section_attempt),
        "remaining_seconds": timer_service.remaining_seconds(section_attempt),
    }


@transaction.atomic
def save_mark(
    attempt: ExamAttempt,
    section_key: str,
    question_id: str,
    marked: bool,
) -> dict[str, Any]:
    attempt = ExamAttempt.objects.select_for_update().get(pk=attempt.pk)
    if attempt.status != "in_progress":
        raise SectionClosed("This examination is no longer accepting answers.")
    _, section_attempt = _snapshot_section(attempt, section_key)
    section_attempt = ExamSectionAttempt.objects.select_for_update().get(pk=section_attempt.pk)
    if section_attempt.status in {"submitted", "expired"}:
        raise SectionClosed("This section has already been submitted.")
    question = _find_question(
        next(
            section
            for section in attempt.version.content_snapshot["sections"]
            if section["key"] == section_key
        ),
        question_id,
    )
    if question is None:
        raise SubmissionError("This question does not belong to the active section.")
    response, _ = ExamResponse.objects.get_or_create(
        section_attempt=section_attempt,
        question_id=question["id"],
        defaults={"value": {}},
    )
    response.marked_for_review = bool(marked)
    response.save(update_fields=["marked_for_review", "updated_at"])
    return {"question_id": str(question_id), "marked_for_review": bool(marked)}


def save_writing(
    attempt: ExamAttempt,
    section_key: str,
    task_id: str,
    text: str,
) -> dict[str, Any]:
    attempt = ExamAttempt.objects.select_for_update().get(pk=attempt.pk)
    if attempt.status != "in_progress":
        raise SectionClosed("This examination is no longer accepting answers.")
    section, section_attempt = _snapshot_section(attempt, section_key)
    if section_attempt.status in {"submitted", "expired"}:
        raise SectionClosed("This writing section has already been submitted.")
    if section_attempt.deadline_at and timezone.now() >= section_attempt.deadline_at:
        submit_section(attempt, section_key, expired=True)
        raise SectionClosed("Time has expired for the writing section.")
    tasks = (section.get("content") or {}).get("tasks") or []
    if not any(str(task.get("id")) == str(task_id) for task in tasks):
        raise SubmissionError("Unknown writing task.")
    if len(text) > 30000:
        raise SubmissionError("The response is too long.")
    submission = save_writing_submission(section_attempt, str(task_id), text)
    return {
        "saved_at": timezone.now().isoformat(),
        "task_id": str(task_id),
        "word_count": submission.word_count,
        "remaining_seconds": timer_service.remaining_seconds(section_attempt),
    }


def _grade_objective(attempt: ExamAttempt, section: dict, section_attempt: ExamSectionAttempt) -> dict[str, Any]:
    responses = {
        str(response.question_id): response.value
        for response in ExamResponse.objects.filter(section_attempt=section_attempt)
    }
    graded = scoring.grade_objective_section(section, responses)
    ExamResponse.objects.filter(section_attempt=section_attempt).update(is_correct=False)
    correct_ids = {
        detail["question_id"] for detail in graded["details"] if detail["is_correct"]
    }
    if correct_ids:
        ExamResponse.objects.filter(
            section_attempt=section_attempt, question_id__in=correct_ids
        ).update(is_correct=True)

    exam_type = (
        attempt.metadata.get("custom_config", {}).get("variant")
        or attempt.definition.exam_type
    )
    band = scoring.raw_to_band(
        graded["raw_score"],
        graded["total"],
        skill=section["skill"],
        exam_type=exam_type,
    )
    section_attempt.raw_score = graded["raw_score"]
    section_attempt.total_questions = graded["total"]
    section_attempt.band = band

    # Refresh the personal mistake knowledge base for this section.
    ExamMistake.objects.filter(
        attempt=attempt, skill=section["skill"], question_type__in={
            detail["question_type"] for detail in graded["details"]
        }
    ).delete()
    questions_by_id = {
        str(question["id"]): question for question in scoring.iter_section_questions(section)
    }
    wrong_by_tag: dict[str, list[dict[str, Any]]] = {}
    for detail in graded["details"]:
        question = questions_by_id[detail["question_id"]]
        try:
            from ...models import QuestionTelemetry

            QuestionTelemetry.record_attempt(
                f"exam:{detail['question_id']}", detail["is_correct"]
            )
        except Exception:
            pass
        if detail["is_correct"] or not detail["answered"]:
            continue
        ExamMistake.objects.create(
            attempt=attempt,
            skill=section["skill"],
            question_type=detail["question_type"],
            skill_tag=detail.get("skill_tag", ""),
            prompt=question.get("prompt", ""),
            selected=detail["response"],
            correct=detail["correct"],
            explanation=question.get("explanation", ""),
        )
        wrong_by_tag.setdefault(
            question.get("skill_tag") or detail["question_type"], []
        ).append(detail)

    if attempt.session_key and wrong_by_tag:
        try:
            from ...models import LearnerProfile

            profile = LearnerProfile.get_or_create_for_session(attempt.session_key)
            for skill_tag, rows in list(wrong_by_tag.items())[:8]:
                profile.record_evidence(
                    skill=skill_tag,
                    is_correct=False,
                    subcategory=rows[0]["question_type"],
                    severity="major" if len(rows) > 2 else "minor",
                    selected_answer=str(rows[0]["response"])[:200],
                    correct_answer=str(rows[0]["correct"])[:200],
                    context_summary=(
                        f"{len(rows)} incorrect answer(s) in an examination section."
                    ),
                )
        except Exception:
            pass
    section_attempt.save(
        update_fields=["raw_score", "total_questions", "band"]
    )
    return graded


def _grade_section(attempt: ExamAttempt, section: dict, section_attempt: ExamSectionAttempt) -> dict[str, Any]:
    skill = section.get("skill")
    if skill in {"listening", "reading"}:
        graded = _grade_objective(attempt, section, section_attempt)
        return {
            "raw_score": graded["raw_score"],
            "total": graded["total"],
            "band": section_attempt.band,
            "questions": graded["details"],
            "pending": 0,
        }
    if skill == "writing":
        result = assess_writing_section(section_attempt, section)
        section_attempt.band = result["band"]
        section_attempt.raw_score = None
        section_attempt.save(update_fields=["band", "raw_score"])
        return result
    if skill == "speaking":
        result = assess_speaking_section(section_attempt, section)
        section_attempt.band = result["band"]
        section_attempt.raw_score = None
        section_attempt.save(update_fields=["band", "raw_score"])
        return result
    return {"band": None, "pending": 0}


def _time_spent(section_attempt: ExamSectionAttempt, ended_at) -> int:
    if not section_attempt.started_at:
        return 0
    cap = None
    if section_attempt.deadline_at:
        cap = max(
            0,
            int(
                (section_attempt.deadline_at - section_attempt.started_at).total_seconds()
            ),
        )
    seconds = max(0, int((ended_at - section_attempt.started_at).total_seconds()))
    if cap is not None:
        seconds = min(seconds, cap + 5)
    return max(0, seconds)


@transaction.atomic
def submit_section(
    attempt: ExamAttempt,
    section_key: str,
    *,
    expired: bool = False,
    finalizing: bool = False,
) -> dict[str, Any]:
    attempt = ExamAttempt.objects.select_for_update().get(pk=attempt.pk)
    section, section_attempt = _snapshot_section(attempt, section_key)
    section_attempt = ExamSectionAttempt.objects.select_for_update().get(pk=section_attempt.pk)
    if section_attempt.status in {"submitted", "expired"}:
        return _section_summary(section, section_attempt)
    if attempt.status != "in_progress":
        raise SectionClosed("This examination has already finished.")
    if not expired and section_attempt.deadline_at and timezone.now() >= section_attempt.deadline_at:
        expired = True

    ended_at = timezone.now()
    if section_attempt.started_at is None:
        section_attempt.started_at = ended_at
    graded = _grade_section(attempt, section, section_attempt)
    section_attempt.time_spent_seconds = _time_spent(section_attempt, ended_at)
    section_attempt.status = "expired" if expired else "submitted"
    section_attempt.completed_at = ended_at
    section_attempt.save(
        update_fields=[
            "status",
            "completed_at",
            "time_spent_seconds",
            "band",
            "raw_score",
            "total_questions",
        ]
    )

    next_section = None
    if session_service.strict_navigation(attempt):
        next_section = session_service.unlock_next_section(attempt, section_attempt)
    else:
        next_section = (
            attempt.section_attempts.filter(status="available").order_by("order").first()
        )
    if next_section:
        attempt.current_section_key = next_section.section_key
        attempt.save(update_fields=["current_section_key", "updated_at"])

    if not finalizing and not attempt.section_attempts.exclude(
        status__in={"submitted", "expired"}
    ).exists():
        finalize_attempt(attempt, status="expired" if expired else "completed")
        attempt.refresh_from_db()

    return {
        **_section_summary(section, section_attempt),
        "next_section_key": next_section.section_key if next_section else "",
        "attempt_status": attempt.status,
    }


def _section_summary(section: dict, section_attempt: ExamSectionAttempt) -> dict[str, Any]:
    return {
        "section_key": section.get("key"),
        "skill": section.get("skill"),
        "status": section_attempt.status,
        "raw_score": section_attempt.raw_score,
        "total_questions": section_attempt.total_questions,
        "band": section_attempt.band,
        "time_spent_seconds": section_attempt.time_spent_seconds,
    }


def expire_overdue(attempt: ExamAttempt) -> list[str]:
    """Submit any section whose server deadline has passed."""

    submitted: list[str] = []
    attempt.refresh_from_db()
    if attempt.status != "in_progress":
        return submitted
    for section_attempt in attempt.section_attempts.filter(status="in_progress"):
        if timer_service.is_overdue(section_attempt):
            submit_section(attempt, section_attempt.section_key, expired=True)
            submitted.append(section_attempt.section_key)
    attempt.refresh_from_db()
    if (
        attempt.deadline_at
        and timezone.now() >= attempt.deadline_at
        and attempt.status == "in_progress"
    ):
        submit_exam(attempt, status="expired")
    return submitted


@transaction.atomic
def submit_exam(attempt: ExamAttempt, *, status: str = "completed") -> ExamAttempt:
    """Finalise every remaining section and lock the examination."""

    attempt = ExamAttempt.objects.select_for_update().get(pk=attempt.pk)
    if attempt.status in {"completed", "expired"}:
        return attempt
    if attempt.status != "in_progress":
        return attempt

    for section_attempt in attempt.section_attempts.order_by("order"):
        if section_attempt.status in {"submitted", "expired"}:
            continue
        try:
            submit_section(
                attempt,
                section_attempt.section_key,
                expired=status == "expired",
                finalizing=True,
            )
        except (SectionClosed, SubmissionError):
            continue
    finalize_attempt(attempt, status=status)
    return ExamAttempt.objects.get(pk=attempt.pk)


def finalize_attempt(attempt: ExamAttempt, *, status: str = "completed") -> ExamAttempt:
    """Calculate the persistent result and report once, then lock the attempt."""

    from .analytics import build_result, build_report

    attempt = ExamAttempt.objects.get(pk=attempt.pk)
    if attempt.status in {"completed", "expired"}:
        return attempt
    if attempt.section_attempts.exclude(status__in={"submitted", "expired"}).exists():
        raise SubmissionError("Every section must be submitted before the attempt is finalised.")
    result = build_result(attempt)
    attempt.status = status
    attempt.completed_at = timezone.now()
    attempt.overall_band = result.overall_band
    attempt.bands = result.bands
    attempt.scoring_status = result.scoring_status
    attempt.save(
        update_fields=[
            "status",
            "completed_at",
            "overall_band",
            "bands",
            "scoring_status",
            "updated_at",
        ]
    )
    # Build the report after the attempt is marked complete so its embedded
    # attempt summary and report URL are accurate.
    build_report(attempt, result=result)
    return attempt