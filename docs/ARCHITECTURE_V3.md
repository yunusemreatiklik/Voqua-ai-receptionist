# AI receptionist — inbound-call booking exercise (V3)

Yunus Emre Atiklik · Independent candidate exercise for Voqua · Synthetic calls only

A small, local-first FastAPI service for the original 2–3 turn booking challenge. V3 keeps the V1 happy path and V2 lifecycle operations, adds 25 question/clarification categories, spoken-clock expressions, relative rescheduling, a browser scenario library, and a large synthetic dialogue corpus. No Voqua systems, real telephone calls, paid AI APIs, GPU or dataset download are needed. Optional Ollama hints run locally and have no authority to change the calendar.

## Run locally (Windows)

Python 3.11+ and PowerShell. Extract into the new `voqua-booking-v3` folder, not over the V1 or V2 folder. Stop the old server with Ctrl+C before starting V3 on port 8000.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\setup.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\start-v3.ps1
```

Open http://127.0.0.1:8000 and use **Run 3-turn demo** or send transcripts individually. OpenAPI: http://127.0.0.1:8000/docs. V3 defaults to a fresh local database. V1/V2 folders, their databases and existing remote appointments are not changed by installation.

For Linux/macOS: `python3 -m venv .venv`, `.venv/bin/python -m pip install -r requirements-dev.txt`, `.venv/bin/python -m pytest -q`, `.venv/bin/python -m uvicorn app.server:app --host 127.0.0.1 --port 8000 --no-access-log`.

### Example conversation

1. `I need a consultation`
2. `My name is Alex, tomorrow at 10 am`
3. `yes` — booking created only after confirmation.
4. `I just wanna change the time` — original appointment retained.
5. `Something in the afternoon` — query real provider slots or simulated local slots.
6. `option 1` — proposed new time read back; no mutation yet.
7. `yes` — reschedule confirmed only after matching calendar response.
8. `cancel my appointment` — request separate confirmation.
9. `no` — keeps the appointment. To test cancellation, request it again and confirm.

Use a future available slot for external mode. Ambiguous date/time choices are not guessed. The simple vocabulary, business time zone, and 30-minute service types are intentionally bounded.

### Optional local AI

If Ollama is already running on `127.0.0.1:11434` and the `qwen2.5:3b` model is installed, stop the service and launch:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\start-v3.ps1 -Ollama
```

The optional model classifies otherwise unrecognized messages into a small enum and suggests a clarification. It cannot supply a booking ID, confirm an operation, invoke a tool, change slots, or override rules. Network timeouts or malformed outputs return a safe clarification. The default rules mode is fully independent of the model. Real-model accuracy and latency have not been benchmarked on this package; the model adapter has HTTP-mocked safety tests.

## HTTP interface

`POST /webhooks/inbound-call` with a new event ID per caller turn:

```json
{"call_id":"sample-call-01","event_id":"turn-01","caller_number":"+12025550101","transcript":"I need a consultation"}
```

Reuse the same call ID and synthetic caller number for the whole call. Replay the exact event ID and payload for network retries; changing its payload returns 409. Caller binding is a demo consistency check, not real authentication. V3 manages the existing appointment within that call; lookup across calls by name or phone is deliberately not supported.

| Endpoint | Purpose |
|---|---|
| GET / | Browser simulator |
| POST /webhooks/inbound-call | Transcript and receptionist reply |
| GET /health | Mode, version, language mode and time zone |
| GET /demo/scenarios | Example utterances; browser selects text without sending it |
| GET /demo/bookings | Current local ledger, no names/phone/email |
| GET /demo/calendar.ics | Local-only calendar export |
| GET /docs | API reference |

## Calendar modes and integrity

- Local SQLite simulation: transactional overlap checks, atomic move/cancel, persistence, 09:00–17:00 illustrative slot suggestions. Direct local slot requests are accepted within the 90-day window even outside suggestion hours. Local availability is not actual business availability.
- Cal.com: the original `POST /v2/bookings` adapter targets `2024-08-13` (V1 live-tested by the candidate). New reschedule/cancel endpoints use `2026-02-25`; slots use `2024-09-04`. These are the versions used in the V2 adapter, carried forward without changes. No bypass flags or batch cancellation. Optional private API key via environment only; new endpoint permissions depend on account/provider behavior.
- Mutations are separate from text interpretation. Every create/move/cancel requires an explicit matching confirmation. The previous booking is kept until a successful move/cancel response is verified. A known rejection leaves the existing local record unchanged. A timeout, unknown result or unexpected response triggers `needs_review`; the service never blindly retries a write. The local ledger in that state is only the last known state: manually reconcile before trusting it. No claim of provider-side exactly-once semantics.
- Availability lookups are read-only and not reservations. A slot can be taken between offer and confirmation. Provider is authoritative in external mode.

