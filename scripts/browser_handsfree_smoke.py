"""Browser integration with synthetic microphone and fake ASR/TTS, real local booking policy."""
import os, sys, tempfile, threading, time, wave, io, socket
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
import uvicorn
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from app.main import create_app
class FakeVoice:
    stt_device='test'
    def __init__(self, texts): self.texts=iter(texts)
    def transcribe(self,data):
        assert len(data)>1000
        # Return a deterministic fake transcript; this is not a real ASR benchmark.
        return {'transcript':next(self.texts),'inference_seconds':0.01,'calendar_write':False}
    def speak(self,text):
        b=io.BytesIO()
        with wave.open(b,'wb') as w:
            w.setnchannels(1);w.setsampwidth(2);w.setframerate(24000);w.writeframes(b'\0'*24000)
        return b.getvalue()
def run(texts,expect_booking):
    # Prepare a temporary microphone fixture and isolated test database.
    with tempfile.TemporaryDirectory() as tmp:
        fixture=Path(tmp)/'mic.wav'
        with wave.open(str(ROOT/'examples'/'voice_demo'/'01_service.wav'),'rb') as src:
            params=src.getparams();frames=src.readframes(src.getnframes())
        with wave.open(str(fixture),'wb') as w:
            w.setparams(params);w.writeframes(frames + b'\0'*(params.framerate*params.sampwidth*params.nchannels*3))
        app=create_app(Path(tmp)/'test.db',mode='local',voice=FakeVoice(texts))
        # Start a loopback server on a free port for browser testing.
        sock=socket.socket();sock.bind(('127.0.0.1',0));sock.listen();url=f'http://127.0.0.1:{sock.getsockname()[1]}'
        server=uvicorn.Server(uvicorn.Config(app,host='127.0.0.1',log_level='error'))
        thread=threading.Thread(target=lambda:server.run(sockets=[sock]),daemon=True);thread.start()
        try:
            for _ in range(100):
                if server.started:break
                time.sleep(.05)
            with sync_playwright() as p:
                browser=p.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH','/usr/bin/chromium'),
                    args=['--no-sandbox','--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream',f'--use-file-for-fake-audio-capture={fixture}'])
                page=browser.new_context(permissions=['microphone']).new_page();errors=[]
                page.on('pageerror',lambda e:errors.append(str(e)))
                page.goto(url);expect(page.locator('#voice-panel')).to_be_visible()
                page.locator('#auto-voice').click()
                expect(page.locator('#response')).to_contain_text('"status": "collecting"',timeout=45000)
                expect(page.locator('#response')).to_contain_text('"status": "awaiting_confirmation"',timeout=45000)
                expect(page.locator('#auto-voice')).to_have_text('Start new hands-free call',timeout=45000)
                bookings=page.request.get(url+'/demo/bookings').json()
                assert len(bookings)==int(expect_booking),bookings
                assert not errors,errors
                print('PASS', 'voice confirmation booked exactly once' if expect_booking else 'bare yes required manual review; no booking',flush=True)
                browser.close()
        finally:
            server.should_exit=True;thread.join(5);sock.close()
if __name__=='__main__':
    for confirm,book in [('Yes, confirm.',True),('Yes.',False)]:
        run(['I need a consultation','My name is Alex, tomorrow at 10 am',confirm],book)
