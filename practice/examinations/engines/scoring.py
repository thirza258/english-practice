"""Deterministic objective grading and IELTS band conversion.

Conversion tables are estimates: official thresholds can vary slightly between
test versions. Each table is versioned so a historical attempt keeps the table
that was used when it was scored.
"""

from __future__ import annotations

import math
import re
import unicodedata
from typing import Any, Iterable


CONVERSION_TABLE_VERSION = "ielts-estimate-2024.1"

# Each entry is (minimum raw score, band). Raw scores are out of 40 unless a
# table explicitly says otherwise. Tables are deliberately versioned and
# configurable without touching the scoring code.
CONVERSION_TABLES: dict[str, dict[str, Any]] = {
    "listening": {
        CONVERSION_TABLE_VERSION: [
            (39, 9.0), (37, 8.5), (35, 8.0), (32, 7.5), (30, 7.0),
            (26, 6.5), (23, 6.0), (18, 5.5), (16, 5.0), (13, 4.5),
            (10, 4.0), (8, 3.5), (6, 3.0), (4, 2.5), (3, 2.0),
            (2, 1.5), (1, 1.0), (0, 0.0),
        ]
    },
    "reading_academic": {
        CONVERSION_TABLE_VERSION: [
            (39, 9.0), (37, 8.5), (35, 8.0), (33, 7.5), (30, 7.0),
            (27, 6.5), (23, 6.0), (19, 5.5), (15, 5.0), (13, 4.5),
            (10, 4.0), (8, 3.5), (6, 3.0), (4, 2.5), (3, 2.0),
            (2, 1.5), (1, 1.0), (0, 0.0),
        ]
    },
    "reading_general_training": {
        CONVERSION_TABLE_VERSION: [
            (40, 9.0), (39, 8.5), (37, 8.0), (36, 7.5), (34, 7.0),
            (32, 6.5), (30, 6.0), (27, 5.5), (23, 5.0), (19, 4.5),
            (15, 4.0), (12, 3.5), (9, 3.0), (6, 2.5), (4, 2.0),
            (3, 1.5), (2, 1.0), (1, 0.5), (0, 0.0),
        ]
    },
}


def _table_key(skill: str, exam_type: str) -> str:
    if skill == "listening":
        return "listening"
    if skill == "reading":
        return (
            "reading_general_training"
            if exam_type == "general_training"
            else "reading_academic"
        )
    return skill


def scaled_raw_score(raw: int, total: int) -> float:
    """Scale a non-standard raw total to the 40-question conversion scale."""

    if total <= 0:
        return 0.0
    if total == 40:
        return float(raw)
    return raw * 40.0 / total


def raw_to_band(
    raw: int,
    total: int,
    *,
    skill: str,
    exam_type: str = "academic",
    table_version: str = CONVERSION_TABLE_VERSION,
) -> float:
    """Convert an objective raw score to an estimated IELTS band."""

    table_name = _table_key(skill, exam_type)
    table = CONVERSION_TABLES.get(table_name, {}).get(table_version)
    if table is None:
        table = CONVERSION_TABLES.get(table_name, {}).get(CONVERSION_TABLE_VERSION)
    if not table:
        # Writing/speaking are not converted from a raw score.
        return 0.0
    score = scaled_raw_score(raw, total)
    for threshold, band in table:
        if score >= threshold:
            return float(band)
    return 0.0


def overall_band(bands: dict[str, float | None]) -> float | None:
    """Average the four skill bands and round the IELTS way (to nearest half).

    Missing skills are ignored only when the attempt genuinely did not include
    them. A skill that is included but still awaiting assessment makes the
    overall band unknown, so callers pass ``None`` for it.
    """

    if any(value is None for value in bands.values()):
        return None
    values = [float(value) for value in bands.values() if value is not None]
    if not values:
        return None
    average = sum(values) / len(values)
    # IELTS rounds .25 up to .5 and .75 up to the next whole band.
    return max(0.0, min(9.0, math.floor(average * 2 + 0.5) / 2))


def average_criteria(criteria: Iterable[float | None]) -> float | None:
    values = [float(value) for value in criteria if value is not None]
    if not values:
        return None
    return max(0.0, min(9.0, math.floor((sum(values) / len(values)) * 2 + 0.5) / 2))


