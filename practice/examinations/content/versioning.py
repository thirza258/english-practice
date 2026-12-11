"""Immutable content snapshots and publication workflow."""

from __future__ import annotations

import hashlib
import json
from typing import Any

from django.db import transaction
from django.utils import timezone

from ..models import ExamQuestion, ExamSection, ExamVersion
from .validators import validate_version


def canonical_json(payload: Any) -> str:
    return json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def checksum_for(payload: Any) -> str:
    return hashlib.sha256(canonical_json(payload).encode("utf-8")).hexdigest()


def package_checksum(package: dict) -> str:
    """Stable checksum of the authored content, ignoring presentation fields."""

    relevant = {
        "title": package.get("title"),
        "exam_type": package.get("exam_type"),
        "skill": package.get("skill"),
        "skills": package.get("skills"),
        "mode": package.get("mode"),
        "difficulty": package.get("difficulty"),
        "strict_navigation": package.get("strict_navigation"),
        "timing_enforced": package.get("timing_enforced"),
        "audio_policy": package.get("audio_policy"),
        "speaking_mode": package.get("speaking_mode"),
        "examiner_style": package.get("examiner_style"),
        "sections": package.get("sections"),
    }
    return checksum_for(relevant)


def _question_payload(question: ExamQuestion) -> dict:
    return {
        "id": question.pk,
        "number": question.question_number,
        "type": question.question_type,
        "prompt": question.prompt,
        "options": question.options,
        "answer_spec": question.answer_spec,
        "explanation": question.explanation,
        "skill_tag": question.skill_tag,
        "difficulty": question.difficulty,
        "word_limit": question.word_limit,
        "points": question.points,
        "estimated_seconds": question.estimated_seconds,
        "metadata": question.metadata,
    }


def _group_payload(group) -> dict:
    return {
        "id": group.pk,
        "order": group.order,
        "title": group.title,
        "instructions": group.instructions,
        "question_type": group.question_type,
        "content": group.content,
        "difficulty": group.difficulty,
        "skill_tag": group.skill_tag,
        "passage_id": group.passage_id,
        "questions": [_question_payload(q) for q in group.questions.all()],
    }


def _section_payload(section: ExamSection) -> dict:
    passages = []
    for passage in section.passages.prefetch_related("groups__questions").all():
        passages.append(
            {
                "id": passage.pk,
                "order": passage.order,
                "title": passage.title,
                "body": passage.body,
                "metadata": passage.metadata,
                "groups": [_group_payload(group) for group in passage.groups.all()],
            }
        )
    return {
        "id": section.pk,
        "key": section.key,
        "skill": section.skill,
        "order": section.order,
        "title": section.title,
        "duration_minutes": section.duration_minutes,
        "instructions": section.instructions,
        "content": section.content,
        "metadata": section.metadata,
        "passages": passages,
        "groups": [
            _group_payload(group)
            for group in section.groups.filter(passage__isnull=True)
            .prefetch_related("questions")
            .all()
        ],
    }


def definition_payload(definition) -> dict:
    return {
        "slug": definition.slug,
        "title": definition.title,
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
        "allow_review_before_submit": definition.allow_review_before_submit,
        "instant_feedback": definition.instant_feedback,
    }


def build_snapshot(version: ExamVersion) -> dict:
    sections = [
        _section_payload(section)
        for section in version.sections.prefetch_related(
            "passages__groups__questions", "groups__questions"
        ).order_by("order", "id")
    ]
    payload = {
        "definition": definition_payload(version.definition),
        "sections": sections,
    }
    payload["checksum"] = checksum_for(payload)
    return payload


@transaction.atomic
def publish_version(
    version: ExamVersion,
    *,
    report: dict | None = None,
    notes: str = "",
    update_definition: bool = True,
    definition_overrides: dict | None = None,
) -> ExamVersion:
    """Validate, freeze and publish a version. Published content is immutable."""

    version = ExamVersion.objects.select_for_update().get(pk=version.pk)
    if version.is_immutable:
        raise ValueError("This examination version is already published or retired.")
    validation = report or validate_version(version)
    validation["checked_at"] = timezone.now().isoformat()
    if not validation.get("valid"):
        version.validation_report = validation
        version.notes = notes or version.notes
        version.save(update_fields=["validation_report", "notes", "updated_at"])
        raise ValueError("Examination content failed validation and was not published.")

    snapshot = build_snapshot(version)
    if definition_overrides:
        snapshot["definition"].update(definition_overrides)
        snapshot["checksum"] = checksum_for(snapshot)
    version.content_snapshot = snapshot
    version.checksum = snapshot["checksum"]
    version.validation_report = validation
    version.notes = notes or version.notes
    version.status = "published"
    version.published_at = timezone.now()
    version.save(
        update_fields=[
            "content_snapshot",
            "checksum",
            "validation_report",
            "notes",
            "status",
            "published_at",
            "updated_at",
        ]
    )

    if update_definition:
        definition = version.definition
        definition.latest_published_version = version
        definition.is_published = True
        definition.section_config = [
            {
                "skill": section.get("skill"),
                "key": section.get("key"),
                "duration_minutes": section.get("duration_minutes"),
                "question_count": _question_count(section),
            }
            for section in snapshot["sections"]
        ]
        definition.save(
            update_fields=[
                "latest_published_version",
                "section_config",
                "is_published",
                "updated_at",
            ]
        )
    return version


def _question_count(section_payload: dict) -> int:
    skill = section_payload.get("skill")
    if skill == "writing":
        return len((section_payload.get("content") or {}).get("tasks", []))
    if skill == "speaking":
        return len((section_payload.get("content") or {}).get("parts", []))
    total = sum(len(group.get("questions", [])) for group in section_payload.get("groups", []))
    for passage in section_payload.get("passages", []):
        total += sum(len(group.get("questions", [])) for group in passage.get("groups", []))
    return total


@transaction.atomic
def retire_version(version: ExamVersion) -> ExamVersion:
    version = ExamVersion.objects.select_for_update().get(pk=version.pk)
    if version.status != "published":
        raise ValueError("Only published versions can be retired.")
    version.status = "retired"
    version.save(update_fields=["status", "updated_at"])
    definition = version.definition
    if definition.latest_published_version_id == version.pk:
        replacement = (
            ExamVersion.objects.filter(definition=definition, status="published")
            .exclude(pk=version.pk)
            .order_by("-version_number")
            .first()
        )
        definition.latest_published_version = replacement
        definition.save(update_fields=["latest_published_version", "updated_at"])
    return version