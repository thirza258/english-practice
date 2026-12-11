"""Results, persistent reports, performance analytics and recommendations."""

from __future__ import annotations

from collections import defaultdict
from datetime import timedelta
from typing import Any

from django.db.models import Count
from django.urls import reverse
from django.utils import timezone

from ..engines import scoring
from ..engines.speaking import assess_speaking_section
from ..engines.writing import assess_writing_section
from ..models import (
    ExamAssessment,
    ExamAttempt,
    ExamMistake,
    ExamReport,
    ExamResponse,
    ExamResult,
    ExamSpeakingRecording,
    ExamWritingSubmission,
)
from ..serializers import attempt_summary, section_review


SKILL_LABELS = {
    "listening": "Listening",
    "reading": "Reading",
    "writing": "Writing",
    "speaking": "Speaking",
}

SKILL_COURSES = {
    "listening": ("ielts-listening", "How to ace IELTS Listening"),
    "reading": ("ielts-reading", "How to ace IELTS Reading"),
    "writing": ("ielts-writing", "How to ace IELTS Writing"),
    "speaking": ("ielts-speaking", "How to ace IELTS Speaking"),
}

LESSON_BY_TAG = {
    "listening_form_completion": "listening-for-details",
    "listening_note_completion": "listening-for-details",
    "listening_flow_chart": "listening-qualified-claims",
    "listening_multiple_choice": "listening-follow-decisions",
    "listening_matching": "listening-follow-decisions",
    "listening_matching_features": "listening-qualified-claims",
    "listening_short_answer": "listening-predict-and-check",
    "reading_true_false_not_given": "reading-for-evidence",
    "reading_yes_no_not_given": "reading-evaluate-an-argument",
    "reading_matching_headings": "reading-paraphrases-and-headings",
    "reading_matching_information": "reading-paraphrases-and-headings",
    "reading_matching_features": "reading-paraphrases-and-headings",
    "reading_matching_sentence_endings": "reading-completion-and-word-limits",
    "reading_sentence_completion": "reading-completion-and-word-limits",
    "reading_summary_completion": "reading-completion-and-word-limits",
    "reading_diagram_labelling": "reading-completion-and-word-limits",
    "reading_short_answer": "reading-locate-before-answering",
    "reading_multiple_choice": "reading-evaluate-an-argument",
}

SECTION_TAG_LABELS = {
    "listening_section_1": "Listening Section 1 (everyday conversation)",
    "listening_section_2": "Listening Section 2 (everyday monologue)",
    "listening_section_3": "Listening Section 3 (training discussion)",
    "listening_section_4": "Listening Section 4 (academic lecture)",
}

SECTION_TAG_LESSONS = {
    "listening_section_1": "listening-for-details",
    "listening_section_2": "listening-follow-decisions",
    "listening_section_3": "listening-follow-decisions",
    "listening_section_4": "listening-qualified-claims",
}


def _group_questions(section: dict):
    """Yield (section_tag, question) for every objective question."""

    for group in section.get("groups", []):
        for question in group.get("questions", []):
            yield group.get("skill_tag", ""), question
    for passage in section.get("passages", []):
        for group in passage.get("groups", []):
            for question in group.get("questions", []):
                yield group.get("skill_tag", ""), question


def _section_attempt(attempt: ExamAttempt, key: str):
    return attempt.section_attempts.filter(section_key=key).first()


def _writing_criteria(attempt: ExamAttempt) -> list[dict[str, Any]]:
    assessments = ExamAssessment.objects.filter(
        attempt=attempt, skill="writing"
    ).order_by("task_id")
    grouped: dict[str, list[tuple[float, float | None]]] = defaultdict(list)
    for assessment in assessments:
        weight = 2.0 if assessment.kind == "task2" else 1.0
        for criterion in assessment.criteria or []:
            grouped[criterion.get("key", "")].append((weight, criterion.get("band")))
    rows = []
    for key, values in grouped.items():
        numeric = [(weight, band) for weight, band in values if band is not None]
        total = sum(weight for weight, _ in numeric)
        rows.append(
            {
                "key": key,
                "label": criterion_label(key),
                "band": (
                    round(sum(weight * band for weight, band in numeric) / total * 2) / 2
                    if total
                    else None
                ),
            }
        )
    return sorted(rows, key=lambda row: row["key"])


