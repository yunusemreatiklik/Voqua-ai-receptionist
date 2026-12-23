"""Actual candidate artifact integration; optional in public source-only clones."""
import hashlib
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from app.main import create_app
from app.clinc_nlu import ClincNlu
from test_booking import NOW, event, book

MODEL=Path(__file__).resolve().parents[1]/'models'/'clinc_intent.joblib'
pytestmark=pytest.mark.skipif(not MODEL.is_file(),reason='Original private model not distributed in public repository')

@pytest.fixture(scope='module')
def nlu():
    import sklearn
    assert sklearn.__version__=='1.10.0'
    assert hashlib.sha256(MODEL.read_bytes()).hexdigest()=='24fc4afdc4aba5c38f368822b90c28ca9d6bf4ba51860675eaf6c3a2b5c64c80'
    model=ClincNlu.from_path(MODEL)
    assert len(model.labels)==151
    return model

@pytest.mark.parametrize('text,expected',[
    ('when is my next meeting','meeting_schedule'),
    ('I need to change something on my calendar','calendar_update'),
    ('please schedule a meeting','schedule_meeting'),
    ('random unknown phrase','oos'),
    ('yes','yes'),
])
def test_original_model_classifies(nlu,text,expected):
    label,score,margin=nlu.classify(text)
    assert label==expected and score is not None and margin is not None

def test_real_advice_and_inspection_never_write(tmp_path,nlu):
    # Verify that real classifier advice and inspection do not mutate the calendar.
    c=TestClient(create_app(tmp_path/'demo.db', mode='local',clock=lambda:NOW,nlu=nlu))
    health=c.get('/health').json()
    assert health['language_mode']=='rules+clinc-advisory' and health['intent_classes']==151
    for text,label in [('please schedule a meeting','schedule_meeting'),('yes','yes'),('random unknown phrase','oos')]:
        r=c.post('/demo/intent',json={'transcript':text})
        assert r.status_code==200 and r.json()['label']==label and r.json()['calendar_write'] is False
    assert c.get('/demo/bookings').json()==[]
    assert book(c).json()['status']=='booked'
    original=c.get('/demo/bookings').json()
    r=event(c,'I need to change something on my calendar',event_id='opaque-change').json()
    assert r['status']=='booked' and 'Do you want to change your appointment?' in r['message']
    event(c,'yes',event_id='bare-yes')
    assert c.get('/demo/bookings').json()==original

def test_preview_unavailable_without_model(tmp_path):
    c=TestClient(create_app(tmp_path/'demo.db',mode='local',clock=lambda:NOW))
    assert c.post('/demo/intent',json={'transcript':'yes'}).status_code==409
    assert not c.get('/health').json()['intent_inspection']
