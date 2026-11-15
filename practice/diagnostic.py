"""Diagnostic Assessment Mode.

Orchestrates a comprehensive multi-skill diagnostic evaluation:
- High-discrimination grammar questions across core skills
- Reading comprehension diagnostic items
- Structured writing task
- Speaking diagnostic prompt
- Outputs a calibrated Diagnostic Report with CEFR, sub-scores, and 90-day learning plan
"""

from __future__ import annotations

from typing import Any

from .learner_model import build_learner_report, mastery_to_cefr_and_ielts

DIAGNOSTIC_GRAMMAR_ITEMS = [
    {
        "id": "diag_gram_1",
        "skill": "articles",
        "question": "The university provides [_____] accommodation for international postgraduates.",
        "options": ["A. an", "B. the", "C. - (no article)", "D. a", "E. one"],
        "correct": "C",
        "rule": "'Accommodation' is uncountable in British/academic English and takes no indefinite article.",
    },
    {
        "id": "diag_gram_2",
        "skill": "verb_tenses",
        "question": "Since the implementation of the carbon tax, industrial emissions [_____] by 18%.",
        "options": ["A. fell", "B. have fallen", "C. had fallen", "D. are falling to", "E. will fall"],
        "correct": "B",
        "rule": "Clauses introduced by 'Since' marking duration up to the present require the Present Perfect.",
    },
    {
        "id": "diag_gram_3",
        "skill": "conditionals",
        "question": "Had the committee reviewed the environmental impact assessment earlier, the project [_____] postponed.",
        "options": ["A. would not be", "B. will not have been", "C. would not have been", "D. had not been", "E. was not"],
        "correct": "C",
        "rule": "Inverted third conditional ('Had the committee...') requires 'would have + past participle' in the main clause.",
    },
    {
        "id": "diag_gram_4",
        "skill": "relative_clauses",
        "question": "The renewable energy initiatives, [_____] were funded by municipal bonds, exceeded efficiency targets.",
        "options": ["A. that", "B. which", "C. what", "D. whom", "E. where"],
        "correct": "B",
        "rule": "Non-defining relative clauses set off by commas must use 'which', not 'that'.",
    },
    {
        "id": "diag_gram_5",
        "skill": "participles",
        "question": "[_____] across multiple peer-reviewed studies, the hypothesis gained broad scientific acceptance.",
        "options": ["A. Having validated", "B. Validating", "C. Having been validated", "D. To validate", "E. Validated for"],
        "correct": "C",
        "rule": "A perfect passive participle clause ('Having been validated') denotes a completed prior action on the subject.",
    },
    {
        "id": "diag_gram_6",
        "skill": "subject_verb_agreement",
        "question": "Neither the department head nor the research assistants [_____] able to replicate the initial findings.",
        "options": ["A. was", "B. were", "C. is", "D. has been", "E. being"],
        "correct": "B",
        "rule": "With 'neither... nor...', the verb agrees with the closer subject ('assistants' is plural -> 'were').",
    },
    {
        "id": "diag_gram_7",
        "skill": "cohesion",
        "question": "The initial trial showed promising results; [_____], subsequent longitudinal data failed to confirm long-term efficacy.",
        "options": ["A. furthermore", "B. nevertheless", "C. consequently", "D. similarly", "E. moreover"],
        "correct": "B",
        "rule": "Use 'nevertheless' or 'however' to indicate concessive or contrasting evidence.",
    },
]

DIAGNOSTIC_READING_ITEMS = [
    {
        "id": "diag_read_1",
        "passage": "Urban heat islands occur when cities replace natural land cover with dense concentrations of pavement, buildings, and other surfaces that absorb and retain heat. This effect increases energy costs, air pollution levels, and heat-related illness.",
        "question": "According to the passage, urban heat islands are primarily exacerbated by:",
        "options": [
            "A. Excessive automobile exhaust alone",
            "B. Dense synthetic surfaces replacing natural land cover",
            "C. Decreased energy consumption in summer",
            "D. Atmospheric changes outside urban centers",
            "E. High cloud cover trapping heat",
        ],
        "correct": "B",
    }
]

DIAGNOSTIC_WRITING_TASK = {
    "title": "Technology and Employment",
    "prompt": "Some people believe that artificial intelligence will create more employment opportunities than it eliminates, while others argue it will lead to widespread unemployment. Discuss both views and give your own opinion.",
    "min_words": 250,
}

DIAGNOSTIC_SPEAKING_PROMPT = {
    "title": "Describe an Environmental Initiative in Your Community",
    "part": 2,
    "cue_points": [
        "What the initiative is and who started it",
        "How it works in practice",
        "What impact it has achieved so far",
        "And explain why you think this initiative is or isn't successful",
    ],
}


def build_diagnostic_package() -> dict[str, Any]:
    """Return the structured multi-part diagnostic assessment questions."""
    return {
        "assessment_type": "diagnostic",
        "instructions": "This diagnostic test measures your current English proficiency across Grammar, Reading, and Writing to build your personalized learner profile.",
        "grammar_items": DIAGNOSTIC_GRAMMAR_ITEMS,
        "reading_items": DIAGNOSTIC_READING_ITEMS,
        "writing_task": DIAGNOSTIC_WRITING_TASK,
        "speaking_prompt": DIAGNOSTIC_SPEAKING_PROMPT,
    }


def evaluate_diagnostic_results(
    grammar_answers: dict[str, str],
    writing_scores: dict[str, float] | None = None,
    speaking_scores: dict[str, float] | None = None,
) -> dict[str, Any]:
    """Score the diagnostic assessment and return a comprehensive profile."""
    mastery_scores: dict[str, float] = {}

    for item in DIAGNOSTIC_GRAMMAR_ITEMS:
        item_id = item["id"]
        skill = item["skill"]
        is_correct = grammar_answers.get(item_id, "").strip().upper() == item["correct"]
        # Diagnostic item weight
        mastery_scores[skill] = 0.85 if is_correct else 0.35

    report = build_learner_report(
        mastery_scores,
        weakness_history=[],
        writing_profile=writing_scores,
        speaking_profile=speaking_scores,
    )

    # Format strategic priorities
    priorities = []
    if report.get("weak_skills"):
        for i, skill in enumerate(report["weak_skills"][:3], 1):
            priorities.append(f"{i}. {skill} Mastery")
    else:
        priorities = ["1. Advanced Clause Architecture", "2. Writing Cohesion", "3. Speaking Part 2 Development"]

    return {
        **report,
        "assessment_mode": "diagnostic",
        "priorities": priorities,
        "disclaimer": "This is a diagnostic estimate for practice and preparation; it is not an official IELTS test certificate.",
    }
