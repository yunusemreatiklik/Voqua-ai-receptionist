"""Optional real Chromium check, using only a disposable local calendar."""
import os
from pathlib import Path
import subprocess
import sys

from playwright.sync_api import sync_playwright, expect

def main():
    root=Path(__file__).resolve().parents[1]
    # Launch an isolated interview server without opening the default browser.
    proc=subprocess.Popen([sys.executable,'-u','scripts/interview_demo.py','--no-browser'],
                          cwd=root,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
    try:
        url=proc.stdout.readline().strip().removeprefix('Interview demo: ')
        assert url.startswith('http://127.0.0.1:'), url
        # Use automated Chromium interactions to exercise the visible demo.
        with sync_playwright() as p:
            executable=os.environ.get('CHROMIUM_PATH')
            browser=p.chromium.launch(executable_path=executable or None)
            page=browser.new_page()
            errors=[]
            page.on('pageerror',lambda error: errors.append(str(error)))
            page.goto(url,wait_until='networkidle')
            expect(page.locator('#mode')).to_contain_text('Calendar mode: local')
            for count in (1,2,3):
                page.get_by_role('button',name='Run 3-turn demo').click()
                expect(page.locator('#response')).to_contain_text('"status": "booked"')
                expect(page.locator('#sample')).to_be_enabled()
                rows=page.request.get(url+'/demo/bookings').json()
                assert len(rows)==count and len({r['start'] for r in rows})==count
            page.reload(wait_until='networkidle')
            expect(page.locator('#mode')).to_contain_text('Calendar mode: local')
            page.locator('#text').fill('cancel my appointment')
            page.get_by_role('button',name='Send transcript').click()
            expect(page.locator('#response')).to_contain_text('"status": "awaiting_cancel_confirmation"')
            assert len(page.request.get(url+'/demo/bookings').json())==3
            page.locator('#text').fill('yes')
            page.get_by_role('button',name='Send transcript').click()
            expect(page.locator('#response')).to_contain_text('"status": "cancelled"')
            assert len(page.request.get(url+'/demo/bookings').json())==2
            assert not errors,errors
            browser.close()
        print('PASS: actual Chromium, 3 repeat bookings, distinct slots, page reload, explicit cancellation; no remote writes.')
    finally:
        proc.terminate()
        try: proc.wait(timeout=10)
        except subprocess.TimeoutExpired: proc.kill(); proc.wait()

if __name__=='__main__':
    main()
