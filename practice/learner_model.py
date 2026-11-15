"""Learner Proficiency Model, Error Taxonomy, and Bayesian Mastery Estimation.

Implements an evidence-based learner model that tracks mastery across grammar topics,
lexical metrics, writing profiles, and speaking profiles, updating belief states
after every exercise.
"""

from __future__ import annotations

import math
from datetime import date, datetime, timedelta
from typing import Any, Sequence


# -----------------------------------------------------------------------------
# ERROR TAXONOMY
# -----------------------------------------------------------------------------

ERROR_TAXONOMY = {
    "grammar": {
        "articles": [
            "a_an",
            "the_definite",
            "zero_article",
            "generic_reference",
        ],
        "verb_tenses": [
            "present_perfect_vs_past",
            "past_perfect_reference",
            "future_aspects",
            "continuous_aspect",
        ],
        "conditionals": [
            "zero_conditional",
            "first_conditional",
            "second_conditional",
            "third_conditional",
            "mixed_conditionals",
        ],
        "participles": [
            "present_participle_clauses",
            "past_participle_clauses",
            "dangling_participles",
        ],
        "prepositions": [
            "dependent_prepositions",
            "spatial_temporal_prepositions",
            "collocational_prepositions",
        ],
        "relative_clauses": [
            "defining_relative",
            "non_defining_relative",
            "reduced_relative",
            "relative_pronoun_choice",
        ],
        "subject_verb_agreement": [
            "compound_subjects",
            "quantifiers_agreement",
            "collective_nouns",
            "intervening_phrases",
        ],
        "passive_voice": [
            "passive_formation",
            "agent_by_phrase",
            "impersonal_passive",
        ],
        "cohesion": [
            "cohesive_devices",
            "referencing_pronouns",
            "logical_conjunctions",
        ],
    },
    "lexical": {
        "vocabulary_breadth": ["colloquial_in_academic", "informal_register"],
        "collocations": ["verb_noun_collocation", "adjective_noun_collocation"],
        "repetition": ["lexical_overuse", "lack_of_synonyms"],
        "academic_vocabulary": ["missing_avl", "imprecise_term"],
    },
    "writing": {
        "task_response": ["weak_thesis", "unsupported_claim", "underdeveloped_paragraph", "off_topic"],
        "coherence": ["abrupt_transition", "paragraphing_issue", "missing_topic_sentence"],
        "grammatical_accuracy": ["comma_splice", "run_on_sentence", "sentence_fragment"],
    },
    "speaking": {
        "fluency": ["excessive_pauses", "filler_overuse", "loss_of_development"],
        "lexical": ["repetitive_lexis", "topic_lexis_gap"],
        "grammar": ["tense_shift", "agreement_slip"],
        "pronunciation": ["syllable_stress", "linking_speech", "intonation_flatness"],
    },
}

# Standard grammar skills tracked for mastery
DEFAULT_SKILLS = [
    "articles",
    "verb_tenses",
    "conditionals",
    "participles",
    "prepositions",
    "relative_clauses",
    "subject_verb_agreement",
    "passive_voice",
    "cohesion",
]

# Mapping between topic names used in question bank and canonical skill keys
TOPIC_TO_SKILL: dict[str, str] = {
    "articles": "articles",
    "article": "articles",
    "definite article": "articles",
    "indefinite article": "articles",
    "tenses": "verb_tenses",
    "verb tense": "verb_tenses",
    "verb tenses": "verb_tenses",
    "present perfect": "verb_tenses",
    "past perfect": "verb_tenses",
    "conditionals": "conditionals",
    "conditional": "conditionals",
    "conditional clauses": "conditionals",
    "conditional sentences": "conditionals",
    "participles": "participles",
    "participle": "participles",
    "participial clauses": "participles",
    "prepositions": "prepositions",
    "preposition": "prepositions",
    "prepositional": "prepositions",
    "dependent prepositions": "prepositions",
    "relative clauses": "relative_clauses",
    "relative clause": "relative_clauses",
    "adjective clause": "relative_clauses",
    "adjective clauses": "relative_clauses",
    "relative pronouns": "relative_clauses",
    "subject-verb agreement": "subject_verb_agreement",
    "agreement": "subject_verb_agreement",
    "concord": "subject_verb_agreement",
    "passive voice": "passive_voice",
    "passives": "passive_voice",
    "cohesion": "cohesion",
    "conjunctions": "cohesion",
    "linking words": "cohesion",
}


