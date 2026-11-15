"""Adaptive Question Selection and Difficulty Engine.

Selects exercises dynamically according to:
1. Learner's current Bayesian skill mastery (focusing on Zone of Proximal Development & weak skills)
2. Skills due for Spaced Repetition (SRS) review
3. Maintenance of mastered skills to prevent forgetting
4. Difficulty scaling matching learner's empirical ability
"""

from __future__ import annotations

import random
from typing import Any, Sequence

from .learner_model import canonical_skill
from .models import QuestionBankQuestion
from .question_bank import QUESTION_BANK, QuestionBlueprint


def select_adaptive_blueprints(
    count: int = 10,
    *,
    grammar_mastery: dict[str, float] | None = None,
    due_skills: Sequence[str] | None = None,
    target_cefr: str = "B2",
    exclude_hashes: Sequence[str] | None = None,
) -> list[QuestionBlueprint]:
    """Select questions adaptively based on mastery state and SRS due skills."""
    mastery = dict(grammar_mastery or {})
    due_set = {canonical_skill(s) for s in (due_skills or [])}

    # Fetch pool of available questions
    qs = QuestionBankQuestion.objects.all()
    if exclude_hashes:
        qs = qs.exclude(content_hash__in=list(exclude_hashes))

    available = list(qs)
    if not available:
        # Fallback to static bank
        available = [QuestionBankQuestion.from_blueprint(bp) for bp in QUESTION_BANK]

    # Map available questions to their canonical skill and scoring weight
    scored_items: list[tuple[float, Any]] = []

    for item in available:
        skill = canonical_skill(item.topic)
        skill_mastery = mastery.get(skill, 0.50)

        # Base weight inversely proportional to mastery (focus on weak skills)
        # e.g. mastery 0.38 -> weight 0.62 * 2 = 1.24
        # e.g. mastery 0.93 -> weight 0.07 * 2 = 0.14
        weight = (1.0 - skill_mastery) * 2.0

        # High priority boost if skill is due for SRS review today
        if skill in due_set:
            weight += 2.5

        # Zone of proximal development bonus (items between 0.35 and 0.70 mastery)
        if 0.35 <= skill_mastery <= 0.70:
            weight += 1.0

        # Maintenance probability: give small random weight to mastered items so they aren't forgotten
        if skill_mastery > 0.80 and random.random() < 0.20:
            weight += 0.8

        # Difficulty bonus matching learner CEFR
        item_level = getattr(item, "level", "intermediate").lower()
        if target_cefr in {"C1", "C2"} and item_level in {"advanced", "ielts_8_9"}:
            weight += 0.8
        elif target_cefr in {"A1", "A2"} and item_level in {"beginner"}:
            weight += 0.8
        elif target_cefr in {"B1", "B2"} and item_level in {"intermediate", "advanced"}:
            weight += 0.8

        # Add slight jitter to avoid identical question repeats
        weight += random.uniform(0.1, 0.4)
        scored_items.append((weight, item))

    # Sort descending by weight
    scored_items.sort(key=lambda x: x[0], reverse=True)

    # Balance selection so one single topic doesn't monopolize the entire test
    selected_blueprints: list[QuestionBlueprint] = []
    topic_counts: dict[str, int] = {}
    max_per_topic = max(2, count // 3)

    for weight, item in scored_items:
        skill = canonical_skill(item.topic)
        if topic_counts.get(skill, 0) >= max_per_topic and len(selected_blueprints) + (len(scored_items) - len(selected_blueprints)) > count:
            continue

        selected_blueprints.append(item.to_blueprint())
        topic_counts[skill] = topic_counts.get(skill, 0) + 1

        if len(selected_blueprints) >= count:
            break

    # If constrained by topic limit, fill remaining from top available
    if len(selected_blueprints) < count:
        for weight, item in scored_items:
            bp = item.to_blueprint()
            if bp not in selected_blueprints:
                selected_blueprints.append(bp)
                if len(selected_blueprints) >= count:
                    break

    random.shuffle(selected_blueprints)
    return selected_blueprints
