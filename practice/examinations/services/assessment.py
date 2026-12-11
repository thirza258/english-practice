"""Assessment retry service."""

from __future__ import annotations

from ..models import ExamAttempt, ExamAssessment
from .analytics import retry_pending_assessments


def pending_assessments(attempt: ExamAttempt):
    return ExamAssessment.objects.filter(
        attempt=attempt, status__in={"pending", "failed"}
    ).order_by("section_attempt__order", "task_id")


def retry(attempt: ExamAttempt) -> dict:
    return retry_pending_assessments(attempt)