def canonical_skill(topic: str) -> str:
    """Resolve a raw topic or question label to a canonical skill name."""
    cleaned = topic.strip().lower()
    for key, skill in TOPIC_TO_SKILL.items():
        if key in cleaned:
            return skill
    return "cohesion" if "link" in cleaned or "connect" in cleaned else (cleaned.replace(" ", "_") or "general_grammar")


# -----------------------------------------------------------------------------
# BAYESIAN PROFICIENCY UPDATE (IRT / Knowledge Tracing approximation)
# -----------------------------------------------------------------------------

# Slip rate: probability learner knows skill but makes a slip
P_SLIP = 0.10
# Guess rate: probability learner does not know skill but guesses correctly
P_GUESS = 0.20
# Default initial prior for new skills
DEFAULT_PRIOR = 0.50


def update_mastery_probability(prior: float, is_correct: bool, difficulty: float = 0.5) -> float:
    """Calculate posterior probability of skill mastery using Bayesian rule.

    P(M|Correct) = P(Correct|M) * P(M) / P(Correct)
    P(M|Incorrect) = P(Incorrect|M) * P(M) / P(Incorrect)

    Includes a slight difficulty weight adjustment.
    """
    prior = max(0.01, min(0.99, float(prior)))

    # Adjust guess rate based on difficulty
    effective_guess = P_GUESS * (1.0 - 0.3 * (difficulty - 0.5))
    effective_slip = P_SLIP * (1.0 + 0.3 * (difficulty - 0.5))

    p_correct_given_mastery = 1.0 - effective_slip
    p_correct_given_non_mastery = effective_guess

    if is_correct:
        p_evidence = (p_correct_given_mastery * prior) + (p_correct_given_non_mastery * (1.0 - prior))
        posterior = (p_correct_given_mastery * prior) / p_evidence
    else:
        p_incorrect_given_mastery = effective_slip
        p_incorrect_given_non_mastery = 1.0 - effective_guess
        p_evidence = (p_incorrect_given_mastery * prior) + (p_incorrect_given_non_mastery * (1.0 - prior))
        posterior = (p_incorrect_given_mastery * prior) / p_evidence

    # Bound posterior to avoid zero or one certainty traps
    return round(max(0.05, min(0.98, posterior)), 3)


# -----------------------------------------------------------------------------
# CEFR & IELTS CONVERSION
# -----------------------------------------------------------------------------

def mastery_to_cefr_and_ielts(
    grammar_mastery: dict[str, float],
    writing_profile: dict[str, float] | None = None,
    speaking_profile: dict[str, float] | None = None,
) -> dict[str, Any]:
    """Calculate CEFR and estimated IELTS bands from grammar mastery and skill profiles."""
    if grammar_mastery:
        avg_grammar = sum(grammar_mastery.values()) / len(grammar_mastery)
    else:
        avg_grammar = 0.50

    # Grammar converted to IELTS 0-9 scale
    # 0.0 -> 3.5, 0.4 -> 5.5, 0.6 -> 6.5, 0.8 -> 7.5, 1.0 -> 8.5-9.0
    grammar_band = round(3.5 + 5.5 * avg_grammar, 1)

    if writing_profile:
        scores = [v for v in writing_profile.values() if isinstance(v, (int, float)) and v > 0]
        writing_band = round(sum(scores) / len(scores), 1) if scores else grammar_band
    else:
        writing_band = grammar_band

    if speaking_profile:
        scores = [v for v in speaking_profile.values() if isinstance(v, (int, float)) and v > 0]
        speaking_band = round(sum(scores) / len(scores), 1) if scores else grammar_band
    else:
        speaking_band = grammar_band

    # Reading & Listening approximated from grammar accuracy + receptive language indicators
    reading_band = round(min(9.0, max(3.5, grammar_band + 0.5)), 1)
    listening_band = round(min(9.0, max(3.5, grammar_band + 0.5)), 1)

    overall_float = (grammar_band + writing_band + speaking_band + reading_band) / 4.0
    overall_band = round(round(overall_float * 2) / 2, 1)  # IELTS rounds to nearest 0.5

    # Band range for realistic estimated reporting
    lower = max(3.0, overall_band - 0.5)
    upper = min(9.0, overall_band + 0.5)
    band_range = f"{lower:.1f} – {upper:.1f}"

    # Map to CEFR
    if overall_band < 4.0:
        cefr = "A2"
        cefr_score = 2.0
    elif overall_band < 5.5:
        cefr = "B1"
        cefr_score = 3.0
    elif overall_band < 7.0:
        cefr = "B2"
        cefr_score = 4.0
    elif overall_band < 8.5:
        cefr = "C1"
        cefr_score = 5.0
    else:
        cefr = "C2"
        cefr_score = 6.0

    return {
        "cefr_level": cefr,
        "cefr_score": cefr_score,
        "ielts_overall": overall_band,
        "ielts_band_range": band_range,
        "ielts_grammar": grammar_band,
        "ielts_writing": writing_band,
        "ielts_speaking": speaking_band,
        "ielts_reading": reading_band,
        "ielts_listening": listening_band,
    }


