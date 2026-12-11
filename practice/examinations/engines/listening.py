"""Listening examination audio policy and transcript release."""

from __future__ import annotations

from typing import Any

from ...models import ExamAudioEvent


POLICY_LIMITS = {
    "single_play": 1,
    "limited_replay": 2,
    "free_replay": None,
}


def effective_policy(attempt) -> str:
    if attempt.mode in {"practice", "diagnostic"}:
        return "free_replay"
    return attempt.definition.audio_policy or "limited_replay"


def _part_group(section: dict, part_key: str) -> dict | None:
    for group in section.get("groups", []):
        content = group.get("content") or {}
        if str(content.get("part")) == str(part_key):
            return group
    # Fall back to a positional part key used by the client.
    try:
        index = int(str(part_key).replace("part", "")) - 1
    except ValueError:
        return None
    groups = section.get("groups", [])
    return groups[index] if 0 <= index < len(groups) else None


def play_state(section_attempt, part_key: str) -> dict[str, Any]:
    attempt = section_attempt.attempt
    policy = effective_policy(attempt)
    limit = POLICY_LIMITS.get(policy)
    plays = ExamAudioEvent.objects.filter(
        section_attempt=section_attempt,
        part_key=part_key,
        event="play",
    ).count()
    remaining = None if limit is None else max(0, limit - plays)
    return {
        "policy": policy,
        "limit": limit,
        "plays": plays,
        "remaining": remaining,
        "can_play": remaining is None or remaining > 0,
    }


def audio_payload(section: dict, part_key: str) -> dict[str, Any]:
    group = _part_group(section, part_key)
    if group is None:
        raise ValueError("Listening part not found.")
    content = group.get("content") or {}
    audio = content.get("audio") or {}
    segments = audio.get("segments") or [
        {"speaker": "Narrator", "text": content.get("transcript", "")}
    ]
    if not content.get("transcript"):
        raise ValueError("This listening part has no recording.")
    words = len(str(content.get("transcript", "")).split())
    return {
        "part_key": part_key,
        "title": group.get("title", f"Part {part_key}"),
        "instructions": group.get("instructions", ""),
        "segments": [
            {
                "speaker": str(segment.get("speaker", "Narrator")),
                "text": str(segment.get("text", "")),
            }
            for segment in segments
            if str(segment.get("text", "")).strip()
        ],
        "voice": audio.get("voice", "en-GB"),
        "rate": float(audio.get("rate", 0.95)),
        "estimated_seconds": max(30, round(words / 2.4)),
    }


def request_play(section_attempt, section: dict, part_key: str) -> dict[str, Any]:
    """Authorise one play of a part and record it server-side."""

    state = play_state(section_attempt, part_key)
    if not state["can_play"]:
        raise PermissionError(
            "The audio policy for this examination does not allow another play of this part."
        )
    payload = audio_payload(section, part_key)
    ExamAudioEvent.objects.create(
        section_attempt=section_attempt,
        part_key=part_key,
        event="play",
        position_seconds=0,
    )
    state = play_state(section_attempt, part_key)
    return {
        **payload,
        "policy": state["policy"],
        "plays": state["plays"],
        "remaining": state["remaining"],
    }


def record_event(section_attempt, part_key: str, event: str, position_seconds: float = 0.0) -> None:
    if event not in {"play", "pause", "seek", "ended"}:
        raise ValueError("Unknown audio event.")
    ExamAudioEvent.objects.create(
        section_attempt=section_attempt,
        part_key=part_key,
        event=event,
        position_seconds=max(0.0, float(position_seconds or 0)),
    )


def transcript_for_review(section: dict) -> list[dict[str, Any]]:
    """Transcripts are released only after the section is submitted."""

    parts = []
    for group in section.get("groups", []):
        content = group.get("content") or {}
        if content.get("transcript"):
            parts.append(
                {
                    "part": content.get("part"),
                    "title": group.get("title", ""),
                    "transcript": content["transcript"],
                    "segments": (content.get("audio") or {}).get("segments", []),
                }
            )
    return parts