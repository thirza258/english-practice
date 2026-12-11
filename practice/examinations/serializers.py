"""Public payloads for the examination runner, history and reports.

Nothing here may expose an answer key, explanation, transcript, or writing
assessment before the attempt has finished (unless the examination's mode
explicitly allows immediate feedback).
"""

from __future__ import annotations

from typing import Any

from django.urls import reverse
from django.utils import timezone

from .engines import listening as listening_engine
from .engines.reading import public_group, public_passage, public_question, question_count
from .engines.scoring import iter_section_questions
from .engines.speaking import examiner_intro
from .models import ExamAttempt, ExamResponse, ExamSpeakingRecording, ExamWritingSubmission


def _iso(value) -> str | None:
    return value.isoformat() if value else None


def _remaining(section_attempt) -> int | None:
    if not section_attempt.deadline_at:
        return None
    return max(0, int((section_attempt.deadline_at - timezone.now()).total_seconds()))


def section_attempt_for(attempt: ExamAttempt, section_key: str):
    return attempt.section_attempts.filter(section_key=section_key).first()


def feedback_visible(attempt: ExamAttempt, section_attempt) -> bool:
    if attempt.status in {"completed", "expired"}:
        return True
    if section_attempt.is_submitted:
        return bool(attempt.definition.instant_feedback) or attempt.mode in {
            "practice",
            "diagnostic",
        }
    return False


def public_definition(definition) -> dict[str, Any]:
    return {
        "slug": definition.slug,
        "title": definition.title,
        "description": definition.description,
        "exam_type": definition.exam_type,
        "skill": definition.skill,
        "mode": definition.mode,
        "difficulty": definition.difficulty,
        "skills": definition.skills,
        "section_config": definition.section_config,
        "strict_navigation": definition.strict_navigation,
        "timing_enforced": definition.timing_enforced,
        "audio_policy": definition.audio_policy,
        "speaking_mode": definition.speaking_mode,
        "examiner_style": definition.examiner_style,
        "duration_minutes": definition.duration_minutes(),
        "allow_review_before_submit": definition.allow_review_before_submit,
        "instant_feedback": definition.instant_feedback,
    }


def _public_listening(section: dict, section_attempt) -> dict[str, Any]:
    groups = []
    for group in section.get("groups", []):
        public = public_group(group)
        part_key = str((group.get("content") or {}).get("part", group.get("order")))
        public["part_key"] = part_key
        public["audio"] = listening_engine.play_state(section_attempt, part_key)
        groups.append(public)
    return {**section, "groups": groups, "question_count": question_count(section)}


def _public_reading(section: dict) -> dict[str, Any]:
    return {
        **section,
        "passages": [public_passage(passage) for passage in section.get("passages", [])],
        "question_count": question_count(section),
    }


def _public_writing(section: dict) -> dict[str, Any]:
    content = dict(section.get("content") or {})
    tasks = []
    for task in content.get("tasks") or []:
        public_task = {key: value for key, value in task.items() if key != "model_notes"}
        tasks.append(public_task)
    content["tasks"] = tasks
    return {**section, "content": content}


def _public_speaking(attempt: ExamAttempt, section: dict, section_attempt) -> dict[str, Any]:
    recordings = ExamSpeakingRecording.objects.filter(section_attempt=section_attempt)
    speaking_mode = attempt.metadata.get("speaking_mode", attempt.definition.speaking_mode)
    transcript_by_part: dict[int, str] = {}
    for recording in recordings:
        if recording.transcript:
            transcript_by_part[recording.part] = (
                transcript_by_part.get(recording.part, "") + " " + recording.transcript
            ).strip()
    content = dict(section.get("content") or {})
    return {
        **section,
        "content": {
            **content,
            "mode": speaking_mode,
            "examiner_style": attempt.definition.examiner_style,
            "examiner_intro": (
                examiner_intro(attempt.definition.examiner_style)
                if speaking_mode == "live"
                else ""
            ),
        },
        "recordings": [
            {
                "id": recording.pk,
                "part": recording.part,
                "question_id": recording.question_id,
                "duration_seconds": recording.duration_seconds,
                "transcript": recording.transcript,
                "playback_url": reverse(
                    "practice:exam-recording", args=[attempt.pk, recording.pk]
                ),
            }
            for recording in recordings
        ],
        "transcripts_by_part": transcript_by_part,
    }


