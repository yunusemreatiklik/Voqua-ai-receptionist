# Voqua — AI Receptionist

Yunus Emre Atiklik | Independent engineering exercise, not production telephony.

A Python/FastAPI voice assistant that collects appointment details, reads back
a proposed slot, and books only after explicit confirmation. Runs locally with
SQLite or against a dedicated real Cal.com test calendar.

## Architecture

Microphone → silence detection → Faster-Whisper base.en (CPU INT8 or CUDA)
→ transcript → deterministic state machine + optional CLINC intent advisor
→ SQLite / Cal.com booking API → local system voice or Kokoro ONNX.

Hands-free mode uses turn-based audio with a 600 ms silence threshold; it is
not full-duplex streaming, and no actual phone calls are involved.

## Run on Windows

Python 3.12 required. Extract or clone the source. Run
`START_INTERVIEW_VOICE.cmd` to install dependencies and download public
Whisper/Kokoro assets. The first launch uses the local simulated calendar.
Grant microphone permission, choose the fast local voice, and start a
hands-free call. Try "I need a consultation", "My name is Alex, tomorrow at
10 AM", then "Yes" only if the exact readback is correct.

Subsequent runs: `START_INTERVIEW_FAST_VOICE.cmd`.
GPU acceleration is optional. Compatible NVIDIA CUDA 12 cuBLAS and cuDNN 9
runtime libraries are needed. CPU fallback is available.
The original privately trained CLINC artifact is not publicly distributed;
without it the deterministic booking rules work normally. To use a trusted
separately supplied model, see `scripts/interview_demo.py --help`.

## Real test calendar (optional)

Only for a dedicated Cal.com test event that you control. Run
`START_INTERVIEW_CALCOM_VOICE.cmd`, enter its numeric event type ID and your
controlled test email. No customer appointments. Check the readback before
confirming. The local launcher remains independent. External bookings
use a separate persistent audit ledger and require explicit confirmation;
ambiguous provider outcomes require manual verification before retrying.

## Verification

Candidate-operated Windows demonstration on GTX 1650 4 GB: both local
and actual Cal.com voice booking succeeded. Cal.com rejected two unsuitable
requests without false success and accepted the next explicitly confirmed
request. Independent confirmation emails were received. Final observed
external turn: ASR 0.441 s, API 2.29 s, voice start 0.39 s, total 3.35 s
from recording completion to first audio. Local observed total 1.07 s.

These are observed examples, not a controlled benchmark. An earlier
regression run had 1,593 passing tests; incremental final behavior was
tested separately. See [final evidence](docs/FINAL_VOICE_VALIDATION.md).

```bash
python -m pip install -r requirements-dev.txt
python -m pytest -q
node scripts/test_handsfree_logic.js
node scripts/test_fast_voice_logic.js
```

## Limitations

English-focused rules and a fixed service catalog. ASR can mishear names;
readback matters. No telephony, production authentication, payment,
multi-tenant security or full-duplex streaming. Public source includes
synthetic audio examples, not the private model, training corpus,
API credentials or actual booking records.
