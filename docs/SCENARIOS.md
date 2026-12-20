# Scenario design and research notes

V2 tests use original synthetic paraphrases and fixtures. They were not sampled from the following public datasets, and no external corpus was downloaded or used to train a model. The research informed the choice of task-oriented dialogue acts, slot state, linguistic variation, spoken-style input and correction.

| Reference | Why relevant |
|---|---|
| [Schema-Guided Dialogue (Google Research)](https://github.com/google-research-datasets/dstc8-schema-guided-dialogue) | Over 20,000 annotated multi-domain conversations; service schemas, transactional calls and state tracking. |
| [MultiWOZ 2.2](https://github.com/budzianowski/multiwoz/tree/master/data/MultiWOZ_2.2) | Multi-turn goal-oriented dialogue and slot correction. |
| [Taskmaster](https://github.com/google-research-datasets/Taskmaster) | Spoken and written task-oriented conversations; useful future source for realistic wording. |
| [PRESTO](https://github.com/google-research-datasets/presto) | Realistic task-oriented language parsing and multilingual variation; optional future evaluation. |

## Regression coverage

The original V1 happy-path suite was retained; V3 tightens one uncertain-confirmation assertion. V2 adds combinatorial paraphrases and focused scenarios, not hundreds of independent real conversations. See `tests/test_conversation_v2.py` for executable fixtures and expected outcomes.

- Booking: synonyms, typo normalization, filler, dates, weekdays, month names, explicit offsets, spoken hour words, separate time/date and name turns.
- Rescheduling: change time, change date, move, postpone, different slot, typo and colloquial variants; proposed time and existing time read back; no mutation before confirmation.
- Cancellation: multiple phrasings, refusal and confirmation, repeated webhook replay.
- Availability: date and morning/afternoon/evening filtering, numbered choices, external read-only lookup, local overlap handling.
- Clarification: unknown service, ambiguous dates, two times, vague hours, invalid and past timestamps, no invented pricing/insurance/address.
- Safety: wrong caller, mismatched operation confirmation, negation, ambiguous cancel/move, prompt-like text, human escalation, no implicit writes.
- Provider integrity: HTTP mocked success, conflict, timeout, malformed response, pending booking, no blind replay, old ledger retained on failed move/cancel.
- Optional local model: enum-only responses, malformed output, unsupported output and no authority over mutations.

## Future external evaluation (not executed)

For a stronger language benchmark, select a licensed, held-out subset of relevant appointment/service dialogues from the cited corpora. Map original annotations to this exercise's intent/slot schema, remove personal identifiers, split by dialogue (not utterance), and manually adjudicate unsupported/mixed requests. Report intent accuracy, slot exact match, task completion, unsafe operation count and clarification rate separately; report model latency on the target laptop. Do not treat synthetic tests as independent natural-dialogue accuracy. The V3 optional research downloader supports a 20 GB budget; external corpora have not been downloaded or used to train the service.

## V3 additions

25 question categories, 231 curated question forms, additional move/cancel/availability/status paraphrases, spoken clock normalization, relative rescheduling, ambiguity checks, and an interactive scenario library. Uncertain or unrelated interruptions revoke a pending confirmation rather than accepting a stale yes. See `tests/test_coverage_v3.py` and `docs/RESEARCH_DATA.md`.
