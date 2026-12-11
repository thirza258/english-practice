"""Import authored packages and build immutable custom examination versions."""

from __future__ import annotations

import copy
import math
from typing import Any

from django.db import transaction

from ..models import (
    ExamDefinition,
    ExamPassage,
    ExamQuestion,
    ExamQuestionGroup,
    ExamSection,
    ExamVersion,
)
from .packages import CUSTOM_DEFINITION, all_packages
from .validators import validate_package, validate_version
from .versioning import package_checksum, publish_version


DEFINITION_FIELDS = (
    "title",
    "description",
    "exam_type",
    "skill",
    "mode",
    "difficulty",
    "skills",
    "section_config",
    "strict_navigation",
    "timing_enforced",
    "audio_policy",
    "speaking_mode",
    "examiner_style",
    "allow_review_before_submit",
    "instant_feedback",
    "is_published",
    "is_recommended",
    "ordering",
)


def _definition_defaults(package: dict) -> dict:
    return {field: package[field] for field in DEFINITION_FIELDS if field in package}


def _default_estimate_seconds(question_type: str | None) -> int:
    return {
        "multiple_choice": 45,
        "true_false_not_given": 40,
        "yes_no_not_given": 40,
        "matching_headings": 55,
        "matching_information": 60,
        "matching_features": 55,
        "matching_sentence_endings": 45,
        "short_answer": 40,
        "form_completion": 35,
        "note_completion": 40,
        "table_completion": 40,
        "flow_chart_completion": 40,
        "sentence_completion": 40,
        "summary_completion": 45,
        "diagram_labelling": 45,
    }.get(str(question_type or ""), 45)


def _create_section(version: ExamVersion, section_data: dict, order: int) -> ExamSection:
    section = ExamSection.objects.create(
        version=version,
        key=section_data["key"],
        skill=section_data["skill"],
        order=order,
        title=section_data.get("title") or section_data["key"].title(),
        duration_minutes=int(section_data.get("duration_minutes") or 30),
        instructions=section_data.get("instructions", ""),
        content=copy.deepcopy(section_data.get("content") or {}),
        metadata=copy.deepcopy(section_data.get("metadata") or {}),
    )

    group_order = 0

    def create_group(group_data: dict, passage=None) -> ExamQuestionGroup:
        nonlocal group_order
        group_order += 1
        group = ExamQuestionGroup.objects.create(
            section=section,
            passage=passage,
            order=group_order,
            title=group_data.get("title", ""),
            instructions=group_data.get("instructions", ""),
            question_type=group_data.get("question_type", ""),
            content=copy.deepcopy(group_data.get("content") or {}),
            difficulty=group_data.get("difficulty", "intermediate"),
            skill_tag=group_data.get("skill_tag", ""),
        )
        for question_data in group_data.get("questions", []):
            answer_spec = question_data.get("answer_spec") or question_data.get("answer") or {}
            ExamQuestion.objects.create(
                group=group,
                question_number=int(question_data["number"]),
                question_type=question_data.get("type") or group.question_type,
                prompt=question_data.get("prompt", ""),
                options=copy.deepcopy(question_data.get("options") or []),
                answer_spec=copy.deepcopy(answer_spec),
                explanation=question_data.get("explanation", ""),
                skill_tag=question_data.get("skill_tag", group.skill_tag),
                difficulty=question_data.get("difficulty", group.difficulty),
                word_limit=question_data.get("word_limit")
                or answer_spec.get("word_limit"),
                points=int(question_data.get("points") or 1),
                estimated_seconds=int(
                    question_data.get("estimated_seconds")
                    or _default_estimate_seconds(question_data.get("type"))
                ),
                metadata=copy.deepcopy(question_data.get("metadata") or {}),
            )
        return group

    for passage_data in section_data.get("passages", []):
        passage = ExamPassage.objects.create(
            section=section,
            order=int(passage_data.get("order") or 1),
            title=passage_data.get("title", ""),
            body=passage_data.get("body", ""),
            metadata=copy.deepcopy(passage_data.get("metadata") or {}),
        )
        for group_data in passage_data.get("groups", []):
            create_group(group_data, passage=passage)

    for group_data in section_data.get("groups", []):
        create_group(group_data)

    return section