def _speaking_criteria(attempt: ExamAttempt) -> list[dict[str, Any]]:
    assessment = ExamAssessment.objects.filter(
        attempt=attempt, skill="speaking", task_id="speaking_overall"
    ).first()
    return [
        {
            "key": criterion.get("key"),
            "label": criterion.get("label"),
            "band": criterion.get("band"),
            "comment": criterion.get("comment", ""),
        }
        for criterion in (assessment.criteria if assessment else [])
    ]


def criterion_label(key: str) -> str:
    return {
        "task_response": "Task Response",
        "task_achievement": "Task Achievement",
        "coherence_cohesion": "Coherence & Cohesion",
        "lexical_resource": "Lexical Resource",
        "grammatical_range": "Grammatical Range & Accuracy",
        "fluency": "Fluency & Coherence",
        "pronunciation": "Pronunciation",
    }.get(key, key.replace("_", " ").title())


def build_result(attempt: ExamAttempt) -> ExamResult:
    """Calculate and persist the deterministic examination result."""

    snapshot = attempt.version.content_snapshot or {}
    sections = snapshot.get("sections") or []
    bands: dict[str, float | None] = {}
    raw_scores: dict[str, Any] = {}
    time_spent: dict[str, int] = {}
    skill_performance: dict[str, Any] = {}
    type_performance: dict[tuple[str, str, str], dict[str, int]] = {}
    section_tag_performance: dict[tuple[str, str], dict[str, int]] = {}
    answered = unanswered = incorrect = total = 0
    pending_assessments = 0
    confidence: dict[str, dict[str, str]] = {}
    conversion_versions: dict[str, str] = {}

    for section in sections:
        key = section.get("key")
        skill = section.get("skill")
        section_attempt = _section_attempt(attempt, key)
        if section_attempt is None:
            continue
        time_spent[skill] = section_attempt.time_spent_seconds
        if skill in {"listening", "reading"}:
            answered_here = 0
            correct_here = 0
            for section_tag, question in _group_questions(section):
                question_id = str(question.get("id"))
                response = ExamResponse.objects.filter(
                    section_attempt=section_attempt, question_id=question_id
                ).first()
                total += 1
                if response and scoring.question_answer_value(response.value):
                    answered_here += 1
                else:
                    unanswered += 1
                is_correct = bool(response and response.is_correct)
                if is_correct:
                    correct_here += 1
                elif response and scoring.question_answer_value(response.value):
                    incorrect += 1
                for bucket, bucket_key in (
                    (type_performance, (skill, question.get("type", ""), question.get("skill_tag", ""))),
                    (section_tag_performance, (skill, section_tag)),
                ):
                    row = bucket.setdefault(
                        bucket_key, {"asked": 0, "correct": 0}
                    )
                    row["asked"] += 1
                    row["correct"] += int(is_correct)
            answered += answered_here
            raw_scores[skill] = {
                "raw": section_attempt.raw_score,
                "total": section_attempt.total_questions,
            }
            bands[skill] = section_attempt.band
            confidence[skill] = scoring.confidence_for_skill(skill)
            conversion_versions[skill] = scoring.CONVERSION_TABLE_VERSION
            skill_performance[skill] = {
                "band": section_attempt.band,
                "raw_score": section_attempt.raw_score,
                "total": section_attempt.total_questions,
                "answered": answered_here,
                "accuracy": round(correct_here / section_attempt.total_questions * 100)
                if section_attempt.total_questions
                else 0,
                "status": section_attempt.status,
            }
        elif skill == "writing":
            tasks = (section.get("content") or {}).get("tasks") or []
            total += len(tasks)
            submissions = ExamWritingSubmission.objects.filter(section_attempt=section_attempt)
            submitted_ids = {
                submission.task_id
                for submission in submissions
                if submission.text.strip()
            }
            answered += len(submitted_ids)
            unanswered += max(0, len(tasks) - len(submitted_ids))
            assessments = ExamAssessment.objects.filter(section_attempt=section_attempt)
            pending_assessments += assessments.filter(
                status__in={"pending", "failed"}
            ).count()
            raw_scores["writing"] = {"tasks": len(tasks)}
            bands["writing"] = section_attempt.band
            confidence["writing"] = scoring.confidence_for_skill(
                "writing",
                assessed_by=(
                    "examiner"
                    if assessments.filter(status="completed").exists()
                    else "measured"
                ),
            )
            skill_performance["writing"] = {
                "band": section_attempt.band,
                "tasks_submitted": len(submitted_ids),
                "tasks_total": len(tasks),
                "criteria": _writing_criteria(attempt),
                "status": section_attempt.status,
            }
        elif skill == "speaking":
            total += 1
            recordings = ExamSpeakingRecording.objects.filter(
                section_attempt=section_attempt
            )
            has_response = recordings.exists() or bool(
                ExamAssessment.objects.filter(
                    section_attempt=section_attempt, task_id="speaking_overall"
                )
                .exclude(status="skipped")
                .exists()
            )
            answered += int(has_response)
            unanswered += int(not has_response)
            assessment = ExamAssessment.objects.filter(
                section_attempt=section_attempt, task_id="speaking_overall"
            ).first()
            if assessment and assessment.status in {"pending", "failed"}:
                pending_assessments += 1
            raw_scores["speaking"] = {"parts": len((section.get("content") or {}).get("parts") or [])}
            bands["speaking"] = section_attempt.band
            confidence["speaking"] = scoring.confidence_for_skill(
                "speaking",
                assessed_by=(assessment.feedback or {}).get("assessed_by", "")
                if assessment
                else "",
            )
            skill_performance["speaking"] = {
                "band": section_attempt.band,
                "criteria": _speaking_criteria(attempt),
                "limited_assessment": bool(
                    assessment and (assessment.feedback or {}).get("limited_assessment")
                ),
                "status": section_attempt.status,
            }

    overall = scoring.overall_band(bands) if bands else None
    if pending_assessments:
        scoring_status = "partial" if any(value is not None for value in bands.values()) else "pending"
    else:
        scoring_status = "complete"

    rows = [
        {
            "skill": skill,
            "question_type": question_type,
            "skill_tag": skill_tag,
            "asked": row["asked"],
            "correct": row["correct"],
            "accuracy": round(row["correct"] / row["asked"] * 100) if row["asked"] else 0,
        }
        for (skill, question_type, skill_tag), row in type_performance.items()
    ]
    rows.sort(key=lambda row: (row["skill"], row["accuracy"], -row["asked"]))
    section_rows = [
        {
            "skill": skill,
            "section_tag": section_tag,
            "label": SECTION_TAG_LABELS.get(section_tag, section_tag),
            "asked": row["asked"],
            "correct": row["correct"],
            "accuracy": round(row["correct"] / row["asked"] * 100) if row["asked"] else 0,
        }
        for (skill, section_tag), row in section_tag_performance.items()
    ]
    bands_present = [band for band in bands.values() if band is not None]
    ranked = sorted(
        [
            {"skill": skill, "label": SKILL_LABELS.get(skill, skill), "band": band}
            for skill, band in bands.items()
            if band is not None
        ],
        key=lambda row: (-row["band"], row["skill"]),
    )
    strongest = ranked[:2]
    weakest = list(reversed(ranked))[:2]

    result, _ = ExamResult.objects.update_or_create(
        attempt=attempt,
        defaults={
            "overall_band": overall,
            "bands": bands,
            "raw_scores": raw_scores,
            "answered_count": answered,
            "unanswered_count": unanswered,
            "incorrect_count": incorrect,
            "total_questions": total,
            "time_spent": time_spent,
            "question_type_performance": rows,
            "skill_performance": skill_performance,
            "strongest": strongest,
            "weakest": weakest,
            "confidence": confidence,
            "scoring_status": scoring_status,
            "conversion_versions": conversion_versions,
            "generated_at": timezone.now(),
        },
    )
    # Store section-level accuracy on the result for recurring weakness analysis.
    result.skill_performance = {
        **result.skill_performance,
        "_section_performance": section_rows,
    }
    result.save(update_fields=["skill_performance"])
    return result


