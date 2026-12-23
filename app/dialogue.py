"""Small, deterministic slot-filling policy for a simulated English call."""
import re
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

SERVICES = ('consultation', 'haircut', 'follow-up')
YES = re.compile(r'^(?:yes(?:,? please)?|confirm(?: it)?|book it|correct|go ahead)[.! ]*$', re.I)
NO = re.compile(r'^(?:no|cancel|stop|never mind|do not book)[.! ]*$', re.I)


def parse_time(text: str, now: datetime, zone: ZoneInfo) -> datetime | None:
    """Accept an ISO timestamp or today/tomorrow at an explicit clock time."""
    # Prefer an explicit ISO timestamp when one is present.
    iso = re.search(r'\b\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}(?::\d{2})?(?:Z|[+-]\d{2}:\d{2})?', text)
    try:
        if iso:
            d = datetime.fromisoformat(iso.group().replace('Z', '+00:00'))
        else:
            # Otherwise parse today or tomorrow with a sufficiently explicit clock.
            m = re.search(r'\b(today|tomorrow)\s+(?:at\s+)?(\d{1,2})(?::(\d{2}))?\s*(am|pm)?\b', text, re.I)
            if not m or (not m[3] and not m[4]):
                return None
            h, minute = int(m[2]), int(m[3] or 0)
            # Convert a 12-hour AM/PM value to a 24-hour clock.
            if m[4]:
                if not 1 <= h <= 12: return None
                h = h % 12 + (12 if m[4].lower() == 'pm' else 0)
            # Build the date relative to the configured business timezone.
            day = now.astimezone(zone).date() + timedelta(days=m[1].lower() == 'tomorrow')
            d = datetime.combine(day, datetime.min.time()).replace(hour=h, minute=minute)
        if d.tzinfo is None:
            # Reject nonexistent or ambiguous wall times rather than guessing a DST fold.
            a, b = d.replace(tzinfo=zone, fold=0), d.replace(tzinfo=zone, fold=1)
            if a.utcoffset() != b.utcoffset(): return None
            d = a
        # Store UTC and reject past bookings or times outside the 90-day window.
        d = d.astimezone(timezone.utc)
        if d <= now or d > now + timedelta(days=90): return None
        return d
    except ValueError:
        return None


def collect(state: dict, text: str, now: datetime, zone: ZoneInfo) -> dict:
    # Copy state so extraction does not mutate the original dictionary.
    out = dict(state)
    # Explicit markers are deliberate: avoid inventing names from transcripts.
    match = re.search(r"\b(?:my name is|i am|i'm|name:)\s+([A-Za-z][A-Za-z '\-]{0,59}?)(?=\s+(?:and|for|tomorrow|today|at|on|i want|i need)\b|[,.;!]|$)", text, re.I)
    if match:
        name = match[1].strip()
        if name: out['name'] = name
    # Accept one service; multiple service types need clarification.
    found = [s for s in SERVICES if re.search(r'\b'+re.escape(s)+r'\b', text, re.I)]
    if len(found) == 1: out['service'] = found[0]
    elif len(found) > 1: out.pop('service', None)
    # Store the parsed time or clear a stale time after an invalid date.
    d = parse_time(text, now, zone)
    if d: out['start'] = d.isoformat()
    elif re.search(r'\b(?:today|tomorrow|\d{4}-\d{2}-\d{2})\b', text, re.I): out.pop('start', None)
    return out


def prompt(state: dict, zone: ZoneInfo) -> tuple[str, str]:
    # Ask for missing slots before offering a readback.
    missing = [label for key,label in [('name','your name (say “my name is Alex”)'),('service','the service (consultation, haircut or follow-up)'),('start','a future date and time (e.g. tomorrow at 10 am)')] if not state.get(key)]
    if missing: return 'collecting', 'Please tell me ' + ' and '.join(missing) + '.'
    # All required fields exist: read back the local appointment and request confirmation.
    local = datetime.fromisoformat(state['start']).astimezone(zone).strftime('%Y-%m-%d %H:%M %Z')
    return 'awaiting_confirmation', f"I have {state['name']} for a 30-minute {state['service']} at {local}. Shall I book it? Say yes to confirm or no to cancel."
