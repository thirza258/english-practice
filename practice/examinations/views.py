"""Examination centre, runner, report, history, analytics and accounts pages."""

from __future__ import annotations

import json
from datetime import date

from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth import login
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.db.models import Q
from django.http import FileResponse, Http404, HttpRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from ..learning_plan import generate_learning_plan
from ..models import LearnerProfile
from .content.selection import ensure_seed_content
from .content.usage import version_management_rows
from .content.validators import validate_version
from .content.versioning import build_snapshot, publish_version, retire_version
from .models import ExamAttempt, ExamDefinition, ExamReport, ExamVersion
from .serializers import attempt_state, attempt_summary, public_definition
from .services import analytics, assessment, session as session_service, submission
from .services.session import claim_anonymous_attempts


CANONICAL_HOST = "https://english.nevatal.id"


def ensure_content() -> None:
    if (
        not ExamDefinition.objects.filter(
            is_published=True, latest_published_version__isnull=False
        ).exists()
        or not ExamDefinition.objects.filter(slug="custom-exam").exists()
    ):
        ensure_seed_content()


def _session_key(request: HttpRequest) -> str:
    if not request.session.session_key:
        request.session.save()
    return request.session.session_key


def _definition_or_404(slug: str) -> ExamDefinition:
    definition = ExamDefinition.objects.filter(slug=slug).first()
    if definition is None or not definition.is_published:
        raise Http404("Examination not found.")
    if definition.slug != "custom-exam" and definition.latest_published_version is None:
        # Seed the bundled bank on a first visit only; do not resurrect an
        # examination whose published version was deliberately retired.
        if not ExamDefinition.objects.filter(
            is_published=True, latest_published_version__isnull=False
        ).exists():
            ensure_seed_content()
            definition.refresh_from_db()
        if definition.latest_published_version is None:
            raise Http404("This examination has no published version.")
    return definition


def _mode_options(definition: ExamDefinition) -> list[dict[str, str]]:
    modes = [
        ("practice", "Practice", "Flexible navigation, timed suggestions, and feedback after each section."),
        ("exam_simulation", "Exam simulation", "Realistic timing, no hints, and no answers until the end."),
        ("strict_simulation", "Strict simulation", "Fixed order, locked sections, and automatic submission when time expires."),
    ]
    if definition.mode == "diagnostic" or definition.slug == "ielts-diagnostic":
        modes.insert(0, ("diagnostic", "Diagnostic", "Targeted sampling to identify strengths and weaknesses."))
    return [
        {"value": value, "label": label, "description": description}
        for value, label, description in modes
    ]


def _attempt_or_403(request: HttpRequest, attempt_id) -> ExamAttempt:
    return session_service.attempt_for_request(request, attempt_id)


@require_GET
def exam_centre(request: HttpRequest):
    ensure_content()
    definitions = list(
        ExamDefinition.objects.filter(
            Q(is_published=True, latest_published_version__isnull=False)
            | Q(is_published=True, slug="custom-exam")
        ).order_by("ordering", "title")
    )
    full_exams = [
        definition
        for definition in definitions
        if definition.exam_type in {"academic", "general_training"}
    ]
    single_exams = [
        definition for definition in definitions if definition.exam_type == "single_skill"
    ]
    diagnostic = [definition for definition in definitions if definition.slug == "ielts-diagnostic"]
    custom = [definition for definition in definitions if definition.slug == "custom-exam"]
    session_key = _session_key(request)
    overdue = ExamAttempt.objects.filter(status="in_progress")
    if request.user.is_authenticated:
        overdue = overdue.filter(user=request.user)
    else:
        overdue = overdue.filter(user__isnull=True, session_key=session_key)
    for open_attempt in overdue.only("pk")[:20]:
        submission.expire_overdue(open_attempt)
    dashboard = analytics.dashboard_data(request.user, session_key)
    resumable = session_service.resumable_attempt(request.user, session_key)
    recommended = next(
        (definition for definition in definitions if definition.is_recommended),
        full_exams[0] if full_exams else (definitions[0] if definitions else None),
    )
    return render(
        request,
        "practice/examinations/centre.html",
        {
            "canonical_url": f"{CANONICAL_HOST}{reverse('practice:exam-centre')}",
            "full_exams": full_exams,
            "single_exams": single_exams,
            "diagnostic_exams": diagnostic,
            "custom_exams": custom,
            "recommended": recommended,
            "dashboard": dashboard,
            "resumable": resumable,
        },
    )


