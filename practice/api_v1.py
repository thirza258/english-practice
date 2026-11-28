"""Version 1 API Endpoints for English Practice & IELTS Coach.

Endpoints:
- /api/v1/learner/profile/
- /api/v1/learner/reviews/
- /api/v1/learner/record-review/
- /api/v1/assessments/start/
- /api/v1/assessments/diagnostic/
- /api/v1/questions/contrastive/
- /api/v1/speaking/evaluate/
- /api/v1/vocabulary/cards/
- /api/v1/vocabulary/submit-example/
- /api/v1/tutor/chat/
- /api/v1/learning-plan/
"""

from __future__ import annotations

import json
import secrets
import uuid
from datetime import date
from typing import Any

from django.contrib.sessions.backends.db import SessionStore
from django.http import Http404, HttpRequest, JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from .contrastive import explain_incorrect_answer
from .courses import ARCHIVED_COURSES, COURSES
from .course_views import _course, _course_summary
from .daily_challenges import DAILY_ATTEMPT_KEY, challenge_for_day
from .diagnostic import build_diagnostic_package, evaluate_diagnostic_results
from .gamification import PROGRESS_KEY, REWARDS_KEY, learning_day, learning_summary, record_activity
from .ielts_skill_courses import LESSON_REDIRECTS, LEVELS
from .learning_plan import generate_learning_plan
from .models import LearnerProfile, SpeakingSubmission, VocabularyCardProgress
from .nlp import WORD_RE
from .services import (
    current_question_payload,
    initialise_session_state,
    save_state,
)
from .speaking import analyze_speaking
from .srs import compute_next_srs_state
from .tutor import tutor_chat
from .vocab_engine import evaluate_learner_sentence, get_contextual_vocabulary


def _json_body(request: HttpRequest) -> dict[str, Any]:
    try:
        return json.loads(request.body.decode("utf-8")) if request.body else {}
    except (ValueError, UnicodeDecodeError):
        return {}


def _save_session(session: Any) -> None:
    if not session.session_key:
        session.save()
    elif not session.exists(session.session_key):
        session.save(must_create=True)
    else:
        session.save()


def _get_profile(request: HttpRequest) -> LearnerProfile:
    # Check Bearer token or X-Session-Key headers for mobile client
    auth_header = request.headers.get("Authorization", "")
    token_key = ""
    if auth_header.startswith("Bearer "):
        token_key = auth_header[7:].strip()
    elif "X-Session-Key" in request.headers:
        token_key = request.headers["X-Session-Key"].strip()

    if token_key:
        # Load or create Django DB session for this token to keep gamification/progress in sync
        if not getattr(request, "session", None) or request.session.session_key != token_key:
            store = SessionStore(session_key=token_key)
            if not store.exists(token_key):
                store.save(must_create=True)
            request.session = store
        return LearnerProfile.get_or_create_for_session(token_key)

    if not getattr(request, "session", None) or not request.session.session_key:
        request.session.save()
    return LearnerProfile.get_or_create_for_session(request.session.session_key)


# -----------------------------------------------------------------------------
# LEARNER PROFILE & SRS ENDPOINTS
# -----------------------------------------------------------------------------

@require_GET
def learner_profile_api(request: HttpRequest) -> JsonResponse:
    profile = _get_profile(request)
    return JsonResponse({"ok": True, "profile": profile.report()})


@require_GET
def learner_reviews_api(request: HttpRequest) -> JsonResponse:
    profile = _get_profile(request)
    due_skills = profile.get_due_srs_skills()
    return JsonResponse({
        "ok": True,
        "due_count": len(due_skills),
        "due_skills": due_skills,
    })


@csrf_exempt
@require_POST
def record_skill_review_api(request: HttpRequest) -> JsonResponse:
    data = _json_body(request)
    skill = data.get("skill")
    rating = data.get("rating", "good")

    if not skill:
        return JsonResponse({"ok": False, "error": "Field 'skill' is required."}, status=400)

    profile = _get_profile(request)
    srs_dict = dict(profile.srs_state)
    current_srs = srs_dict.get(skill)
    srs_dict[skill] = compute_next_srs_state(current_srs, rating)
    profile.srs_state = srs_dict
    profile.save(update_fields=["srs_state", "updated_at"])

    return JsonResponse({
        "ok": True,
        "skill": skill,
        "srs_state": srs_dict[skill],
    })