def _result_payload(result: ExamResult) -> dict[str, Any]:
    return {
        "overall_band": result.overall_band,
        "bands": result.bands,
        "raw_scores": result.raw_scores,
        "answered_count": result.answered_count,
        "unanswered_count": result.unanswered_count,
        "incorrect_count": result.incorrect_count,
        "total_questions": result.total_questions,
        "time_spent": result.time_spent,
        "question_type_performance": result.question_type_performance,
        "skill_performance": {
            key: value
            for key, value in result.skill_performance.items()
            if not key.startswith("_")
        },
        "section_performance": result.skill_performance.get("_section_performance", []),
        "strongest": result.strongest,
        "weakest": result.weakest,
        "confidence": result.confidence,
        "scoring_status": result.scoring_status,
        "conversion_versions": result.conversion_versions,
        "estimated": True,
        "disclaimer": (
            "Estimated IELTS performance for practice. These are not official "
            "IELTS scores. Band conversions vary slightly between test versions."
        ),
    }


# -----------------------------------------------------------------------------
# RECOMMENDATIONS
# -----------------------------------------------------------------------------

def _course_url(skill: str) -> str:
    slug, _ = SKILL_COURSES.get(skill, ("courses", ""))
    return reverse("practice:course-detail", args=[slug])


def _lesson_url(skill: str, tag: str) -> str:
    lesson = LESSON_BY_TAG.get(tag) or SECTION_TAG_LESSONS.get(tag)
    if lesson:
        return reverse(
            "practice:course-lesson",
            args=[SKILL_COURSES.get(skill, ("ielts-reading", ""))[0], lesson],
        )
    return _course_url(skill)


