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
from typing import Any

from django.http import HttpRequest, JsonResponse
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from .contrastive import explain_incorrect_answer
from .diagnostic import build_diagnostic_package, evaluate_diagnostic_results
from .learning_plan import generate_learning_plan
from .models import LearnerProfile, SpeakingSubmission, VocabularyCardProgress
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


def _get_profile(request: HttpRequest) -> LearnerProfile:
    if not request.session.session_key:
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
