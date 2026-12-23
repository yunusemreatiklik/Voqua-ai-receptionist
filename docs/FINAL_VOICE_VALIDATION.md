# Final live interview validation — 22 December 2026

Candidate-operated Windows test: Intel i7-9750H, 8 GB RAM, NVIDIA GTX 1650
4 GB, CUDA driver reported 12.9. Whisper base.en INT8 on GPU,
CLINC advisory classifier (151 classes), FastAPI, Windows local TTS,
600 ms browser silence endpoint; Cal.com dedicated test event.

**Local voice:** booking confirmed in SQLite; one observed response start
1.07 seconds after recording ended.

**External voice:** the user spoke service/name, requested 19:00 then 23:00,
confirmed each proposal; the external calendar rejected both. The system
reported both failures without a false success. The next 13:00 request
was confirmed after the spoken "yes"; API returned booked/provider calcom
and a provider UID, ledger recorded one 30-minute appointment, and separate
Cal.com confirmation emails arrived. No attendee details or UID are published.
The exact rejection reasons were not measured.

Observed final successful external turn:
- ASR: 0.441 s
- Booking API: 2.29 s
- Local speech start: 0.39 s
- End of recording to first audio: 3.35 s

Individual measurements, not a statistically controlled benchmark; the earlier
36.312 s CPU recognition of a different recording is not directly comparable.
Prior full regression 1,593 passing (earlier voice iteration, not final revision).
Final incremental JS mocked conversation tests and HTTP adapter simulation
passed; actual candidate PC demonstrated the external audio flow independently
of those tests. Speech recognition still misheard the caller name. Confirm only
after reading the name and exact slot. This is half-duplex, not full-duplex or
telephone integration. Real customer use would require authentication, security
review, operational monitoring and more evaluation.

The user modified the installed HTML after the last update to accept bare yes
in Cal.com mode. This source reconstructs that same acceptance behavior, keeps
the 600 ms silence timeout, and updates on-screen instructions.