def _practice_url(skill: str, level: str = "intermediate") -> str:
    if skill == "writing":
        return f"{reverse('practice:test')}?mode=writing&level={level}"
    if skill == "reading":
        return f"{reverse('practice:test')}?mode=paragraph&level={level}"
    return f"{reverse('practice:test')}?mode=sentence&level={level}"


def _priority_skill(result: ExamResult) -> str | None:
    candidates = [
        (value.get("band"), skill)
        for skill, value in (result.skill_performance or {}).items()
        if isinstance(value, dict) and value.get("band") is not None
    ]
    if candidates:
        return min(candidates, key=lambda item: (item[0], item[1]))[1]
    weakest = result.weakest or []
    return weakest[0].get("skill") if weakest else None


def _recurring_weaknesses(attempt: ExamAttempt) -> list[dict[str, Any]]:
    previous = (
        ExamResult.objects.filter(
            attempt__definition=attempt.definition,
            attempt__status="completed",
        )
        .exclude(attempt=attempt)
        .order_by("-generated_at")[:8]
    )
    current = ExamResult.objects.filter(attempt=attempt).first()
    results = ([current] if current else []) + list(previous)
    if not results:
        return []

    aggregates: dict[tuple[str, str], dict[str, Any]] = {}
    for result in results:
        for section_row in result.skill_performance.get("_section_performance", []):
            key = (section_row["skill"], section_row["section_tag"])
            row = aggregates.setdefault(
                key,
                {
                    "skill": section_row["skill"],
                    "section_tag": section_row["section_tag"],
                    "label": section_row.get("label", section_row["section_tag"]),
                    "attempts": 0,
                    "asked": 0,
                    "correct": 0,
                },
            )
            row["attempts"] += 1
            row["asked"] += section_row.get("asked", 0)
            row["correct"] += section_row.get("correct", 0)

    weaknesses = []
    for row in aggregates.values():
        if row["asked"] < 3:
            continue
        accuracy = round(row["correct"] / row["asked"] * 100)
        if accuracy < 65 and row["attempts"] >= 2:
            weaknesses.append(
                {
                    **row,
                    "accuracy": accuracy,
                    "message": (
                        f"You consistently score {accuracy}% in {row['label']} across "
                        f"{row['attempts']} attempt(s). Target the relevant lesson and "
                        "retest this section."
                    ),
                    "lesson_url": _lesson_url(row["skill"], row["section_tag"]),
                }
            )
    weaknesses.sort(key=lambda item: (item["accuracy"], -item["asked"]))
    return weaknesses[:5]