@require_GET
def exam_definition(request: HttpRequest, slug: str):
    ensure_content()
    definition = _definition_or_404(slug)
    version = definition.latest_published_version
    sections = (version.content_snapshot or {}).get("sections", []) if version else []
    structure = [
        {
            "key": section["key"],
            "skill": section["skill"],
            "title": section.get("title"),
            "duration_minutes": section.get("duration_minutes"),
            "question_count": session_service.section_question_total(section),
        }
        for section in sections
    ]
    return render(
        request,
        "practice/examinations/definition.html",
        {
            "canonical_url": f"{CANONICAL_HOST}{reverse('practice:exam-definition', args=[slug])}",
            "definition": definition,
            "public_definition": public_definition(definition),
            "structure": structure,
            "modes": _mode_options(definition),
            "is_custom": definition.slug == "custom-exam",
            "is_authenticated": request.user.is_authenticated,
        },
    )


def _custom_config_from_post(request: HttpRequest) -> dict | None:
    skills = request.POST.getlist("skills")
    if not skills:
        skills = ["listening", "reading", "writing", "speaking"]
    counts = {}
    durations = {}
    for skill in ("listening", "reading", "writing", "speaking"):
        try:
            counts[skill] = int(request.POST.get(f"count_{skill}", "0") or 0)
        except ValueError:
            counts[skill] = 0
        try:
            durations[skill] = int(request.POST.get(f"duration_{skill}", "0") or 0)
        except ValueError:
            durations[skill] = 0
    return {
        "variant": request.POST.get("variant", "academic"),
        "skills": skills,
        "counts": counts,
        "durations": durations,
        "strict_navigation": request.POST.get("navigation") == "strict",
        "timing_enforced": request.POST.get("timing", "on") == "on",
    }


@require_POST
def exam_start(request: HttpRequest, slug: str):
    ensure_content()
    definition = _definition_or_404(slug)
    mode = request.POST.get("mode") or definition.mode
    difficulty = request.POST.get("difficulty") or definition.difficulty
    custom_config = (
        _custom_config_from_post(request) if definition.slug == "custom-exam" else None
    )
    try:
        attempt = session_service.create_attempt(
            definition,
            user=request.user,
            session_key=_session_key(request),
            mode=mode,
            difficulty=difficulty,
            speaking_mode=request.POST.get("speaking_mode") or None,
            custom_config=custom_config,
        )
    except ValueError as exc:
        return render(
            request,
            "practice/examinations/start_error.html",
            {
                "definition": definition,
                "error": str(exc),
                "canonical_url": f"{CANONICAL_HOST}{reverse('practice:exam-definition', args=[slug])}",
            },
            status=400,
        )
    return redirect("practice:exam-runner", attempt_id=attempt.pk)


@ensure_csrf_cookie
@require_http_methods(["GET", "HEAD"])
def exam_runner(request: HttpRequest, attempt_id):
    attempt = _attempt_or_403(request, attempt_id)
    submission.expire_overdue(attempt)
    attempt.refresh_from_db()
    if attempt.status in {"completed", "expired"}:
        return redirect("practice:exam-report", attempt_id=attempt.pk)
    if attempt.status == "abandoned":
        return render(
            request,
            "practice/examinations/attempt_closed.html",
            {"attempt": attempt, "canonical_url": f"{CANONICAL_HOST}{reverse('practice:exam-centre')}"},
        )
    state = attempt_state(attempt)
    return render(
        request,
        "practice/examinations/runner.html",
        {
            "canonical_url": f"{CANONICAL_HOST}{reverse('practice:exam-runner', args=[attempt.pk])}",
            "attempt": attempt,
            "definition": attempt.definition,
            "initial_state": state,
            "initial_state_json": json.dumps(state),
        },
    )


@require_GET
def exam_report(request: HttpRequest, attempt_id):
    attempt = _attempt_or_403(request, attempt_id)
    if attempt.status not in {"completed", "expired"}:
        return redirect("practice:exam-runner", attempt_id=attempt.pk)
    report = ExamReport.objects.filter(attempt=attempt).first()
    if report is None or not report.payload:
        report = analytics.build_report(attempt)
    payload = report.payload
    pending = bool(
        (payload.get("result") or {}).get("scoring_status") in {"pending", "partial"}
    )
    return render(
        request,
        "practice/examinations/report.html",
        {
            "canonical_url": f"{CANONICAL_HOST}{reverse('practice:exam-report', args=[attempt.pk])}",
            "attempt": attempt,
            "definition": attempt.definition,
            "report": report,
            "payload": payload,
            "result": payload.get("result") or {},
            "recommendations": payload.get("recommendations") or report.recommendations,
            "sections": payload.get("sections") or [],
            "pending_assessments": pending,
            "print_mode": request.GET.get("print") == "1",
            "retried": request.GET.get("retried") == "1",
        },
    )


