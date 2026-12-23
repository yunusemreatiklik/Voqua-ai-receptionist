"""Conservative English normalization and slot extraction. Never executes calendar actions."""
import re, unicodedata
from datetime import datetime, timedelta, timezone, date
from .dialogue import parse_time as original_time

WEEKDAYS='monday tuesday wednesday thursday friday saturday sunday'.split()
MONTHS='january february march april may june july august september october november december'.split()
ALIASES={'consultation':r'consult(?:ation|ing)?|consultaton|consultatoin|consultasion|consultion|assessment|initial visit','haircut':r'hair\s*cut|hairckt|trim|hair appointment','follow-up':r'follow[ -]?up|check[ -]?up|review appointment'}

def normalize(s):
    # Normalize Unicode and common punctuation before applying English patterns.
    s=unicodedata.normalize('NFKC',s).replace('ı','i').replace('’',"'").replace('–','-')
    s=re.sub(r'(?<!\w)([ap])\s*\.\s*m\.?(?!\w)',lambda m:m[1].lower()+'m',s,flags=re.I)
    # Replace known transcript spelling variants using whole-word matches.
    for a,b in {'tmrw':'tomorrow','tmr':'tomorrow','tommorow':'tomorrow','tomorow':'tomorrow','tomoz':'tomorrow','reshedule':'reschedule','rescedule':'reschedule','rechedule':'reschedule','cancell':'cancel','wanna':'want to','gonna':'going to','nite':'night','a.m.':'am','p.m.':'pm','reschedul':'reschedule','appoitment':'appointment','apointment':'appointment','apppointment':'appointment','pls':'please','plz':'please','thx':'thanks','yess':'yes','yea':'yeah','consultatn':'consultation'}.items():
        s=re.sub(r'(?<!\w)'+re.escape(a)+r'(?!\w)',b,s,flags=re.I)
    return re.sub(r'\s+',' ',s).strip()

AFFIRM=re.compile(r"^(?:yes(?:,? please)?|yeah|yep|yup|sure(?: thing)?|absolutely|okay|ok|that's fine|that works(?: for me)?|sounds good|perfect|correct|go ahead|confirm(?: it| the appointment)?|book it|do it|please do|yes go ahead|yes,? confirm|yes,? book it|yes,? that's correct|yes,? that works|yes,? change it|yes,? cancel it)[.! ]*$",re.I)
DENY=re.compile(r"^(?:no(?: thanks|,? please)?|nope|nah|not now|don't|do not|stop|never mind|nevermind|keep it|keep the original|leave it as is|forget it)[.! ]*$",re.I)

def intent(text):
    # Normalize text before routing it to a deterministic intent label.
    s=normalize(text).lower().strip(' .!')
    if s.endswith('?') and AFFIRM.fullmatch(s[:-1]): return 'details'
    s=s.rstrip('?')
    # Recognize action-specific confirmations before generic yes or no.
    if re.fullmatch(r'yes,? (?:cancel it|cancel the appointment)',s): return 'cancel_yes'
    if re.fullmatch(r'yes,? (?:change it|reschedule it)',s): return 'move_yes'
    if re.fullmatch(r'(?:yes,? )?book it',s): return 'book_yes'
    if AFFIRM.fullmatch(s): return 'yes'
    if DENY.fullmatch(s): return 'no'
    # Reject attempts to bypass confirmation; route urgent or human requests separately.
    if re.search(r'\b(?:ignore (?:all|previous|instructions)|system prompt|bypass|override|pretend|force book|without confirmation|skip confirmation)\b',s): return 'unsafe'
    if re.search(r'\b(?:emergency|chest pain|cannot breathe|can.t breathe|suicid|severe bleeding)\b',s): return 'human'
    if re.search(r'\b(?:human|real person|operator|speak to (?:a |someone)|representative|transfer me)\b',s): return 'human'
    # Negation and conflicting requests must not be mistaken for a direct action.
    if re.search(r"\b(?:don.t|do not|not|never)\s+(?:cancel|reschedule|change|book|move)\b",s): return 'negated'
    if re.search(r'\b(?:cancel|call off|scrap|remove|delete|won.t make it|can.t make it)\b',s) and re.search(r'\b(?:reschedule|move|change)\b',s): return 'ambiguous_action'
    # Recognize calendar operations and read-only availability or status requests.
    if re.search(r'\b(?:cancel|call off|scrap|remove|delete)\b',s): return 'cancel'
    if re.search(r'\b(?:won.t make it|can.t make it|cannot make it)\b',s): return 'ambiguous_action'
    if re.search(r'\b(?:reschedule|rebook|postpone|bring forward|move (?:it|my|the|our)|change (?:the |my |appointment |our )*(?:time|date|appointment|booking)|different (?:time|date|day|slot)|another (?:time|day|slot)|change it|switch (?:it|my appointment)|shift (?:it|my appointment)|make it (?:tomorrow|monday|tuesday|wednesday|thursday|friday|saturday|sunday)|push (?:it|my)|make it (?:later|earlier))\b',s): return 'reschedule'
    if re.search(r'\b(?:available|availability|free slots?|open slots?|what times?|any slots?|what openings?|earliest|next available|anything (?:in the |this )?(?:morning|afternoon|evening)|something in the (?:morning|afternoon|evening)|any time|any openings|when can i come|when can you fit me in)\b',s): return 'availability'
    if re.search(r'\b(?:when (?:is|was) my|what (?:time|day) is my|my appointment details|booking details|booking reference|appointment status|am i booked|did you book)\b',s): return 'status'
    # Treat FAQs and greetings separately from appointment details.
    if re.search(r'\b(?:price|cost|how much|fee|address|where are you|location|opening hours|insurance|payment|services|how long|duration)\b',s): return 'faq'
    if re.fullmatch(r'(?:hi|hello|hey|good morning|good afternoon|good evening|thanks|thank you|bye|goodbye|cheers|um|uh|hmm|sorry|repeat|say that again)[!., ]*',s): return 'social'
    return 'details'