# -----------------------------------------------------------------------------
# ASSESSMENTS & DIAGNOSTIC ENDPOINTS
# -----------------------------------------------------------------------------

@csrf_exempt
@require_POST
def assessment_start_api(request: HttpRequest) -> JsonResponse:
    data = _json_body(request)
    level = data.get("level", "all")
    mode = data.get("mode", "sentence")

    profile = _get_profile(request)
    try:
        state = initialise_session_state(level=level, mode=mode, profile=profile)
    except ValueError as exc:
        return JsonResponse({"ok": False, "error": str(exc)}, status=400)

    save_state(request, state)
    total_items = state.get("total_paragraphs") or state.get("total_tasks") or state.get("total_questions", 10)

    return JsonResponse({
        "ok": True,
        "test_id": state["id"],
        "mode": state.get("test_type", "sentence"),
        "level": state.get("level", "all"),
        "total_items": total_items,
        "question": current_question_payload(state),
    })


@csrf_exempt
@require_http_methods(["GET", "POST"])
def diagnostic_assessment_api(request: HttpRequest) -> JsonResponse:
    if request.method == "GET":
        return JsonResponse({"ok": True, "package": build_diagnostic_package()})

    # POST: evaluate answers
    data = _json_body(request)
    grammar_answers = data.get("grammar_answers", {})
    writing_scores = data.get("writing_scores")
    speaking_scores = data.get("speaking_scores")

    result = evaluate_diagnostic_results(
        grammar_answers=grammar_answers,
        writing_scores=writing_scores,
        speaking_scores=speaking_scores,
    )

    # Persist in learner profile
    profile = _get_profile(request)
    if "mastery_breakdown" in result:
        profile.grammar_mastery = {
            k.lower().replace(" ", "_"): v / 100.0
            for k, v in result["mastery_breakdown"].items()
        }
        profile.cefr_level = result["cefr_level"]
        profile.ielts_overall = result["ielts_overall"]
        profile.save(update_fields=["grammar_mastery", "cefr_level", "ielts_overall", "updated_at"])

    return JsonResponse({"ok": True, "diagnostic_report": result})


# -----------------------------------------------------------------------------
# "WHY WAS THIS WRONG?" CONTRASTIVE ENDPOINT
# -----------------------------------------------------------------------------

@csrf_exempt
@require_POST
def contrastive_explanation_api(request: HttpRequest) -> JsonResponse:
    data = _json_body(request)
    question = data.get("question", "")
    selected_answer = data.get("selected_answer", "")
    correct_answer = data.get("correct_answer", "")
    topic = data.get("topic", "")
    rule = data.get("rule", "")
    explanation = data.get("explanation", "")

    if not question or not selected_answer or not correct_answer:
        return JsonResponse({
            "ok": False,
            "error": "question, selected_answer, and correct_answer are required.",
        }, status=400)

    result = explain_incorrect_answer(
        question=question,
        selected_answer=selected_answer,
        correct_answer=correct_answer,
        topic=topic,
        rule=rule,
        explanation=explanation,
    )
    return JsonResponse({"ok": True, "contrastive": result})


# -----------------------------------------------------------------------------
# SPEAKING EVALUATION ENDPOINT
# -----------------------------------------------------------------------------

