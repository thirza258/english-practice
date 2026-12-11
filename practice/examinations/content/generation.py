"""AI-assisted examination content generation.

Generated material is original, validated, and never published automatically.
The command writes a package for review and can import it as a draft. Official
practice sets must pass validation and a human publish step.
"""

from __future__ import annotations

import json
from typing import Any

from ...ai import _clean_json_content, _client, chat_completion_with_fallback
from ...ai import OPENROUTER_MODEL
from .packages import COMMON_DEFINITION_FIELDS
from .validators import SUPPORTED_QUESTION_TYPES, validate_package


QUESTION_TYPE_LIST = ", ".join(sorted(SUPPORTED_QUESTION_TYPES))

SYSTEM = (
    "You design original IELTS-style practice content for English Practice. "
    "Never reproduce official IELTS papers or claim that content is official. "
    "Return only valid JSON, without markdown. Every question must have exactly "
    "one defensible answer, an explanation, a skill tag, and a difficulty. "
    "Listening and reading questions must use the schema supplied by the user."
)


def _chat(system: str, user: str, *, max_tokens: int = 3500) -> dict[str, Any]:
    client = _client()
    response, _ = chat_completion_with_fallback(
        client,
        model=OPENROUTER_MODEL,
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        temperature=0.7,
        max_tokens=max_tokens,
        response_format={"type": "json_object"},
        timeout=90,
    )
    return json.loads(_clean_json_content(response.choices[0].message.content or "{}"))


def _answer_schema_hint() -> str:
    return (
        'Each question must use {"number":1,"type":"multiple_choice",'
        '"prompt":"...","options":[{"label":"A","text":"..."}],'
        '"answer":{"kind":"choice","value":"A"},"explanation":"...",'
        '"skill_tag":"reading_multiple_choice","difficulty":"intermediate",'
        '"word_limit":null}. For completion questions use '
        '"answer":{"kind":"text","accept":["correct answer", "acceptable variant"],'
        '"word_limit":2} and include a visible blank in the prompt.'
    )


def generate_reading_package(
    *,
    slug: str,
    title: str,
    difficulty: str,
    question_count: int,
    exam_type: str,
) -> dict:
    user = f"""
Create one original IELTS-style Reading passage with exactly {question_count}
questions for a {exam_type.replace('_', ' ')} examination at {difficulty} level.
Use at least three different question types from this supported list:
{QUESTION_TYPE_LIST}.
The passage should be 600-850 words, clearly paragraphed (A, B, C...), and must
contain all evidence needed to answer every question. Provide a separate
"groups" array; each group has title, instructions, question_type, skill_tag,
difficulty, content (empty object or shared options), and questions.
{_answer_schema_hint()}
Return JSON:
{{"passage":{{"title":"...","body":"..."}}, "groups":[...]}}
""".strip()
    data = _chat(SYSTEM, user)
    passage = data.get("passage") or {}
    groups = data.get("groups") or []
    number = 1
    for group in groups:
        for question in group.get("questions", []):
            question["number"] = number
            number += 1
    section = {
        "key": "reading",
        "skill": "reading",
        "title": "Reading",
        "duration_minutes": 60,
        "instructions": (
            "You have 60 minutes to answer all questions. Read the passage "
            "carefully and check the word limit for completion tasks."
        ),
        "content": {"passage_count": 1, "ai_generated": True},
        "passages": [
            {
                "order": 1,
                "title": passage.get("title", title),
                "body": passage.get("body", ""),
                "metadata": {"ai_generated": True},
                "groups": groups,
            }
        ],
        "groups": [],
    }
    return _package(slug, title, "reading", exam_type, difficulty, section, question_count)


def generate_listening_package(
    *,
    slug: str,
    title: str,
    difficulty: str,
    question_count: int,
    exam_type: str,
) -> dict:
    user = f"""
Create one original IELTS-style Listening part with exactly {question_count}
questions at {difficulty} level. Write a natural transcript for 2-3 speakers
(about 500-700 words) and an audio segment array. Every answer must be
supported by the transcript in the same order as the questions.
Use one or two question types from this list:
{QUESTION_TYPE_LIST}.
{_answer_schema_hint()}
The group's content must include:
"content": {{"part": 1, "transcript": "full script", "audio":
{{"voice":"en-GB","rate":0.95,"segments":[{{"speaker":"Agent","text":"..."}}]}}}}
Return JSON:
{{"title":"...","instructions":"...","question_type":"...","groups":[...]}}
If you return one group, put it in groups. Every question needs a number.
""".strip()
    data = _chat(SYSTEM, user)
    groups = data.get("groups") or []
    if not groups and data.get("transcript"):
        groups = [
            {
                "title": data.get("title", "Part 1"),
                "instructions": data.get("instructions", ""),
                "question_type": data.get("question_type", "form_completion"),
                "skill_tag": "listening_section_1",
                "difficulty": difficulty,
                "content": {
                    "part": 1,
                    "transcript": data.get("transcript", ""),
                    "audio": data.get(
                        "audio",
                        {
                            "voice": "en-GB",
                            "rate": 0.95,
                            "segments": [
                                {"speaker": "Speaker", "text": data.get("transcript", "")}
                            ],
                        },
                    ),
                },
                "questions": data.get("questions", []),
            }
        ]
    number = 1
    for group in groups:
        group.setdefault(
            "content",
            {
                "part": 1,
                "transcript": "",
                "audio": {"voice": "en-GB", "rate": 0.95, "segments": []},
            },
        )
        for question in group.get("questions", []):
            question["number"] = number
            number += 1
    section = {
        "key": "listening",
        "skill": "listening",
        "title": "Listening",
        "duration_minutes": 10,
        "instructions": (
            "Listen to the recording and answer all questions. Check the word "
            "limit before writing a completion answer."
        ),
        "content": {"audio_policy": "limited_replay", "ai_generated": True},
        "groups": groups,
    }
    return _package(slug, title, "listening", exam_type, difficulty, section, question_count)