def import_package(
    package: dict,
    *,
    publish: bool = True,
    notes: str = "",
) -> tuple[ExamVersion, bool]:
    """Create or update a definition from a content package.

    Returns ``(version, created)``. If the latest published version already has
    the same checksum, nothing is recreated.
    """

    package = copy.deepcopy(package)
    validation = validate_package(package)
    if not validation["valid"]:
        raise ValueError(
            "Content package failed validation: " + "; ".join(validation["errors"][:5])
        )
    checksum = package_checksum(package)

    definition, _ = ExamDefinition.objects.update_or_create(
        slug=package["slug"],
        defaults=_definition_defaults(package),
    )

    latest = definition.versions.order_by("-version_number").first()
    latest_package_checksum = (
        (latest.validation_report or {}).get("package_checksum") if latest else None
    )
    if latest and latest.status == "published" and latest_package_checksum == checksum:
        return latest, False

    if (
        latest
        and latest.status in {"draft", "validated"}
        and latest_package_checksum == checksum
    ):
        draft = latest
    else:
        draft = ExamVersion.objects.create(
            definition=definition,
            version_number=(latest.version_number + 1 if latest else 1),
            status="draft",
            checksum=checksum,
            validation_report={
                "package_checksum": checksum,
                "valid": validation["valid"],
                "errors": validation["errors"],
                "warnings": validation["warnings"],
            },
            notes=notes,
        )
        if (
            not publish
            and definition.is_published
            and definition.latest_published_version_id is None
        ):
            definition.is_published = False
            definition.save(update_fields=["is_published", "updated_at"])
        for order, section_data in enumerate(package["sections"], start=1):
            _create_section(draft, section_data, order)

    if publish:
        report = validate_version(draft)
        report["package_checksum"] = checksum
        report["warnings"] = list(report.get("warnings", [])) + list(
            validation.get("warnings", [])
        )
        if not report["valid"]:
            raise ValueError(
                "Imported content failed database validation: "
                + "; ".join(report["errors"][:5])
            )
        draft = publish_version(
            draft, report=report, notes=notes or "Seeded examination content."
        )
        return draft, True
    return draft, True


def ensure_seed_content() -> dict[str, Any]:
    """Idempotently seed every bundled examination definition."""

    created = 0
    reused = 0
    versions: list[str] = []
    for package in all_packages():
        version, was_created = import_package(package)
        versions.append(f"{package['slug']} v{version.version_number}")
        if was_created:
            created += 1
        else:
            reused += 1

    ExamDefinition.objects.update_or_create(
        slug=CUSTOM_DEFINITION["slug"],
        defaults=_definition_defaults(CUSTOM_DEFINITION),
    )
    return {
        "created": created,
        "reused": reused,
        "versions": versions,
    }


# -----------------------------------------------------------------------------
# CUSTOM EXAM BUILDING
# -----------------------------------------------------------------------------

SKILL_ORDER = ("listening", "reading", "writing", "speaking")


def _snapshot_section_to_package(section: dict) -> dict:
    """Convert a snapshot section back to the import package shape."""

    def convert_question(question: dict) -> dict:
        return {
            "number": question["number"],
            "type": question["type"],
            "prompt": question["prompt"],
            "options": copy.deepcopy(question.get("options") or []),
            "answer": copy.deepcopy(question.get("answer_spec") or {}),
            "explanation": question.get("explanation", ""),
            "skill_tag": question.get("skill_tag", ""),
            "difficulty": question.get("difficulty", "intermediate"),
            "word_limit": question.get("word_limit"),
            "points": question.get("points", 1),
            "estimated_seconds": question.get("estimated_seconds", 45),
            "metadata": copy.deepcopy(question.get("metadata") or {}),
        }

    def convert_group(group: dict) -> dict:
        return {
            "title": group.get("title", ""),
            "instructions": group.get("instructions", ""),
            "question_type": group.get("question_type", ""),
            "content": copy.deepcopy(group.get("content") or {}),
            "difficulty": group.get("difficulty", "intermediate"),
            "skill_tag": group.get("skill_tag", ""),
            "questions": [convert_question(q) for q in group.get("questions", [])],
        }

    return {
        "key": section["key"],
        "skill": section["skill"],
        "title": section.get("title", ""),
        "duration_minutes": section.get("duration_minutes", 30),
        "instructions": section.get("instructions", ""),
        "content": copy.deepcopy(section.get("content") or {}),
        "metadata": copy.deepcopy(section.get("metadata") or {}),
        "passages": [
            {
                "order": passage.get("order", 1),
                "title": passage.get("title", ""),
                "body": passage.get("body", ""),
                "metadata": copy.deepcopy(passage.get("metadata") or {}),
                "groups": [convert_group(group) for group in passage.get("groups", [])],
            }
            for passage in section.get("passages", [])
        ],
        "groups": [convert_group(group) for group in section.get("groups", [])],
    }


