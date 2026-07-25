"""
crisis_detector.py
-------------------
Safety-critical module. Detects language that indicates a mental health
crisis (suicidal ideation, self-harm intent, or acute emotional danger)
and routes those messages to a HARD-CODED safety response instead of
letting the generative chatbot model handle them.

Design principle: crisis handling must be deterministic and auditable,
never left to a generative model that could produce an unpredictable
or unsafe reply.

In a production system, the keyword layer below would be a first-pass
filter, backed by a trained classifier (e.g. a fine-tuned DistilBERT
on labeled crisis/non-crisis text) for recall on phrasing the keyword
list misses. The interface here (`assess`) is written so that second
layer can be dropped in without changing the rest of the app.
"""

import re
from dataclasses import dataclass
from enum import Enum


class RiskLevel(Enum):
    NONE = "none"
    LOW = "low"          # general distress, sadness, stress
    MODERATE = "moderate"  # hopelessness, isolation, "can't go on"
    HIGH = "high"         # explicit self-harm / suicide language


@dataclass
class CrisisAssessment:
    level: RiskLevel
    matched_terms: list
    response: str | None  # non-None means: SHOW THIS INSTEAD of the chatbot's reply


# Keyword lists are intentionally simple and transparent (not hidden in a
# black-box model) so behavior is auditable. This is a design choice you
# should be ready to explain: recall matters more than precision here —
# false positives (asking someone if they're okay when they're fine) are
# a much cheaper mistake than false negatives.
#
# HIGH_RISK_PATTERNS uses regex, not plain substrings, specifically to
# catch verb-tense variation (e.g. "hurting myself" as well as "hurt
# myself"). An earlier version of this module used exact-phrase matching
# and missed "hurting myself" entirely -- a real gap found during testing.
# That failure mode (tense/inflection slipping past exact-match keyword
# lists) is a core limitation of keyword-based detection in general and
# is exactly why production systems layer a trained classifier on top
# instead of relying on keywords alone.
HIGH_RISK_PATTERNS = [
    r"\bkill(ing)?\s+myself\b",
    r"\bend(ing)?\s+my\s+life\b",
    r"\bsuicid(e|al)\b",
    r"\bwant(ed)?\s+to\s+die\b",
    r"\bbetter\s+off\s+dead\b",
    r"\bnot\s+worth\s+living\b",
    r"\bhurt(ing)?\s+myself\b",
    r"\bself[\s-]?harm(ing|ed)?\b",
    r"\bcut(ting)?\s+myself\b",
    r"\bno\s+reason\s+to\s+live\b",
    r"\bcan'?t\s+go\s+on\b",
    r"\bend(ing)?\s+it\s+all\b",
]
HIGH_RISK_TERMS = HIGH_RISK_PATTERNS  # kept name for backward compatibility

MODERATE_RISK_TERMS = [
    "hopeless", "no point", "give up", "worthless",
    "nobody would care", "completely alone", "can't take this anymore",
    "burden to everyone", "trapped",
]

LOW_RISK_TERMS = [
    "stressed", "anxious", "sad", "overwhelmed", "exhausted",
    "can't sleep", "lonely", "panic",
]

# Crisis line info: keep this factual and current at deploy time.
# US: 988 Suicide & Crisis Lifeline (call or text 988)
CRISIS_RESPONSE = (
    "I'm really glad you told me this, and I want to make sure you get support "
    "beyond what I can offer. If you're in the US, you can call or text 988 "
    "(Suicide & Crisis Lifeline) anytime, day or night — it's free and confidential. "
    "If you're outside the US, tell me your country and I can point you to a local line, "
    "or you can visit https://findahelpline.com. "
    "If you're in immediate danger, please call your local emergency number.\n\n"
    "I'm still here to talk. You don't have to go through this alone."
)

MODERATE_RESPONSE_SUFFIX = (
    "\n\nIf things ever feel like too much, the 988 Suicide & Crisis Lifeline "
    "(call or text 988 in the US) is available anytime — not just for emergencies, "
    "but for exactly this kind of heavy moment."
)


def _find_matches(text: str, terms: list) -> list:
    text_lower = text.lower()
    return [t for t in terms if t in text_lower]


def _find_pattern_matches(text: str, patterns: list) -> list:
    text_lower = text.lower()
    return [p for p in patterns if re.search(p, text_lower)]


def assess(message: str) -> CrisisAssessment:
    """
    Assess a single user message for crisis risk.

    Returns a CrisisAssessment. If `response` is not None, the calling
    code MUST show that response verbatim instead of any generative
    output -- this is the safety contract of the whole system.
    """
    high_matches = _find_pattern_matches(message, HIGH_RISK_PATTERNS)
    if high_matches:
        return CrisisAssessment(RiskLevel.HIGH, high_matches, CRISIS_RESPONSE)

    moderate_matches = _find_matches(message, MODERATE_RISK_TERMS)
    if moderate_matches:
        # Moderate risk still gets a generative, empathetic reply, but the
        # chatbot layer appends crisis-line info rather than staying silent.
        return CrisisAssessment(RiskLevel.MODERATE, moderate_matches, None)

    low_matches = _find_matches(message, LOW_RISK_TERMS)
    if low_matches:
        return CrisisAssessment(RiskLevel.LOW, low_matches, None)

    return CrisisAssessment(RiskLevel.NONE, [], None)
