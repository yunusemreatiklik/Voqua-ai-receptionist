"""Advisory adapter for the candidate's saved CLINC LinearSVC pipeline.

Only load an artifact you created and trust: joblib is a pickle-based format.
Predictions never initiate an operation or authorize a calendar write.
"""
import math
from pathlib import Path

from .local_nlu import QUESTIONS

# Historical validation-selected thresholds (2026-12-14). SVC decision
# scores are not calibrated probabilities.
CONFIDENCE_THRESHOLD = -0.5057465789824185
MARGIN_THRESHOLD = 0.06299921339663583

# CLINC is a general-purpose intent benchmark, not a booking-specific corpus.
# A narrow allowlist of relevant predictions can prompt clarification only.
LABEL_HINTS = {
    "calendar": "status",
    "calendar_update": "reschedule",
    "schedule_meeting": "booking",
    "meeting_schedule": "status",
    "cancel_reservation": "cancel",
    "oos": "unknown",
}


class ClincNlu:
    mode = "rules+clinc-advisory"

    def __init__(self, pipeline):
        # Read the trained pipeline's intent labels and verify its scoring interface.
        self.pipeline = pipeline
        self.labels = tuple(str(x) for x in pipeline.classes_)
        if len(self.labels) < 3 or "oos" not in self.labels:
            raise ValueError("Expected a multiclass CLINC model including oos")
        if not callable(getattr(pipeline, "decision_function", None)):
            raise ValueError("Model must expose decision_function")

    @classmethod
    def from_path(cls, path):
        # Load only the explicitly configured trusted local model file.
        path = Path(path)
        if not path.is_file():
            raise FileNotFoundError("CLINC model not found. Use your locally trained clinc_intent.joblib.")
        # Imported only in explicit opt-in mode. Never accept uploads/URL paths.
        import joblib
        return cls(joblib.load(path))

    def classify(self, transcript):
        """Return (label, score, margin), or oos on low confidence/errors."""
        try:
            # Calculate a decision score for every intent class.
            scores = [float(x) for x in self.pipeline.decision_function([transcript[:1000]])[0]]
            if len(scores) != len(self.labels) or not all(math.isfinite(x) for x in scores):
                return "oos", None, None
            # Find the two strongest classes; their score difference measures separation.
            top, second = sorted(range(len(scores)), key=scores.__getitem__, reverse=True)[:2]
            score, margin = scores[top], scores[top] - scores[second]
            # Abstain if the top score or its margin is below the historical threshold.
            label = ("oos" if score < CONFIDENCE_THRESHOLD or margin < MARGIN_THRESHOLD
                     else self.labels[top])
            return label, score, margin
        except Exception:
            # Safe fallback: a broken model must not prevent a clarification.
            return "oos", None, None

    def hint(self, transcript, has_booking):
        # Convert the predicted label into an allowed clarification, never a calendar action.
        label, _, _ = self.classify(transcript)
        intent = LABEL_HINTS.get(label, "unknown")
        if not has_booking and intent in ("status", "reschedule", "cancel"):
            intent = "unknown"
        return QUESTIONS[intent]
