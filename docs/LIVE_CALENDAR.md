# Live external calendar acceptance

V1 successfully created a live test appointment according to candidate API output and the provider dashboard, 13 December 2026. The report intentionally excludes identifiers, personal email, meeting link and event type ID. V3 retains the same booking adapter. The new reschedule, cancel and slots endpoints have HTTP-mocked tests only; they need a controlled live check.

Use only a dedicated 30-minute public test event you control. No actual customer appointments. Choose a genuinely available date/time from the test calendar. No payment or manual approval. Do not publish the API key, database, attendee email or booking UID. If an API key becomes necessary, keep it only in your local environment; do not send it in chat or commit it. Provider permissions may differ by account.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\start-v3.ps1 -External
```

Enter the test event ID and controlled test email. The script uses a new V3 database. To optionally provide a private key, set `$env:CALCOM_API_KEY` locally before launching; do not enable a paid plan just for this test. The automatic demo is disabled in external mode. For each step, record redacted API output and independently inspect the provider dashboard:

1. Create one synthetic booking by three turns and verify its time and status.
2. In the same call, ask `Can we change the time?`, then `available times tomorrow afternoon`. If the API cannot list slots, consult the public test booking page and send an explicit available timestamp instead. Verify no change before `yes`.
3. Confirm the new slot. Verify the new time and provider UID; ensure the old slot is not a second active booking.
4. Request `cancel my appointment`. Verify it still exists before confirmation. Send `no` to test abandonment, then request again and explicitly confirm only if ready to remove the test appointment.
5. Verify the cancellation in the provider dashboard. If `pending` or `needs_review` occurs, stop; manually reconcile in Cal.com before any new attempt. Never retry blindly. The local ledger may be stale after external changes.
6. Clean up any remaining synthetic appointments through the dashboard after collecting redacted evidence. Existing V1 appointments are not automatically migrated or modified by this script.

| Capability | Live status |
|---|---|
| V1 booking | Candidate verified, 13 Dec 2026 |
| V3 booking | Pending fresh local operator run |
| V3 available slots | HTTP mock only |
| V3 rescheduling | HTTP mock only |
| V3 cancellation | HTTP mock only |
| V3 Ollama on target laptop | HTTP mock only |

References: [Create booking](https://cal.com/docs/api-reference/v2/bookings/create-a-booking), [Reschedule](https://cal.com/docs/api-reference/v2/bookings/reschedule-a-booking), [Cancel](https://cal.com/docs/api-reference/v2/bookings/cancel-a-booking), [Slots](https://cal.com/docs/api-reference/v2/slots/get-available-time-slots-for-an-event-type).