@csrf_exempt
@require_POST
def speaking_evaluate_api(request: HttpRequest) -> JsonResponse:
    data = _json_body(request)
    transcript = data.get("transcript", "")
    duration_seconds = float(data.get("duration_seconds", 60.0))
    part = int(data.get("part", 2))
    task_prompt = data.get("prompt_title", "")

    if not transcript.strip():
        return JsonResponse({"ok": False, "error": "Speech transcript is required."}, status=400)

    analysis = analyze_speaking(
        transcript=transcript,
        duration_seconds=duration_seconds,
        part=part,
        task_prompt=task_prompt,
    )

    profile = _get_profile(request)
    SpeakingSubmission.objects.create(
        profile=profile,
        prompt_title=task_prompt or f"Part {part} Speaking",
        part=part,
        transcript=transcript,
        duration_seconds=duration_seconds,
        fluency_score=analysis["bands"]["fluency"],
        lexical_score=analysis["bands"]["lexical_resource"],
        grammar_score=analysis["bands"]["grammatical_range"],
        pronunciation_score=analysis["bands"]["pronunciation"],
        overall_band=analysis["overall_band"],
        metrics={
            "wpm": analysis["words_per_minute"],
            "filler_count": analysis["filler_count"],
            "ttr": analysis["type_token_ratio"],
        },
        feedback={
            "strengths": analysis["strengths"],
            "issues": analysis["issues"],
        },
    )

    # Update profile speaking estimate
    profile.speaking_profile = analysis["bands"]
    profile.save(update_fields=["speaking_profile", "updated_at"])

    return JsonResponse({"ok": True, "analysis": analysis})


# -----------------------------------------------------------------------------
# CONTEXTUAL VOCABULARY ENDPOINTS
# -----------------------------------------------------------------------------

@require_GET
def vocabulary_cards_api(request: HttpRequest) -> JsonResponse:
    topic = request.GET.get("topic")
    limit = int(request.GET.get("limit", 10))
    cards = get_contextual_vocabulary(topic=topic, limit=limit)
    return JsonResponse({"ok": True, "cards": cards})


@csrf_exempt
@require_POST
def vocabulary_sentence_evaluate_api(request: HttpRequest) -> JsonResponse:
    data = _json_body(request)
    word = data.get("word", "")
    sentence = data.get("sentence", "")

    if not word or not sentence:
        return JsonResponse({"ok": False, "error": "word and sentence are required."}, status=400)

    result = evaluate_learner_sentence(word=word, sentence=sentence)

    # Record progress
    profile = _get_profile(request)
    card_prog, _ = VocabularyCardProgress.objects.get_or_create(profile=profile, word=word.lower().strip())
    card_prog.review_count += 1
    if result.get("valid"):
        card_prog.success_count += 1
        card_prog.state = "mastered" if card_prog.success_count >= 2 else "learning"
    else:
        card_prog.state = "weak"
    card_prog.last_example = sentence
    card_prog.last_feedback = result.get("feedback", "")
    card_prog.save()

    return JsonResponse({"ok": True, "evaluation": result})


# -----------------------------------------------------------------------------
# AI TUTOR ENDPOINT
# -----------------------------------------------------------------------------

@csrf_exempt
@require_POST
def tutor_chat_api(request: HttpRequest) -> JsonResponse:
    data = _json_body(request)
    message = data.get("message", "").strip()
    history = data.get("history", [])

    if not message:
        return JsonResponse({"ok": False, "error": "message is required."}, status=400)

    profile = _get_profile(request)
    profile_data = profile.report()

    result = tutor_chat(
        user_message=message,
        profile_data=profile_data,
        conversation_history=history,
    )
    return JsonResponse({"ok": True, **result})


# -----------------------------------------------------------------------------
# LEARNING PLAN ENGINE ENDPOINT
# -----------------------------------------------------------------------------

@csrf_exempt
@require_http_methods(["GET", "POST"])
def learning_plan_api(request: HttpRequest) -> JsonResponse:
    profile = _get_profile(request)
    report = profile.report()

    if request.method == "POST":
        data = _json_body(request)
        target = float(data.get("target_band", profile.target_band or 7.5))
        days = int(data.get("days", 90))
        profile.target_band = target
        profile.save(update_fields=["target_band", "updated_at"])
    else:
        target = float(request.GET.get("target_band", profile.target_band or 7.5))
        days = int(request.GET.get("days", 90))

    plan = generate_learning_plan(
        current_band=report.get("ielts_overall", 6.5),
        target_band=target,
        days_to_exam=days,
        weak_skills=report.get("weak_skills"),
    )
    return JsonResponse({"ok": True, "plan": plan})