def _type_recommendations(result: ExamResult) -> list[dict[str, Any]]:
    recommendations = []
    for row in result.question_type_performance or []:
        if row["asked"] < 2 or row["accuracy"] >= 70:
            continue
        recommendations.append(
            {
                "skill": row["skill"],
                "question_type": row["question_type"],
                "accuracy": row["accuracy"],
                "message": (
                    f"{row['question_type'].replace('_', ' ').title()} accuracy is "
                    f"{row['accuracy']}%. Practise this question type with a worked "
                    "example and a timed set."
                ),
                "lesson_url": _lesson_url(row["skill"], row.get("skill_tag", "")),
            }
        )
    recommendations.sort(key=lambda item: item["accuracy"])
    return recommendations[:6]


def build_recommendations(attempt: ExamAttempt, result: ExamResult) -> dict[str, Any]:
    priority = _priority_skill(result)
    priority_band = (
        (result.skill_performance.get(priority) or {}).get("band") if priority else None
    )
    target = min(9.0, (priority_band or 6.0) + 0.5)
    recurring = _recurring_weaknesses(attempt)
    type_recommendations = _type_recommendations(result)

    steps: list[dict[str, Any]] = []
    if priority:
        course_slug, course_title = SKILL_COURSES.get(priority, ("", ""))
        steps.append(
            {
                "title": f"Strengthen {SKILL_LABELS.get(priority, priority)}",
                "detail": (
                    f"Work through {course_title}, focusing on the lessons linked to "
                    "the weakest question types in this report."
                ),
                "url": _course_url(priority),
            }
        )
        if priority in {"writing", "speaking"}:
            criteria = (result.skill_performance.get(priority) or {}).get("criteria") or []
            weakest_criterion = min(
                (criterion for criterion in criteria if criterion.get("band") is not None),
                key=lambda criterion: criterion["band"],
                default=None,
            )
            if weakest_criterion:
                steps.append(
                    {
                        "title": f"Raise {weakest_criterion['label']}",
                        "detail": (
                            f"Your lowest criterion is {weakest_criterion['label']} "
                            f"(Band {weakest_criterion['band']:.1f}). Practise one "
                            "focused response and review the criterion comments."
                        ),
                        "url": _course_url(priority),
                    }
                )
        steps.append(
            {
                "title": "Targeted timed practice",
                "detail": (
                    "Complete a shorter timed set on the weakest question types, then "
                    "review every wrong answer before retaking."
                ),
                "url": _practice_url(priority, attempt.difficulty),
            }
        )
        steps.append(
            {
                "title": f"Retake the {SKILL_LABELS.get(priority, priority)} examination",
                "detail": (
                    f"Retake the single-skill examination and compare the new score with "
                    f"this attempt. Target Band {target:.1f}."
                ),
                "url": reverse("practice:exam-centre"),
            }
        )

    return {
        "priority_skill": priority,
        "priority_label": SKILL_LABELS.get(priority, priority or ""),
        "current_band": priority_band,
        "target_band": target,
        "headline": (
            f"Improve {SKILL_LABELS.get(priority, 'your weakest skill')} from "
            f"Band {priority_band:.1f} to {target:.1f}"
            if priority and priority_band is not None
            else "Build a balanced improvement plan"
        ),
        "steps": steps,
        "question_types": type_recommendations,
        "recurring_weaknesses": recurring,
        "links": {
            "courses": reverse("practice:courses"),
            "daily_challenge": f"{reverse('practice:landing')}#daily-challenge",
            "writing_practice": _practice_url("writing", attempt.difficulty),
            "sentence_practice": _practice_url("listening", attempt.difficulty),
            "paragraph_practice": _practice_url("reading", attempt.difficulty),
            "vocabulary": f"{reverse('practice:landing')}#daily-challenge",
            "tutor": reverse("practice:tutor"),
            "exam_centre": reverse("practice:exam-centre"),
        },
        "generated_at": timezone.now().isoformat(),
    }


# -----------------------------------------------------------------------------
# REPORT
# -----------------------------------------------------------------------------

def _unanswered_and_incorrect(sections_review: list[dict[str, Any]]) -> tuple[list, list]:
    unanswered = []
    incorrect = []
    for section in sections_review:
        for question in section.get("questions", []):
            target = unanswered if not question.get("answered") else incorrect
            if question.get("answered") and question.get("is_correct"):
                continue
            target.append(
                {
                    "section": section.get("title") or section.get("key"),
                    "number": question.get("number"),
                    "prompt": question.get("prompt", ""),
                    "learner_answer": question.get("learner_answer"),
                    "correct_answer": question.get("correct_answer"),
                    "skill_tag": question.get("skill_tag", ""),
                }
            )
    return unanswered, incorrect


