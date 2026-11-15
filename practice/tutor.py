"""AI Tutor Mode with Structured Learner Memory.

Provides a personal English & IELTS tutor that receives a compact, structured
representation of the learner's proficiency and error history rather than an
opaque chat history, delivering targeted explanations, contrastive pairs, and
guided practice questions.
"""

from __future__ import annotations

import json
import logging
from typing import Any

from .ai import _client, chat_completion_with_fallback
from .learner_model import canonical_skill

logger = logging.getLogger(__name__)

TUTOR_SYSTEM_PROMPT = """You are an intelligent, pedagogical English & IELTS coach.
You have access to the learner's structured profile (CEFR level, estimated IELTS band, weak skills, and recent errors).
Follow these pedagogical rules:
1. Ground your explanation in the learner's actual mistakes or questions.
2. Keep explanations concise, clear, and actionable (avoid verbose essays).
3. Always include 1 clear minimal contrast pair:
   ❌ [Incorrect sentence illustrating the misconception]
   ✓ [Correct sentence]
4. End with exactly 1 guided check question with multiple-choice options (A, B, C, D) so the learner immediately practices the concept.
5. Maintain an encouraging, academic tone.
"""


def format_tutor_memory(profile_data: dict[str, Any]) -> str:
    """Format compact learner memory for token-efficient prompt injection."""
    compact = {
        "cefr": profile_data.get("cefr_level", "B2"),
        "ielts_estimate": profile_data.get("ielts_estimate", "6.5"),
        "weak_skills": profile_data.get("weak_skills", []),
        "critical_weakness": profile_data.get("critical_weakness"),
        "recent_errors": profile_data.get("recent_errors", [])[:5],
    }
    return json.dumps(compact, ensure_ascii=False)


def tutor_chat(
    user_message: str,
    profile_data: dict[str, Any],
    conversation_history: list[dict[str, str]] | None = None,
) -> dict[str, Any]:
    """Generate a tutor response grounded in the learner's profile."""
    memory_str = format_tutor_memory(profile_data)

    messages = [
        {"role": "system", "content": TUTOR_SYSTEM_PROMPT},
        {
            "role": "system",
            "content": f"Learner Structured Profile Memory:\n{memory_str}",
        },
    ]

    for item in (conversation_history or [])[-4:]:
        role = item.get("role", "user")
        content = item.get("content", "")
        if role in {"user", "assistant"} and content:
            messages.append({"role": role, "content": content})

    messages.append({"role": "user", "content": user_message})

    try:
        client = _client()
        response, used_model = chat_completion_with_fallback(
            client,
            messages=messages,
            max_tokens=650,
            temperature=0.3,
        )
        reply_text = response.choices[0].message.content or ""
        return {
            "reply": reply_text,
            "model": used_model,
            "status": "success",
        }
    except Exception as exc:
        logger.warning("AI tutor call failed: %s; using rule-based coaching fallback.", exc)
        # Pedagogical rule-based fallback
        fallback_reply = (
            f"I hear your question about '{user_message}'. "
            "When practicing this area, the most important rule is to look for time markers and clause relationships.\n\n"
            "Compare:\n"
            "❌ Yesterday I had gone to the lecture.\n"
            "✓ Yesterday I went to the lecture.\n\n"
            "Try this check question:\n"
            "Two years ago, the team [_____] their initial findings.\n"
            "A. published\nB. had published\nC. has published\nD. was publishing"
        )
        return {
            "reply": fallback_reply,
            "model": "rule-based-fallback",
            "status": "fallback",
        }