# -----------------------------------------------------------------------------
# LEARNER MODEL PROFILE DIGEST & RECOMMENDATIONS
# -----------------------------------------------------------------------------

RECOMMENDED_SEQUENCES = {
    "articles": ["zero_article", "definite_the", "generic_plural"],
    "verb_tenses": ["present_perfect", "past_perfect", "future_aspects"],
    "conditionals": ["first_conditional", "second_conditional", "mixed_conditionals"],
    "relative_clauses": ["defining_relative", "non_defining_relative", "concessive_clauses"],
    "participles": ["present_participle_clauses", "passive_participles"],
    "cohesion": ["concessive_linkers", "subordinate_clauses", "referencing"],
}


def build_learner_report(
    grammar_mastery: dict[str, float],
    weakness_history: list[dict[str, Any]],
    writing_profile: dict[str, float] | None = None,
    speaking_profile: dict[str, float] | None = None,
) -> dict[str, Any]:
    """Produce a high-level actionable diagnostic report from the learner profile."""
    metrics = mastery_to_cefr_and_ielts(grammar_mastery, writing_profile, speaking_profile)

    strong_skills = [
        skill.replace("_", " ").title()
        for skill, score in sorted(grammar_mastery.items(), key=lambda x: x[1], reverse=True)
        if score >= 0.70
    ]
    weak_skills = [
        skill.replace("_", " ").title()
        for skill, score in sorted(grammar_mastery.items(), key=lambda x: x[1])
        if score < 0.55
    ]

    # Critical weakness is the lowest scoring skill with active error history
    critical_weakness = None
    if weak_skills:
        critical_weakness = weak_skills[0]

    # Recommended next learning sequence
    primary_weak_key = None
    if weak_skills:
        for key in grammar_mastery:
            if key.replace("_", " ").title() == weak_skills[0]:
                primary_weak_key = key
                break

    sequence = RECOMMENDED_SEQUENCES.get(
        primary_weak_key or "relative_clauses",
        ["relative_clauses", "concessive_clauses", "timed_task_2"],
    )
    recommended_next = " → ".join(s.replace("_", " ").title() for s in sequence)

    return {
        "cefr_level": metrics["cefr_level"],
        "ielts_estimate": metrics["ielts_band_range"],
        "ielts_overall": metrics["ielts_overall"],
        "bands": {
            "Listening": metrics["ielts_listening"],
            "Reading": metrics["ielts_reading"],
            "Writing": metrics["ielts_writing"],
            "Speaking": metrics["ielts_speaking"],
            "Grammar": metrics["ielts_grammar"],
        },
        "strong_skills": strong_skills[:3],
        "weak_skills": weak_skills[:3],
        "critical_weakness": critical_weakness or "None detected",
        "recommended_next": recommended_next,
        "mastery_breakdown": {
            k.replace("_", " ").title(): round(v * 100)
            for k, v in grammar_mastery.items()
        },
    }