def build_report(attempt: ExamAttempt, *, result: ExamResult | None = None) -> ExamReport:
    result = result or build_result(attempt)
    snapshot = attempt.version.content_snapshot or {}
    sections_review = [
        section_review(attempt, section)
        for section in sorted(
            snapshot.get("sections") or [], key=lambda item: item.get("order", 0)
        )
    ]
    for section in sections_review:
        for question in section.get("questions", []):
            question["recommended_url"] = _lesson_url(
                section.get("skill", ""), question.get("skill_tag", "")
            )
    unanswered, incorrect = _unanswered_and_incorrect(sections_review)
    recommendations = build_recommendations(attempt, result)
    payload = {
        "attempt": attempt_summary(attempt),
        "result": _result_payload(result),
        "sections": sections_review,
        "writing_criteria": _writing_criteria(attempt),
        "speaking_criteria": _speaking_criteria(attempt),
        "unanswered_questions": unanswered,
        "incorrect_answers": incorrect,
        "recommendations": recommendations,
        "integrity": {
            "estimated": True,
            "objective_grading": "Deterministic server-side grading.",
            "writing_assessment": (
                "AI examiner when available; otherwise a clearly labelled measured estimate."
            ),
            "speaking_assessment": (
                "Transcript-based. Pronunciation is unassessed because no acoustic "
                "model is configured."
            ),
        },
    }
    report, _ = ExamReport.objects.update_or_create(
        attempt=attempt,
        defaults={
            "payload": payload,
            "recommendations": recommendations,
            "generated_at": timezone.now(),
        },
    )
    return report


def retry_pending_assessments(attempt: ExamAttempt) -> dict[str, Any]:
    """Safely retry writing/speaking assessments without losing responses."""

    snapshot = attempt.version.content_snapshot or {}
    retried = 0
    for section in snapshot.get("sections") or []:
        section_attempt = _section_attempt(attempt, section.get("key"))
        if section_attempt is None:
            continue
        pending = ExamAssessment.objects.filter(
            section_attempt=section_attempt, status__in={"pending", "failed"}
        ).exists()
        if not pending:
            continue
        retried += 1
        if section.get("skill") == "writing":
            outcome = assess_writing_section(section_attempt, section, force=True)
            section_attempt.band = outcome["band"]
        elif section.get("skill") == "speaking":
            outcome = assess_speaking_section(section_attempt, section, force=True)
            section_attempt.band = outcome["band"]
        section_attempt.save(update_fields=["band"])

    result = build_result(attempt)
    build_report(attempt, result=result)
    attempt.overall_band = result.overall_band
    attempt.bands = result.bands
    attempt.scoring_status = result.scoring_status
    attempt.save(
        update_fields=["overall_band", "bands", "scoring_status", "updated_at"]
    )
    return {
        "retried_sections": retried,
        "overall_band": result.overall_band,
        "bands": result.bands,
        "scoring_status": result.scoring_status,
    }


# -----------------------------------------------------------------------------
# HISTORY / DASHBOARD / ANALYTICS
# -----------------------------------------------------------------------------

def owner_attempts(user, session_key: str, *, completed_only: bool = True):
    queryset = ExamAttempt.objects.select_related("definition", "version")
    if user is not None and user.is_authenticated:
        queryset = queryset.filter(user=user)
    else:
        queryset = queryset.filter(user__isnull=True, session_key=session_key)
    if completed_only:
        queryset = queryset.filter(status__in={"completed", "expired"})
    return queryset.order_by("-started_at")


def dashboard_data(user, session_key: str) -> dict[str, Any]:
    attempts = list(owner_attempts(user, session_key))
    scores = [attempt.overall_band for attempt in attempts if attempt.overall_band is not None]
    best = max(scores) if scores else None
    average = round(sum(scores) / len(scores), 1) if scores else None

    latest = attempts[0] if attempts else None
    latest_result = ExamResult.objects.filter(attempt=latest).first() if latest else None
    streak = _attempt_streak(attempts)
    skill_progression = _skill_progression(attempts[:10])
    weakness = _weakness_analysis(attempts[:10])

    return {
        "attempts": attempts,
        "attempt_count": len(attempts),
        "best_overall": best,
        "average_overall": average,
        "latest": latest,
        "latest_result": latest_result,
        "streak": streak,
        "skill_progression": skill_progression,
        "weakness": weakness,
        "recommended_practice": (latest_result and build_recommendations(latest, latest_result)) or None,
    }


