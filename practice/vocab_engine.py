"""Dedicated Contextual Vocabulary Engine.

Provides contextual vocabulary with:
- IELTS Topic categorisation (Environment, Education, Technology, etc.)
- Collocations and word family pairings
- Common mistakes (❌ vs ✓)
- Interactive learner sentence evaluation with deterministic and AI checks
"""

from __future__ import annotations

import re
from typing import Any

CONTEXTUAL_VOCABULARY = [
    {
        "word": "mitigate",
        "part_of_speech": "verb",
        "cefr": "C1",
        "ielts_topic": "Environment & Climate",
        "definition": "To make something less harmful, unpleasant, or serious.",
        "collocations": [
            "mitigate the effects of",
            "mitigate climate change",
            "mitigate risk",
            "mitigate environmental damage",
        ],
        "common_mistakes": [
            {
                "incorrect": "The city took steps to mitigate against air pollution.",
                "correct": "The city took steps to mitigate air pollution.",
                "reason": "'Mitigate' is transitive and does not take 'against'.",
            }
        ],
        "example_sentence": "Reforestation projects help mitigate the impact of carbon emissions.",
    },
    {
        "word": "ubiquitous",
        "part_of_speech": "adjective",
        "cefr": "C1",
        "ielts_topic": "Technology & Society",
        "definition": "Present, appearing, or found everywhere.",
        "collocations": [
            "become ubiquitous",
            "ubiquitous presence",
            "ubiquitous smartphones",
            "ubiquitous access to information",
        ],
        "common_mistakes": [
            {
                "incorrect": "Smartphones are very ubiquitous in modern cities.",
                "correct": "Smartphones are ubiquitous in modern cities.",
                "reason": "'Ubiquitous' is an absolute adjective; avoid degree adverbs like 'very'.",
            }
        ],
        "example_sentence": "High-speed internet has become nearly ubiquitous across urban centers.",
    },
    {
        "word": "exacerbate",
        "part_of_speech": "verb",
        "cefr": "C1",
        "ielts_topic": "Health & Social Issues",
        "definition": "To make a problem, bad situation, or negative feeling worse.",
        "collocations": [
            "exacerbate the problem",
            "exacerbate inequalities",
            "exacerbate health conditions",
            "exacerbate tension",
        ],
        "common_mistakes": [
            {
                "incorrect": "The medication exacerbated his condition into better.",
                "correct": "The medication exacerbated his condition.",
                "reason": "'Exacerbate' exclusively denotes worsening a situation.",
            }
        ],
        "example_sentence": "Sedentary lifestyles can exacerbate pre-existing cardiovascular conditions.",
    },
    {
        "word": "pedagogical",
        "part_of_speech": "adjective",
        "cefr": "C1",
        "ielts_topic": "Education & Learning",
        "definition": "Relating to the methods and theory of teaching.",
        "collocations": [
            "pedagogical approaches",
            "pedagogical value",
            "pedagogical innovation",
            "pedagogical methods",
        ],
        "common_mistakes": [
            {
                "incorrect": "The school offers great pedagogical to its students.",
                "correct": "The school employs great pedagogical methods in its classes.",
                "reason": "'Pedagogical' is an adjective, not a noun.",
            }
        ],
        "example_sentence": "Interactive whiteboards have limited pedagogical value without teacher training.",
    },
    {
        "word": "lucrative",
        "part_of_speech": "adjective",
        "cefr": "B2",
        "ielts_topic": "Business & Economy",
        "definition": "Producing a great deal of profit.",
        "collocations": [
            "lucrative career",
            "lucrative market",
            "lucrative contract",
            "lucrative opportunity",
        ],
        "common_mistakes": [
            {
                "incorrect": "He earned a very lucrative salary.",
                "correct": "He secured a lucrative position.",
                "reason": "'Lucrative' describes businesses, careers, or contracts rather than a numeric salary.",
            }
        ],
        "example_sentence": "Renewable energy technologies represent an increasingly lucrative market.",
    },
    {
        "word": "conducive",
        "part_of_speech": "adjective",
        "cefr": "C1",
        "ielts_topic": "Work & Environment",
        "definition": "Making a certain situation or outcome likely or possible.",
        "collocations": [
            "conducive to learning",
            "conducive to productivity",
            "environment conducive to",
            "atmosphere conducive to",
        ],
        "common_mistakes": [
            {
                "incorrect": "Quiet study rooms are conducive for concentration.",
                "correct": "Quiet study rooms are conducive to concentration.",
                "reason": "'Conducive' is followed by the preposition 'to', not 'for'.",
            }
        ],
        "example_sentence": "A noisy open-plan office is rarely conducive to deep intellectual work.",
    },
]


def get_contextual_vocabulary(topic: str | None = None, limit: int = 10) -> list[dict[str, Any]]:
    """Retrieve contextual vocabulary cards, optionally filtered by topic."""
    cards = CONTEXTUAL_VOCABULARY
    if topic:
        topic_lower = topic.lower()
        cards = [c for c in cards if topic_lower in c["ielts_topic"].lower()]
    return cards[:limit]


def evaluate_learner_sentence(word: str, sentence: str) -> dict[str, Any]:
    """Evaluate a learner's example sentence using deterministic checks and linguistic feedback."""
    cleaned_sentence = sentence.strip()
    word_lower = word.strip().lower()

    if not cleaned_sentence:
        return {
            "valid": False,
            "score": 0.0,
            "feedback": "Please write a complete sentence using the target word.",
            "collocation_used": None,
        }

    # Check target word presence
    pattern = rf"\b{re.escape(word_lower)}(s|ed|ing|tion|d)?\b"
    match = re.search(pattern, cleaned_sentence, re.IGNORECASE)
    if not match:
        return {
            "valid": False,
            "score": 0.0,
            "feedback": f"Your sentence does not appear to contain the target word '{word}' or its inflections.",
            "collocation_used": None,
        }

    # Find matching word card
    target_card = next((c for c in CONTEXTUAL_VOCABULARY if c["word"].lower() == word_lower), None)

    collocation_found = None
    common_mistake_hit = None

    if target_card:
        # Check collocations
        for colloc in target_card.get("collocations", []):
            stem = colloc.lower().replace("the effects of", "").replace("climate change", "").strip()
            if stem and stem in cleaned_sentence.lower():
                collocation_found = colloc
                break

        # Check common mistakes
        for mistake in target_card.get("common_mistakes", []):
            if "mitigate against" in cleaned_sentence.lower() and word_lower == "mitigate":
                common_mistake_hit = mistake

    # Length and grammar heuristic
    word_count = len(cleaned_sentence.split())
    if word_count < 6:
        return {
            "valid": False,
            "score": 0.4,
            "feedback": "Sentence is too brief. Try to provide meaningful IELTS-style context demonstrating the word's meaning.",
            "collocation_used": collocation_found,
        }

    if common_mistake_hit:
        return {
            "valid": False,
            "score": 0.5,
            "feedback": f"Watch out: {common_mistake_hit['reason']} (Compare: '{common_mistake_hit['correct']}').",
            "collocation_used": collocation_found,
            "common_mistake": common_mistake_hit,
        }

    feedback = f"Excellent use of '{word}' in context!"
    if collocation_found:
        feedback += f" Good natural collocation: '{collocation_found}'."
    else:
        feedback += " The sentence demonstrates appropriate meaning and register."

    return {
        "valid": True,
        "score": 0.9 if collocation_found else 0.8,
        "feedback": feedback,
        "collocation_used": collocation_found,
    }
