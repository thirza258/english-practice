"""Assemble original content into examination definitions and packages."""

from __future__ import annotations

import copy

from .listening import listening_section
from .reading import academic_reading_section, general_reading_section
from .speaking import speaking_section
from .writing import academic_writing_section, general_writing_section


COMMON_DEFINITION_FIELDS = {
    "mode": "exam_simulation",
    "difficulty": "intermediate",
    "strict_navigation": True,
    "timing_enforced": True,
    "audio_policy": "limited_replay",
    "speaking_mode": "recorded",
    "examiner_style": "standard",
    "allow_review_before_submit": True,
    "instant_feedback": False,
    "is_published": True,
    "is_recommended": False,
    "ordering": 0,
}


def _section_config(sections: list[dict]) -> list[dict]:
    config = []
    for section in sections:
        skill = section["skill"]
        if skill == "writing":
            count = len(section.get("content", {}).get("tasks", []))
        elif skill == "speaking":
            count = 1
        else:
            count = sum(
                len(group.get("questions", []))
                for group in section.get("groups", [])
            )
            if not count:
                count = sum(
                    len(group.get("questions", []))
                    for passage in section.get("passages", [])
                    for group in passage.get("groups", [])
                )
        config.append(
            {
                "skill": skill,
                "key": section["key"],
                "duration_minutes": section["duration_minutes"],
                "question_count": count,
            }
        )
    return config


def _full_package(exam_type: str) -> dict:
    is_academic = exam_type == "academic"
    label = "Academic" if is_academic else "General Training"
    reading = academic_reading_section() if is_academic else general_reading_section()
    writing = academic_writing_section() if is_academic else general_writing_section()
    sections = [listening_section(), reading, writing, speaking_section()]

    slug = "ielts-academic-full" if is_academic else "ielts-general-full"
    return {
        "slug": slug,
        "title": f"IELTS {label} Full Mock Examination",
        "description": (
            "A complete four-skill IELTS-style mock examination with "
            "authentic section timing, realistic navigation, automatic "
            "objective grading, AI-assisted writing and speaking assessment, "
            "and a detailed performance report."
        ),
        "exam_type": exam_type,
        "skill": "",
        "skills": ["listening", "reading", "writing", "speaking"],
        "section_config": _section_config(sections),
        **COMMON_DEFINITION_FIELDS,
        "audio_policy": "single_play",
        "is_recommended": is_academic,
        "ordering": 1 if is_academic else 2,
        "sections": sections,
    }


def _single_skill_package(skill: str, exam_type: str | None = None) -> dict:
    if skill == "listening":
        section = listening_section()
        title = "IELTS Listening Single-Skill Examination"
        slug = "ielts-listening-exam"
        description = "A complete 40-question Listening examination with four recorded parts and server-controlled audio."
        exam_kind = "single_skill"
        actual_type = "academic"
        ordering = 10
    elif skill == "reading":
        is_academic = exam_type != "general_training"
        section = academic_reading_section() if is_academic else general_reading_section()
        label = "Academic" if is_academic else "General Training"
        title = f"IELTS {label} Reading Single-Skill Examination"
        slug = "ielts-academic-reading-exam" if is_academic else "ielts-general-reading-exam"
        description = f"A complete 60-minute {label} Reading examination with three passages and 40 questions."
        exam_kind = "single_skill"
        actual_type = "academic" if is_academic else "general_training"
        ordering = 11 if is_academic else 12
    elif skill == "writing":
        is_academic = exam_type != "general_training"
        section = academic_writing_section() if is_academic else general_writing_section()
        label = "Academic" if is_academic else "General Training"
        title = f"IELTS {label} Writing Single-Skill Examination"
        slug = "ielts-academic-writing-exam" if is_academic else "ielts-general-writing-exam"
        description = f"A complete 60-minute {label} Writing examination with two timed tasks and four-criterion assessment."
        exam_kind = "single_skill"
        actual_type = "academic" if is_academic else "general_training"
        ordering = 13 if is_academic else 14
    elif skill == "speaking":
        section = speaking_section()
        title = "IELTS Speaking Single-Skill Examination"
        slug = "ielts-speaking-exam"
        description = "A complete three-part Speaking examination with cue card, preparation timer, recordings and AI-assisted feedback."
        exam_kind = "single_skill"
        actual_type = "academic"
        ordering = 15
    else:
        raise ValueError(f"Unknown skill: {skill}")

    return {
        "slug": slug,
        "title": title,
        "description": description,
        "exam_type": exam_kind,
        "skill": skill,
        "skills": [skill],
        "section_config": _section_config([section]),
        **COMMON_DEFINITION_FIELDS,
        "audio_policy": "limited_replay",
        "ordering": ordering,
        "sections": [section],
    }


