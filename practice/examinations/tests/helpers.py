"""Shared helpers for examination tests."""

from __future__ import annotations

import json

from ..models import ExamAttempt, ExamDefinition, ExamQuestion
from ..content.selection import ensure_seed_content


def seed_content():
    ensure_seed_content()


def definition(slug: str) -> ExamDefinition:
    return ExamDefinition.objects.get(slug=slug)


def start_attempt(
    client,
    slug: str,
    *,
    mode: str = "practice",
    difficulty: str = "intermediate",
    extra: dict | None = None,
) -> ExamAttempt:
    data = {"mode": mode, "difficulty": difficulty}
    data.update(extra or {})
    response = client.post(f"/exams/{slug}/start/", data)
    assert response.status_code in {302, 303}, response.content[:500]
    return ExamAttempt.objects.order_by("-started_at").first()


def api_state(client, attempt: ExamAttempt) -> dict:
    response = client.get(f"/api/exams/attempts/{attempt.pk}/")
    assert response.status_code == 200, response.content[:500]
    return response.json()["state"]


def post_json(client, url: str, payload: dict | None = None):
    return client.post(
        url, data=json.dumps(payload or {}), content_type="application/json"
    )


def start_section(client, attempt: ExamAttempt, key: str):
    return post_json(client, f"/api/exams/attempts/{attempt.pk}/sections/{key}/start/")


def submit_section(client, attempt: ExamAttempt, key: str):
    return post_json(client, f"/api/exams/attempts/{attempt.pk}/sections/{key}/submit/")


def section_questions(attempt: ExamAttempt, section_key: str) -> list[ExamQuestion]:
    return list(
        ExamQuestion.objects.filter(
            group__section__key=section_key,
            group__section__version=attempt.version,
        ).order_by("question_number")
    )


def correct_value(question: ExamQuestion) -> str:
    spec = question.answer_spec or {}
    if spec.get("kind") == "choice":
        return str(spec.get("value", ""))
    accepted = spec.get("accept") or [""]
    return str(accepted[0])


def answer_correctly(
    client,
    attempt: ExamAttempt,
    section_key: str,
    *,
    limit: int | None = None,
    wrong: bool = False,
) -> int:
    answered = 0
    for question in section_questions(attempt, section_key):
        if limit is not None and answered >= limit:
            break
        value = correct_value(question)
        if wrong:
            value = "zzzz wrong answer"
            if len(value.split()) > (question.word_limit or 10):
                value = "zzzz"
        response = post_json(
            client,
            f"/api/exams/attempts/{attempt.pk}/answers/",
            {
                "section_key": section_key,
                "question_id": str(question.pk),
                "value": value,
            },
        )
        assert response.status_code == 200, response.content[:500]
        answered += 1
    return answered


def save_writing_response(
    client,
    attempt: ExamAttempt,
    task_id: str,
    text: str | None = None,
):
    text = text or (
        "Public transport deserves sustained investment because it moves many people "
        "efficiently. A reliable bus network reduces congestion and gives people without "
        "cars access to work. However, roads remain necessary for deliveries and rural "
        "journeys. The fairest policy therefore combines both, prioritising public "
        "transport where demand is highest. " * 6
    )
    return post_json(
        client,
        f"/api/exams/attempts/{attempt.pk}/writing/",
        {"section_key": "writing", "task_id": task_id, "text": text},
    )


def save_speaking_transcript(
    client,
    attempt: ExamAttempt,
    transcript: str | None = None,
    *,
    part: int = 1,
    question_id: str = "p1q1",
):
    transcript = transcript or (
        "I live in a small apartment near the city centre because it is close to my "
        "work, and I enjoy walking in the park at weekends. The area is lively but "
        "quiet in the evenings, which helps me relax."
    )
    return client.post(
        f"/api/exams/attempts/{attempt.pk}/sections/speaking/recordings/",
        {
            "part": str(part),
            "question_id": question_id,
            "transcript": transcript,
            "duration_seconds": "45",
        },
    )


def ai_writing_report(task_kind: str = "task2") -> dict:
    return {
        "bands": {
            "task_response": 7.0,
            "coherence_cohesion": 7.5,
            "lexical_resource": 7.0,
            "grammatical_range": 6.5,
        },
        "comments": {
            "task_response": "Addresses the question with a clear position.",
            "coherence_cohesion": "Ideas progress logically.",
            "lexical_resource": "Some precise vocabulary.",
            "grammatical_range": "A mix of complex structures with occasional slips.",
        },
        "strengths": ["Clear position"],
        "improvements": ["Develop the counterargument"],
        "corrections": [{"original": "peoples", "corrected": "people", "why": "plural noun"}],
        "vocabulary_upgrades": [{"basic": "big", "stronger": "substantial"}],
        "structure": ["The overview could come earlier."],
        "improved_example": "A more precise topic sentence.",
        "model": "mock-examiner",
    }


def ai_speaking_report() -> dict:
    return {
        "bands": {
            "fluency": 7.0,
            "lexical_resource": 7.5,
            "grammatical_range": 6.5,
        },
        "comments": {
            "fluency": "Develops answers with limited hesitation.",
            "lexical_resource": "Uses topic-specific vocabulary.",
            "grammatical_range": "Some complex forms, with minor errors.",
        },
        "strengths": ["Extended answers"],
        "improvements": ["Use more precise collocations"],
        "corrections": [],
        "improved_answers": [
            {"question": "Where do you live?", "improved_answer": "A more developed example."}
        ],
        "model": "mock-examiner",
    }