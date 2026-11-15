"""Minimal Contrast Pair Engine: "Why Was This Wrong?"

Provides pedagogically sound contrastive explanations when an answer is incorrect,
comparing the incorrect form against the correct form using minimal pairs and
offering an immediate follow-up contrastive challenge.
"""

from __future__ import annotations

import re
from typing import Any

# Curated repository of common English & IELTS misconceptions with minimal contrast pairs
CONTRASTIVE_PATTERNS = [
    {
        "keywords": ["had gone", "went", "yesterday", "ago", "last"],
        "misconception": "past_perfect_without_prior_point",
        "explanation": "You chose past perfect ('had gone') because it refers to the past, but past perfect requires a reference point in the past to precede. For a simple past event with an explicit finished time, use simple past.",
        "incorrect_example": "Yesterday I had gone to the museum.",
        "correct_example": "Yesterday I went to the museum.",
        "reference_example": "Before the museum opened, I had already arrived in the city.",
        "follow_up": {
            "question": "Two hours ago, Sarah [_____] her keys in the car.",
            "options": ["A. left", "B. had left", "C. has left", "D. was leaving", "E. would leave"],
            "correct": "A",
            "rule": "Finished past time markers ('two hours ago') require Simple Past.",
        },
    },
    {
        "keywords": ["mitigate against", "mitigate"],
        "misconception": "mitigate_preposition_error",
        "explanation": "'Mitigate' is a transitive verb meaning to make less severe. It takes a direct object without 'against'. ('Militate against' means to work against, which is often confused).",
        "incorrect_example": "The government took steps to mitigate against climate change.",
        "correct_example": "The government took steps to mitigate climate change.",
        "reference_example": "Poor infrastructure may militate against rapid economic recovery.",
        "follow_up": {
            "question": "Engineers designed flood walls to [_____] the risk of storm surges.",
            "options": ["A. mitigate", "B. mitigate against", "C. mitigating", "D. mitigated to", "E. mitigation of"],
            "correct": "A",
            "rule": "'Mitigate' takes a direct object with no preposition.",
        },
    },
    {
        "keywords": ["advice", "an advice", "advices"],
        "misconception": "uncountable_noun_article",
        "explanation": "'Advice' is an uncountable noun in English. It cannot be preceded by 'an' or pluralized as 'advices'. Use 'some advice' or 'a piece of advice'.",
        "incorrect_example": "The professor gave me an advice about my thesis.",
        "correct_example": "The professor gave me advice about my thesis.",
        "reference_example": "Let me share an important piece of advice with you.",
        "follow_up": {
            "question": "The counselor offered valuable [_____] on career planning.",
            "options": ["A. advice", "B. an advice", "C. advices", "D. some advices", "E. one advice"],
            "correct": "A",
            "rule": "'Advice' is uncountable; do not use 'an' or plural 'advices'.",
        },
    },
    {
        "keywords": ["if i will", "if i would", "if will", "will have"],
        "misconception": "future_in_if_clause",
        "explanation": "In standard first conditional clauses referring to future possibilities, the condition clause (with 'if' / 'when' / 'as soon as') uses the simple present, not 'will'.",
        "incorrect_example": "If the rain will stop, we will go hiking.",
        "correct_example": "If the rain stops, we will go hiking.",
        "reference_example": "When the results arrive, we will evaluate our strategy.",
        "follow_up": {
            "question": "If global temperatures [_____] by 2 degrees, coastal cities will face severe flooding.",
            "options": ["A. rise", "B. will rise", "C. would rise", "D. are rising to", "E. will be rising"],
            "correct": "A",
            "rule": "Real conditional 'if'-clauses take the present tense for future events.",
        },
    },
    {
        "keywords": ["despite of", "in spite of", "despite"],
        "misconception": "despite_preposition_error",
        "explanation": "'Despite' is a preposition and is followed directly by a noun phrase or gerund without 'of'. 'In spite of' requires 'of'. Never write 'despite of'.",
        "incorrect_example": "Despite of the heavy traffic, we arrived on schedule.",
        "correct_example": "Despite the heavy traffic, we arrived on schedule.",
        "reference_example": "In spite of the heavy traffic, we arrived on schedule.",
        "follow_up": {
            "question": "[_____] the economic downturn, renewable energy investment grew by 15%.",
            "options": ["A. Despite", "B. Despite of", "C. In spite", "D. Although of", "E. Even though of"],
            "correct": "A",
            "rule": "Use 'Despite' directly before noun phrases, without 'of'.",
        },
    },
    {
        "keywords": ["between", "among", "two", "three", "several"],
        "misconception": "between_vs_among",
        "explanation": "Use 'between' for distinct, individual entities (traditionally two), and 'among' when referring to a collective, group, or undistinguished mass of three or more.",
        "incorrect_example": "Negotiations broke down between the twenty member states.",
        "correct_example": "Negotiations broke down among the twenty member states.",
        "reference_example": "Trade agreements were signed between Canada and Mexico.",
        "follow_up": {
            "question": "There is strong consensus [_____] international climatologists that emissions must peak.",
            "options": ["A. among", "B. between", "C. amid of", "D. amidst to", "E. amongst between"],
            "correct": "A",
            "rule": "Use 'among' when referring to a collective body of three or more members.",
        },
    },
]


def explain_incorrect_answer(
    *,
    question: str,
    selected_answer: str,
    correct_answer: str,
    topic: str = "",
    rule: str = "",
    explanation: str = "",
) -> dict[str, Any]:
    """Produce a minimal contrast pair explanation for an incorrect answer."""
    selected_lower = selected_answer.lower().strip()
    correct_lower = correct_answer.lower().strip()
    question_lower = question.lower()
    combo = f"{selected_lower} {correct_lower} {question_lower} {topic.lower()}"

    # Search for curated contrastive patterns
    for item in CONTRASTIVE_PATTERNS:
        if any(kw in combo for kw in item["keywords"]):
            return {
                "why": item["explanation"],
                "incorrect_sentence": item["incorrect_example"],
                "correct_sentence": item["correct_example"],
                "contrast_sentence": item.get("reference_example"),
                "follow_up": item.get("follow_up"),
                "skill": topic or "Grammar accuracy",
            }

    # Dynamic fallback generator based on rule and options
    dynamic_why = (
        f"You selected '{selected_answer}', but '{correct_answer}' is required here. "
        f"{explanation or rule or 'Observe the grammatical relationship in the sentence.'}"
    )

    incorrect_preview = question.replace("[_____]", selected_answer).replace("___", selected_answer)
    correct_preview = question.replace("[_____]", correct_answer).replace("___", correct_answer)

    return {
        "why": dynamic_why,
        "incorrect_sentence": f"❌ {incorrect_preview}",
        "correct_sentence": f"✓ {correct_preview}",
        "contrast_sentence": f"Rule: {rule}" if rule else None,
        "follow_up": None,
        "skill": topic or "General accuracy",
    }