@require_POST
def exam_retry_assessment(request: HttpRequest, attempt_id):
    attempt = _attempt_or_403(request, attempt_id)
    if attempt.status not in {"completed", "expired"}:
        return redirect("practice:exam-runner", attempt_id=attempt.pk)
    assessment.retry(attempt)
    return redirect(f"{reverse('practice:exam-report', args=[attempt.pk])}?retried=1")


@require_GET
def exam_recording(request: HttpRequest, attempt_id, recording_id: int):
    attempt = _attempt_or_403(request, attempt_id)
    recording = get_object_or_404(
        attempt.recordings, pk=recording_id
    )
    if not recording.audio:
        raise Http404("Recording not found.")
    import mimetypes
    from pathlib import Path as FilePath

    suffix = FilePath(recording.audio.name).suffix.lower()
    if suffix not in {".webm", ".ogg", ".oga", ".mp4", ".m4a", ".wav", ".mpeg", ".mp3"}:
        raise Http404("Recording not found.")
    content_type = mimetypes.guess_type(recording.audio.name)[0] or "application/octet-stream"
    if not content_type.startswith("audio/"):
        content_type = "application/octet-stream"
    try:
        audio_file = recording.audio.open("rb")
    except FileNotFoundError as exc:
        raise Http404("Recording not found.") from exc
    response = FileResponse(audio_file, content_type=content_type)
    response["Content-Disposition"] = (
        f'inline; filename="response-{recording.pk}{suffix}"'
    )
    response["Cache-Control"] = "private, no-store"
    response["X-Content-Type-Options"] = "nosniff"
    return response


@require_GET
def exam_history(request: HttpRequest):
    attempts = analytics.owner_attempts(
        request.user, _session_key(request), completed_only=False
    )
    return render(
        request,
        "practice/examinations/history.html",
        {
            "canonical_url": f"{CANONICAL_HOST}{reverse('practice:exam-history')}",
            "attempts": attempts,
            "rows": [attempt_summary(attempt) for attempt in attempts],
        },
    )


@require_http_methods(["GET", "POST"])
def exam_analytics(request: HttpRequest):
    session_key = _session_key(request)
    profile = LearnerProfile.get_or_create_for_session(session_key)
    if request.user.is_authenticated and not profile.user_id:
        profile.user_id = f"user:{request.user.pk}"
        profile.save(update_fields=["user_id", "updated_at"])
    data = analytics.analytics_data(request.user, session_key)
    plan = None
    error = None
    if request.method == "POST":
        try:
            target_band = float(request.POST.get("target_band", "7.5"))
            target_date_value = request.POST.get("target_date", "")
            target_date = date.fromisoformat(target_date_value) if target_date_value else None
            days = (target_date - timezone.localdate()).days if target_date else 90
            if days < 1:
                raise ValueError("Choose a target date in the future.")
            current = (
                data["progression"][-1]["overall"]
                if data["progression"] and data["progression"][-1]["overall"] is not None
                else profile.ielts_overall
            )
            weak = []
            if data["question_types"]:
                weak = [
                    row["question_type"].replace("_", " ").title()
                    for row in data["question_types"][:3]
                ]
            plan = generate_learning_plan(
                current_band=current,
                target_band=min(9.0, max(0.0, target_band)),
                days_to_exam=min(730, max(1, days)),
                weak_skills=weak,
            )
            profile.target_band = target_band
            profile.target_date = target_date
            profile.save(update_fields=["target_band", "target_date", "updated_at"])
        except (ValueError, TypeError) as exc:
            error = str(exc)
    return render(
        request,
        "practice/examinations/analytics.html",
        {
            "canonical_url": f"{CANONICAL_HOST}{reverse('practice:exam-analytics')}",
            "data": data,
            "plan": plan,
            "error": error,
            "profile": profile,
        },
    )


@require_GET
def exam_compare(request: HttpRequest):
    attempts = list(
        analytics.owner_attempts(request.user, _session_key(request), completed_only=True)
    )
    comparison = None
    error = None
    a_id = request.GET.get("a")
    b_id = request.GET.get("b")
    if a_id and b_id:
        attempt_a = next((attempt for attempt in attempts if str(attempt.pk) == a_id), None)
        attempt_b = next((attempt for attempt in attempts if str(attempt.pk) == b_id), None)
        if attempt_a is None or attempt_b is None:
            error = "Choose two completed attempts from your history."
        elif attempt_a.pk == attempt_b.pk:
            error = "Choose two different attempts."
        else:
            comparison = analytics.compare_attempts(attempt_a, attempt_b)
    return render(
        request,
        "practice/examinations/compare.html",
        {
            "canonical_url": f"{CANONICAL_HOST}{reverse('practice:exam-compare')}",
            "attempts": attempts,
            "comparison": comparison,
            "error": error,
            "selected_a": a_id or "",
            "selected_b": b_id or "",
        },
    )


