"""
mood_tracker.py
----------------
Lightweight, dependency-free sentiment scoring used to track mood trends
across a conversation session. Scores messages on a -1 (very negative) to
+1 (very positive) scale using a small valence lexicon.

This is intentionally simple and explainable rather than a black-box
model — in an interview you can say exactly why a message scored the
way it did. A production version would swap this for a fine-tuned
sentiment classifier (e.g. RoBERTa trained on emotion-labeled text)
behind the same `score_message` interface.
"""

from dataclasses import dataclass, field
from datetime import datetime

POSITIVE_WORDS = {
    "good": 0.5, "great": 0.8, "happy": 0.8, "better": 0.5, "hope": 0.5,
    "hopeful": 0.6, "calm": 0.5, "relieved": 0.6, "grateful": 0.7,
    "okay": 0.3, "fine": 0.3, "excited": 0.7, "proud": 0.6, "peaceful": 0.6,
    "improving": 0.5, "thankful": 0.6, "love": 0.7, "enjoy": 0.5,
}

NEGATIVE_WORDS = {
    "sad": -0.5, "anxious": -0.5, "stressed": -0.5, "tired": -0.3,
    "exhausted": -0.5, "worried": -0.5, "scared": -0.6, "angry": -0.5,
    "lonely": -0.6, "hopeless": -0.8, "worthless": -0.8, "overwhelmed": -0.6,
    "panic": -0.7, "hate": -0.6, "hurt": -0.5, "cry": -0.5, "crying": -0.5,
    "depressed": -0.7, "numb": -0.5, "trapped": -0.6, "alone": -0.5,
}


@dataclass
class MoodEntry:
    timestamp: datetime
    text: str
    score: float  # -1.0 to 1.0


@dataclass
class MoodTracker:
    history: list = field(default_factory=list)

    def score_message(self, text: str) -> float:
        words = text.lower().replace(",", " ").replace(".", " ").split()
        if not words:
            return 0.0
        total = 0.0
        hits = 0
        for w in words:
            if w in POSITIVE_WORDS:
                total += POSITIVE_WORDS[w]
                hits += 1
            elif w in NEGATIVE_WORDS:
                total += NEGATIVE_WORDS[w]
                hits += 1
        if hits == 0:
            return 0.0
        # average, clamped to [-1, 1]
        return max(-1.0, min(1.0, total / hits))

    def log(self, text: str) -> float:
        score = self.score_message(text)
        self.history.append(MoodEntry(datetime.now(), text, score))
        return score

    def trend(self, window: int = 5) -> str:
        """Returns 'improving', 'declining', 'stable', or 'insufficient_data'."""
        if len(self.history) < 2:
            return "insufficient_data"
        recent = [e.score for e in self.history[-window:]]
        if len(recent) < 2:
            return "insufficient_data"
        first_half_avg = sum(recent[: len(recent) // 2]) / max(1, len(recent) // 2)
        second_half_avg = sum(recent[len(recent) // 2 :]) / max(1, len(recent) - len(recent) // 2)
        delta = second_half_avg - first_half_avg
        if delta > 0.15:
            return "improving"
        elif delta < -0.15:
            return "declining"
        return "stable"

    def scores(self) -> list:
        return [e.score for e in self.history]