# -----------------------------------------------------------------------------
# MOBILE AUTHENTICATION & SECURESTORE ENDPOINTS
# -----------------------------------------------------------------------------

@csrf_exempt
@require_POST
def mobile_session_api(request: HttpRequest) -> JsonResponse:
    """Create or resume an authenticated session for the mobile application."""
    data = _json_body(request)
    device_id = data.get("device_id") or str(uuid.uuid4())
    user_id = data.get("user_id") or f"mobile_{device_id[:12]}"
    onboarding = data.get("onboarding_data") or {}

    access_token = f"ep_acc_{secrets.token_hex(16)}"
    refresh_token = f"ep_ref_{secrets.token_hex(24)}"

    # Initialize Django session store
    store = SessionStore(session_key=access_token)
    store["device_id"] = device_id
    store["user_id"] = user_id
    _save_session(store)
    request.session = store

    profile = LearnerProfile.get_or_create_for_session(access_token)
    profile.user_id = user_id

    # Apply onboarding preferences if provided
    if onboarding:
        if "cefr_level" in onboarding:
            profile.cefr_level = str(onboarding["cefr_level"]).upper()
        if "target_band" in onboarding:
            try:
                profile.target_band = float(onboarding["target_band"])
            except (ValueError, TypeError):
                pass
        profile.weakness_history.append({
            "event": "onboarding_completed",
            "goals": onboarding.get("learning_goal"),
            "target_daily_minutes": onboarding.get("daily_practice_target", 20),
            "priorities": onboarding.get("priorities", []),
        })
    profile.save()

    return JsonResponse({
        "ok": True,
        "access_token": access_token,
        "refresh_token": refresh_token,
        "session_key": access_token,
        "profile": profile.report(),
        "learning": learning_summary(request.session),
    }, status=201)


@csrf_exempt
@require_POST
def token_refresh_api(request: HttpRequest) -> JsonResponse:
    """Refresh access token for mobile client."""
    data = _json_body(request)
    refresh_token = data.get("refresh_token")
    if not refresh_token:
        return JsonResponse({"ok": False, "error": "refresh_token is required."}, status=400)

    # Issue refreshed tokens
    new_access_token = f"ep_acc_{secrets.token_hex(16)}"
    new_refresh_token = f"ep_ref_{secrets.token_hex(24)}"

    return JsonResponse({
        "ok": True,
        "access_token": new_access_token,
        "refresh_token": new_refresh_token,
    })


# -----------------------------------------------------------------------------
# COURSES & CURRICULUM REST API
# -----------------------------------------------------------------------------

@require_GET
def courses_list_api(request: HttpRequest) -> JsonResponse:
    """Return JSON catalogue of all general and IELTS courses with learner progress."""
    _get_profile(request)
    progress = request.session.get(PROGRESS_KEY, {})

    summaries = []
    for course in COURSES:
        summary = _course_summary(course, progress)
        summaries.append({
            "slug": course.slug,
            "title": course.title,
            "category": course.category,
            "level": course.level,
            "description": course.description,
            "outcomes": list(course.outcomes),
            "project": course.project,
            "minutes": course.minutes,
            "lesson_count": len(course.lessons),
            "completed_count": summary["completed_count"],
            "percent": summary["percent"],
            "is_complete": summary["is_complete"],
            "is_ielts": course.is_ielts,
            "skill": course.skill,
            "next_lesson_slug": summary["next_lesson"].slug if summary.get("next_lesson") else "",
        })

    return JsonResponse({
        "ok": True,
        "courses": summaries,
        "learning": learning_summary(request.session),
    })


