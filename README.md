# AI Receptionist — Booking Webhook

Yunus Emre Atiklik · Independent candidate exercise for Voqua

A FastAPI demo that receives mock call transcripts, collects the caller's name, service and preferred appointment time, then creates a booking after explicit confirmation. No real phone calls, paid AI service or large dataset are required.

## Quick start

Python 3.11+.

```bash
python -m venv .venv
# Linux/macOS: source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
python -m pytest -q
python -m uvicorn app.server:app --host 127.0.0.1 --port 8000
```

Open [the browser demo](http://127.0.0.1:8000) and click **Run 3-turn demo**; [interactive API documentation](http://127.0.0.1:8000/docs) is also available. The default calendar is a local SQLite simulation.

## The three-turn flow

Send each transcript to `POST /webhooks/inbound-call` with the same call ID and mock phone number, but a unique event ID:

| Caller transcript | Expected status |
|---|---|
| I need a consultation | collecting |
| My name is Alex, tomorrow at 10 am | awaiting_confirmation |
| yes | booked |

Example first request:

```json
{"call_id":"demo-01","event_id":"turn-1","caller_number":"+12025550101","transcript":"I need a consultation"}
```

The assistant reads the appointment back before performing a write. A repeated event with the same payload returns the original response and does not create another booking. Use `GET /demo/bookings` to inspect the ledger.

## Connect a real test calendar

Create a dedicated, publicly bookable 30-minute Cal.com test event and use an email address you control. Set these environment variables before starting the server:

| Variable | Example or purpose |
|---|---|
| CALENDAR_MODE | calcom |
| CALCOM_EVENT_TYPE_ID | Your dedicated numeric test event ID |
| CALCOM_TEST_EMAIL | Your controlled test email |
| CALCOM_API_KEY | Optional private credential, only in your environment |
| BOOKING_TIMEZONE | Europe/Istanbul (default) |
| BOOKING_DB | A fresh local SQLite database path |

On Windows the helper `scripts/start-v3.ps1 -External` prompts for the event ID and test email. Choose an actually available future slot. The original V1 create-booking adapter was live-tested on 13 December 2026, according to the earlier candidate test record. V3 has the same create adapter with automated HTTP-mocked provider tests; a live V3 booking was successfully verified on December 20, 2026. See [live verification checklist](docs/LIVE_CALENDAR.md).

## Design decisions and trade-offs

- **Deterministic dialogue policy:** rules collect and validate details, and only an explicit, operation-specific confirmation authorizes a mutation. An optional local model can suggest clarifications, but cannot book, move or cancel.
- **State and replay protection:** SQLite stores dialogue state, event replies and the booking ledger. Transactions prevent overlapping local bookings; a reused event ID with changed content returns HTTP 409.
- **Calendar boundary:** local and Cal.com modes share the workflow. For a confirmed external write, verify the returned status, ID and time; ambiguous outcomes enter manual review rather than issuing another write.
- **Scope:** the demo uses mock calls and synthetic data, English-focused rules, 30-minute appointments and a configurable time zone. It does not implement ASR/TTS, production authentication, tenant isolation or automated reconciliation. Local availability is simulated, not the provider's real schedule.

## Verification

- **1,581 passing tests** on 20 December 2026 with Python 3.12 and pinned requirements. One dependency deprecation warning; no failing tests. Covers the three-turn flow, missing details, ambiguous dates, duplicate events, conflicts, mutations and mocked provider errors.
- Local live HTTP smoke check: run `python scripts/smoke_http.py`; see [output](docs/HTTP_SMOKE_2026-12-20.txt).
- [Full regression output](docs/TEST_RESULTS.txt). CI is configured for Windows and Linux; remote runs are separate from local results.
- Optional extended scenario and synthetic corpus work: [architecture](docs/ARCHITECTURE_V3.md) and [research documentation](docs/RESEARCH_DATA.md). The generated corpus is not a measure of real conversation accuracy.

`app/` contains the API, dialogue policy, calendar adapter, and demo interface; `tests/` contains the regression suite. No secrets, actual attendee details, or database are distributed.

## Optional CLINC machine-learning advisor (V3 NLP extension)

The original rules remain authoritative. When a caller's utterance is not understood by the rules, the optional ML adapter uses the previously trained word/character TF-IDF + LinearSVC CLINC pipeline to suggest a clarification. Low top score or small top-two margin abstains; unrelated CLINC labels also fall back to a generic clarification. The adapter cannot supply or confirm booking details or perform calendar writes. Scores are not probabilities.

Start on Windows using the trusted model produced by your earlier local training:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\start-nlp.ps1 -ModelPath "D:\Downloads\voqua-booking-v3\data\research_eval\clinc_intent.joblib"
```

This installs optional NLP dependencies (scikit-learn 1.10.0), verifies actual model inference, and starts in local mode. Add `-External` only for a controlled Cal.com test. For Linux/macOS, install `requirements-nlp.txt`, set `VOQUA_CLINC_MODEL` to your trusted local file, run `python -m research.check_clinc` and launch Uvicorn as before. In the demo, check that the health line reads `rules+clinc-advisory`. The three-turn flow remains unchanged.

The historical CLINC experiment reported 86.38% classification accuracy and 64.3% out-of-scope recall after applying thresholds, versus 79.58% and 21.1% before. These are historical benchmark metrics, not measured booking performance. See [NLP integration details](docs/CLINC_ADVISOR.md). The 20 GB corpus and the trained model artifact are **not** included. The actual existing model must be verified on the machine that trained it. The original training script is available as `research/voqua_eval.py`; with an existing CLINC JSON at `data/public/clinc.json`, run `python -m research.voqua_eval train` to retrain the base classifier. Do not use untrusted joblib/pickle files. No raw transcripts or model files are committed.


## Final live integration verification

- 1,581 automated tests passed.
- Original CLINC model loaded successfully (151 intent classes).
- Three-turn appointment booking verified against the real Cal.com API.
- Booking confirmed independently in the Cal.com dashboard.
- HTTP 409 conflicts handled without false booking confirmations.
- No private credentials or calendar identifiers are published.
