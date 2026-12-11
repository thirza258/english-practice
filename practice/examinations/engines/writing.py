"""Writing examination assessment.

Academic Task 1 and General Training Task 1 are assessed for Task Achievement;
Task 2 is assessed for Task Response. Task 2 carries twice the weight of
Task 1 when the section band is calculated, matching IELTS reporting practice.
"""

from __future__ import annotations

import math
import os
from typing import Any

from django.conf import settings
from django.utils import timezone

from ... import nlp
from ...ai import evaluate_exam_writing
from ...models import ExamAssessment, ExamWritingSubmission
from .scoring import average_criteria, confidence_for_skill


WRITING_MIN_SUBMIT_WORDS = int(os.environ.get("WRITING_MIN_SUBMIT_WORDS", "25"))
WRITING_AI_MIN_WORDS = int(os.environ.get("WRITING_AI_MIN_WORDS", "40"))

CRITERION_LABELS = {
    "task_response": "Task Response",
    "task_achievement": "Task Achievement",
    "coherence_cohesion": "Coherence & Cohesion",
    "lexical_resource": "Lexical Resource",
    "grammatical_range": "Grammatical Range & Accuracy",
}


def _ai_enabled() -> bool:
    if os.environ.get("WRITING_AI_ENABLED", "").strip().lower() in {"0", "false", "no", "off"}:
        return False
    if not settings.EXAM_AI_ENABLED:
        return False
    return bool(os.environ.get("OPENROUTER_API_KEY") or os.environ.get("OPENAI_API_KEY"))


def _task_criterion(task: dict) -> str:
    return "task_achievement" if task.get("kind") in {"academic_task1", "gt_task1"} else "task_response"


def _relabel_bands(bands: dict[str, float], task: dict) -> dict[str, float]:
    relabelled = dict(bands)
    if _task_criterion(task) == "task_achievement" and "task_response" in relabelled:
        relabelled["task_achievement"] = relabelled.pop("task_response")
    return relabelled


def _local_feedback(metrics: dict[str, Any], task: dict, notes: list[str]) -> dict[str, Any]:
    from ...services import (
        _local_criterion_comments,
        _local_improvements,
        _local_strengths,
        _merge_vocabulary_upgrades,
    )

    comments = _local_criterion_comments(metrics)
    if _task_criterion(task) == "task_achievement":
        comments["task_achievement"] = comments.pop("task_response")
    return {
        "comments": comments,
        "strengths": _local_strengths(metrics),
        "improvements": _local_improvements(metrics),
        "corrections": [],
        "vocabulary_upgrades": _merge_vocabulary_upgrades([], metrics),
        "structure": [],
        "improved_example": "",
        "notes": notes,
        "assessed_by": "measured",
    }


def _criteria_from_bands(
    *,
    bands: dict[str, float],
    comments: dict[str, str],
    measured_bands: dict[str, float],
    task: dict,
) -> list[dict[str, Any]]:
    criterion_key = _task_criterion(task)
    ordered = [criterion_key, "coherence_cohesion", "lexical_resource", "grammatical_range"]
    return [
        {
            "key": key,
            "label": CRITERION_LABELS[key],
            "band": bands.get(key),
            "comment": comments.get(key, ""),
            "measured_band": measured_bands.get(
                "task_response" if key == "task_achievement" else key
            ),
        }
        for key in ordered
        if key in bands
    ]


def _missing_task_criteria(task: dict) -> list[dict[str, Any]]:
    criterion_key = _task_criterion(task)
    return [
        {
            "key": key,
            "label": CRITERION_LABELS[key],
            "band": 0.0,
            "comment": "No response was submitted for this task.",
            "measured_band": 0.0,
        }
        for key in [criterion_key, "coherence_cohesion", "lexical_resource", "grammatical_range"]
    ]


