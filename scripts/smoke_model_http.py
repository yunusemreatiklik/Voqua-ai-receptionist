"""Verify the original model over real local HTTP, without external writes."""
from pathlib import Path
import subprocess
import sys
import time
import httpx

ROOT=Path(__file__).resolve().parents[1]

def main():
    # Start the application with the trusted model explicitly enabled.
    proc=subprocess.Popen([sys.executable,'-u','scripts/interview_demo.py','--no-browser','--bundled-model'],
                          cwd=ROOT,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
    try:
        line=proc.stdout.readline().strip()
        if not line.startswith('Interview demo: http://127.0.0.1:'):
            raise RuntimeError(line or 'Model launch failed')
        url=line.removeprefix('Interview demo: ')
        # Exercise actual classifier HTTP inference through the live local server.
        with httpx.Client(base_url=url,trust_env=False,timeout=5) as c:
            for _ in range(100):
                if proc.poll() is not None:
                    raise RuntimeError('Server stopped during model preflight')
                try:
                    r=c.get('/health');r.raise_for_status();break
                except httpx.HTTPError: time.sleep(.1)
            else: raise RuntimeError('Model HTTP server did not start')
            health=r.json()
            assert health['calendar_mode']=='local' and health['language_mode']=='rules+clinc-advisory'
            assert health['intent_classes']==151
            print('GET /health:',health)
            for phrase,label in [('please schedule a meeting','schedule_meeting'),
                                 ('I need to change something on my calendar','calendar_update'),
                                 ('random unknown phrase','oos'),('yes','yes')]:
                r=c.post('/demo/intent',json={'transcript':phrase});r.raise_for_status()
                result=r.json()
                assert result['label']==label and result['calendar_write'] is False
                print('Intent:',phrase,'->',label,'(no calendar write)')
            assert c.get('/demo/bookings').json()==[]
            def call(turn,text):
                r=c.post('/webhooks/inbound-call',json={'call_id':'check','event_id':str(turn),
                    'caller_number':'+12025550101','transcript':text});r.raise_for_status()
                return r.json()
            for i,(phrase,status) in enumerate([('I need a consultation','collecting'),
                ('My name is Alex, tomorrow at 10 am','awaiting_confirmation'),('yes','booked')]):
                assert call(i,phrase)['status']==status
            before=c.get('/demo/bookings').json()
            assert len(before)==1
            advice=call(3,'I need to change something on my calendar')
            assert advice['status']=='booked' and 'Do you want to change your appointment?' in advice['message']
            call(4,'yes')
            assert c.get('/demo/bookings').json()==before
            print('PASS: actual CLINC inference, local booking and advisory-only mutation protection.')
    finally:
        proc.terminate()
        try: proc.wait(timeout=10)
        except subprocess.TimeoutExpired: proc.kill();proc.wait()
if __name__=='__main__':
    main()