## Design and trade-offs

```mermaid
flowchart LR
    A[Mock transcript webhook] --> B[Input validation and replay guard]
    B --> C[Intent and slot parser]
    C --> D[Persistent dialogue state]
    C -. unknown wording .-> E[Optional local model clarification]
    D --> F{Explicit matching confirmation?}
    F -->|No| G[Clarify or read-only availability]
    F -->|Yes| H[SQLite or Cal.com]
    H --> I[Verified result or manual review]
```

The state machine retains committed appointments separately from proposed changes. This favors reliability and repeatable testing over open-ended natural-language generation. A local model is optional to avoid making narrow hardware or network capabilities a requirement. The synthetic suite is broad but does not prove coverage of every real utterance, accent, language or speech recognition error. Unsupported pricing, addresses and transfers are stated as unconfigured, not invented. There is no real audio, ASR/TTS, authentication, rate limiting, tenant isolation, cross-call customer identification or automated reconciliation. The application is bound to localhost for the candidate exercise, not production. Model requests, when enabled, are local and should contain synthetic data only.

## Verification and evidence

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

- V1: 37 tests, a local booking and a real Cal.com booking were reported by the candidate on 13 December 2026; the provider dashboard independently displayed the booking for the synthetic attendee. This is historical V1 evidence, not V3 external validation.
- V3: the full regression suite runs offline, including real SQLite transactions and HTTP-mocked provider/Ollama responses. See [test output](TEST_RESULTS.txt), [scenario catalogue and research sources](SCENARIOS.md), and [live acceptance checklist](LIVE_CALENDAR.md). GitHub CI is configured, not yet run remotely. New live move/cancel/availability and real local-model evaluation remain to be performed.

## Layout

```text
app/dialogue.py      Original time validation and prompt policy
app/language.py      Intent routing, normalization, slot collection
app/coverage.py      Expanded questions, transcript variants, relative move requests
app/local_nlu.py     Optional constrained Ollama clarification
app/calendar.py      Cal.com HTTP adapter
app/main.py          FastAPI and transactional orchestration
app/demo.html        Browser simulator
scripts/start-v3.ps1 Explicit local/external/model configuration
scripts/setup.ps1    Dependencies and regression tests
scripts/run.ps1      Launch server
scripts/publish.ps1  Optional private GitHub publishing after review
research/            Corpus generator, public research downloader, aggregate audit and replay
 tests/              V1/V2 regressions plus V3 extended checks
 docs/               Evidence, sources, and operator guides
```

No credentials, database, private attendee address or live booking identifier included in the distribution. `.env.example` is a template only; environment variables are read by the service, not automatically loaded from a `.env` file.

## Large research corpus (optional, not required to run the service)

`research/sample/synthetic-100k.jsonl.gz` contains 100,000 generated dialogue records with a fixed evaluation clock, expected turn statuses, and expected final booking counts. These are original template combinations, not 100,000 independently collected conversations. The API uses the expanded deterministic rules; it does not load the whole corpus into RAM. See [corpus documentation](RESEARCH_DATA.md).

```powershell
# Replay 1,000 spaced samples through the actual local HTTP endpoint
.\.venv\Scripts\python.exe -m research.evaluate_synthetic --limit 1000 --stride 97
# Lightweight language audit over all 100,000 records
.\.venv\Scripts\python.exe -m research.audit_synthetic
# Optional, explicit public corpus download (up to 20 decimal GB, including evaluation audio)
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\research-20gb.ps1
# Or download text sources only
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\research-20gb.ps1 -TextOnly
```

The data tool stores downloads under ignored `data/public/`, preserves attribution/links and writes per-file outcomes and checksums. It does not train a model or upload any data. It requires internet access and enough disk; availability, licensing and actual downloaded sizes must be verified. AppTek audio is evaluation-only, not used by this transcript simulator. No external dataset has been downloaded in the build environment (DNS/network unavailable). For a candidate review, keep the repository small; do not publish the downloaded corpora.