def assess_writing_section(section_attempt, section: dict, *, force: bool = False) -> dict[str, Any]:
    """Assess every writing task, persisting one ExamAssessment per task."""

    tasks = list((section.get("content") or {}).get("tasks") or [])
    submissions = {
        submission.task_id: submission
        for submission in ExamWritingSubmission.objects.filter(section_attempt=section_attempt)
    }
    warnings: list[str] = []
    task_bands: list[tuple[float, float | None]] = []  # (weight, band)
    pending = 0
    task_results: list[dict[str, Any]] = []

    for task in tasks:
        task_id = str(task.get("id") or f"task{task.get('task_number', 1)}")
        assessment, _ = ExamAssessment.objects.get_or_create(
            section_attempt=section_attempt,
            task_id=task_id,
            defaults={
                "attempt": section_attempt.attempt,
                "skill": "writing",
                "kind": task.get("kind", "task2"),
            },
        )
        if assessment.status == "completed" and not force:
            task_bands.append((_task_weight(task), assessment.band))
            task_results.append(_assessment_result(task, assessment))
            continue

        submission = submissions.get(task_id)
        essay = (submission.text if submission else "").strip()
        if not essay:
            assessment.status = "skipped"
            assessment.criteria = _missing_task_criteria(task)
            assessment.feedback = {
                "notes": ["No response was submitted for this task."],
                "assessed_by": "missing",
            }
            assessment.band = 0.0
            assessment.completed_at = timezone.now()
            assessment.save()
            task_bands.append((_task_weight(task), 0.0))
            task_results.append(_assessment_result(task, assessment))
            continue

        metrics = nlp.analyze_writing(essay, min_words=int(task.get("min_words") or 150))
        local_bands = _relabel_bands(metrics["local_bands"], task)
        ai_report = None
        ai_error = None
        if _ai_enabled() and metrics["word_count"] >= WRITING_AI_MIN_WORDS:
            try:
                ai_report = evaluate_exam_writing(
                    essay=essay,
                    digest=metrics["digest"],
                    local_bands=metrics["local_bands"],
                    task_kind=task.get("kind", "task2"),
                    task_title=task.get("title", ""),
                    task_prompt=task.get("prompt", ""),
                    min_words=int(task.get("min_words") or 150),
                )
            except Exception as exc:  # provider failure: keep the response, mark pending
                ai_error = f"{type(exc).__name__}: {exc}"[:300]

        if ai_report:
            bands = _relabel_bands(ai_report["bands"], task)
            bands, penalty_notes = nlp.apply_length_penalty(
                {"task_response" if key == "task_achievement" else key: value for key, value in bands.items()},
                metrics,
            )
            bands = _relabel_bands(bands, task)
            comments = dict(ai_report["comments"])
            assessment.status = "completed"
            assessment.provider = "openrouter"
            assessment.model = str(ai_report.get("model", ""))
            assessment.band = nlp.overall_band(
                {"task_response" if key == "task_achievement" else key: value for key, value in bands.items()}
            )
            feedback = {
                "task_id": task_id,
                "task_number": task.get("task_number"),
                "task_kind": task.get("kind"),
                "title": task.get("title", ""),
                "prompt": task.get("prompt", ""),
                "essay": essay,
                "word_count": metrics["word_count"],
                "min_words": int(task.get("min_words") or 150),
                "strengths": ai_report["strengths"],
                "improvements": ai_report["improvements"],
                "corrections": ai_report["corrections"],
                "vocabulary_upgrades": ai_report["vocabulary_upgrades"],
                "structure": ai_report.get("structure", []),
                "improved_example": ai_report.get("improved_example", ""),
                "notes": penalty_notes,
                "assessed_by": "examiner",
                "model": assessment.model,
                "metrics": _public_metrics(metrics),
            }
        elif settings.EXAM_REQUIRE_AI_FOR_WRITING and _ai_enabled():
            assessment.status = "pending"
            assessment.error = ai_error or "AI examiner unavailable."
            assessment.provisional_bands = local_bands
            assessment.criteria = [
                {
                    "key": _task_criterion(task) if index == 0 else key,
                    "label": CRITERION_LABELS[_task_criterion(task) if index == 0 else key],
                    "band": None,
                    "comment": "Awaiting examiner assessment.",
                    "measured_band": local_bands.get(
                        "task_response" if key == "task_achievement" else key
                    ),
                }
                for index, key in enumerate(
                    ["task_response", "coherence_cohesion", "lexical_resource", "grammatical_range"]
                )
            ]
            assessment.band = None
            feedback = {
                "task_id": task_id,
                "essay": essay,
                "word_count": metrics["word_count"],
                "notes": [
                    "Your response was saved. The AI examiner is temporarily unavailable, "
                    "so the band is pending and will be recalculated when it returns."
                ],
                "assessed_by": "pending",
                "metrics": _public_metrics(metrics),
            }
            pending += 1
            task_bands.append((_task_weight(task), None))
            warnings.append("Writing assessment is pending; retry from the report page.")
            assessment.feedback = feedback
            assessment.provisional_bands = local_bands
            assessment.completed_at = timezone.now()
            assessment.save()
            task_results.append(_assessment_result(task, assessment))
            continue
        else:
            bands = _relabel_bands(metrics["local_bands"], task)
            penalty_input = {
                "task_response" if key == "task_achievement" else key: value
                for key, value in bands.items()
            }
            penalised, penalty_notes = nlp.apply_length_penalty(penalty_input, metrics)
            bands = _relabel_bands(penalised, task)
            notes = list(penalty_notes)
            if ai_error:
                notes.append(
                    "The AI examiner could not be reached, so a deterministic measured "
                    "estimate is shown. It measures language form, not relevance or ideas."
                )
            elif not _ai_enabled():
                notes.append(
                    "No AI examiner is configured. This is a measured estimate based on "
                    "length, vocabulary, structure and cohesion; it cannot judge how well "
                    "the answer addresses the task."
                )
            assessment.status = "local_estimate"
            assessment.provider = "measured"
            assessment.error = ai_error or ""
            assessment.band = nlp.overall_band(
                {
                    "task_response" if key == "task_achievement" else key: value
                    for key, value in bands.items()
                }
            )
            local = _local_feedback(metrics, task, notes)
            feedback = {
                "task_id": task_id,
                "task_number": task.get("task_number"),
                "task_kind": task.get("kind"),
                "title": task.get("title", ""),
                "prompt": task.get("prompt", ""),
                "essay": essay,
                "word_count": metrics["word_count"],
                "min_words": int(task.get("min_words") or 150),
                "strengths": local["strengths"],
                "improvements": local["improvements"],
                "corrections": [],
                "vocabulary_upgrades": local["vocabulary_upgrades"],
                "structure": [],
                "improved_example": "",
                "notes": notes,
                "assessed_by": "measured",
                "metrics": _public_metrics(metrics),
            }
            comments = local["comments"]

        assessment.criteria = _criteria_from_bands(
            bands=bands,
            comments=comments,
            measured_bands=metrics["local_bands"],
            task=task,
        )
        assessment.feedback = feedback
        assessment.provisional_bands = local_bands
        assessment.completed_at = timezone.now()
        if ai_error:
            assessment.error = ai_error
        assessment.save()
        task_bands.append((_task_weight(task), assessment.band))
        task_results.append(_assessment_result(task, assessment))

    if not tasks:
        raise ValueError("The writing section has no tasks.")

    if pending:
        section_band = None
    else:
        weighted = [
            (weight, band)
            for weight, band in task_bands
            if band is not None
        ]
        total_weight = sum(weight for weight, _ in weighted)
        if total_weight:
            raw = sum(weight * band for weight, band in weighted) / total_weight
            section_band = max(0.0, min(9.0, math.floor(raw * 2 + 0.5) / 2))
        else:
            section_band = None

    aggregate = _aggregate_criteria(task_results)
    try:
        from ...models import LearnerProfile

        session_key = section_attempt.attempt.session_key
        if session_key:
            profile = LearnerProfile.get_or_create_for_session(session_key)
            profile.writing_profile = {
                row["key"]: row["band"]
                for row in aggregate
                if row.get("band") is not None
            }
            profile.save(update_fields=["writing_profile", "updated_at"])
    except Exception:
        pass

    return {
        "band": section_band,
        "pending": pending,
        "tasks": task_results,
        "warnings": warnings,
        "criteria": aggregate,
        "confidence": confidence_for_skill(
            "writing",
            assessed_by=(
                "examiner"
                if any(task.get("assessed_by") == "examiner" for task in task_results)
                else "measured"
            ),
        ),
    }