@require_GET
def course_lesson_detail_api(request: HttpRequest, course_slug: str, lesson_slug: str) -> JsonResponse:
    """Return full JSON payload for an individual lesson."""
    _get_profile(request)
    canonical_course_slug, canonical_lesson_slug = LESSON_REDIRECTS.get((course_slug, lesson_slug), (course_slug, lesson_slug))
    try:
        course = _course(canonical_course_slug)
    except Http404:
        return JsonResponse({"ok": False, "error": "Course not found."}, status=404)

    lesson_idx = next((i for i, l in enumerate(course.lessons) if l.slug == canonical_lesson_slug), None)
    if lesson_idx is None:
        return JsonResponse({"ok": False, "error": "Lesson not found."}, status=404)

    lesson = course.lessons[lesson_idx]
    progress = request.session.get(PROGRESS_KEY, {})
    attempt = progress.get(course.slug, {}).get(lesson.slug, {})

    # Build structured activity payload if present
    activity_payload = None
    if lesson.activity:
        activity_payload = {
            "kind": lesson.activity.kind,
            "title": lesson.activity.title,
            "text": lesson.activity.text,
            "seconds": lesson.activity.seconds,
            "preparation_seconds": lesson.activity.preparation_seconds,
            "map_rows": [list(row) for row in lesson.activity.map_rows],
        }

    return JsonResponse({
        "ok": True,
        "course_slug": course.slug,
        "course_title": course.title,
        "lesson_number": lesson_idx + 1,
        "total_lessons": len(course.lessons),
        "lesson": {
            "slug": lesson.slug,
            "title": lesson.title,
            "minutes": lesson.minutes,
            "goal": lesson.goal,
            "skill": lesson.skill,
            "level": lesson.level,
            "technique": lesson.technique,
            "sections": [{"title": s.title, "text": s.text} for s in lesson.sections],
            "example": {
                "before": lesson.example.before,
                "after": lesson.example.after,
                "explanation": lesson.example.explanation,
            },
            "questions": [
                {
                    "prompt": q.prompt,
                    "options": list(q.options),
                    "correct": q.correct,
                    "explanation": q.explanation,
                }
                for q in lesson.questions
            ],
            "assignment": {
                "prompt": lesson.assignment.prompt,
                "min_words": lesson.assignment.min_words,
                "checklist": list(lesson.assignment.checklist),
                "sample": lesson.assignment.sample,
                "label": lesson.assignment.label,
            },
            "activity": activity_payload,
        },
        "saved_draft": attempt.get("draft", ""),
        "completed": bool(attempt.get("completed")),
        "previous_lesson": {"slug": course.lessons[lesson_idx - 1].slug, "title": course.lessons[lesson_idx - 1].title} if lesson_idx > 0 else None,
        "next_lesson": {"slug": course.lessons[lesson_idx + 1].slug, "title": course.lessons[lesson_idx + 1].title} if lesson_idx + 1 < len(course.lessons) else None,
    })


