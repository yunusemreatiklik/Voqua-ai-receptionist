# Conversation research and evaluation (V3)

## Separate evidence levels

1. **Generated corpus:** 100,000 original synthetic multi-turn records, no real customer transcripts, fixed UTC clock and Istanbul timezone. The gzip file is included for repeatability. Corpus construction and evaluation are not model training. Template combinations are correlated, not independent observations.
2. **Executable regressions:** original unit/integration checks plus expanded question routing, pending-write interruption safety, date/time variants and calendar lifecycle. The V1 "maybe" test was intentionally tightened: it now withdraws the proposed booking and a subsequent stale yes does not create it.
3. **HTTP replay:** a deterministic, spaced 1,000-record sample checks each expected response status and final local booking count. This is not an accuracy score for real conversations. See `CORPUS_REPLAY.json`.
4. **Public research corpus:** optional download on a connected machine. No external dataset was downloaded or trained on in this build (network unavailable). An aggregate text-routing audit counts outputs, not independently adjudicated accuracy. Audio is not consumed by the API.

## Public sources and intended use

| Source | Purpose | Upstream reference |
|---|---|---|
| Taskmaster 1/2/3 | Task-oriented spoken/written conversation, questions and turns | https://github.com/google-research-datasets/Taskmaster — CC BY 4.0, original authors and attribution in repository |
| Schema-Guided Dialogue | Service schemas, goal tracking, clarification and slot correction | https://github.com/google-research-datasets/dstc8-schema-guided-dialogue — consult upstream license |
| PRESTO | Over 550k contextual examples, multilingual, disfluencies, code-switching, revisions | https://github.com/google-research-datasets/presto — CC BY 4.0 |
| CLINC OOS | In-scope/out-of-scope intent examples | https://github.com/clinc/oos-eval — consult upstream license |
| AppTek Call-Center Dialogues | Realistic role-played service calls across English accent groups, ASR evaluation only | https://huggingface.co/datasets/apptek-com/apptek_callcenter_dialogues — CC BY-SA 4.0, dataset card restricts intended use to evaluation/analysis, not training |

AppTek's full repository was listed at about 55.2 GB, long-form test directory about 34.8 GB. Downloader selects a bounded subset, round-robin across accent directories; it does not duplicate other configurations. The source may change, rate limit or refuse access. Total payload budget is at most 20 decimal GB with a small manifest reserve, plus a minimum 2 GB free disk guard. Partial files are removed on known download failures; existing files are skipped and hashed. No cloud compute, paid plan, or API key is required by the code. Network transport, upstream archive layout and actual size have not been live-tested here. The downloader mechanics were tested with synthetic in-memory HTTP fixtures.

## Windows workflow

From project root after setup:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\research-20gb.ps1 -MaxGB 20
```

Optional text-only mode: add `-TextOnly`. `data/public/manifest.jsonl` records actual source URLs, status, bytes and checksums. `data/public/routing_audit.json` gives aggregate counts. Read the original licenses and dataset cards before use, and do not publish raw downloads, real customer records, or audio in the candidate repository. All public downloads stay in the ignored `data/` directory. The synthetic archive is only ~2.8 MB compressed; it is intentionally included.

```powershell
# Generate additional combinations, bounded by uncompressed byte budget
.\.venv\Scripts\python.exe -m research.build_corpus --rows 1000000 --max-gb 20
# Replay all included generated records (can be expensive; optional)
.\.venv\Scripts\python.exe -m research.evaluate_synthetic --limit 100000 --stride 1
```

The production-like system is still an English transcript exercise with one active appointment per call. Separate booking authentication, multi-person bookings, real human transfer, business-specific policies, real audio, ASR/TTS, and provider-side reconciliation are deliberately not fabricated. Unconfigured questions receive a safe clarification or referral. Local optional Qwen suggests clarifying questions only, and external write operations require rule-validated details and explicit confirmation. Real provider V3 reschedule/cancel and actual Ollama performance still require target-machine tests.