def _task_weight(task: dict) -> float:
    return 2.0 if task.get("kind") == "task2" or task.get("task_number") == 2 else 1.0


def _public_metrics(metrics: dict[str, Any]) -> dict[str, Any]:
    return {
        "word_count": metrics.get("word_count"),
        "paragraph_count": metrics.get("paragraph_count"),
        "average_sentence_length": metrics.get("average_sentence_length"),
        "complex_sentence_ratio": round(metrics.get("complex_sentence_ratio", 0), 2),
        "beyond_core_ratio": round(metrics.get("beyond_core_ratio", 0), 2),
        "overused_words": metrics.get("overused_words", [])[:5],
    }


def _assessment_result(task: dict, assessment: ExamAssessment) -> dict[str, Any]:
    return {
        "task_id": assessment.task_id,
        "task_number": task.get("task_number"),
        "task_kind": task.get("kind"),
        "title": task.get("title", ""),
        "status": assessment.status,
        "band": assessment.band,
        "criteria": assessment.criteria,
        "feedback": assessment.feedback,
        "assessed_by": (assessment.feedback or {}).get("assessed_by", ""),
    }


def _aggregate_criteria(task_results: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Average criteria across tasks, weighting Task 2 twice."""

    grouped: dict[str, list[tuple[float, float | None]]] = {}
    for task in task_results:
        weight = 2.0 if task.get("task_kind") == "task2" else 1.0
        for criterion in task.get("criteria") or []:
            grouped.setdefault(criterion["key"], []).append((weight, criterion.get("band")))
    rows = []
    for key, values in grouped.items():
        numeric = [(weight, band) for weight, band in values if band is not None]
        total = sum(weight for weight, _ in numeric)
        band = (
            round(sum(weight * band for weight, band in numeric) / total * 2) / 2
            if total
            else None
        )
        rows.append(
            {
                "key": key,
                "label": CRITERION_LABELS.get(key, key),
                "band": band,
                "comment": "",
                "measured_band": None,
            }
        )
    order = {
        "task_achievement": 0,
        "task_response": 0,
        "coherence_cohesion": 1,
        "lexical_resource": 2,
        "grammatical_range": 3,
    }
    rows.sort(key=lambda row: order.get(row["key"], 9))
    return rows


def save_writing_submission(section_attempt, task_id: str, text: str) -> ExamWritingSubmission:
    words = nlp.WORD_RE.findall(text)
    submission, _ = ExamWritingSubmission.objects.update_or_create(
        section_attempt=section_attempt,
        task_id=task_id,
        defaults={"text": text, "word_count": len(words)},
    )
    return submission