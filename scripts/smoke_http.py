"""Start an isolated local server and check the public HTTP flow; no external writes."""
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx

def main():
    root = Path(__file__).resolve().parents[1]
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ, CALENDAR_MODE="local", VOQUA_OLLAMA="0", VOQUA_CLINC_MODEL="",
                   BOOKING_DB=str(Path(tmp) / "smoke.sqlite3"), BOOKING_TIMEZONE="Europe/Istanbul")
        proc = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "app.server:app", "--host", "127.0.0.1",
             "--port", "18173", "--no-access-log"],
            cwd=root, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        try:
            with httpx.Client(base_url="http://127.0.0.1:18173", timeout=5, trust_env=False) as client:
                for _ in range(50):
                    if proc.poll() is not None:
                        raise RuntimeError("Local server exited; check port 18173")
                    try:
                        client.get("/health").raise_for_status()
                        break
                    except httpx.HTTPError:
                        time.sleep(.1)
                else:
                    raise RuntimeError("Local server did not start")
                print("Synthetic local calendar only.")
                health = client.get("/health").json()
                assert health["calendar_mode"] == "local"
                print("GET /health:", health)
                def request(turn, transcript):
                    response = client.post("/webhooks/inbound-call", json={
                        "call_id": "smoke-01", "event_id": f"turn-{turn}",
                        "caller_number": "+12025550101", "transcript": transcript,
                    })
                    response.raise_for_status()
                    return response.json()
                def ledger():
                    return client.get("/demo/bookings").json()
                assert ledger() == []
                for turn, transcript, expected in [
                    (1, "I need a consultation", "collecting"),
                    (2, "My name is Alex, tomorrow at 10 am", "awaiting_confirmation"),
                    (3, "yes", "booked"),
                ]:
                    response = request(turn, transcript)
                    assert response["status"] == expected, response
                    print(f'Turn {turn}: {transcript!r} -> {response["status"]}; {response["message"]}')
                    assert len(ledger()) == (1 if turn == 3 else 0)
                assert request(3, "yes") == response and len(ledger()) == 1
                print("Replay: identical response; 1 booking in ledger.")
                assert client.get("/demo/calendar.ics").text.startswith("BEGIN:VCALENDAR")
                print("Calendar export: PASS.")
                for path in ("/", "/docs", "/demo/scenarios"):
                    assert client.get(path).status_code == 200
                    print(f"GET {path}: 200")
                print("PASS. No external calendar requests.")
        finally:
            proc.terminate()
            proc.wait(timeout=10)

if __name__ == "__main__":
    main()
