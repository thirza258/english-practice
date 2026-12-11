"""Validation for examination content packages and published versions."""

from __future__ import annotations

from collections import Counter
from typing import Any

from django.db.models import Count

from ..models import ExamQuestion, ExamSection, ExamVersion


SUPPORTED_QUESTION_TYPES = {
    "multiple_choice",
    "matching",
    "matching_headings",
    "matching_information",
    "matching_features",
    "matching_sentence_endings",
    "true_false_not_given",
    "yes_no_not_given",
    "form_completion",
    "note_completion",
    "table_completion",
    "flow_chart_completion",
    "sentence_completion",
    "summary_completion",
    "short_answer",
    "diagram_labelling",
    "plan_map_diagram_labelling",
}

TEXT_TYPES = {
    "form_completion",
    "note_completion",
    "table_completion",
    "flow_chart_completion",
    "sentence_completion",
    "summary_completion",
    "short_answer",
}

CHOICE_TYPES = {
    "multiple_choice",
    "matching",
    "matching_headings",
    "matching_information",
    "matching_features",
    "matching_sentence_endings",
    "true_false_not_given",
    "yes_no_not_given",
    "diagram_labelling",
    "plan_map_diagram_labelling",
}

EXPECTED_COUNTS = {
    ("listening", "full"): 40,
    ("reading", "full"): 40,
    ("writing", "full"): 2,
}


def _iter_groups(section: dict):
    for group in section.get("groups", []):
        yield group
    for passage in section.get("passages", []):
        for group in passage.get("groups", []):
            yield group


def _all_questions(section: dict) -> list[dict]:
    questions = []
    for group in _iter_groups(section):
        questions.extend(group.get("questions", []))
    return questions


def _option_values(question: dict) -> set[str]:
    return {
        str(option.get("label", ""))
        for option in question.get("options", [])
        if isinstance(option, dict) and option.get("label")
    }


def _validate_question(
    question: dict,
    *,
    section_key: str,
    group_index: int,
    errors: list[str],
    warnings: list[str],
) -> None:
    number = question.get("number")
    location = f"{section_key} group {group_index} question {number}"
    question_type = str(question.get("type", "")).strip()
    if question_type not in SUPPORTED_QUESTION_TYPES:
        errors.append(f"{location}: unsupported question type '{question_type}'.")
        return
    if not str(question.get("prompt", "")).strip():
        errors.append(f"{location}: empty prompt.")

    answer = question.get("answer") or {}
    kind = str(answer.get("kind", "")).strip()
    if kind == "text":
        accept = answer.get("accept") or []
        if not isinstance(accept, list) or not accept or not all(str(a).strip() for a in accept):
            errors.append(f"{location}: text answer needs at least one accepted answer.")
        word_limit = answer.get("word_limit", question.get("word_limit"))
        if word_limit is not None:
            try:
                if int(word_limit) < 1:
                    errors.append(f"{location}: word limit must be positive.")
            except (TypeError, ValueError):
                errors.append(f"{location}: word limit must be an integer.")
    elif kind == "choice":
        value = str(answer.get("value", "")).strip()
        if not value:
            errors.append(f"{location}: choice answer has no correct value.")
        options = _option_values(question)
        if not options:
            group_options = question.get("_group_options") or []
            options = {str(option.get("label", "")) for option in group_options}
        if options and value not in options:
            errors.append(
                f"{location}: correct choice '{value}' is not one of the options."
            )
        labels = [
            str(option.get("label", ""))
            for option in question.get("options", [])
            if isinstance(option, dict)
        ]
        if len(labels) != len(set(labels)):
            errors.append(f"{location}: duplicate option labels.")
        texts = [
            str(option.get("text", "")).strip().lower()
            for option in question.get("options", [])
            if isinstance(option, dict)
        ]
        if len(texts) != len(set(texts)):
            warnings.append(f"{location}: duplicate option text.")
    else:
        errors.append(f"{location}: answer kind must be 'text' or 'choice'.")

    if question_type in TEXT_TYPES and kind != "text":
        warnings.append(f"{location}: {question_type} normally uses a text answer.")
    if question_type in CHOICE_TYPES and kind != "choice":
        warnings.append(f"{location}: {question_type} normally uses a choice answer.")

    if not str(question.get("explanation", "")).strip():
        warnings.append(f"{location}: no explanation; answer review will be sparse.")


