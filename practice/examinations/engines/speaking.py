"""Speaking examination engine.

Recordings are stored privately. Assessment is transcript-based: fluency,
lexical resource and grammatical range are measured and optionally reviewed by
an AI examiner. Pronunciation is *not* scored in this deployment because no
acoustic model is available; it is reported as unassessed instead of invented.
"""

from __future__ import annotations

import json
import os
import uuid
from pathlib import Path
from typing import Any

from django.conf import settings
from django.utils import timezone

from ...ai import (
    _clean_json_content,
    _client,
    chat_completion_with_fallback,
    evaluate_exam_speaking,
)
from ...models import ExamAssessment, ExamSpeakingRecording
from ...speaking import analyze_speaking
from .scoring import average_criteria, confidence_for_skill


SPEAKING_CRITERIA = {
    "fluency": "Fluency & Coherence",
    "lexical_resource": "Lexical Resource",
    "grammatical_range": "Grammatical Range & Accuracy",
    "pronunciation": "Pronunciation",
}

PRONUNCIATION_NOTE = (
    "Pronunciation was not acoustically analysed. No audio model is configured "
    "for this examination, so no pronunciation band is claimed. Recordings are "
    "kept for replay and self-review. Fluency here is based on the transcript "
    "and timing, not on measured pauses or intonation."
)

STYLE_INTROS = {
    "standard": "Good morning. My name is Alex and I will be your examiner today. Can you hear me clearly?",
    "encouraging": "Hello, and welcome. I'm Alex, your examiner. Take your time and speak as fully as you can. Let's begin.",
    "brisk": "Good morning. I'm your examiner. We have limited time, so let's begin straight away.",
}


def _ai_enabled() -> bool:
    if os.environ.get("WRITING_AI_ENABLED", "").strip().lower() in {"0", "false", "no", "off"}:
        return False
    if not settings.EXAM_AI_ENABLED:
        return False
    return bool(os.environ.get("OPENROUTER_API_KEY") or os.environ.get("OPENAI_API_KEY"))


def examiner_intro(examiner_style: str = "standard") -> str:
    return STYLE_INTROS.get(examiner_style, STYLE_INTROS["standard"])


def _part_questions(part: dict) -> list[dict]:
    return list(part.get("questions") or [])


def _asked_ids(history: list[dict]) -> set[str]:
    return {
        str(item.get("item_id"))
        for item in history
        if item.get("role") == "examiner" and item.get("item_id")
    }


def _last_candidate_answer(history: list[dict]) -> str:
    for item in reversed(history):
        if item.get("role") == "candidate" and item.get("text"):
            return str(item["text"])
    return ""


def _scripted_turn(section: dict, history: list[dict], examiner_style: str) -> dict[str, Any] | None:
    """Return the next examiner turn from the authored structure."""

    parts = list((section.get("content") or {}).get("parts") or [])
    asked = _asked_ids(history)
    last_answer = _last_candidate_answer(history)
    short_answer = len(last_answer.split()) < 25
    follow_up_frequency = {
        "standard": 1,
        "encouraging": 2,
        "brisk": 0,
    }.get(examiner_style, 1)

    for part in parts:
        part_number = int(part.get("part") or 1)
        if part_number == 2:
            cue = part.get("cue_card") or {}
            cue_id = f"p2_cue"
            if cue_id not in asked:
                return {
                    "done": False,
                    "kind": "cue_card",
                    "part": 2,
                    "item_id": cue_id,
                    "text": cue.get("topic", "Describe the topic on your cue card."),
                    "cue_card": cue,
                    "preparation_seconds": int(part.get("preparation_seconds") or 60),
                    "speaking_seconds": int(part.get("speaking_seconds") or 120),
                    "instructions": part.get("instructions", ""),
                }
            follow_up = str(cue.get("follow_up", "")).strip()
            follow_id = f"p2_follow"
            if follow_up and follow_id not in asked:
                return {
                    "done": False,
                    "kind": "follow_up",
                    "part": 2,
                    "item_id": follow_id,
                    "text": follow_up,
                    "preparation_seconds": 0,
                    "speaking_seconds": 30,
                }
            continue

        for question in _part_questions(part):
            item_id = f"p{part_number}_{question.get('id')}"
            if item_id not in asked:
                return {
                    "done": False,
                    "kind": "question",
                    "part": part_number,
                    "item_id": item_id,
                    "text": question.get("text", ""),
                    "preparation_seconds": 0,
                    "speaking_seconds": 45 if part_number == 1 else 60,
                }
            follow_ups = list(question.get("follow_ups") or [])
            if short_answer and follow_up_frequency:
                for index, follow_up in enumerate(follow_ups[:follow_up_frequency]):
                    follow_id = f"{item_id}_f{index}"
                    if follow_id not in asked:
                        return {
                            "done": False,
                            "kind": "follow_up",
                            "part": part_number,
                            "item_id": follow_id,
                            "text": follow_up,
                            "preparation_seconds": 0,
                            "speaking_seconds": 30 if part_number == 1 else 45,
                        }
    return None