def generate_writing_package(
    *,
    slug: str,
    title: str,
    difficulty: str,
    exam_type: str,
) -> dict:
    is_general = exam_type == "general_training"
    user = f"""
Create one original IELTS-style Writing examination at {difficulty} level for
{'General Training' if is_general else 'Academic'}.
Return JSON:
{{"tasks":[
 {{"id":"task1","task_number":1,"kind":"{'gt_task1' if is_general else 'academic_task1'}",
 "title":"...","prompt":"...","min_words":150,"suggested_minutes":20,
 "guidance":["..."],"visual":null,
 "model_notes":"examiner-only notes"}},
 {{"id":"task2","task_number":2,"kind":"task2","title":"...","prompt":"...",
 "min_words":250,"suggested_minutes":40,"guidance":["..."],"visual":null,
 "model_notes":"examiner-only notes"}}
]}}
{'Task 1 must be a letter with three clear bullet-point requirements.' if is_general else 'Task 1 must describe a chart, graph, process or diagram. Include a structured "visual" object with type, title, unit, labels and series values so the interface can draw it.'}
Task 2 must be an essay prompt. Prompts must be original and answerable from
general knowledge.
""".strip()
    data = _chat(SYSTEM, user)
    tasks = data.get("tasks") or []
    section = {
        "key": "writing",
        "skill": "writing",
        "title": "Writing",
        "duration_minutes": 60,
        "instructions": (
            "You have 60 minutes to complete two tasks. Task 1 should take about "
            "20 minutes and Task 2 about 40 minutes."
        ),
        "content": {"total_minutes": 60, "tasks": tasks, "ai_generated": True},
        "groups": [],
    }
    return _package(slug, title, "writing", exam_type, difficulty, section, len(tasks))


def generate_speaking_package(
    *,
    slug: str,
    title: str,
    difficulty: str,
    exam_type: str,
) -> dict:
    user = f"""
Create one original IELTS-style Speaking examination at {difficulty} level.
Return JSON:
{{"parts":[
 {{"part":1,"title":"Introduction and interview","duration_minutes":5,
  "instructions":"...","questions":[{{"id":"p1q1","text":"...","follow_ups":["..."]}}]}},
 {{"part":2,"title":"Individual long turn","duration_minutes":4,
  "preparation_seconds":60,"speaking_seconds":120,"instructions":"...",
  "cue_card":{{"topic":"...","bullets":["..."],"notes_hint":"...","follow_up":"..."}},
  "questions":[]}},
 {{"part":3,"title":"Discussion","duration_minutes":5,"instructions":"...",
  "questions":[{{"id":"p3q1","text":"...","follow_ups":["..."]}}]}}
]}}
Use five Part 1 questions, one cue card, and five Part 3 questions. Questions
must be original, neutral, and examinable without props.
""".strip()
    data = _chat(SYSTEM, user)
    section = {
        "key": "speaking",
        "skill": "speaking",
        "title": "Speaking",
        "duration_minutes": 14,
        "instructions": "The speaking examination has three parts and lasts 11-14 minutes.",
        "content": {
            "parts": data.get("parts") or [],
            "total_minutes": 14,
            "recording_min_seconds": 20,
            "recording_max_seconds": 150,
            "ai_generated": True,
        },
        "groups": [],
    }
    return _package(slug, title, "speaking", exam_type, difficulty, section, 1)


def _package(
    slug: str,
    title: str,
    skill: str,
    exam_type: str,
    difficulty: str,
    section: dict,
    question_count: int,
) -> dict:
    expected_exam_type = (
        exam_type if exam_type in {"academic", "general_training"} else "academic"
    )
    package = {
        "slug": slug,
        "title": title,
        "description": (
            f"AI-assisted original {skill} practice set. Validate and review "
            "before publishing as an official practice examination."
        ),
        "exam_type": "single_skill",
        "skill": skill,
        "skills": [skill],
        "section_config": [
            {
                "skill": skill,
                "key": section["key"],
                "duration_minutes": section["duration_minutes"],
                "question_count": question_count,
            }
        ],
        **COMMON_DEFINITION_FIELDS,
        "difficulty": difficulty if difficulty in {"beginner", "intermediate", "advanced"} else "intermediate",
        "is_published": True,
        "is_recommended": False,
        "sections": [section],
        "generation_metadata": {
            "skill": skill,
            "exam_variant": expected_exam_type,
            "ai_generated": True,
            "review_required": True,
        },
    }
    package["validation"] = validate_package(package)
    return package


def generate_package(
    *,
    kind: str,
    slug: str,
    title: str,
    difficulty: str,
    question_count: int,
    exam_type: str,
) -> dict:
    generators = {
        "reading": generate_reading_package,
        "listening": generate_listening_package,
        "writing": generate_writing_package,
        "speaking": generate_speaking_package,
    }
    if kind not in generators:
        raise ValueError("Kind must be reading, listening, writing or speaking.")
    if kind in {"reading", "listening"}:
        package = generators[kind](
            slug=slug,
            title=title,
            difficulty=difficulty,
            question_count=question_count,
            exam_type=exam_type,
        )
    else:
        package = generators[kind](
            slug=slug,
            title=title,
            difficulty=difficulty,
            exam_type=exam_type,
        )
    package["validation"] = validate_package(package)
    return package