def validate_package(package: dict) -> dict[str, Any]:
    errors: list[str] = []
    warnings: list[str] = []
    stats: dict[str, Any] = {"sections": {}, "total_questions": 0}

    for field in ("slug", "title", "exam_type", "skills"):
        if not package.get(field):
            errors.append(f"Package is missing required field '{field}'.")

    sections = package.get("sections") or []
    if not sections:
        errors.append("Package has no sections.")

    seen_keys: set[str] = set()
    seen_numbers: dict[str, set[int]] = {}
    for section_index, section in enumerate(sections):
        key = str(section.get("key", "")).strip()
        skill = str(section.get("skill", "")).strip()
        if not key:
            errors.append(f"Section {section_index + 1} has no key.")
            continue
        if key in seen_keys:
            errors.append(f"Duplicate section key '{key}'.")
        seen_keys.add(key)
        if skill not in {"listening", "reading", "writing", "speaking"}:
            errors.append(f"Section '{key}' has invalid skill '{skill}'.")
        if int(section.get("duration_minutes", 0) or 0) <= 0:
            errors.append(f"Section '{key}' has no positive duration.")
        if not str(section.get("instructions", "")).strip():
            warnings.append(f"Section '{key}' has no instructions.")

        if skill in {"listening", "reading"}:
            questions = _all_questions(section)
            if not questions:
                errors.append(f"Section '{key}' has no questions.")
            numbers = [q.get("number") for q in questions]
            if len(numbers) != len(set(numbers)):
                errors.append(f"Section '{key}' has duplicate question numbers.")
            if numbers and sorted(numbers) != list(range(1, len(numbers) + 1)):
                errors.append(
                    f"Section '{key}' question numbers must run from 1 to {len(numbers)}."
                )
            prompts = Counter(
                " ".join(str(q.get("prompt", "")).lower().split()) for q in questions
            )
            duplicates = [prompt for prompt, count in prompts.items() if count > 1 and prompt]
            if duplicates:
                warnings.append(
                    f"Section '{key}' has {len(duplicates)} repeated question prompt(s)."
                )
            stats["sections"][key] = len(questions)
            stats["total_questions"] += len(questions)

            for group_index, group in enumerate(_iter_groups(section), start=1):
                if skill == "listening":
                    transcript = str(
                        (group.get("content") or {}).get("transcript", "")
                    ).strip()
                    if not transcript:
                        errors.append(
                            f"Section '{key}' group {group_index}: listening group has no transcript."
                        )
                    audio = (group.get("content") or {}).get("audio") or {}
                    segments = audio.get("segments") or []
                    if transcript and not segments:
                        warnings.append(
                            f"Section '{key}' group {group_index}: no audio segments; "
                            "the script will be read as a single voice."
                        )
                group_options = (group.get("content") or {}).get("options") or []
                for question in group.get("questions", []):
                    question = dict(question)
                    question["_group_options"] = group_options
                    _validate_question(
                        question,
                        section_key=key,
                        group_index=group_index,
                        errors=errors,
                        warnings=warnings,
                    )
            expected = EXPECTED_COUNTS.get((skill, "full"))
            if expected and package.get("exam_type") in {"academic", "general_training"}:
                if len(questions) != expected:
                    warnings.append(
                        f"Section '{key}' has {len(questions)} questions; a full "
                        f"IELTS section normally has {expected}."
                    )
        elif skill == "writing":
            tasks = (section.get("content") or {}).get("tasks") or []
            if not tasks:
                errors.append(f"Writing section '{key}' has no tasks.")
            for task in tasks:
                if not str(task.get("prompt", "")).strip():
                    errors.append(f"Writing task '{task.get('id')}' has no prompt.")
                if int(task.get("min_words", 0) or 0) < 1:
                    errors.append(f"Writing task '{task.get('id')}' has no minimum length.")
                kind = task.get("kind")
                if kind not in {"academic_task1", "gt_task1", "task2"}:
                    errors.append(f"Writing task '{task.get('id')}' has invalid kind '{kind}'.")
                if kind == "academic_task1" and not task.get("visual"):
                    warnings.append(
                        f"Academic Task 1 '{task.get('id')}' has no visual data."
                    )
            stats["sections"][key] = len(tasks)
        elif skill == "speaking":
            parts = (section.get("content") or {}).get("parts") or []
            if not parts:
                errors.append(f"Speaking section '{key}' has no parts.")
            part_numbers = [part.get("part") for part in parts]
            if len(part_numbers) != len(set(part_numbers)):
                errors.append(f"Speaking section '{key}' has duplicate part numbers.")
            if 2 not in part_numbers:
                errors.append("Speaking section needs a Part 2 long turn.")
            stats["sections"][key] = len(parts)

    # Cross-section number continuity for the objective sections of a single test.
    objective_keys = [
        section.get("key")
        for section in sections
        if section.get("skill") in {"listening", "reading"}
    ]
    for key in objective_keys:
        if key == "reading" and "listening" in objective_keys:
            # Reading is numbered independently (1-40) from Listening (1-40).
            pass

    return {
        "valid": not errors,
        "errors": errors,
        "warnings": warnings,
        "stats": stats,
        "checked_at": None,
    }


