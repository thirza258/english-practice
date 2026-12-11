"""Empirical question-difficulty calibration.

Authored difficulty is never overwritten automatically. The command records the
observed accuracy next to each question so content reviewers can recalibrate
items that behave much harder or easier than intended.
"""

from __future__ import annotations

from typing import Any

from django.utils import timezone

from ..models import ExamQuestion, ExamVersion, QuestionTelemetry


def calibrate_version(version: ExamVersion, *, minimum_attempts: int = 5) -> dict[str, Any]:
    questions = list(
        ExamQuestion.objects.filter(group__section__version=version).order_by(
            "question_number"
        )
    )
    telemetry = {
        row.question_id: row
        for row in QuestionTelemetry.objects.filter(
            question_id__in=[f"exam:{question.pk}" for question in questions]
        )
    }
    rows = []
    changed = 0
    for question in questions:
        observed = telemetry.get(f"exam:{question.pk}")
        if observed is None or observed.attempts < minimum_attempts:
            continue
        expected = {"beginner": 0.75, "intermediate": 0.6, "advanced": 0.45}.get(
            question.difficulty, 0.6
        )
        gap = round(expected - observed.accuracy, 3)
        metadata = dict(question.metadata or {})
        metadata["calibration"] = {
            "attempts": observed.attempts,
            "accuracy": observed.accuracy,
            "expected_accuracy": expected,
            "gap": gap,
            "suggested_difficulty": (
                "advanced"
                if observed.accuracy < 0.35
                else "beginner"
                if observed.accuracy > 0.85
                else question.difficulty
            ),
            "calibrated_at": timezone.now().isoformat(),
        }
        question.metadata = metadata
        # Calibration metadata is derived telemetry, not authored content. The
        # queryset update records it without rewriting the frozen question.
        ExamQuestion.objects.filter(pk=question.pk).update(metadata=metadata)
        changed += 1
        rows.append(
            {
                "question_id": question.pk,
                "number": question.question_number,
                "authored": question.difficulty,
                "accuracy": observed.accuracy,
                "attempts": observed.attempts,
                "suggested": metadata["calibration"]["suggested_difficulty"],
            }
        )
    return {
        "version": version.pk,
        "questions": len(questions),
        "calibrated": changed,
        "rows": rows,
    }