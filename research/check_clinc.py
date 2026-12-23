"""Verify the real local artifact and exercise its advisory inference."""
import os
import json
import sklearn
from app.clinc_nlu import ClincNlu

def main():
    # Load the configured local classifier and verify the expected label count.
    nlu = ClincNlu.from_path(os.environ["VOQUA_CLINC_MODEL"])
    if len(nlu.labels) != 151:
        print(f"Note: expected historical 151 labels, found {len(nlu.labels)}")
    print("scikit-learn:", sklearn.__version__)
    print("CLINC classes:", len(nlu.labels))
    print("Recognized advisory CLINC labels:", sorted(set(nlu.labels).intersection(
        ("calendar", "calendar_update", "schedule_meeting", "meeting_schedule", "cancel_reservation", "oos"))))
    # Run a small inference smoke test across representative phrases.
    for phrase in ("when is my next meeting", "I need to change something on my calendar",
                   "please schedule a meeting", "random unknown phrase", "yes"):
        label, score, margin = nlu.classify(phrase)
        print(json.dumps({"transcript": phrase, "label": label, "score": score, "margin": margin,
                          "advisory": nlu.hint(phrase, True)}))
        if score is None or margin is None:
            raise RuntimeError("Model inference failed: verify artifact and dependency versions.")
    print("PASS: local model inference; no calendar was contacted.")

if __name__ == "__main__":
    main()