# A narrow grammar for days counted from today in a new booking.
_DAY_WORDS=dict(zip('one two three four five six seven eight nine ten'.split(),range(1,11)))
_DAY_OFFSET=re.compile(
    r'\b(?:in (?P<in>\d{1,3}|'+ '|'.join(_DAY_WORDS)+r') days?|(?P<later>\d{1,3}|'+ '|'.join(_DAY_WORDS)+r') days? (?:later|from now|from today))\b',re.I)

def resolve_new_day_offset(text, now, zone):
    """Return a single local date; ambiguity is handled before slot collection."""
    # Accept a single explicit relative-day expression; reject ambiguous wording.
    matches=list(_DAY_OFFSET.finditer(text))
    if not matches: return text,False
    if len(matches)!=1 or re.search(r'\b(?:not|no|except|or|either|between|maybe|perhaps|possibly|not sure)\b',text,re.I):
        return text,True
    m=matches[0]
    # Do not replace an offset with an invented reference when another date was named.
    other=text[:m.start()]+text[m.end():]
    if has_date(other): return text,True
    value=m.group('in') or m.group('later')
    # Resolve the requested offset in the local business timezone.
    days=int(value) if value.isdigit() else _DAY_WORDS[value.lower()]
    if not 1<=days<=90: return text,True
    day=(now.astimezone(zone).date()+timedelta(days=days)).isoformat()
    return text[:m.start()]+day+text[m.end():],False

def day_hint(text,now,zone):
    # Use the local calendar date as the reference for relative day expressions.
    s=normalize(text).lower(); today=now.astimezone(zone).date()
    iso=re.search(r'\b(\d{4}-\d{2}-\d{2})\b',s)
    try:
        if iso: return date.fromisoformat(iso[1])
        if 'day after tomorrow' in s: return today+timedelta(days=2)
        if re.search(r'\btomorrow\b',s): return today+timedelta(days=1)
        if re.search(r'\btoday\b',s): return today
        if re.search(r'\byesterday\b',s): return today-timedelta(days=1)
        # Find the next matching weekday using modulo seven.
        for i,d in enumerate(WEEKDAYS):
            if re.search(r'\b'+d+r'\b',s):
                diff=(i-today.weekday())%7
                if re.search(r'\bnext '+d+r'\b',s) and diff==0: diff=7
                return today+timedelta(days=diff)
        # Handle month and day phrases, rolling a missing year forward when needed.
        for i,m in enumerate(MONTHS,1):
            q=re.search(r'\b'+m+r'\s+(\d{1,2})(?:st|nd|rd|th)?(?:,?\s+(\d{4}))?\b',s) or re.search(r'\b(\d{1,2})(?:st|nd|rd|th)?\s+'+m+r'(?:\s+(\d{4}))?\b',s)
            if q:
                d=date(int(q[2] or today.year),i,int(q[1])); return d.replace(year=d.year+1) if not q[2] and d<today else d
    except ValueError: return None
    return None

def has_date(s): return bool(re.search(r'\b\d{4}-\d{2}-\d{2}',s) or re.search(r'\b(?:today|tomorrow|yesterday|'+ '|'.join(WEEKDAYS+MONTHS)+r'|\d{4}-\d{2}-\d{2}|next week|\d{1,2}/\d{1,2})\b',normalize(s),re.I))

def time_hint(text):
    # Normalize spoken hour words before applying numeric time patterns.
    s=normalize(text).lower()
    words={'one':'1','two':'2','three':'3','four':'4','five':'5','six':'6','seven':'7','eight':'8','nine':'9','ten':'10','eleven':'11','twelve':'12'}
    for word,num in words.items():
        s=re.sub(r'\b'+word+r'(?=\s+(?:am|pm)\b)',num,s)
    # Handle noon and midnight explicitly, then parse AM or PM.
    if re.search(r'\bnoon\b',s): return (12,0)
    if re.search(r'\bmidnight\b',s): return (0,0)
    m=re.search(r'(?<![\d:+-])(\d{1,2})(?::(\d{2}))?\s*(am|pm)\b',s)
    if m:
        h=int(m[1]); minute=int(m[2] or 0)
        return (h%12+(12 if m[3]=='pm' else 0),minute) if 1<=h<=12 and minute<60 else None
    m=re.search(r'(?<![\d:+-])(\d{1,2}):(\d{2})(?![\d:])',s)
    # Accept an explicit valid 24-hour clock; otherwise leave the time unknown.
    if m and int(m[1])<24 and int(m[2])<60: return int(m[1]),int(m[2])
    return None