def _copy_groups(groups: list[dict], max_questions: int, start_number: int) -> tuple[list[dict], int]:
    """Copy groups, keeping at most ``max_questions`` and renumbering them."""

    result: list[dict] = []
    number = start_number
    remaining = max_questions
    for group in groups:
        if remaining <= 0:
            break
        copied = copy.deepcopy(group)
        kept = []
        for question in copied.get("questions", []):
            if remaining <= 0:
                break
            question["number"] = number
            number += 1
            kept.append(question)
            remaining -= 1
        if kept:
            copied["questions"] = kept
            result.append(copied)
    return result, number


def _slice_reading(section: dict, max_questions: int) -> dict:
    sliced = copy.deepcopy(section)
    sliced["passages"] = sliced["passages"][:1]
    passage = sliced["passages"][0]
    groups, _ = _copy_groups(passage["groups"], max_questions, 1)
    passage["groups"] = groups
    sliced["content"] = {"passage_count": 1, "diagnostic": True}
    return sliced


def diagnostic_package() -> dict:
    listening = copy.deepcopy(listening_section())
    all_groups = []
    for group in listening["groups"]:
        all_groups.append(group)
    groups, _ = _copy_groups(all_groups[:2], 10, 1)
    listening["groups"] = groups
    listening["duration_minutes"] = 10
    listening["instructions"] = (
        "This is a short diagnostic Listening section. You will hear two "
        "recordings and answer ten questions. Your performance identifies "
        "which listening skills to practise first."
    )
    listening["content"] = {"audio_policy": "limited_replay", "parts": [1, 2], "diagnostic": True}

    reading = _slice_reading(academic_reading_section(), 10)
    reading["duration_minutes"] = 15
    reading["instructions"] = (
        "This is a short diagnostic Reading section with one passage and ten "
        "questions. It samples several question types to identify strengths "
        "and weaknesses."
    )

    writing = academic_writing_section()
    writing["content"] = {
        "total_minutes": 15,
        "tasks": [
            {
                **copy.deepcopy(writing["content"]["tasks"][1]),
                "min_words": 120,
                "suggested_minutes": 15,
                "diagnostic_min_words": 120,
            }
        ],
    }
    writing["duration_minutes"] = 15
    writing["instructions"] = (
        "Write a short diagnostic essay of at least 120 words in 15 minutes. "
        "The purpose is to identify which writing criteria need attention, "
        "not to produce a final examination answer."
    )

    speaking = speaking_section()
    speaking["content"] = {
        "parts": [
            {
                **copy.deepcopy(speaking["content"]["parts"][0]),
                "questions": copy.deepcopy(speaking["content"]["parts"][0]["questions"][:3]),
                "duration_minutes": 4,
            },
            {
                **copy.deepcopy(speaking["content"]["parts"][1]),
                "duration_minutes": 3,
                "speaking_seconds": 90,
            },
        ],
        "total_minutes": 7,
        "recording_min_seconds": 10,
        "recording_max_seconds": 120,
        "diagnostic": True,
    }
    speaking["duration_minutes"] = 7
    speaking["instructions"] = (
        "This short diagnostic Speaking section samples Part 1 and Part 2. "
        "Record your answers and review the feedback after submission."
    )

    sections = [listening, reading, writing, speaking]
    return {
        "slug": "ielts-diagnostic",
        "title": "IELTS Diagnostic Examination",
        "description": (
            "A 47-minute targeted diagnostic across all four skills. It uses a "
            "sample of examination questions to identify proficiency and "
            "weaknesses, then recommends where to begin."
        ),
        "exam_type": "custom",
        "skill": "",
        "skills": ["listening", "reading", "writing", "speaking"],
        "section_config": _section_config(sections),
        "mode": "diagnostic",
        "difficulty": "intermediate",
        "strict_navigation": False,
        "timing_enforced": True,
        "audio_policy": "limited_replay",
        "speaking_mode": "recorded",
        "examiner_style": "standard",
        "allow_review_before_submit": True,
        "instant_feedback": True,
        "is_published": True,
        "is_recommended": False,
        "ordering": 5,
        "sections": sections,
    }


def all_packages() -> list[dict]:
    return [
        _full_package("academic"),
        _full_package("general_training"),
        diagnostic_package(),
        _single_skill_package("listening"),
        _single_skill_package("reading", "academic"),
        _single_skill_package("reading", "general_training"),
        _single_skill_package("writing", "academic"),
        _single_skill_package("writing", "general_training"),
        _single_skill_package("speaking"),
    ]


CUSTOM_DEFINITION = {
    "slug": "custom-exam",
    "title": "Custom Examination",
    "description": (
        "Configure the skills, difficulty, question count and duration to "
        "build a targeted examination. Objective sections are graded "
        "automatically; writing and speaking receive AI-assisted feedback."
    ),
    "exam_type": "custom",
    "skill": "",
    "skills": ["listening", "reading", "writing", "speaking"],
    "section_config": [],
    "mode": "practice",
    "difficulty": "intermediate",
    "strict_navigation": False,
    "timing_enforced": True,
    "audio_policy": "limited_replay",
    "speaking_mode": "recorded",
    "examiner_style": "standard",
    "allow_review_before_submit": True,
    "instant_feedback": False,
    "is_published": True,
    "is_recommended": False,
    "ordering": 20,
}