def public_section(attempt: ExamAttempt, section: dict, section_attempt) -> dict[str, Any]:
    skill = section.get("skill")
    if skill == "listening":
        content = _public_listening(section, section_attempt)
    elif skill == "reading":
        content = _public_reading(section)
    elif skill == "writing":
        content = _public_writing(section)
    elif skill == "speaking":
        content = _public_speaking(attempt, section, section_attempt)
    else:
        content = section
    payload = {
        "key": section["key"],
        "skill": skill,
        "order": section.get("order"),
        "title": section.get("title"),
        "duration_minutes": section.get("duration_minutes"),
        "instructions": section.get("instructions", ""),
        "status": section_attempt.status,
        "started_at": _iso(section_attempt.started_at),
        "deadline_at": _iso(section_attempt.deadline_at),
        "remaining_seconds": _remaining(section_attempt),
        "completed_at": _iso(section_attempt.completed_at),
        "current_question_id": section_attempt.current_question_id,
        "question_count": (
            len((section.get("content") or {}).get("tasks") or [])
            if skill == "writing"
            else 1
            if skill == "speaking"
            else question_count(section)
        ),
        **content,
    }
    if feedback_visible(attempt, section_attempt) and section_attempt.is_submitted:
        payload["review"] = section_review(attempt, section)
    return payload


def attempt_state(attempt: ExamAttempt, *, include_review: bool = False) -> dict[str, Any]:
    snapshot = attempt.version.content_snapshot or {}
    sections = snapshot.get("sections") or []
    section_attempts = {sa.section_key: sa for sa in attempt.section_attempts.all()}
    public_sections = []
    for section in sorted(sections, key=lambda item: item.get("order", 0)):
        section_attempt = section_attempts.get(section["key"])
        if section_attempt is None:
            continue
        public_sections.append(public_section(attempt, section, section_attempt))

    responses = ExamResponse.objects.filter(
        section_attempt__attempt=attempt
    ).select_related("question")
    response_payload = {
        str(response.question_id): response.value for response in responses
    }
    marked = [
        str(response.question_id) for response in responses if response.marked_for_review
    ]
    writing = {
        submission.task_id: {
            "text": submission.text,
            "word_count": submission.word_count,
            "updated_at": _iso(submission.updated_at),
        }
        for submission in ExamWritingSubmission.objects.filter(
            section_attempt__attempt=attempt
        )
    }

    return {
        "attempt_id": str(attempt.pk),
        "definition": public_definition(attempt.definition),
        "version": attempt.version.version_number,
        "status": attempt.status,
        "mode": attempt.mode,
        "difficulty": attempt.difficulty,
        "attempt_number": attempt.attempt_number,
        "started_at": _iso(attempt.started_at),
        "completed_at": _iso(attempt.completed_at),
        "current_section_key": attempt.current_section_key,
        "server_time": timezone.now().isoformat(),
        "scoring_status": attempt.scoring_status,
        "overall_band": attempt.overall_band,
        "bands": attempt.bands,
        "sections": public_sections,
        "responses": response_payload,
        "marked_for_review": marked,
        "writing": writing,
        "review_available": attempt.status in {"completed", "expired"},
        "include_review": include_review,
    }


def attempt_summary(attempt: ExamAttempt) -> dict[str, Any]:
    return {
        "attempt_id": str(attempt.pk),
        "definition_slug": attempt.definition.slug,
        "title": attempt.definition.title,
        "exam_type": attempt.definition.exam_type,
        "mode": attempt.mode,
        "difficulty": attempt.difficulty,
        "attempt_number": attempt.attempt_number,
        "status": attempt.status,
        "started_at": _iso(attempt.started_at),
        "completed_at": _iso(attempt.completed_at),
        "overall_band": attempt.overall_band,
        "bands": attempt.bands,
        "scoring_status": attempt.scoring_status,
        "report_url": (
            reverse("practice:exam-report", args=[attempt.pk])
            if attempt.status in {"completed", "expired"}
            else ""
        ),
    }


def _display_answer(question: dict, value: Any) -> str:
    if value is None:
        return "No answer"
    if isinstance(value, dict):
        raw = value.get("text") or value.get("value") or value.get("selected") or ""
    else:
        raw = value
    raw = str(raw).strip()
    if not raw:
        return "No answer"
    for option in question.get("options") or []:
        if str(option.get("label", "")).upper() == raw.upper():
            return f"{option.get('label')}. {option.get('text')}"
    return raw


def _correct_answer(question: dict) -> str:
    spec = question.get("answer_spec") or {}
    if spec.get("kind") == "choice":
        value = str(spec.get("value", ""))
        for option in question.get("options") or []:
            if str(option.get("label", "")) == value:
                return f"{option.get('label')}. {option.get('text')}"
        return value
    accepted = spec.get("accept") or []
    return " / ".join(str(item) for item in accepted[:4])