def validate_version(version: ExamVersion) -> dict[str, Any]:
    """Validate the relational content of a draft version."""

    errors: list[str] = []
    warnings: list[str] = []
    sections = list(
        version.sections.prefetch_related(
            "groups__questions", "passages__groups__questions"
        ).order_by("order")
    )
    if not sections:
        errors.append("Version has no sections.")
    total = 0
    for section in sections:
        questions = list(
            ExamQuestion.objects.filter(group__section=section).select_related("group")
        )
        if section.skill in {"listening", "reading"}:
            total += len(questions)
            numbers = [question.question_number for question in questions]
            if sorted(numbers) != list(range(1, len(numbers) + 1)):
                errors.append(
                    f"Section '{section.key}' question numbers are not consecutive."
                )
            for question in questions:
                if question.question_type not in SUPPORTED_QUESTION_TYPES:
                    errors.append(
                        f"Question {question.question_number}: unsupported type."
                    )
                if not question.prompt.strip():
                    errors.append(
                        f"Question {question.question_number}: empty prompt."
                    )
                if question.answer_spec.get("kind") == "text":
                    accept = question.answer_spec.get("accept") or []
                    if not accept:
                        errors.append(
                            f"Question {question.question_number}: empty answer key."
                        )
                elif question.answer_spec.get("kind") == "choice":
                    value = str(question.answer_spec.get("value", ""))
                    labels = {
                        str(option.get("label"))
                        for option in (question.options or [])
                        if isinstance(option, dict)
                    }
                    group_options = {
                        str(option.get("label"))
                        for option in (question.group.content or {}).get("options", [])
                        if isinstance(option, dict)
                    }
                    if value and value not in (labels | group_options):
                        errors.append(
                            f"Question {question.question_number}: answer key does not "
                            "match any option."
                        )
                else:
                    errors.append(
                        f"Question {question.question_number}: invalid answer kind."
                    )
        if section.skill == "listening":
            for group in section.groups.all():
                if not str((group.content or {}).get("transcript", "")).strip():
                    errors.append(f"Listening group '{group.title}' has no transcript.")
        if section.skill == "writing":
            tasks = (section.content or {}).get("tasks") or []
            if not tasks:
                errors.append("Writing section has no tasks.")
        if section.skill == "speaking":
            parts = (section.content or {}).get("parts") or []
            if not parts:
                errors.append("Speaking section has no parts.")

    return {
        "valid": not errors,
        "errors": errors,
        "warnings": warnings,
        "stats": {"sections": len(sections), "total_questions": total},
    }


def content_usage(version: ExamVersion) -> dict[str, Any]:
    """Usage and duplicate diagnostics for the content management screens."""

    from ..models import ExamResponse

    questions = ExamQuestion.objects.filter(group__section__version=version)
    usage = {
        row["question_id"]: row["count"]
        for row in ExamResponse.objects.filter(question__in=questions)
        .values("question_id")
        .annotate(count=Count("id"))
    }
    duplicates = (
        ExamQuestion.objects.filter(group__section__version=version)
        .values("prompt")
        .annotate(count=Count("id"))
        .filter(count__gt=1)
    )
    return {
        "used_questions": len(usage),
        "attempts": sum(usage.values()),
        "duplicates": [
            {"prompt": row["prompt"], "count": row["count"]} for row in duplicates
        ],
    }