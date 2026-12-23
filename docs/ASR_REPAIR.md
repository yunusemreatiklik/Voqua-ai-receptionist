# Speech decoder compatibility repair — 22 December 2026

## Confirmed root cause
Faster-Whisper 1.2.1 calls PyAV's file decoder with the `metadata_errors`
argument. PyAV 19 removed that argument. The same TypeError from the uploaded
historical pilot report was reproduced with PyAV 19.0.0. The upstream report
is https://github.com/SYSTRAN/faster-whisper/issues/1589.

The isolated `.venv-asr` environment pins Faster-Whisper 1.2.1 and PyAV 18.1.1.
It does not modify the working CLINC/booking environment.

## Fresh evidence
- PyAV 19.0.0: original TypeError reproduced on a real WAV.
- PyAV 18.1.1: actual Faster-Whisper decode of 24 kHz stereo WAV into
  finite 16 kHz mono float32 samples passed.
- Actual Whisper base.en model, CPU int8: the bundled synthesized English
  audio sample (generated with FFmpeg/libflite) was transcribed as
  "I would like to book an appointment."
- The repaired evaluation script independently processed the same sample
  through its actual model and WER pipeline: 1/1 file, zero errors,
  seven reference words, WER 0.0, about 0.64 seconds inference for 2.19
  seconds of audio in the validation environment.
- This is one synthetic speech sample, **not** AppTek corpus accuracy.
  The original audio recordings are not included; their 14-file pilot
  must be rerun on the user's computer. The speech tool does not perform
  calendar writes or provide a phone/microphone interface.
- Windows setup has not yet been run on the user's computer.

## Windows steps
1. Extract the whole private package. Double-click `REPAIR_ASR.cmd`.
2. The isolated setup installs pinned dependencies, tests actual decoding,
   and transcribes the bundled sample if the original Whisper model is cached.
3. If model weights are not cached, use `REPAIR_ASR.cmd -AllowDownload`
   from a command prompt to explicitly authorize the public model download.
4. To rerun the 14-file pilot, enter the old project folder containing
   `data/public/apptek/test` and `data/research_eval/matches.json` when
   prompted. Do not re-download the old audio; it is read in place.
   Leave the prompt blank if you only want the short sample.
5. Results are written separately to `data/asr_repair/`. New cache keys
   include actual decoder/inference dependency versions. Incomplete runs
   return a nonzero exit code and do not claim success.

Optional manual commands:

```powershell
.\.venv-asr\Scripts\python.exe -m research.asr_demo --wav "C:\path\sample.wav"
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\repair-asr.ps1 -OldProject "D:\Downloads\voqua-booking-v3"
```

The sample WAV and aggregate historical reports are included, but raw AppTek
audio/transcripts and public Whisper model weights are not bundled. All
recognition runs locally; public model download does not upload recordings.
