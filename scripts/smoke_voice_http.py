"""Real local HTTP: Whisper audio -> explicit transcript submit -> CLINC/rules -> Kokoro."""
import io
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
import wave
import httpx

ROOT=Path(__file__).resolve().parents[1]
def main():
    # Keep voice HTTP smoke-test resources and server output in a temporary folder.
    with tempfile.TemporaryDirectory() as temp:
        logfile=Path(temp)/'server.log'
        with logfile.open('w') as log:
            proc=subprocess.Popen([sys.executable,'-u','scripts/interview_demo.py','--no-browser',
                                   '--bundled-model','--voice'],cwd=ROOT,stdout=log,stderr=subprocess.STDOUT)
            try:
                url=None
                for _ in range(600):
                    if proc.poll() is not None: raise RuntimeError(logfile.read_text(errors='replace'))
                    m=re.search(r'Interview demo: (http://127\.0\.0\.1:[0-9]+)',logfile.read_text(errors='replace'))
                    if m: url=m.group(1); break
                    time.sleep(.1)
                if not url: raise RuntimeError('Voice model startup timed out')
                with httpx.Client(base_url=url,trust_env=False,timeout=60) as c:
                    for _ in range(100):
                        try:
                            r=c.get('/health',timeout=2);r.raise_for_status();break
                        except httpx.HTTPError:time.sleep(.1)
                    else:raise RuntimeError('Voice HTTP server failed to start')
                    health=r.json()
                    assert health['voice_enabled'] and health['intent_classes']==151 and health['calendar_mode']=='local'
                    assert c.get('/demo/bookings').json()==[]
                    print('Health:',health,flush=True)
                    last=None
                    for i,(name,expected) in enumerate([('01_service.webm','collecting'),('02_details.wav','awaiting_confirmation'),('03_confirm.wav','booked')]):
                        data=(ROOT/'examples'/'voice_demo'/name).read_bytes()
                        r=c.post('/demo/voice/transcribe',content=data);r.raise_for_status()
                        transcription=r.json();assert transcription['calendar_write'] is False
                        assert c.get('/demo/bookings').json()==[]
                        print('Whisper:',name,'->',transcription['transcript'],flush=True)
                        r=c.post('/webhooks/inbound-call',json={'call_id':'voice-smoke','event_id':str(i),'caller_number':'+12025550101','transcript':transcription['transcript']})
                        r.raise_for_status();last=r.json()
                        assert last['status']==expected,last
                        print('Booking state:',last['status'],flush=True)
                        reply=c.post('/demo/voice/speak',json={'text':last['message']});reply.raise_for_status()
                        with wave.open(io.BytesIO(reply.content),'rb') as w:
                            assert w.getframerate()==24000 and w.getnchannels()==1 and w.getnframes()>1000
                            print('Kokoro response WAV:',round(w.getnframes()/24000,2),'seconds',flush=True)
                        assert len(c.get('/demo/bookings').json())==(1 if i==2 else 0)
                    # A repeated transcription or TTS request alone cannot create another booking.
                    x=c.post('/demo/voice/transcribe',content=(ROOT/'examples'/'voice_demo'/'03_confirm.wav').read_bytes())
                    assert x.status_code==200 and len(c.get('/demo/bookings').json())==1
                    assert c.post('/demo/voice/transcribe',content=b'bad').status_code==422
                    print('PASS: real Whisper + CLINC-enabled booking + Kokoro; WebM and WAV, 3 turns, 1 local booking.',flush=True)
            finally:
                proc.terminate()
                try:proc.wait(timeout=10)
                except subprocess.TimeoutExpired:proc.kill();proc.wait()
if __name__=='__main__':main()
