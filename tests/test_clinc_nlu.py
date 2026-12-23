import pytest
from fastapi.testclient import TestClient

from app.clinc_nlu import ClincNlu, CONFIDENCE_THRESHOLD, MARGIN_THRESHOLD
from app.local_nlu import QUESTIONS
from app.main import create_app
from test_booking import NOW, event, ready, book

class FakePipeline:
    classes_ = ["calendar", "calendar_update", "oos", "schedule_meeting", "yes"]
    def __init__(self, scores): self.scores = scores
    def decision_function(self, xs): return [self.scores]

@pytest.mark.parametrize("scores,label", [
    ([0.9, -1, -2, -1, -1], "calendar"),
    ([-.6, -.9, -1, -1, -1], "oos"),
    ([.5, .49, -1, -1, -1], "oos"),
    ([float("nan"), -1, -2, -1, -1], "oos"),
    ([.9, -.1], "oos"),
    ([-1, -1, 1, -1, -1], "oos"),
])
def test_clinc_thresholds(scores, label):
    # Test abstention using controlled class scores.
    assert ClincNlu(FakePipeline(scores)).classify("an utterance")[0] == label

def test_unsupported_label_is_never_confirmation():
    nlu = ClincNlu(FakePipeline([-1,-1,-1,-1,1]))
    assert nlu.hint("yes", True) == QUESTIONS["unknown"]

def test_hint_requires_booking_context():
    nlu = ClincNlu(FakePipeline([1,-1,-1,-1,-1]))
    assert nlu.hint("opaque wording", False) == QUESTIONS["unknown"]
    assert nlu.hint("opaque wording", True) == QUESTIONS["status"]

def test_inference_failure_is_safe():
    pipe = FakePipeline(None)
    assert ClincNlu(pipe).hint("something", True) == QUESTIONS["unknown"]

def test_missing_file(tmp_path):
    with pytest.raises(FileNotFoundError):
        ClincNlu.from_path(tmp_path / "missing.joblib")

def test_real_webhook_uses_hint_without_calendar_mutation(tmp_path):
    # Exercise the real webhook with fake advisory inference.
    nlu = ClincNlu(FakePipeline([-1,1,-1,-1,-1]))
    c = TestClient(create_app(tmp_path/"demo.db",mode="local",clock=lambda:NOW,nlu=nlu))
    assert c.get("/health").json()["language_mode"] == "rules+clinc-advisory"
    book(c)
    previous = c.get("/demo/bookings").json()
    response = event(c, "This is awkward for me",event_id="ambiguous").json()
    assert response["status"] == "booked"
    assert "change your appointment" in response["message"]
    event(c,"yes",event_id="bare-yes")
    assert c.get("/demo/bookings").json() == previous