def _attempt_streak(attempts: list[ExamAttempt]) -> int:
    days = sorted(
        {
            timezone.localtime(attempt.completed_at).date()
            for attempt in attempts
            if attempt.completed_at
        },
        reverse=True,
    )
    if not days:
        return 0
    today = timezone.localdate()
    if days[0] not in {today, today - timedelta(days=1)}:
        return 0
    streak = 1
    for previous, current in zip(days, days[1:]):
        if previous - current == timedelta(days=1):
            streak += 1
        else:
            break
    return streak


def _skill_progression(attempts: list[ExamAttempt]) -> list[dict[str, Any]]:
    rows = []
    for attempt in reversed(attempts):
        rows.append(
            {
                "attempt_id": str(attempt.pk),
                "date": attempt.completed_at.isoformat() if attempt.completed_at else "",
                "overall": attempt.overall_band,
                "bands": attempt.bands,
            }
        )
    return rows


def _weakness_analysis(attempts: list[ExamAttempt]) -> dict[str, Any] | None:
    aggregates: dict[str, dict[str, Any]] = {}
    for attempt in attempts:
        result = ExamResult.objects.filter(attempt=attempt).first()
        if not result:
            continue
        for row in result.question_type_performance or []:
            key = row["question_type"]
            entry = aggregates.setdefault(
                key,
                {
                    "question_type": key,
                    "skill": row["skill"],
                    "asked": 0,
                    "correct": 0,
                },
            )
            entry["asked"] += row["asked"]
            entry["correct"] += row["correct"]
    ranked = []
    for entry in aggregates.values():
        if not entry["asked"]:
            continue
        entry["accuracy"] = round(entry["correct"] / entry["asked"] * 100)
        ranked.append(entry)
    ranked.sort(key=lambda item: item["accuracy"])
    if not ranked:
        return None
    weakest = ranked[0]
    return {
        **weakest,
        "message": (
            f"Across recent attempts, your lowest question-type accuracy is "
            f"{weakest['accuracy']}% in "
            f"{weakest['question_type'].replace('_', ' ')} ({weakest['skill']})."
        ),
    }