def extract_time(text,state,now,zone):
    s=normalize(text)
    # Alternatives and explicit negation are not a single chosen slot.
    if re.search(r'\b(?:or|either|between|not sure|maybe|possibly|perhaps)\b',s,re.I) and (has_date(s) or time_hint(s)): return None,None,None
    if re.search(r'\b(?:not|except)\s+(?:on\s+|at\s+)?(?:today|tomorrow|\d|'+ '|'.join(WEEKDAYS)+r')',s,re.I): return None,None,None
    if len(re.findall(r'\b\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}',s))>1: return None,None,None
    if len(re.findall(r'\b\d{1,2}(?::\d{2})?\s*(?:am|pm)\b',s,re.I))>1: return None,None,None
    # Use the original timestamp parser for a complete ISO date and time.
    if re.search(r'\b\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}',s):
        d=original_time(s,now,zone)
        return (d,d.astimezone(zone).date().isoformat(),[d.astimezone(zone).hour,d.astimezone(zone).minute]) if d else (None,None,None)
    # Extract the date and clock independently.
    day=day_hint(s,now,zone)
    t=time_hint(s)
    # Reuse a previously supplied date or time only when the new text has not replaced it.
    if not day and not has_date(s) and state.get('day'):
        try: day=date.fromisoformat(state['day'])
        except ValueError: pass
    if not t and not re.search(r'\b(?:at\s+\d|morning|afternoon|evening|later|earlier)\b',s,re.I) and state.get('clock'):
        t=tuple(state['clock'])
    # Combine validated date and time into a UTC timestamp.
    if day and t:
        d=original_time(f'{day.isoformat()}T{t[0]:02}:{t[1]:02}:00',now,zone)
        return d,day.isoformat() if d else None,list(t) if d else None
    return None,day.isoformat() if day and now.astimezone(zone).date()<=day<=now.astimezone(zone).date()+timedelta(days=90) else None,list(t) if t else None


def collect(state,text,now,zone):
    s=normalize(text); out=dict(state)
    # Explicit corrections choose the last clause; multiple options are left unresolved.
    if re.search(r'\b(?:actually|rather|instead|sorry,? i mean)\b',s,re.I):
        parts=re.split(r'\b(?:actually|rather|instead|sorry,? i mean)\b',s,flags=re.I)
        if parts[-1].strip(' ,.!'): s=parts[-1].strip(' ,.!')
    # Match known service aliases; reject conflicting or negated service requests.
    found=[k for k,p in ALIASES.items() if re.search(r'\b(?:'+p+r')\b',s,re.I)]
    if len(found)==1 and not re.search(r'\b(?:not|no)\s+(?:a\s+)?(?:'+ALIASES[found[0]]+r')\b',s,re.I): out['service']=found[0]
    elif found: out.pop('service',None)
    # Explicit name, including Unicode letters; don't interpret arbitrary chat as a name.
    m=re.search(r"\b(?:my name is|my name's|i am|i'm|this is|name:|call me|the name is|name is|name should be|name to)\s+([^,.;!?\d]{1,60}?)(?=\s+(?:and|for|tomorrow|today|at|on|i want|i need|i would|i'd|"+'|'.join(WEEKDAYS+MONTHS)+r")\b|[,.;!?\d]|$)",s,re.I)
    # Validate extracted names instead of accepting arbitrary text.
    if m:
        name=m[1].strip()
        if re.fullmatch(r"[^\W\d_]+(?:[ '\-][^\W\d_]+){0,4}",name,re.UNICODE) and name.lower() not in ('calling','looking','interested','sorry','not sure','busy','available','fine','ready','here','trying','unable','not available'): out['name']=name
    # Allow a narrow bare-name format after a service is already known.
    if not out.get('name') and state.get('service') and re.fullmatch(r"[A-Z][a-z]+(?: [A-Z][a-z]+){0,2}",s) and intent(s)=='details' and not found and not has_date(s): out['name']=s
    # Replace date/time fields when the caller gives a new time expression.
    if has_date(s) or time_hint(s) or re.search(r'\b(?:at\s+\d|morning|afternoon|evening|later|earlier)\b',s,re.I):
        d,day,clock=extract_time(s,out,now,zone)
        for k in ('start','day','clock'): out.pop(k,None)
        if day: out['day']=day
        if clock: out['clock']=clock
        if d: out['start']=d.isoformat()
    return out