@csrf_exempt
@require_POST
def course_lesson_submit_api(request: HttpRequest, course_slug: str, lesson_slug: str) -> JsonResponse:
    """Submit drafted answers for a course lesson and compute completion & XP."""
    _get_profile(request)
    canonical_course_slug, canonical_lesson_slug = LESSON_REDIRECTS.get((course_slug, lesson_slug), (course_slug, lesson_slug))
    try:
        course = _course(canonical_course_slug)
    except Http404:
        return JsonResponse({"ok": False, "error": "Course not found."}, status=404)

    lesson_idx = next((i for i, l in enumerate(course.lessons) if l.slug == canonical_lesson_slug), None)
    if lesson_idx is None:
        return JsonResponse({"ok": False, "error": "Lesson not found."}, status=404)

    lesson = course.lessons[lesson_idx]
    data = _json_body(request)
    draft = str(data.get("draft", ""))
    answers = data.get("answers", {})
    reviewed = bool(data.get("reviewed", False))
    practised_aloud = bool(data.get("practised_aloud", True if not lesson.activity or lesson.activity.kind != "speaking" else False))

    # Evaluate multiple-choice answers
    correct_count = 0
    question_evaluations = []
    for idx, question in enumerate(lesson.questions):
        user_choice = str(answers.get(f"question_{idx}", answers.get(str(idx), ""))).strip()
        is_correct = user_choice == str(question.correct)
        if is_correct:
            correct_count += 1
        question_evaluations.append({
            "index": idx,
            "correct": is_correct,
            "selected": user_choice,
            "correct_option": question.correct,
            "explanation": question.explanation,
        })

    words = WORD_RE.findall(draft)
    word_count = len(words)
    min_words_met = word_count >= lesson.assignment.min_words

    all_questions_correct = correct_count == len(lesson.questions)
    is_complete = all_questions_correct and min_words_met and reviewed and practised_aloud

    # Save to session progress
    progress = dict(request.session.get(PROGRESS_KEY, {}))
    course_prog = dict(progress.get(course.slug, {}))
    already_complete = bool(course_prog.get(lesson.slug, {}).get("completed"))

    attempt = {
        "draft": draft,
        "answers": answers,
        "reviewed": reviewed,
        "practised_aloud": practised_aloud,
        "checked": True,
        "completed": already_complete or is_complete,
    }
    course_prog[lesson.slug] = attempt
    progress[course.slug] = course_prog
    request.session[PROGRESS_KEY] = progress

    xp_earned = 0
    if is_complete and not already_complete:
        record_activity(request.session)
        xp_earned = 40

    _save_session(request.session)
    summary = learning_summary(request.session)

    return JsonResponse({
        "ok": True,
        "completed": is_complete or already_complete,
        "newly_completed": is_complete and not already_complete,
        "all_questions_correct": all_questions_correct,
        "correct_count": correct_count,
        "total_questions": len(lesson.questions),
        "word_count": word_count,
        "min_words_required": lesson.assignment.min_words,
        "min_words_met": min_words_met,
        "xp_earned": xp_earned,
        "question_evaluations": question_evaluations,
        "learning": summary,
    })


# -----------------------------------------------------------------------------
# DAILY CHALLENGE REST API
# -----------------------------------------------------------------------------

@require_GET
def daily_challenge_api(request: HttpRequest) -> JsonResponse:
    """Return today's UTC word of the day and daily challenge."""
    today = learning_day()
    challenge = challenge_for_day(today)
    rewards = request.session.get(REWARDS_KEY, {})
    already_solved = today.isoformat() in rewards.get("daily_solved", [])

    return JsonResponse({
        "ok": True,
        "date": today.isoformat(),
        "already_solved": already_solved,
        "challenge": {
            "word": challenge.word,
            "word_class": challenge.word_class,
            "meaning": challenge.meaning,
            "example": challenge.example,
            "question": {
                "prompt": challenge.question.prompt,
                "options": list(challenge.question.options),
            },
        },
        "learning": learning_summary(request.session),
    })


@csrf_exempt
@require_POST
def daily_challenge_submit_api(request: HttpRequest) -> JsonResponse:
    """Validate daily challenge answer and award streak/XP."""
    today = learning_day()
    challenge = challenge_for_day(today)
    data = _json_body(request)

    date_str = data.get("date", today.isoformat())
    if date_str != today.isoformat():
        return JsonResponse({
            "ok": False,
            "error": "The daily challenge has refreshed. Please attempt today's question.",
        }, status=400)

    try:
        user_answer = int(data.get("answer", -1))
    except (ValueError, TypeError):
        return JsonResponse({"ok": False, "error": "Invalid answer format."}, status=400)

    is_correct = user_answer == challenge.question.correct
    rewards = request.session.get(REWARDS_KEY, {})
    already_solved = today.isoformat() in rewards.get("daily_solved", [])

    xp_earned = 0
    if is_correct and not already_solved:
        record_activity(request.session, daily=True, today=today)
        _save_session(request.session)
        xp_earned = 15

    return JsonResponse({
        "ok": True,
        "correct": is_correct,
        "correct_answer": challenge.question.correct,
        "explanation": challenge.question.explanation,
        "xp_earned": xp_earned,
        "learning": learning_summary(request.session),
    })


# -----------------------------------------------------------------------------
# LISTENING EXERCISES REST API
# -----------------------------------------------------------------------------

