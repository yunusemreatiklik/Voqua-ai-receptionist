# Interview validation — 22 December 2026

Linux Python 3.12, pinned application dependencies and scikit-learn 1.10.0.

- Original baseline: 1,581 automated tests passed.
- First interview hardening: 1,583 automated tests passed.
- Private model-enabled package: **1,590 tests passed in 50.29 seconds**,
  including seven additional tests for the original supplied model and
  read-only intent inspection.
- Original 151-class candidate model loaded; exact artifact checksum verified.
- Separate-process HTTP smoke: PASS, local create/replay/export/reschedule/
  cancellation/unsafe interruption. No external calendar writes.
- Real model HTTP preflight: PASS; mode rules+clinc-advisory, four inference
  probes including oos, local booking, advisory clarification and unchanged
  ledger after bare yes. No mock model used for this preflight.
- Isolated runner: previous separate-start smoke passed; inherited Cal.com/model
  config does not activate external writes in local interview modes.
- JavaScript syntax check: PASS. Actual browser execution remains NOT VERIFIED:
  Chromium was missing and Playwright browser download failed in this environment.
- Windows launcher and external Cal.com operations are not freshly verified.
- Historical 14-file AppTek pilot failed. Subsequent isolated decoder repair and real Whisper synthetic-sample transcription passed; see ASR_REPAIR.md. Original audio tests remain pending.

The private package includes the original trained model and aggregate evaluation
reports. It excludes raw transcripts, audio, the historical compressed synthetic
corpus and credentials. See MODEL_EVIDENCE.md. Do not publish the private model.
No production-readiness, general accuracy or zero-defect guarantee is implied.