def _ai_follow_up(
    *,
    last_answer: str,
    part: int,
    examiner_style: str,
) -> str | None:
    """Optional contextual follow-up. Fails silently to the scripted sequence."""

    if not _ai_enabled() or len(last_answer.split()) < 8:
        return None
    try:
        client = _client()
        response, _ = chat_completion_with_fallback(
            client,
            model=os.environ.get("OPENROUTER_MODEL", "openrouter/free"),
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You are an IELTS speaking examiner. Write ONE short, neutral "
                        "follow-up question about the candidate's answer. Never give "
                        "hints, corrections, or feedback, and never comment on "
                        "pronunciation. Return JSON: {\"follow_up\":\"...\"}."
                    ),
                },
                {
                    "role": "user",
                    "content": (
                        f"PART: {part}\nSTYLE: {examiner_style}\n"
                        f"CANDIDATE ANSWER:\n{last_answer[:1200]}"
                    ),
                },
            ],
            temperature=0.4,
            max_tokens=80,
            response_format={"type": "json_object"},
            timeout=15,
        )
        data = json.loads(_clean_json_content(response.choices[0].message.content or "{}"))
        follow_up = " ".join(str(data.get("follow_up", "")).split())
        return follow_up[:240] or None
    except Exception:
        return None


def next_examiner_turn(
    section: dict,
    history: list[dict],
    *,
    examiner_style: str = "standard",
    use_ai: bool = False,
) -> dict[str, Any]:
    """Live-examiner state machine. Never returns answer keys or explanations."""

    turn = _scripted_turn(section, history, examiner_style)
    if turn is not None:
        # Occasionally replace a scripted follow-up with a contextual one.
        if (
            use_ai
            and turn.get("kind") == "follow_up"
            and examiner_style in {"standard", "encouraging"}
        ):
            contextual = _ai_follow_up(
                last_answer=_last_candidate_answer(history),
                part=int(turn.get("part") or 1),
                examiner_style=examiner_style,
            )
            if contextual:
                turn["text"] = contextual
                turn["generated"] = True
        return turn
    return {
        "done": True,
        "kind": "end",
        "text": "That is the end of the speaking examination. Thank you.",
        "part": 3,
    }


def save_recording(
    section_attempt,
    *,
    part: int,
    question_id: str,
    audio,
    transcript: str,
    duration_seconds: float,
) -> ExamSpeakingRecording:
    if audio is not None:
        suffix = Path(str(getattr(audio, "name", ""))).suffix.lower()
        audio.name = f"{uuid.uuid4().hex}{suffix}"
    return ExamSpeakingRecording.objects.create(
        attempt=section_attempt.attempt,
        section_attempt=section_attempt,
        part=part,
        question_id=question_id,
        audio=audio,
        transcript=transcript,
        duration_seconds=duration_seconds,
    )


def _part_transcript(recordings: list[ExamSpeakingRecording], part_number: int) -> str:
    texts = [
        recording.transcript.strip()
        for recording in recordings
        if recording.part == part_number and recording.transcript.strip()
    ]
    return " ".join(texts)


