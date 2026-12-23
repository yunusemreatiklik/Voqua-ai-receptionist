# Voice interview demo — 22 December 2026

## Windows setup and 3-turn walkthrough

1. Extract the complete private ZIP into a folder (do not run inside the archive).
2. Check Python 3.12 with `py -3.12 --version`. Chrome or Edge is recommended.
3. Double-click `START_INTERVIEW_VOICE.cmd`. Leave its console open until the
   browser launches. First startup requires internet for package installation
   and public model weights (~136 MiB for Kokoro plus Whisper base.en weights).
   The original CLINC model is included; the raw training/audio corpus is not.
4. Allow the browser microphone permission. Click Record, say
   "I need a consultation", click Stop, check the transcript, then Send transcript.
5. Listen to the reply (use the audio player's Play button if autoplay is blocked).
6. Repeat with "My name is Alex, tomorrow at 10 am", and inspect the proposed slot.
7. Repeat with "Yes, please" only if the proposed appointment is correct.
   Inspect the booking ledger. If a transcription is wrong, correct the text
   before sending. Nothing is booked merely by recording or transcribing.
8. If the microphone is unavailable, use Upload audio and select the bundled
   samples in examples/voice_demo in order, or use the text controls.
9. Close the console to stop the local demo. Keep START_INTERVIEW_AI.cmd as an
   independent fallback; START_INTERVIEW.cmd also works without optional models.

## Architecture

Microphone or short audio file -> bounded PyAV decoder -> faster-whisper
base.en, English, CPU int8 -> editable transcript -> explicit send ->
FastAPI inbound-call webhook -> deterministic booking policy + read-only CLINC
intent advisor (151 classes) -> SQLite local calendar -> assistant response ->
Kokoro v1.0 int8 ONNX, CPU -> 24 kHz WAV -> browser audio player.

Voice endpoints do not write bookings. The same booking policy validates dates,
confirmation, conflicts and event replay for both voice and text. CLINC is a
traditional classifier, not a generative LLM. This is push-to-talk, not continuous
streaming, voice interruption or production phone integration.

## Executed verification

- 1,593 automated regression tests passed in the Linux Python 3.12 environment.
- Original CLINC artifact loaded with scikit-learn 1.10.0; 151 intent classes.
- Real Whisper and Kokoro models warmed successfully.
- Real HTTP requests exercised WebM plus WAV inputs, collecting ->
  awaiting_confirmation -> booked, with WAV replies and exactly one local booking.
- Chromium headless browser exercised a simulated microphone through the real
  MediaRecorder API, WAV file uploads, transcript review and sending, audio
  metadata/playability, and exactly one local booking.
- Actual Windows installation, physical microphone and real-time acoustic
  quality in the candidate's room have not been tested here.
- This voice demo never contacts Cal.com; earlier real-calendar testing applies
  to the separate text/webhook version, not this iteration.
- Public Kokoro assets are downloaded from the upstream release and SHA-256
  verified. Whisper downloads through faster-whisper's normal model cache.
  No paid voice API or private credential needs to be supplied.

Re-run real HTTP smoke:
```
python scripts/smoke_voice_http.py
```
The optional browser smoke also requires Playwright and a compatible Chromium
binary; set CHROMIUM_PATH to its executable. It uses a synthetic audio fixture,
not a human microphone. Both tests require installed models (run the voice
launcher once to download missing weights).


## GPU and hands-free update

On the candidate's GTX 1650 (4 GB), the actual standalone base.en INT8 GPU
inference successfully recognized a 2-second synthetic sample in 2.565 s
(including first inference, excluding model load) after installing NVIDIA
cuBLAS 12.9.1.4 and cuDNN 9.10.2.21. This is not a controlled comparison with
the previous 36.312 s recording of different length and content.

Extract the update ZIP into the existing AI_REC project, replacing the listed
source files but retaining .venv-voice and models. Double-click
START_INTERVIEW_FAST_VOICE.cmd. It searches NVIDIA wheel DLL directories
inside the current virtual environment, selects GPU if detected, and
requires a successful real speech startup probe before reporting CUDA.
CPU fallback remains available. The health line displays the selected STT
device. No extra install is needed if the previous user GPU test succeeded.

To try hands-free mode, click Start new hands-free call. The receptionist
speaks a greeting, then listens. Browser sound-level endpointing stops the
recording after about 850 ms of silence or the 19-second bound. A recognized
utterance is sent automatically, except confirmation. At the booking
proposal say "Yes, confirm"; the explicit recognized phrase is required
for automatic local booking, otherwise the user reviews and sends manually.
The microphone is not used during reply playback. The assistant stops
after booking, and the local ledger shows the result. No actual phone or
Cal.com calls. This is half-duplex, turn-based speech, not streaming ASR or
barge-in. Real-world microphone acoustics and the integrated Windows GPU
startup must still be tested on the candidate's PC.