def _flatten_questions(section: dict):
    """Yield mutable references to every question, in display order."""

    buckets = []
    for group in section.get("groups", []):
        buckets.append((group, group.get("questions", [])))
    for passage in section.get("passages", []):
        for group in passage.get("groups", []):
            buckets.append((group, group.get("questions", [])))
    flat = []
    index = 0
    for group, questions in buckets:
        for question in questions:
            flat.append((index, group, question))
            index += 1
    return flat


def _slice_objective(section: dict, count: int, difficulty: str) -> None:
    flat = _flatten_questions(section)
    total = len(flat)
    if count <= 0 or count >= total:
        return

    preferred = [item for item in flat if item[2].get("difficulty") == difficulty]
    pool = preferred if len(preferred) >= count else flat
    step = len(pool) / count
    chosen_indexes = {
        pool[min(len(pool) - 1, int(math.floor(position * step)))][0]
        for position in range(count)
    }
    chosen = [(index, group, question) for index, group, question in flat if index in chosen_indexes]
    chosen_ids = {id(question) for _, _, question in chosen}

    # Remove unchosen questions from every group, then drop empty groups.
    for group_holder in [*section.get("groups", [])]:
        group_holder["questions"] = [
            q for q in group_holder.get("questions", []) if id(q) in chosen_ids
        ]
    for passage in section.get("passages", []):
        for group_holder in passage.get("groups", []):
            group_holder["questions"] = [
                q for q in group_holder.get("questions", []) if id(q) in chosen_ids
            ]
    section["groups"] = [g for g in section.get("groups", []) if g.get("questions")]
    for passage in section.get("passages", []):
        passage["groups"] = [g for g in passage.get("groups", []) if g.get("questions")]
    section["passages"] = [p for p in section.get("passages", []) if p.get("groups")]

    for number, (_, _, question) in enumerate(chosen, start=1):
        question["number"] = number


def _slice_writing(section: dict, count: int) -> None:
    tasks = (section.get("content") or {}).get("tasks") or []
    if count <= 0 or count >= len(tasks):
        return
    if count == 1 and len(tasks) > 1:
        selected = [task for task in tasks if task.get("kind") == "task2"] or tasks[-1:]
    else:
        selected = tasks[:count]
    for number, task in enumerate(selected, start=1):
        task["task_number"] = number
    section.setdefault("content", {})["tasks"] = selected


def _choose_questions(section: dict, count: int, difficulty: str) -> None:
    skill = section.get("skill")
    if skill in {"listening", "reading"}:
        _slice_objective(section, count, difficulty)
    elif skill == "writing":
        _slice_writing(section, count)


