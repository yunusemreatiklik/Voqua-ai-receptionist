# Original CLINC model — private interview package

## What is connected
The candidate-supplied `models/clinc_intent.joblib` is loaded locally with
scikit-learn 1.10.0. It is a TF-IDF word/character feature pipeline and LinearSVC
classifier, not a generative LLM, with 151 intent labels (including oos).
The bundled launcher checks the exact supplied file hash and dependency version,
then verifies real HTTP inference before opening the application. Hash matching
ensures artifact integrity, not the safety of untrusted pickles. Use this
candidate-owned artifact only; never distribute it or accept uploads to load.

The model may suggest clarification; the deterministic dialogue state machine
and explicit confirmation determine calendar writes. **Inspect AI intent** in
the local dashboard is a separate read-only diagnostic. SVC decision scores and
top-two margins are not calibrated probabilities.

## Supplied historical report (not rerun on the original dataset)
| Metric | Before thresholding | After thresholding |
|---|---:|---:|
| Test accuracy | 79.58% | 86.38% |
| Out-of-scope recall | 21.1% | 64.3% |
| Macro F1 | 85.28% | 89.28% |

Training: 15,095 examples after overlap removal; validation: 3,100 examples;
test: 5,500 examples. These are historical general-intent dataset results,
not end-to-end booking accuracy. The dataset itself was not supplied.
See [intent](model_evidence/intent_summary.json) and
[threshold report](model_evidence/confidence_report.json).

## Fresh validation (22 December 2026)
The supplied model loaded successfully with the original scikit-learn version.
Real HTTP inference returned schedule_meeting, calendar_update, oos and yes
for the fixed smoke phrases. In the actual booking workflow the
calendar_update label suggested clarification; a subsequent bare yes could
not modify the existing booking. The preview endpoint itself never writes.
See `scripts/smoke_model_http.py` and `tests/test_bundled_model.py`.

## Audio data is not runtime input
The uploaded audio matching report records 966 matching files, 14 accents,
168.22 matched hours. The supplied matches.json contains reference transcripts
and metadata, not the audio recordings or the CLINC training dataset. Raw
transcripts and filenames are not distributed in this package. The historical ASR pilot
report says 0 successful files, 14 errors and no WER; that pilot remains
unverified on original recordings. The decoder compatibility was subsequently
repaired and real Whisper transcription passed on one synthetic sample;
see [ASR repair](ASR_REPAIR.md). Only aggregate summaries are
included. No live microphone, TTS or phone capability is claimed, and the original raw files
remain unmodified.
