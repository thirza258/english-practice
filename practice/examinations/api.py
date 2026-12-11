"""JSON API for the examination simulator."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.db.models import Q
from django.http import HttpRequest, JsonResponse
from django.urls import reverse
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from .content.selection import ensure_seed_content
from .engines import listening as listening_engine
from .engines import speaking as speaking_engine
from .models import ExamAttempt, ExamDefinition
from .serializers import (
    attempt_state,
    attempt_summary,
    public_definition,
    public_section,
)
from .services import analytics, assessment, session as session_service, submission, timer


ALLOWED_AUDIO_EXTENSIONS = {".webm", ".ogg", ".oga", ".mp4", ".m4a", ".wav", ".mpeg", ".mp3"}


def _valid_audio_upload(audio) -> bool:
    if audio is None:
        return True
    suffix = Path(str(audio.name or "")).suffix.lower()
    content_type = str(getattr(audio, "content_type", "") or "").lower()
    return suffix in ALLOWED_AUDIO_EXTENSIONS and content_type.startswith("audio/")


def _json_body(request: HttpRequest) -> dict[str, Any]:
    if not request.body:
        return {}
    try:
        data = json.loads(request.body.decode("utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise ValueError("Request body must be valid JSON.") from exc
    if not isinstance(data, dict):
        raise ValueError("Request body must be a JSON object.")
    return data


def _body_or_error(request: HttpRequest) -> tuple[dict[str, Any] | None, JsonResponse | None]:
    try:
        return _json_body(request), None
    except ValueError as exc:
        return None, _error(str(exc))


def _error(message: str, status: int = 400, **extra: Any) -> JsonResponse:
    return JsonResponse({"ok": False, "error": message, **extra}, status=status)


def _ok(payload: dict[str, Any], status: int = 200) -> JsonResponse:
    return JsonResponse({"ok": True, **payload}, status=status)


def _session_key(request: HttpRequest) -> str:
    if not request.session.session_key:
        request.session.save()
    return request.session.session_key


def _attempt(request: HttpRequest, attempt_id) -> ExamAttempt:
    return session_service.attempt_for_request(request, attempt_id)


def _handle(callable_):
    try:
        return callable_()
    except PermissionDenied as exc:
        return _error(str(exc), status=403)
    except submission.SectionClosed as exc:
        return _error(str(exc), status=409)
    except PermissionError as exc:
        return _error(str(exc), status=403)
    except ValueError as exc:
        return _error(str(exc), status=400)


@require_GET
def exam_definitions_api(request: HttpRequest):
    if (
        not ExamDefinition.objects.filter(
            is_published=True, latest_published_version__isnull=False
        ).exists()
        or not ExamDefinition.objects.filter(slug="custom-exam").exists()
    ):
        ensure_seed_content()
    definitions = ExamDefinition.objects.filter(
        Q(is_published=True, latest_published_version__isnull=False)
        | Q(is_published=True, slug="custom-exam")
    ).order_by("ordering", "title")
    return _ok(
        {
            "definitions": [
                {
                    **public_definition(definition),
                    "version": (
                        definition.latest_published_version.version_number
                        if definition.latest_published_version
                        else None
                    ),
                    "is_recommended": definition.is_recommended,
                    "start_url": reverse(
                        "practice:exam-definition", args=[definition.slug]
                    ),
                }
                for definition in definitions
            ]
        }
    )


@require_POST
def exam_start_api(request: HttpRequest):
    if (
        not ExamDefinition.objects.filter(
            is_published=True, latest_published_version__isnull=False
        ).exists()
        or not ExamDefinition.objects.filter(slug="custom-exam").exists()
    ):
        ensure_seed_content()
    data, body_error = _body_or_error(request)
    if body_error:
        return body_error
    definition = ExamDefinition.objects.filter(
        slug=data.get("slug"), is_published=True
    ).first()
    if definition and definition.slug != "custom-exam" and definition.latest_published_version is None:
        definition = None
    if definition is None:
        return _error("Examination not found.", status=404)
    custom_config = None
    if definition.slug == "custom-exam":
        custom_config = {
            "variant": data.get("variant", "academic"),
            "skills": data.get("skills") or ["listening", "reading", "writing", "speaking"],
            "counts": data.get("counts") or {},
            "durations": data.get("durations") or {},
            "strict_navigation": bool(data.get("strict_navigation", False)),
            "timing_enforced": bool(data.get("timing_enforced", True)),
        }

    def create():
        attempt = session_service.create_attempt(
            definition,
            user=request.user,
            session_key=_session_key(request),
            mode=data.get("mode"),
            difficulty=data.get("difficulty"),
            speaking_mode=data.get("speaking_mode"),
            custom_config=custom_config,
        )
        return _ok(
            {
                "attempt_id": str(attempt.pk),
                "state": attempt_state(attempt),
                "report_url": "",
                "runner_url": reverse("practice:exam-runner", args=[attempt.pk]),
            },
            status=201,
        )

    return _handle(create)


@require_GET
def exam_attempt_api(request: HttpRequest, attempt_id):
    attempt = _attempt(request, attempt_id)
    submission.expire_overdue(attempt)
    attempt.refresh_from_db()
    payload = attempt_state(attempt)
    payload["report_url"] = (
        reverse("practice:exam-report", args=[attempt.pk])
        if attempt.status in {"completed", "expired"}
        else ""
    )
    payload["resumable"] = attempt.status == "in_progress"
    return _ok({"state": payload})


@require_POST
def exam_start_section_api(request: HttpRequest, attempt_id, section_key: str):
    attempt = _attempt(request, attempt_id)

    def start():
        session_service.start_section(attempt, section_key)
        attempt.refresh_from_db()
        section, section_attempt = session_service.get_section(attempt, section_key)
        return _ok(
            {
                "section": public_section(attempt, section, section_attempt),
                "timer": timer.timer_payload(attempt),
                "state": attempt_state(attempt),
            }
        )

    return _handle(start)


@require_POST
def exam_answer_api(request: HttpRequest, attempt_id):
    attempt = _attempt(request, attempt_id)
    data, body_error = _body_or_error(request)
    if body_error:
        return body_error
    section_key = str(data.get("section_key", ""))
    question_id = str(data.get("question_id", ""))
    if not section_key or not question_id:
        return _error("section_key and question_id are required.")

    def save():
        result = submission.save_response(
            attempt,
            section_key,
            question_id,
            data.get("value"),
            marked_for_review=data.get("marked_for_review"),
            time_spent_seconds=int(data.get("time_spent_seconds") or 0),
        )
        return _ok(result)

    return _handle(save)


@require_POST
def exam_mark_api(request: HttpRequest, attempt_id):
    attempt = _attempt(request, attempt_id)
    data, body_error = _body_or_error(request)
    if body_error:
        return body_error
    return _handle(
        lambda: _ok(
            submission.save_mark(
                attempt,
                str(data.get("section_key", "")),
                str(data.get("question_id", "")),
                bool(data.get("marked")),
            )
        )
    )


@require_POST
def exam_writing_api(request: HttpRequest, attempt_id):
    attempt = _attempt(request, attempt_id)
    data, body_error = _body_or_error(request)
    if body_error:
        return body_error
    return _handle(
        lambda: _ok(
            submission.save_writing(
                attempt,
                str(data.get("section_key", "writing")),
                str(data.get("task_id", "")),
                str(data.get("text", "")),
            )
        )
    )


@require_POST
def exam_submit_section_api(request: HttpRequest, attempt_id, section_key: str):
    attempt = _attempt(request, attempt_id)

    def submit():
        result = submission.submit_section(attempt, section_key)
        attempt.refresh_from_db()
        return _ok(
            {
                **result,
                "attempt_status": attempt.status,
                "report_url": (
                    reverse("practice:exam-report", args=[attempt.pk])
                    if attempt.status in {"completed", "expired"}
                    else ""
                ),
                "state": attempt_state(attempt),
            }
        )

    return _handle(submit)


@require_POST
def exam_submit_api(request: HttpRequest, attempt_id):
    attempt = _attempt(request, attempt_id)

    def submit():
        submission.submit_exam(attempt)
        attempt.refresh_from_db()
        return _ok(
            {
                "attempt": attempt_summary(attempt),
                "report_url": reverse("practice:exam-report", args=[attempt.pk]),
            }
        )

    return _handle(submit)


@require_GET
def exam_timer_api(request: HttpRequest, attempt_id):
    attempt = _attempt(request, attempt_id)
    submission.expire_overdue(attempt)
    attempt.refresh_from_db()
    return _ok(
        {
            "timer": timer.timer_payload(attempt),
            "status": attempt.status,
            "report_url": (
                reverse("practice:exam-report", args=[attempt.pk])
                if attempt.status in {"completed", "expired"}
                else ""
            ),
        }
    )


@require_POST
def exam_audio_api(request: HttpRequest, attempt_id, section_key: str, part_key: str):
    attempt = _attempt(request, attempt_id)
    _, section_attempt = session_service.get_section(attempt, section_key)
    if section_attempt.skill != "listening":
        return _error("This section is not a listening section.")
    if section_attempt.status not in {"in_progress", "available"}:
        return _error("The listening section is not open.", status=409)
    if section_attempt.status == "available":
        session_service.start_section(attempt, section_key)
    section = next(
        item
        for item in attempt.version.content_snapshot["sections"]
        if item["key"] == section_key
    )
    submission.expire_overdue(attempt)
    attempt.refresh_from_db()
    if attempt.status != "in_progress":
        return _error("This examination has finished.", status=409)

    def play():
        payload = listening_engine.request_play(section_attempt, section, part_key)
        return _ok(payload)

    return _handle(play)


@require_POST
def exam_audio_event_api(request: HttpRequest, attempt_id, section_key: str):
    attempt = _attempt(request, attempt_id)
    _, section_attempt = session_service.get_section(attempt, section_key)
    data, body_error = _body_or_error(request)
    if body_error:
        return body_error
    return _handle(
        lambda: (
            listening_engine.record_event(
                section_attempt,
                str(data.get("part_key", "")),
                str(data.get("event", "")),
                float(data.get("position_seconds") or 0),
            )
            or _ok({"recorded": True})
        )
    )


@require_POST
def exam_recording_api(request: HttpRequest, attempt_id, section_key: str):
    attempt = _attempt(request, attempt_id)
    _, section_attempt = session_service.get_section(attempt, section_key)
    if section_attempt.skill != "speaking":
        return _error("This section is not a speaking section.")
    audio = request.FILES.get("audio")
    if audio is not None and audio.size > settings.EXAM_MAX_RECORDING_BYTES:
        return _error("The recording is too large.", status=413)
    if not _valid_audio_upload(audio):
        return _error("Upload a valid audio recording (webm, ogg, mp4, m4a, wav or mp3).")
    transcript = str(request.POST.get("transcript", ""))[:20000]
    allow_post_submission_transcript = bool(
        section_attempt.status in {"submitted", "expired"}
        and attempt.status in {"completed", "expired"}
        and audio is None
        and transcript.strip()
    )
    if section_attempt.status in {"submitted", "expired"} and not allow_post_submission_transcript:
        return _error("This speaking section has already been submitted.", status=409)
    if section_attempt.status == "available":
        session_service.start_section(attempt, section_key)
    try:
        duration = float(request.POST.get("duration_seconds") or 0)
    except ValueError:
        duration = 0.0
    part = int(request.POST.get("part") or 1)
    question_id = str(request.POST.get("question_id", ""))
    if not transcript.strip() and audio is None:
        return _error("Provide a recording or a transcript.")
    recording = speaking_engine.save_recording(
        section_attempt,
        part=part,
        question_id=question_id,
        audio=audio,
        transcript=transcript,
        duration_seconds=duration,
    )
    return _ok(
        {
            "recording": {
                "id": recording.pk,
                "part": recording.part,
                "question_id": recording.question_id,
                "duration_seconds": recording.duration_seconds,
                "transcript": recording.transcript,
                "playback_url": reverse(
                    "practice:exam-recording", args=[attempt.pk, recording.pk]
                ),
            }
        },
        status=201,
    )


@require_POST
def exam_examiner_api(request: HttpRequest, attempt_id, section_key: str):
    attempt = _attempt(request, attempt_id)
    section, section_attempt = session_service.get_section(attempt, section_key)
    if section_attempt.skill != "speaking":
        return _error("This section is not a speaking section.")
    data, body_error = _body_or_error(request)
    if body_error:
        return body_error
    history = data.get("history") or []
    if not isinstance(history, list):
        return _error("history must be a list.")
    turn = speaking_engine.next_examiner_turn(
        section,
        history,
        examiner_style=attempt.definition.examiner_style,
        use_ai=bool(settings.EXAM_AI_ENABLED),
    )
    return _ok({"turn": turn})


@require_POST
def exam_retry_assessment_api(request: HttpRequest, attempt_id):
    attempt = _attempt(request, attempt_id)
    if attempt.status not in {"completed", "expired"}:
        return _error("Assessments can be retried after the attempt is completed.", status=409)
    result = assessment.retry(attempt)
    return _ok({"assessment": result, "state": attempt_state(attempt)})


@require_GET
def exam_report_api(request: HttpRequest, attempt_id):
    attempt = _attempt(request, attempt_id)
    if attempt.status not in {"completed", "expired"}:
        return _error("The examination is not complete yet.", status=409)
    report = analytics.build_report(attempt)
    return _ok({"report": report.payload, "recommendations": report.recommendations})


@require_GET
def exam_history_api(request: HttpRequest):
    attempts = analytics.owner_attempts(
        request.user, _session_key(request), completed_only=False
    )
    return _ok({"attempts": [attempt_summary(attempt) for attempt in attempts]})


@require_GET
def exam_analytics_api(request: HttpRequest):
    data = analytics.analytics_data(request.user, _session_key(request))
    return _ok(
        {
            "count": data["count"],
            "progression": data["progression"],
            "question_types": data["question_types"],
            "sections": data["sections"],
            "criteria": data["criteria"],
            "recurring_weaknesses": data["recurring_weaknesses"],
            "average_response_seconds": data["average_response_seconds"],
            "improvement": data["improvement"],
        }
    )