def normalize_text(value: Any) -> str:
    text = unicodedata.normalize("NFKC", str(value or ""))
    text = text.replace("’", "'").replace("‘", "'").replace("–", "-").replace("—", "-")
    text = text.lower().strip()
    text = re.sub(r"[^\w\s'\-]", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def answer_word_count(value: Any) -> int:
    return len(re.findall(r"[A-Za-z0-9]+(?:['\-][A-Za-z0-9]+)*", str(value or "")))


def _text_matches(response: str, accepted: Iterable[str]) -> bool:
    normalized = normalize_text(response)
    if not normalized:
        return False
    variants = {normalized, normalized.replace("-", " "), normalized.replace("-", "")}
    for candidate in accepted:
        candidate_norm = normalize_text(candidate)
        candidate_variants = {
            candidate_norm,
            candidate_norm.replace("-", " "),
            candidate_norm.replace("-", ""),
        }
        if variants & candidate_variants:
            return True
    return False


def question_answer_value(value: Any) -> str:
    """Pull the learner's answer out of the stored response object."""

    if isinstance(value, dict):
        for key in ("text", "value", "selected", "answer"):
            if key in value and value[key] is not None:
                return str(value[key]).strip()
        return ""
    return str(value or "").strip()


def grade_question(question: dict, value: Any) -> dict[str, Any]:
    """Grade one objective question against its hidden answer specification."""

    spec = question.get("answer_spec") or question.get("answer") or {}
    kind = str(spec.get("kind", "text"))
    response = question_answer_value(value)
    word_limit = spec.get("word_limit") or question.get("word_limit")
    over_limit = bool(
        word_limit
        and response
        and answer_word_count(response) > int(word_limit)
    )

    if kind == "choice":
        selected = response.strip().upper().rstrip(".")
        correct_value = str(spec.get("value", "")).strip().upper().rstrip(".")
        accepted_labels = {correct_value}
        for option in question.get("options") or []:
            label = str(option.get("label", "")).strip().upper()
            text = str(option.get("text", "")).strip()
            if label == correct_value or text.upper() == correct_value:
                if label:
                    accepted_labels.add(label)
                if text:
                    accepted_labels.add(text.upper())
        is_correct = bool(selected) and selected in accepted_labels
        return {
            "is_correct": is_correct,
            "response": response,
            "correct": str(spec.get("value", "")),
            "over_word_limit": False,
        }

    accepted = spec.get("accept") or []
    is_correct = (not over_limit) and _text_matches(response, accepted)
    return {
        "is_correct": is_correct,
        "response": response,
        "correct": str(accepted[0]) if accepted else "",
        "over_word_limit": over_limit,
        "word_count": answer_word_count(response),
    }


def iter_section_questions(section: dict) -> Iterable[dict]:
    for group in section.get("groups", []):
        yield from group.get("questions", [])
    for passage in section.get("passages", []):
        for group in passage.get("groups", []):
            yield from group.get("questions", [])


def grade_objective_section(
    section: dict,
    responses_by_question_id: dict[str, Any],
) -> dict[str, Any]:
    """Grade every question in a listening or reading section snapshot."""

    details = []
    score = 0
    total = 0
    for question in iter_section_questions(section):
        total += int(question.get("points") or 1)
        response = responses_by_question_id.get(str(question["id"]))
        result = grade_question(question, response)
        if result["is_correct"]:
            score += int(question.get("points") or 1)
        details.append(
            {
                "question_id": str(question["id"]),
                "number": question["number"],
                "question_type": question["type"],
                "skill_tag": question.get("skill_tag", ""),
                "is_correct": result["is_correct"],
                "response": result["response"],
                "correct": result["correct"],
                "answered": bool(result["response"]),
                "over_word_limit": result.get("over_word_limit", False),
            }
        )
    return {"raw_score": score, "total": total, "details": details}


def confidence_for_skill(skill: str, *, assessed_by: str = "") -> dict[str, str]:
    if skill in {"listening", "reading"}:
        return {
            "level": "High",
            "reason": "Objective answers were graded deterministically.",
        }
    if assessed_by == "examiner":
        return {
            "level": "Medium",
            "reason": "AI examiner estimate against IELTS criteria; not an official score.",
        }
    return {
        "level": "Low",
        "reason": "Deterministic language measurements only; meaning and relevance were not judged.",
    }