@require_GET
def exam_certificate(request: HttpRequest, attempt_id):
    attempt = _attempt_or_403(request, attempt_id)
    if attempt.status != "completed":
        raise Http404("A certificate is available after completion.")
    report = ExamReport.objects.filter(attempt=attempt).first() or analytics.build_report(attempt)
    return render(
        request,
        "practice/examinations/certificate.html",
        {
            "canonical_url": f"{CANONICAL_HOST}{reverse('practice:exam-certificate', args=[attempt.pk])}",
            "attempt": attempt,
            "definition": attempt.definition,
            "result": report.payload.get("result") or {},
            "recommendations": report.payload.get("recommendations") or {},
            "learner": request.user.get_username() if request.user.is_authenticated else "English Practice learner",
            "print_mode": request.GET.get("print") == "1",
        },
    )


# -----------------------------------------------------------------------------
# ACCOUNTS
# -----------------------------------------------------------------------------

def register(request: HttpRequest):
    if request.user.is_authenticated:
        return redirect("practice:exam-centre")
    form = UserCreationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        claim_anonymous_attempts(user, _session_key(request))
        login(request, user)
        return redirect("practice:exam-centre")
    return render(
        request,
        "practice/examinations/register.html",
        {"form": form, "canonical_url": f"{CANONICAL_HOST}{reverse('practice:register')}"},
    )


def login_view(request: HttpRequest):
    if request.user.is_authenticated:
        return redirect("practice:exam-centre")
    form = AuthenticationForm(request, data=request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.get_user()
        anonymous_session_key = _session_key(request)
        login(request, user)
        claim_anonymous_attempts(user, anonymous_session_key)
        next_url = request.GET.get("next") or reverse("practice:exam-centre")
        if not next_url.startswith("/"):
            next_url = reverse("practice:exam-centre")
        return redirect(next_url)
    return render(
        request,
        "practice/examinations/login.html",
        {"form": form, "canonical_url": f"{CANONICAL_HOST}{reverse('practice:login')}"},
    )


@require_POST
def logout_view(request: HttpRequest):
    from django.contrib.auth import logout

    logout(request)
    return redirect("practice:landing")


# -----------------------------------------------------------------------------
# CONTENT MANAGEMENT (staff)
# -----------------------------------------------------------------------------

@staff_member_required
def exam_content_manage(request: HttpRequest):
    ensure_content()
    if request.method == "POST":
        action = request.POST.get("action")
        version = get_object_or_404(ExamVersion, pk=request.POST.get("version"))
        try:
            if action == "validate":
                report = validate_version(version)
                version.validation_report = report
                version.save(update_fields=["validation_report", "updated_at"])
            elif action == "publish":
                publish_version(version)
            elif action == "retire":
                retire_version(version)
            elif action == "unpublish":
                definition = version.definition
                definition.is_published = False
                definition.save(update_fields=["is_published", "updated_at"])
        except ValueError as exc:
            return render(
                request,
                "practice/examinations/content_manage.html",
                {
                    "definitions": ExamDefinition.objects.order_by("ordering", "title"),
                    "rows": version_management_rows(),
                    "error": str(exc),
                    "canonical_url": f"{CANONICAL_HOST}{reverse('practice:exam-content-manage')}",
                },
                status=400,
            )
        return redirect("practice:exam-content-manage")
    return render(
        request,
        "practice/examinations/content_manage.html",
        {
            "definitions": ExamDefinition.objects.order_by("ordering", "title"),
            "rows": version_management_rows(),
            "error": "",
            "canonical_url": f"{CANONICAL_HOST}{reverse('practice:exam-content-manage')}",
        },
    )


@staff_member_required
def exam_content_preview(request: HttpRequest, version_id: int):
    version = get_object_or_404(
        ExamVersion.objects.select_related("definition"), pk=version_id
    )
    snapshot = version.content_snapshot or {}
    if not snapshot.get("sections"):
        snapshot = build_snapshot(version)
    return render(
        request,
        "practice/examinations/content_preview.html",
        {
            "canonical_url": f"{CANONICAL_HOST}{reverse('practice:exam-content-manage')}",
            "version": version,
            "definition": version.definition,
            "sections": snapshot.get("sections", []),
            "validation": version.validation_report or {},
        },
    )