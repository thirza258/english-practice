"""Reading examination helpers: public payload, layouts, and answer limits."""

from __future__ import annotations

from typing import Any

from .scoring import answer_word_count, iter_section_questions, question_answer_value


DEFAULT_INSTRUCTIONS = {
    "true_false_not_given": "Choose TRUE, FALSE or NOT GIVEN.",
    "yes_no_not_given": "Choose YES, NO or NOT GIVEN.",
    "matching_headings": "Choose the correct heading from the list of headings.",
    "matching_information": "Choose the paragraph that contains the information.",
    "matching_features": "Match each statement with the correct option.",
    "matching_sentence_endings": "Complete each sentence with the correct ending.",
    "multiple_choice": "Choose the correct letter.",
    "form_completion": "Complete the form. Respect the word limit.",
    "note_completion": "Complete the notes. Respect the word limit.",
    "table_completion": "Complete the table. Respect the word limit.",
    "flow_chart_completion": "Complete the flow-chart. Respect the word limit.",
    "sentence_completion": "Complete the sentence. Respect the word limit.",
    "summary_completion": "Complete the summary. Respect the word limit.",
    "short_answer": "Answer the question. Respect the word limit.",
    "diagram_labelling": "Label the diagram.",
    "plan_map_diagram_labelling": "Label the plan, map or diagram.",
}


def question_count(section: dict) -> int:
    return sum(1 for _ in iter_section_questions(section))


def validate_response_value(question: dict, value: Any) -> str:
    """Validate a reading/listening answer before it is saved or graded."""

    answer = question_answer_value(value)
    word_limit = (question.get("answer_spec") or {}).get("word_limit") or question.get(
        "word_limit"
    )
    if word_limit and answer and answer_word_count(answer) > int(word_limit):
        raise ValueError(
            f"Answer for question {question.get('number')} exceeds the word limit "
            f"of {word_limit}."
        )
    if len(answer) > 500:
        raise ValueError("An objective answer cannot exceed 500 characters.")
    return answer


def public_passage(passage: dict) -> dict[str, Any]:
    return {
        "id": passage.get("id"),
        "order": passage.get("order"),
        "title": passage.get("title", ""),
        "body": passage.get("body", ""),
        "metadata": passage.get("metadata", {}),
        "groups": [public_group(group) for group in passage.get("groups", [])],
    }


def public_group(group: dict) -> dict[str, Any]:
    content = dict(group.get("content") or {})
    # Never expose a listening transcript before submission.
    content.pop("transcript", None)
    content.pop("audio", None)
    return {
        "id": group.get("id"),
        "order": group.get("order"),
        "title": group.get("title", ""),
        "instructions": group.get("instructions", "")
        or DEFAULT_INSTRUCTIONS.get(group.get("question_type", ""), ""),
        "question_type": group.get("question_type", ""),
        "content": content,
        "difficulty": group.get("difficulty", ""),
        "questions": [public_question(question) for question in group.get("questions", [])],
    }


def public_question(question: dict) -> dict[str, Any]:
    return {
        "id": str(question.get("id")),
        "number": question.get("number"),
        "type": question.get("type"),
        "prompt": question.get("prompt", ""),
        "options": question.get("options", []),
        "word_limit": question.get("word_limit"),
        "metadata": question.get("metadata", {}),
    }


def public_reading_section(section: dict) -> dict[str, Any]:
    return {
        "key": section.get("key"),
        "skill": section.get("skill"),
        "title": section.get("title"),
        "duration_minutes": section.get("duration_minutes"),
        "instructions": section.get("instructions", ""),
        "content": section.get("content", {}),
        "passages": [public_passage(passage) for passage in section.get("passages", [])],
        "question_count": question_count(section),
    }