def analytics_data(user, session_key: str) -> dict[str, Any]:
    attempts = list(owner_attempts(user, session_key))
    progression = _skill_progression(attempts)

    type_totals: dict[tuple[str, str], dict[str, Any]] = {}
    section_totals: dict[tuple[str, str], dict[str, Any]] = {}
    criterion_totals: dict[tuple[str, str], list[float]] = defaultdict(list)
    response_times: dict[str, list[float]] = defaultdict(list)
    recurring: dict[tuple[str, str], dict[str, Any]] = {}

    for attempt in attempts:
        result = ExamResult.objects.filter(attempt=attempt).first()
        if not result:
            continue
        for row in result.question_type_performance or []:
            key = (row["skill"], row["question_type"])
            entry = type_totals.setdefault(
                key,
                {"skill": row["skill"], "question_type": row["question_type"], "asked": 0, "correct": 0},
            )
            entry["asked"] += row["asked"]
            entry["correct"] += row["correct"]
        for row in result.skill_performance.get("_section_performance", []):
            key = (row["skill"], row["section_tag"])
            entry = section_totals.setdefault(
                key,
                {"skill": row["skill"], "section_tag": row["section_tag"], "asked": 0, "correct": 0},
            )
            entry["asked"] += row["asked"]
            entry["correct"] += row["correct"]
        for assessment in ExamAssessment.objects.filter(attempt=attempt):
            for criterion in assessment.criteria or []:
                if criterion.get("band") is not None:
                    criterion_totals[(assessment.skill, criterion["key"])].append(
                        float(criterion["band"])
                    )
        for skill, seconds in (result.time_spent or {}).items():
            answered = sum(
                1
                for response in ExamResponse.objects.filter(
                    section_attempt__attempt=attempt, section_attempt__skill=skill
                )
                if scoring.question_answer_value(response.value)
            )
            if answered:
                response_times[skill].append(seconds / answered)

    type_rows = []
    for entry in type_totals.values():
        entry["accuracy"] = round(entry["correct"] / entry["asked"] * 100) if entry["asked"] else 0
        type_rows.append(entry)
    type_rows.sort(key=lambda item: item["accuracy"])

    section_rows = []
    for entry in section_totals.values():
        entry["accuracy"] = round(entry["correct"] / entry["asked"] * 100) if entry["asked"] else 0
        entry["label"] = SECTION_TAG_LABELS.get(entry["section_tag"], entry["section_tag"])
        section_rows.append(entry)
        if entry["asked"] >= 3 and entry["accuracy"] < 65:
            recurring[(entry["skill"], entry["section_tag"])] = {
                **entry,
                "message": (
                    f"Persistent weakness: {entry['label']} averages "
                    f"{entry['accuracy']}% across attempts."
                ),
                "lesson_url": _lesson_url(entry["skill"], entry["section_tag"]),
            }
    section_rows.sort(key=lambda item: item["accuracy"])

    criterion_rows = [
        {
            "skill": skill,
            "criterion": criterion,
            "label": criterion_label(criterion),
            "average_band": round(sum(values) / len(values) * 2) / 2,
            "attempts": len(values),
        }
        for (skill, criterion), values in criterion_totals.items()
    ]
    criterion_rows.sort(key=lambda item: (item["skill"], item["average_band"]))

    mistake_rows = (
        ExamMistake.objects.filter(attempt__in=attempts)
        .values("skill", "question_type", "skill_tag")
        .annotate(count=Count("id"))
        .order_by("-count")[:8]
    )
    mistake_counts = [
        {
            **row,
            "label": row["question_type"].replace("_", " ").title(),
            "lesson_url": _lesson_url(row["skill"], row.get("skill_tag", "")),
        }
        for row in mistake_rows
    ]
    recent = [
        {
            "attempt": attempt,
            "result": ExamResult.objects.filter(attempt=attempt).first(),
        }
        for attempt in attempts[:12]
    ]
    improvement = None
    if len(progression) >= 2:
        first = progression[0]["overall"]
        last = progression[-1]["overall"]
        if first is not None and last is not None:
            improvement = round(last - first, 1)

    return {
        "attempts": attempts,
        "recent": recent,
        "progression": progression,
        "question_types": type_rows,
        "sections": section_rows,
        "criteria": criterion_rows,
        "recurring_weaknesses": list(recurring.values()),
        "mistake_counts": list(mistake_counts),
        "average_response_seconds": {
            skill: round(sum(values) / len(values), 1)
            for skill, values in response_times.items()
            if values
        },
        "improvement": improvement,
        "count": len(attempts),
    }


def compare_attempts(attempt_a: ExamAttempt, attempt_b: ExamAttempt) -> dict[str, Any]:
    result_a = ExamResult.objects.filter(attempt=attempt_a).first()
    result_b = ExamResult.objects.filter(attempt=attempt_b).first()
    if result_a is None or result_b is None:
        raise ValueError("Both attempts need a completed result before they can be compared.")

    def band_map(result):
        return {skill: band for skill, band in (result.bands or {}).items()}

    bands_a = band_map(result_a)
    bands_b = band_map(result_b)
    skills = sorted(set(bands_a) | set(bands_b))
    differences = []
    for skill in skills:
        before = bands_a.get(skill)
        after = bands_b.get(skill)
        differences.append(
            {
                "skill": skill,
                "label": SKILL_LABELS.get(skill, skill),
                "before": before,
                "after": after,
                "change": (
                    round(after - before, 1)
                    if before is not None and after is not None
                    else None
                ),
            }
        )
    return {
        "before": {"attempt": attempt_summary(attempt_a), "result": _result_payload(result_a)},
        "after": {"attempt": attempt_summary(attempt_b), "result": _result_payload(result_b)},
        "overall_change": (
            round(result_b.overall_band - result_a.overall_band, 1)
            if result_a.overall_band is not None and result_b.overall_band is not None
            else None
        ),
        "skill_changes": differences,
    }