@require_GET
def listening_exercises_api(request: HttpRequest) -> JsonResponse:
    """Provide mobile listening drills with audio transcripts, questions, and speed variations."""
    _get_profile(request)
    exercises = []

    for course in COURSES:
        for lesson in course.lessons:
            if lesson.skill == "Listening" or (lesson.activity and lesson.activity.kind == "listening"):
                audio_text = lesson.activity.text if lesson.activity else lesson.example.after
                exercises.append({
                    "id": lesson.slug,
                    "title": lesson.title,
                    "course_slug": course.slug,
                    "level": lesson.level or "Intermediate",
                    "audio_text": audio_text,
                    "activity_title": lesson.activity.title if lesson.activity else lesson.title,
                    "speeds": [0.75, 1.0, 1.25, 1.5],
                    "modes": ["comprehension", "dictation", "shadowing"],
                    "questions": [
                        {
                            "prompt": q.prompt,
                            "options": list(q.options),
                            "correct": q.correct,
                            "explanation": q.explanation,
                        }
                        for q in lesson.questions
                    ],
                    "assignment": {
                        "prompt": lesson.assignment.prompt,
                        "min_words": lesson.assignment.min_words,
                        "sample": lesson.assignment.sample,
                    },
                })

    return JsonResponse({"ok": True, "exercises": exercises})


# -----------------------------------------------------------------------------
# OFFLINE BATCH SYNC REST API
# -----------------------------------------------------------------------------

@csrf_exempt
@require_POST
def offline_sync_api(request: HttpRequest) -> JsonResponse:
    """Deterministically synchronize offline actions, vocabulary reviews, and lesson completions."""
    profile = _get_profile(request)
    data = _json_body(request)
    actions = data.get("actions", [])

    processed_count = 0
    today = learning_day()

    for item in actions:
        act_type = item.get("type")
        payload = item.get("payload", {})

        if act_type == "RECORD_SRS_REVIEW":
            skill = payload.get("skill")
            rating = payload.get("rating", "good")
            if skill:
                srs_dict = dict(profile.srs_state)
                curr_srs = srs_dict.get(skill)
                srs_dict[skill] = compute_next_srs_state(curr_srs, rating)
                profile.srs_state = srs_dict
                processed_count += 1

        elif act_type == "COMPLETE_DAILY_CHALLENGE":
            date_val = payload.get("date", today.isoformat())
            ans = payload.get("answer")
            try:
                ch = challenge_for_day(date.fromisoformat(date_val))
                if int(ans) == ch.question.correct:
                    record_activity(request.session, daily=True, today=date.fromisoformat(date_val))
                    processed_count += 1
            except Exception:
                pass

        elif act_type == "SUBMIT_LESSON":
            c_slug = payload.get("course_slug")
            l_slug = payload.get("lesson_slug")
            if c_slug and l_slug:
                progress = dict(request.session.get(PROGRESS_KEY, {}))
                course_prog = dict(progress.get(c_slug, {}))
                course_prog[l_slug] = {"completed": True, "checked": True}
                progress[c_slug] = course_prog
                request.session[PROGRESS_KEY] = progress
                record_activity(request.session)
                processed_count += 1

        elif act_type == "SUBMIT_VOCAB_EXAMPLE":
            word = payload.get("word", "").strip().lower()
            sentence = payload.get("sentence", "").strip()
            if word and sentence:
                eval_res = evaluate_learner_sentence(word=word, sentence=sentence)
                card_prog, _ = VocabularyCardProgress.objects.get_or_create(profile=profile, word=word)
                card_prog.review_count += 1
                if eval_res.get("valid"):
                    card_prog.success_count += 1
                    card_prog.state = "mastered" if card_prog.success_count >= 2 else "learning"
                card_prog.last_example = sentence
                card_prog.last_feedback = eval_res.get("feedback", "")
                card_prog.save()
                processed_count += 1

    profile.save()
    _save_session(request.session)

    return JsonResponse({
        "ok": True,
        "processed_count": processed_count,
        "profile": profile.report(),
        "learning": learning_summary(request.session),
    })
