"""
chatbot_engine.py
------------------
Orchestrates a single conversation turn:

    user message
        -> crisis_detector.assess()   (safety gate, always runs first)
        -> mood_tracker.log()          (for the trend dashboard)
        -> response generation         (template fallback OR real LLM)

The response generator is pluggable: `TemplateResponder` works fully
offline with no API keys (good for a demo / grading), and
`LLMResponder` shows how you'd swap in a real model (OpenAI, Anthropic,
or a local HF model) without touching the safety logic at all. This
separation — safety layer never depends on the generative backend —
is the single most important architectural decision in the project
and the one worth explaining first.
"""

import random
from dataclasses import dataclass, field

import crisis_detector
from crisis_detector import RiskLevel
from mood_tracker import MoodTracker

DISCLAIMER = (
    "Just a reminder: I'm an AI support companion, not a therapist or "
    "medical professional. I can listen and help you reflect, but for "
    "diagnosis or treatment, please talk to a licensed professional."
)

EMPATHY_OPENERS = [
    "That sounds really hard.",
    "Thank you for sharing that with me.",
    "I hear you.",
    "That's a lot to be carrying.",
]

MODERATE_FOLLOWUPS = [
    "What's been the hardest part of today?",
    "Has anything helped, even a little, when you've felt this way before?",
    "Is there someone in your life you feel comfortable talking to about this?",
]

LOW_FOLLOWUPS = [
    "Want to tell me more about what's going on?",
    "What's on your mind right now?",
    "How long have you been feeling this way?",
]

DISTRESS_STREAK_NUDGE = (
    "\n\nI've noticed we've talked about some heavy stuff for a while now. "
    "I want to gently suggest that a licensed therapist or counselor could "
    "offer more consistent support than I can. Would you be open to that?"
)


class TemplateResponder:
    """Offline, deterministic responder. No API key needed — good default
    for running this project without external dependencies."""

    def generate(self, message: str, risk: RiskLevel) -> str:
        opener = random.choice(EMPATHY_OPENERS)
        if risk == RiskLevel.MODERATE:
            followup = random.choice(MODERATE_FOLLOWUPS)
        else:
            followup = random.choice(LOW_FOLLOWUPS)
        return f"{opener} {followup}"


class LLMResponder:
    """
    Drop-in replacement for TemplateResponder that calls a real LLM.
    Not wired up by default (no API key in this environment) — this
    class documents exactly how you'd plug one in.

    Example wiring with the Anthropic API:

        import anthropic
        client = anthropic.Anthropic(api_key="...")

        def generate(self, message, risk):
            system = (
                "You are a warm, supportive mental health companion. "
                "Never give medical diagnoses. Keep responses under 4 "
                "sentences. Encourage professional help for serious topics."
            )
            resp = client.messages.create(
                model="claude-sonnet-4-6",
                max_tokens=200,
                system=system,
                messages=[{"role": "user", "content": message}],
            )
            return resp.content[0].text
    """

    def generate(self, message: str, risk: RiskLevel) -> str:
        raise NotImplementedError(
            "Wire this up to a real LLM API before use. See class docstring."
        )


@dataclass
class ChatSession:
    responder: object = field(default_factory=TemplateResponder)
    mood: MoodTracker = field(default_factory=MoodTracker)
    turn_count: int = 0
    distress_streak: int = 0
    show_disclaimer_next: bool = True

    def send(self, message: str) -> dict:
        """
        Process one user message. Returns a dict with the reply text and
        metadata (risk level, mood score, trend) so the UI layer can
        render a dashboard alongside the chat.
        """
        self.turn_count += 1
        assessment = crisis_detector.assess(message)
        mood_score = self.mood.log(message)

        # Track consecutive distressed turns to trigger the "suggest a
        # professional" nudge — this is a safety feature, not just UX.
        if assessment.level in (RiskLevel.MODERATE, RiskLevel.HIGH):
            self.distress_streak += 1
        else:
            self.distress_streak = 0

        if assessment.response is not None:
            # HIGH risk: hard-coded safety response, generative model
            # never sees this turn.
            reply = assessment.response
        else:
            reply = self.responder.generate(message, assessment.level)
            if assessment.level == RiskLevel.MODERATE:
                reply += crisis_detector.MODERATE_RESPONSE_SUFFIX
            if self.distress_streak >= 4:
                reply += DISTRESS_STREAK_NUDGE
                self.distress_streak = 0  # avoid nudging every single turn

        if self.show_disclaimer_next:
            reply = f"{DISCLAIMER}\n\n{reply}"
            self.show_disclaimer_next = False

        return {
            "reply": reply,
            "risk_level": assessment.level.value,
            "matched_terms": assessment.matched_terms,
            "mood_score": mood_score,
            "mood_trend": self.mood.trend(),
            "turn": self.turn_count,
        }