def review_questions(attempt: ExamAttempt, section: dict) -> list[dict[str, Any]]:
    section_attempt = section_attempt_for(attempt, section["key"])
    if section_attempt is None:
        return []
    responses = {
        str(response.question_id): response
        for response in ExamResponse.objects.filter(section_attempt=section_attempt)
    }
    review = []
    for group in section.get("groups", []):
        for question in group.get("questions", []):
            review.append(_review_question(question, responses.get(str(question["id"]))))
    for passage in section.get("passages", []):
        for group in passage.get("groups", []):
            for question in group.get("questions", []):
                review.append(_review_question(question, responses.get(str(question["id"]))))
    return review


def _review_question(question: dict, response) -> dict[str, Any]:
    value = response.value if response else None
    return {
        "question_id": str(question["id"]),
        "number": question.get("number"),
        "type": question.get("type"),
        "prompt": question.get("prompt", ""),
        "options": question.get("options", []),
        "learner_answer": _display_answer(question, value),
        "raw_answer": value,
        "correct_answer": _correct_answer(question),
        "is_correct": bool(response.is_correct) if response else False,
        "answered": bool(response and response.value),
        "marked_for_review": bool(response and response.marked_for_review),
        "explanation": question.get("explanation", ""),
        "skill_tag": question.get("skill_tag", ""),
        "difficulty": question.get("difficulty", ""),
    }


def writing_section_review(section_attempt, section: dict) -> dict[str, Any]:
    from .models import ExamAssessment

    tasks = list((section.get("content") or {}).get("tasks") or [])
    submissions = {
        submission.task_id: submission
        for submission in ExamWritingSubmission.objects.filter(section_attempt=section_attempt)
    }
    assessments = {
        assessment.task_id: assessment
        for assessment in ExamAssessment.objects.filter(section_attempt=section_attempt)
    }
    rows = []
    for task in tasks:
        task_id = str(task.get("id") or f"task{task.get('task_number', 1)}")
        submission = submissions.get(task_id)
        assessment = assessments.get(task_id)
        rows.append(
            {
                "task_id": task_id,
                "task_number": task.get("task_number"),
                "kind": task.get("kind"),
                "title": task.get("title", ""),
                "prompt": task.get("prompt", ""),
                "guidance": task.get("guidance", []),
                "visual": task.get("visual"),
                "min_words": task.get("min_words"),
                "essay": submission.text if submission else "",
                "word_count": submission.word_count if submission else 0,
                "status": assessment.status if assessment else "missing",
                "band": assessment.band if assessment else None,
                "criteria": assessment.criteria if assessment else [],
                "feedback": assessment.feedback if assessment else {},
                "provisional_bands": (
                    assessment.provisional_bands if assessment else {}
                ),
                "error": assessment.error if assessment else "",
            }
        )
    return {"tasks": rows}


def speaking_section_review(attempt: ExamAttempt, section_attempt, section: dict) -> dict[str, Any]:
    from .models import ExamAssessment

    assessment = ExamAssessment.objects.filter(
        section_attempt=section_attempt, task_id="speaking_overall"
    ).first()
    recordings = ExamSpeakingRecording.objects.filter(section_attempt=section_attempt)
    return {
        "parts": list((section.get("content") or {}).get("parts") or []),
        "recordings": [
            {
                "id": recording.pk,
                "part": recording.part,
                "question_id": recording.question_id,
                "transcript": recording.transcript,
                "duration_seconds": recording.duration_seconds,
                "playback_url": reverse(
                    "practice:exam-recording", args=[attempt.pk, recording.pk]
                ),
            }
            for recording in recordings
        ],
        "status": assessment.status if assessment else "missing",
        "band": assessment.band if assessment else None,
        "criteria": assessment.criteria if assessment else [],
        "feedback": assessment.feedback if assessment else {},
        "error": assessment.error if assessment else "",
    }


def section_review(attempt: ExamAttempt, section: dict) -> dict[str, Any]:
    section_attempt = section_attempt_for(attempt, section["key"])
    if section_attempt is None:
        return {"key": section["key"], "skill": section.get("skill"), "status": "missing"}
    skill = section.get("skill")
    payload: dict[str, Any] = {
        "key": section["key"],
        "skill": skill,
        "title": section.get("title"),
        "status": section_attempt.status,
        "raw_score": section_attempt.raw_score,
        "total_questions": section_attempt.total_questions,
        "band": section_attempt.band,
        "time_spent_seconds": section_attempt.time_spent_seconds,
    }
    if skill in {"listening", "reading"}:
        payload["questions"] = review_questions(attempt, section)
        if skill == "listening":
            payload["transcripts"] = listening_engine.transcript_for_review(section)
    elif skill == "writing":
        payload.update(writing_section_review(section_attempt, section))
    elif skill == "speaking":
        payload.update(speaking_section_review(attempt, section_attempt, section))
    return payload