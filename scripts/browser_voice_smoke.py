"""Optional real Chromium test with a synthetic microphone file, no physical mic."""
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
from playwright.sync_api import sync_playwright, expect

ROOT=Path(__file__).resolve().parents[1]
def main():
    # Isolate temporary server logs and browser-test resources.
    with tempfile.TemporaryDirectory() as temp:
        logfile=Path(temp)/'server.log'
        with logfile.open('w') as log:
            proc=subprocess.Popen([sys.executable,'-u','scripts/interview_demo.py','--no-browser','--bundled-model','--voice'],
                                  cwd=ROOT,stdout=log,stderr=subprocess.STDOUT)
            try:
                url=None
                for _ in range(600):
                    if proc.poll() is not None: raise RuntimeError(logfile.read_text(errors='replace'))
                    m=re.search(r'Interview demo: (http://127\.0\.0\.1:[0-9]+)',logfile.read_text(errors='replace'))
                    if m: url=m.group(1);break
                    time.sleep(.1)
                assert url,'voice server startup timed out'
                with sync_playwright() as p:
                    fake_mic=ROOT/'examples'/'voice_demo'/'01_service.wav'
                    browser=p.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH') or None,
                        args=['--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream',
                              f'--use-file-for-fake-audio-capture={fake_mic}'])
                    context=browser.new_context(permissions=['microphone'])
                    page=context.new_page();errors=[]
                    page.on('pageerror',lambda e: errors.append(str(e)))
                    page.goto(url,wait_until='networkidle',timeout=60000)
                    expect(page.locator('#voice-panel')).to_be_visible()
                    page.get_by_role('button',name='Start microphone').click()
                    expect(page.get_by_role('button',name='Stop recording')).to_be_visible()
                    page.wait_for_timeout(2600)
                    page.get_by_role('button',name='Stop recording').click()
                    expect(page.locator('#voice-status')).to_contain_text('Review the transcript',timeout=60000)
                    assert 'consultation' in page.locator('#text').input_value().lower()
                    assert page.request.get(url+'/demo/bookings').json()==[]
                    print('Browser synthetic microphone recording and STT PASS.',flush=True)
                    page.get_by_role('button',name='Send transcript').click()
                    expect(page.locator('#response')).to_contain_text('"status": "collecting"',timeout=60000)
                    expect(page.locator('#voice-player')).to_be_visible(timeout=60000)
                    page.wait_for_function("document.getElementById('voice-player').duration > 0")
                    print('Browser reply audio loaded:',page.locator('#voice-player').evaluate('e=>e.duration'),flush=True)
                    for name,status,count in [('02_details.wav','awaiting_confirmation',0),('03_confirm.wav','booked',1)]:
                        expect(page.get_by_role('button',name='Send transcript')).to_be_enabled(timeout=60000)
                        page.locator('#voice-file').set_input_files(ROOT/'examples'/'voice_demo'/name)
                        expect(page.locator('#voice-status')).to_contain_text('Review the transcript',timeout=60000)
                        assert len(page.request.get(url+'/demo/bookings').json())==0
                        page.get_by_role('button',name='Send transcript').click()
                        expect(page.locator('#response')).to_contain_text(f'"status": "{status}"',timeout=60000)
                        expect(page.get_by_role('button',name='Send transcript')).to_be_enabled(timeout=60000)
                        assert len(page.request.get(url+'/demo/bookings').json())==count
                    assert not errors,errors
                    browser.close()
                    print('PASS: Chromium synthetic mic, file upload, displayed transcript, controlled booking, playable TTS audio.',flush=True)
            finally:
                proc.terminate()
                try:proc.wait(timeout=10)
                except subprocess.TimeoutExpired:proc.kill();proc.wait()
if __name__=='__main__':main()
