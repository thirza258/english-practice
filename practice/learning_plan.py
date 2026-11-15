"""Learning Plan Engine.

Generates a structured, adaptive study plan based on:
- Current estimated band vs target IELTS band
- Timeframe (e.g. 30, 60, or 90 days)
- Individual skill gap analysis
"""

from __future__ import annotations

from typing import Any


def generate_learning_plan(
    current_band: float = 6.5,
    target_band: float = 7.5,
    days_to_exam: int = 90,
    weak_skills: list[str] | None = None,
) -> dict[str, Any]:
    """Build a personalized weekly schedule and milestones."""
    band_gap = max(0.0, round(target_band - current_band, 1))
    weeks = max(1, days_to_exam // 7)

    primary_focus = weak_skills[0] if weak_skills else "Articles & Complex Clauses"
    secondary_focus = weak_skills[1] if weak_skills and len(weak_skills) > 1 else "Task 2 Paragraph Development"

    weekly_schedule = [
        {
            "day": "Monday",
            "module": "Grammar & Sentence Architecture",
            "duration": "15 min",
            "activity": f"Targeted practice: {primary_focus} with minimal contrast pairs.",
        },
        {
            "day": "Tuesday",
            "module": "Writing: Task Response & Cohesion",
            "duration": "30 min",
            "activity": f"Paragraph construction drill focusing on {secondary_focus}.",
        },
        {
            "day": "Wednesday",
            "module": "Speaking: Fluency & Topic Development",
            "duration": "15 min",
            "activity": "Part 2 two-minute sustained speech recording with filler reduction.",
        },
        {
            "day": "Thursday",
            "module": "Contextual Academic Vocabulary",
            "duration": "10 min",
            "activity": "Contextual word cards & interactive collocation example sentences.",
        },
        {
            "day": "Friday",
            "module": "Writing: Timed Essay",
            "duration": "40 min",
            "activity": "Full Task 2 response with objective NLP & examiner feedback.",
        },
        {
            "day": "Weekend",
            "module": "Diagnostic & Spaced Review",
            "duration": "30 min",
            "activity": "Review all SRS-due skills and complete mini diagnostic assessment.",
        },
    ]

    milestones = [
        {
            "week": 1,
            "goal": "Diagnose baseline errors and calibrate error taxonomy profile.",
        },
        {
            "week": max(2, weeks // 3),
            "goal": f"Close {primary_focus} error rate by 50% and raise fluency to 110 WPM.",
        },
        {
            "week": max(3, (weeks * 2) // 3),
            "goal": f"Consistently achieve Band {min(target_band, current_band + 0.5):.1f} in Task 2 practice.",
        },
        {
            "week": weeks,
            "goal": f"Final multi-skill diagnostic achieving target Band {target_band:.1f}.",
        },
    ]

    return {
        "current_band": current_band,
        "target_band": target_band,
        "band_gap": band_gap,
        "days_to_exam": days_to_exam,
        "weeks": weeks,
        "weekly_schedule": weekly_schedule,
        "milestones": milestones,
    }