def build_custom_version(
    *,
    definition: ExamDefinition,
    variant: str = "academic",
    skills: list[str] | None = None,
    difficulty: str = "intermediate",
    counts: dict[str, int] | None = None,
    durations: dict[str, int] | None = None,
    strict_navigation: bool | None = None,
    timing_enforced: bool | None = None,
    notes: str = "",
) -> ExamVersion:
    """Create a published, immutable custom version from the seeded bank."""

    skills = [skill for skill in (skills or list(SKILL_ORDER)) if skill in SKILL_ORDER]
    if not skills:
        raise ValueError("Choose at least one skill for the custom examination.")
    difficulty = difficulty if difficulty in {"beginner", "intermediate", "advanced"} else "intermediate"
    counts = counts or {}
    durations = durations or {}

    source_slug = (
        "ielts-general-full" if variant == "general_training" else "ielts-academic-full"
    )
    source = ExamDefinition.objects.filter(slug=source_slug).first()
    if not source or not source.latest_published_version:
        ensure_seed_content()
        source = ExamDefinition.objects.filter(slug=source_slug).first()
    if not source or not source.latest_published_version:
        raise ValueError("The examination content bank has not been seeded.")
    source_snapshot = source.latest_published_version.content_snapshot
    source_sections = {section["key"]: section for section in source_snapshot["sections"]}

    built_sections: list[dict] = []
    for skill in SKILL_ORDER:
        if skill not in skills or skill not in source_sections:
            continue
        section = _snapshot_section_to_package(copy.deepcopy(source_sections[skill]))
        _choose_questions(
            section,
            int(counts.get(skill, 0) or 0),
            difficulty,
        )
        if skill in durations and int(durations[skill] or 0) > 0:
            section["duration_minutes"] = int(durations[skill])
        elif counts.get(skill) and skill in {"listening", "reading"}:
            total = len(_flatten_questions(section))
            section["duration_minutes"] = max(5, round(total * 1.5)) if skill == "reading" else max(3, round(total * 0.75))
        built_sections.append(section)

    if not built_sections:
        raise ValueError("No matching sections were available for this custom examination.")

    package = {
        "slug": definition.slug,
        "title": definition.title,
        "exam_type": "custom",
        "skill": "",
        "skills": skills,
        "section_config": [],
        "mode": definition.mode,
        "difficulty": difficulty,
        "strict_navigation": (
            definition.strict_navigation if strict_navigation is None else strict_navigation
        ),
        "timing_enforced": (
            definition.timing_enforced if timing_enforced is None else timing_enforced
        ),
        "audio_policy": definition.audio_policy,
        "speaking_mode": definition.speaking_mode,
        "examiner_style": definition.examiner_style,
        "allow_review_before_submit": definition.allow_review_before_submit,
        "is_published": True,
        "is_recommended": False,
        "ordering": definition.ordering,
        "sections": built_sections,
    }
    validation = validate_package(package)
    if not validation["valid"]:
        raise ValueError(
            "Custom examination failed validation: "
            + "; ".join(validation["errors"][:5])
        )

    with transaction.atomic():
        latest = definition.versions.order_by("-version_number").first()
        version = ExamVersion.objects.create(
            definition=definition,
            version_number=(latest.version_number + 1 if latest else 1),
            status="draft",
            notes=notes or "Custom examination generated from published content.",
            validation_report=validation,
        )
        for order, section_data in enumerate(built_sections, start=1):
            _create_section(version, section_data, order)
        report = validate_version(version)
        if not report["valid"]:
            raise ValueError(
                "Custom examination failed database validation: "
                + "; ".join(report["errors"][:5])
            )
        version = publish_version(
            version,
            report=report,
            notes=notes or "Custom examination.",
            update_definition=False,
            definition_overrides={
                "skills": skills,
                "section_config": [
                    {
                        "skill": section["skill"],
                        "key": section["key"],
                        "duration_minutes": section["duration_minutes"],
                        "question_count": (
                            len((section.get("content") or {}).get("tasks") or [])
                            if section["skill"] == "writing"
                            else 1
                            if section["skill"] == "speaking"
                            else sum(
                                len(group.get("questions", []))
                                for group in section.get("groups", [])
                            )
                            + sum(
                                len(group.get("questions", []))
                                for passage in section.get("passages", [])
                                for group in passage.get("groups", [])
                            )
                        ),
                    }
                    for section in built_sections
                ],
                "strict_navigation": package["strict_navigation"],
                "timing_enforced": package["timing_enforced"],
                "difficulty": difficulty,
                "mode": package["mode"],
            },
        )
    return version


def latest_published_version(definition: ExamDefinition) -> ExamVersion | None:
    if definition.latest_published_version_id:
        return definition.latest_published_version
    return definition.versions.filter(status="published").order_by("-version_number").first()