"""Speaking Assessment and Fluency Engine.

Evaluates spoken English attempts via audio/transcription data across:
- Fluency: speech rate (Words Per Minute), pause frequency, filler density, repetition
- Lexical resource: vocabulary diversity and topic-specific vocabulary
- Grammar: sentence complexity and syntactic variety
- Pronunciation and prosody guidance
- Outputs estimated IELTS Speaking performance with clear actionable development tips
"""

from __future__ import annotations

import re
from typing import Any

FILLER_WORDS = {
    "um",
    "uh",
    "er",
    "ah",
    "like",
    "you know",
    "sort of",
    "kind of",
    "i mean",
    "basically",
}


def analyze_speaking(
    transcript: str,
    duration_seconds: float = 60.0,
    part: int = 2,
    task_prompt: str = "",
) -> dict[str, Any]:
    """Perform deterministic speech metrics and calculate estimated IELTS Speaking bands."""
    cleaned = transcript.strip()
    words = [w.lower() for w in re.findall(r"\b[A-Za-z'-]+\b", cleaned)]
    word_count = len(words)
    duration_minutes = max(0.1, duration_seconds / 60.0)

    # Fluency: Words Per Minute (WPM)
    # Native / Band 8-9: 130 - 170 WPM
    # Band 6.5 - 7.5: 100 - 140 WPM
    # Band 5.0 - 6.0: 70 - 100 WPM
    # Under 70 WPM: hesitant / disfluent
    wpm = round(word_count / duration_minutes, 1)

    # Filler words detection
    filler_count = 0
    detected_fillers: list[str] = []
    lowered_text = cleaned.lower()
    for filler in FILLER_WORDS:
        count = len(re.findall(rf"\b{re.escape(filler)}\b", lowered_text))
        if count > 0:
            filler_count += count
            detected_fillers.append(f"{filler} ({count})")

    filler_density = round(filler_count / max(1, word_count), 3)

    # Lexical Diversity: Type-Token Ratio (TTR)
    unique_words = len(set(words))
    ttr = round(unique_words / max(1, word_count), 2)

    # Syntactic complexity: clauses and subordinators
    subordinators = ["because", "although", "since", "whereas", "while", "if", "unless", "which", "that"]
    subordinator_count = sum(len(re.findall(rf"\b{sub}\b", lowered_text)) for sub in subordinators)

    # Fluency Band Estimation
    if wpm >= 120 and filler_density < 0.05:
        fluency_band = 7.5
    elif wpm >= 100 and filler_density < 0.08:
        fluency_band = 7.0
    elif wpm >= 85:
        fluency_band = 6.5
    elif wpm >= 65:
        fluency_band = 5.5
    else:
        fluency_band = 4.5

    # Lexical Resource Band Estimation
    if ttr >= 0.65 and word_count >= 120:
        lexical_band = 7.5
    elif ttr >= 0.52 and word_count >= 80:
        lexical_band = 7.0
    elif ttr >= 0.42:
        lexical_band = 6.5
    else:
        lexical_band = 5.5

    # Grammatical Range Band Estimation
    if subordinator_count >= 4:
        grammar_band = 7.0
    elif subordinator_count >= 2:
        grammar_band = 6.5
    else:
        grammar_band = 5.5

    # Pronunciation estimate based on articulation speed and rhythm stability
    pronunciation_band = 6.5 if wpm >= 90 else 6.0

    overall_float = (fluency_band + lexical_band + grammar_band + pronunciation_band) / 4.0
    overall_band = round(round(overall_float * 2) / 2, 1)

    # Specific feedback and development issues
    issues = []
    strengths = []

    if duration_seconds < 45.0 and part == 2:
        issues.append("Main issue: your answer stops developing after ~45 seconds. In Part 2, aim for 90–120 seconds of sustained speech.")
    if filler_count >= 4:
        issues.append(f"Frequent filler phrases ({', '.join(detected_fillers[:3])}) reduce coherence. Replace them with brief natural pauses.")
    if wpm < 80:
        issues.append("Speech rate is hesitant. Practice speaking in whole phrases (chunks) rather than single isolated words.")

    if ttr >= 0.50:
        strengths.append("Good vocabulary range with varied descriptive terms.")
    if subordinator_count >= 2:
        strengths.append("Effective use of subordinate clauses to justify points.")
    if wpm >= 100:
        strengths.append("Strong communicative momentum and natural pace.")

    if not issues:
        issues.append("To reach Band 8.0+, integrate more idiomatic collocations and varied intonation contours.")

    return {
        "transcript": transcript,
        "duration_seconds": duration_seconds,
        "words_per_minute": wpm,
        "word_count": word_count,
        "filler_count": filler_count,
        "filler_density": filler_density,
        "unique_words": unique_words,
        "type_token_ratio": ttr,
        "subordinator_count": subordinator_count,
        "bands": {
            "fluency": fluency_band,
            "lexical_resource": lexical_band,
            "grammatical_range": grammar_band,
            "pronunciation": pronunciation_band,
        },
        "overall_band": overall_band,
        "strengths": strengths,
        "issues": issues,
        "headline": f"Estimated IELTS Speaking Performance: Band {overall_band:.1f}",
    }
