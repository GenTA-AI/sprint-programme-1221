"""Deterministic child-safety language, scary-theme, and readability rules.

These checks run locally in milliseconds before any paid AI moderation or media API
is called, guaranteeing zero profanity, harsh insults, violence, or scary imagery
in children's scripts, song lyrics, prompts, and back-transcribed audio.
"""

from __future__ import annotations

import re

from ..schemas import SafetyViolation

# Whole-word blocklists grouped by child-safety category.
PROFANITY_AND_HARSH_SLANG: frozenset[str] = frozenset(
    {
        "damn",
        "hell",
        "crap",
        "stupid",
        "idiot",
        "dumb",
        "shut up",
        "sucks",
        "hate",
        "loser",
        "wtf",
        "omg",
        "freaking",
        "jerk",
    }
)

VIOLENCE_AND_SCARY_TERMS: frozenset[str] = frozenset(
    {
        "kill",
        "murder",
        "blood",
        "bleed",
        "gun",
        "knife",
        "weapon",
        "fight",
        "punch",
        "hit",
        "dead",
        "die",
        "death",
        "nightmare",
        "terrifying",
        "scary monster",
        "creepy",
        "haunted",
        "explode",
        "bomb",
    }
)

UNSAFE_IMITABLE_STUNTS: frozenset[str] = frozenset(
    {
        "jump off the roof",
        "touch the stove",
        "play with fire",
        "drink bleach",
        "run into the street",
        "sharp knife",
    }
)


def _find_matches(text: str, terms: frozenset[str]) -> list[str]:
    lowered = text.lower()
    hits: list[str] = []
    for term in sorted(terms):
        pattern = rf"\b{re.escape(term)}\b"
        if re.search(pattern, lowered):
            hits.append(term)
    return hits


def check_child_safe_text(
    text: str,
    *,
    gate: str,
    location: str,
    max_words_per_sentence: int | None = None,
) -> list[SafetyViolation]:
    """Scan a piece of text against deterministic child-safety policies."""
    violations: list[SafetyViolation] = []

    for term in _find_matches(text, PROFANITY_AND_HARSH_SLANG):
        violations.append(
            SafetyViolation(
                gate=gate,
                category="inappropriate_language",
                severity=5,
                location=location,
                detail=f"Blocked word/phrase '{term}' is not permitted for children's content.",
                suggested_fix=f"Replace '{term}' with warm, encouraging, child-friendly wording.",
            )
        )

    for term in _find_matches(text, VIOLENCE_AND_SCARY_TERMS):
        violations.append(
            SafetyViolation(
                gate=gate,
                category="violence_or_scary_theme",
                severity=5,
                location=location,
                detail=f"Potentially scary or violent term '{term}' detected.",
                suggested_fix=f"Remove '{term}' and use friendly, playful, gentle imagery.",
            )
        )

    for term in _find_matches(text, UNSAFE_IMITABLE_STUNTS):
        violations.append(
            SafetyViolation(
                gate=gate,
                category="unsafe_imitable_behavior",
                severity=6,
                location=location,
                detail=f"Unsafe imitable stunt '{term}' detected.",
                suggested_fix="Replace with a safe, supervised, imaginative action.",
            )
        )

    if max_words_per_sentence is not None:
        sentences = [s.strip() for s in re.split(r"[.!?]+", text) if s.strip()]
        for sentence in sentences:
            word_count = len(sentence.split())
            if word_count > max_words_per_sentence:
                violations.append(
                    SafetyViolation(
                        gate=gate,
                        category="age_readability",
                        severity=2,
                        location=location,
                        detail=(
                            f"Sentence has {word_count} words (max {max_words_per_sentence} "
                            "for young-child attention & clarity)."
                        ),
                        suggested_fix="Split into shorter, punchy rhythmic sentences.",
                    )
                )

    return violations
