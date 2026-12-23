"""Voice HTTP boundary tests do not load optional model weights."""
import pytest
from fastapi.testclient import TestClient
from app.main import create_app
from app.voice import MAX_BYTES, AudioInputError

class FakeVoice:
    def transcribe(self,data):
        if data==b'bad': raise AudioInputError('Invalid sample')
        return {'transcript':'yes','calendar_write':False}
    def speak(self,text): return b'RIFF-fake-test-only'

def test_voice_is_disabled_by_default(tmp_path):
    c=TestClient(create_app(tmp_path/'demo.db',mode='local'))
    assert c.get('/health').json()['voice_enabled'] is False
    assert c.post('/demo/voice/transcribe',content=b'audio').status_code==404

def test_voice_never_writes_calendar(tmp_path):
    # Use fake voice inference to check that audio endpoints are read-only.
    c=TestClient(create_app(tmp_path/'demo.db',mode='local',voice=FakeVoice()))
    assert c.get('/health').json()['voice_enabled'] is True
    assert c.post('/demo/voice/transcribe',content=b'audio').json()['calendar_write'] is False
    assert c.post('/demo/voice/speak',json={'text':'yes'}).headers['content-type']=='audio/wav'
    assert c.get('/demo/bookings').json()==[]
    assert c.post('/demo/voice/transcribe',content=b'bad').status_code==422
    assert c.post('/demo/voice/transcribe',content=b'x'*(MAX_BYTES+1)).status_code==413
    assert c.post('/demo/voice/speak',json={'text':'x'*1001}).status_code==422
    assert c.post('/demo/voice/speak',json={'text':'yes'},headers={'Origin':'https://bad.invalid'}).status_code==403

def test_voice_refuses_remote_mode(tmp_path):
    with pytest.raises(ValueError,match='local-calendar'):
        create_app(tmp_path/'demo.db',mode='calcom',voice=FakeVoice())