def _local_bands(metrics: dict[str, Any]) -> dict[str, float]:
    return {
        "fluency": float(metrics["bands"]["fluency"]),
        "lexical_resource": float(metrics["bands"]["lexical_resource"]),
        "grammatical_range": float(metrics["bands"]["grammatical_range"]),
    }


def _metrics_digest(metrics: dict[str, Any]) -> str:
    return (
        f"words={metrics['word_count']}; wpm={metrics['words_per_minute']}; "
        f"fillers={metrics['filler_count']} ({metrics['filler_density']}); "
        f"ttr={metrics['type_token_ratio']}; subordinators={metrics['subordinator_count']}; "
        f"duration={round(metrics['duration_seconds'])}s"
    )


def assess_speaking_section(section_attempt, section: dict, *, force: bool = False) -> dict[str, Any]:
    recordings = list(
        ExamSpeakingRecording.objects.filter(section_attempt=section_attempt).order_by(
            "part", "created_at"
        )
    )
    parts = list((section.get("content") or {}).get("parts") or [])
    assessment, _ = ExamAssessment.objects.get_or_create(
        section_attempt=section_attempt,
        task_id="speaking_overall",
        defaults={"attempt": section_attempt.attempt, "skill": "speaking", "kind": "speaking"},
    )
    if assessment.status in {"completed", "local_estimate"} and not force:
        return _assessment_payload(assessment)

    part_summaries = []
    combined_transcripts = []
    for part in parts:
        part_number = int(part.get("part") or 1)
        transcript = _part_transcript(recordings, part_number)
        part_recordings = [r for r in recordings if r.part == part_number]
        duration = sum(r.duration_seconds for r in part_recordings)
        if transcript:
            combined_transcripts.append(transcript)
        part_summaries.append(
            {
                "part": part_number,
                "title": part.get("title", f"Part {part_number}"),
                "transcript": transcript,
                "duration_seconds": round(duration, 1),
                "recordings": [
                    {
                        "id": recording.pk,
                        "question_id": recording.question_id,
                        "duration_seconds": recording.duration_seconds,
                        "has_audio": bool(recording.audio),
                    }
                    for recording in part_recordings
                ],
            }
        )

    transcript = " ".join(combined_transcripts).strip()
    duration_seconds = sum(r.duration_seconds for r in recordings)
    has_audio = any(recording.audio for recording in recordings)

    if not transcript:
        if has_audio:
            assessment.status = "pending"
            assessment.error = "Audio was saved but no transcript is available yet."
            assessment.feedback = {
                "part_summaries": part_summaries,
                "notes": [
                    "Your recordings were saved. Speech-to-text is unavailable in this "
                    "browser session, so assessment is pending. Add a transcript on the "
                    "speaking page or retry assessment later."
                ],
            }
        else:
            assessment.status = "skipped"
            assessment.band = 0.0
            assessment.criteria = [
                {
                    "key": key,
                    "label": label,
                    "band": 0.0 if key != "pronunciation" else None,
                    "comment": (
                        "No spoken response was submitted."
                        if key != "pronunciation"
                        else PRONUNCIATION_NOTE
                    ),
                }
                for key, label in SPEAKING_CRITERIA.items()
            ]
            assessment.feedback = {
                "part_summaries": part_summaries,
                "notes": ["No spoken response was submitted."],
            }
        assessment.completed_at = timezone.now()
        assessment.save()
        return _assessment_payload(assessment)

    metrics = analyze_speaking(
        transcript=transcript,
        duration_seconds=max(duration_seconds, 1.0),
        part=2,
        task_prompt="IELTS Speaking examination",
    )
    local_bands = _local_bands(metrics)
    ai_report = None
    ai_error = None
    if _ai_enabled() and metrics["word_count"] >= 20:
        try:
            ai_report = evaluate_exam_speaking(
                transcript=transcript,
                duration_seconds=duration_seconds,
                part_summaries=part_summaries,
                metrics_digest=_metrics_digest(metrics),
                local_bands=local_bands,
            )
        except Exception as exc:
            ai_error = f"{type(exc).__name__}: {exc}"[:300]

    if ai_report:
        bands = dict(ai_report["bands"])
        comments = dict(ai_report["comments"])
        status = "completed"
        assessed_by = "examiner"
        provider = "openrouter"
        model = str(ai_report.get("model", ""))
        strengths = ai_report["strengths"]
        improvements = ai_report["improvements"]
        corrections = ai_report["corrections"]
        improved_answers = ai_report["improved_answers"]
        notes = [
            "The examiner assessed the transcript only. Pronunciation is unassessed."
        ]
    else:
        bands = local_bands
        comments = {
            "fluency": (
                f"{metrics['word_count']} words at {metrics['words_per_minute']} words per minute, "
                f"with {metrics['filler_count']} filler expression(s)."
            ),
            "lexical_resource": (
                f"Type-token ratio {metrics['type_token_ratio']} across "
                f"{metrics['unique_words']} different words."
            ),
            "grammatical_range": (
                f"{metrics['subordinator_count']} subordinating conjunction(s) detected."
            ),
        }
        status = "local_estimate"
        assessed_by = "measured"
        provider = "measured"
        model = ""
        strengths = metrics["strengths"]
        improvements = metrics["issues"]
        corrections = []
        improved_answers = []
        notes = [
            "No AI examiner is configured, so these bands come from transcript metrics only."
        ]
        if ai_error:
            notes.append(
                "The AI examiner could not be reached; the transcript measurements stand alone."
            )

    speaking_band = average_criteria(list(bands.values()))
    criteria = [
        {
            "key": "fluency",
            "label": SPEAKING_CRITERIA["fluency"],
            "band": bands.get("fluency"),
            "comment": comments.get("fluency", ""),
        },
        {
            "key": "lexical_resource",
            "label": SPEAKING_CRITERIA["lexical_resource"],
            "band": bands.get("lexical_resource"),
            "comment": comments.get("lexical_resource", ""),
        },
        {
            "key": "grammatical_range",
            "label": SPEAKING_CRITERIA["grammatical_range"],
            "band": bands.get("grammatical_range"),
            "comment": comments.get("grammatical_range", ""),
        },
        {
            "key": "pronunciation",
            "label": SPEAKING_CRITERIA["pronunciation"],
            "band": None,
            "comment": PRONUNCIATION_NOTE,
        },
    ]
    assessment.status = status
    assessment.provider = provider
    assessment.model = model
    assessment.error = ai_error or ""
    assessment.band = speaking_band
    assessment.criteria = criteria
    assessment.provisional_bands = {**local_bands, "pronunciation": None}
    assessment.feedback = {
        "transcript": transcript,
        "part_summaries": part_summaries,
        "strengths": strengths,
        "improvements": improvements,
        "corrections": corrections,
        "improved_answers": improved_answers,
        "notes": notes,
        "pronunciation_note": PRONUNCIATION_NOTE,
        "limited_assessment": True,
        "assessed_by": assessed_by,
        "metrics": {
            "word_count": metrics["word_count"],
            "words_per_minute": metrics["words_per_minute"],
            "filler_count": metrics["filler_count"],
            "type_token_ratio": metrics["type_token_ratio"],
            "subordinator_count": metrics["subordinator_count"],
            "duration_seconds": round(duration_seconds, 1),
        },
        "confidence": confidence_for_skill("speaking", assessed_by=assessed_by),
    }
    assessment.completed_at = timezone.now()
    assessment.save()
    try:
        from ...models import LearnerProfile

        session_key = section_attempt.attempt.session_key
        if session_key:
            profile = LearnerProfile.get_or_create_for_session(session_key)
            profile.speaking_profile = {
                key: value
                for key, value in bands.items()
                if value is not None
            }
            profile.save(update_fields=["speaking_profile", "updated_at"])
    except Exception:
        pass
    return _assessment_payload(assessment)


def _assessment_payload(assessment: ExamAssessment) -> dict[str, Any]:
    return {
        "task_id": assessment.task_id,
        "skill": assessment.skill,
        "status": assessment.status,
        "band": assessment.band,
        "criteria": assessment.criteria,
        "feedback": assessment.feedback,
        "assessed_by": (assessment.feedback or {}).get("assessed_by", ""),
        "error": assessment.error,
        "limited_assessment": (assessment.feedback or {}).get("limited_assessment", False),
    }