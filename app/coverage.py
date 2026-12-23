"""Expanded conversational routing. No tool authorization, no invented business facts.
The original booking engine still owns all writes and explicit confirmation.
"""
import re
from .language import intent as base_intent, normalize as base_normalize

# Ordered by priority. These are read-only clarifications, not calendar actions.
QUESTIONS = {
 'audio': (r"\b(?:can you hear me|are you there|bad connection|line is breaking|can't hear|cannot hear|speak louder|speak slowly|lost connection|on mute|hello hello)\b", 'I can read your transcript. Please repeat the last detail or tell me what you need.'),
 'third_party': (r"\b(?:for (?:my|our) (?:mother|father|mom|mum|dad|wife|husband|son|daughter|child|friend|partner|boss|colleague)|on behalf of|someone else|another person|for two people|for both of us|group booking|two appointments|multiple appointments|book another appointment)\b", 'This demo handles one appointment for the current caller. Is this appointment for you? If booking for someone else, contact the business.'),
 'identity': (r"\b(?:find my booking|look up my|lookup|other booking|another booking|previous appointment|last appointment|my other appointment|different phone|confirmation email|booking (?:by|using) (?:name|phone|email)|already have (?:a|an) (?:booking|appointment))\b", 'I can read the appointment linked to this mock call only. I cannot look up other callers or send confirmation emails. Contact the business to verify an existing booking.'),
 'policy': (r"\b(?:cancellation policy|cancel(?:lation)? fee|late fee|refund|deposit|no[ -]show|penalty|late arrival|running late|grace period|terms and conditions)\b", 'Cancellation fees, refunds and late-arrival policies are not configured. Please check with the business before deciding.'),
 'waitlist': (r"\b(?:wait[ -]?list|notify me|let me know if|call me back|text me|email me|send me (?:a|the)|remind me|reminder|sms|whatsapp)\b", 'Waitlists, callbacks and messaging are not configured in this exercise. I can check available appointment times now.'),
 'access': (r"\b(?:wheelchair|accessible|accessibility|disability|interpreter|sign language|hearing impaired|step[ -]free|service animal|guide dog)\b", 'Accessibility arrangements are not configured. Please confirm your needs with a staff member before booking.'),
 'location': (r"\b(?:parking|car park|directions|how (?:do i|to) get there|nearest branch|which branch|which location|public transport|entrance|floor number|address|location|where are you)\b", 'The test calendar does not provide a verified physical address, parking information or directions. Ask the business directly.'),
 'hours': (r"\b(?:opening hours|business hours|closing time|what time do you (?:open|close)|are you open|work on weekends|open on (?:saturday|sunday|holidays))\b", 'Business opening hours are not configured. I can query the calendar for available appointment times, which may differ from opening hours.'),
 'provider': (r"\b(?:same (?:doctor|stylist|therapist|person)|specific (?:doctor|stylist|staff)|who will (?:see|meet)|which (?:doctor|stylist|employee)|prefer (?:a|the) (?:doctor|stylist|staff)|female (?:doctor|stylist)|male (?:doctor|stylist))\b", 'Individual staff selection is not configured. Please contact the business for a specific provider.'),
 'requirements': (r"\b(?:what (?:should|do) i (?:bring|wear)|need to bring|prepare for|preparation|documents|paperwork|what to expect|first visit|how does (?:it|the consultation) work)\b", 'Preparation instructions are not configured. Ask the business before your appointment.'),
 'privacy': (r"\b(?:privacy policy|delete my data|delete my information|personal data|recording this call|recorded call|data protection|credit card number|social security|passport number|password)\b", 'Please do not provide sensitive information. This synthetic demo is not a customer identity or payment system. Contact the business for privacy requests.'),
 'language': (r"\b(?:do you speak|speak (?:spanish|french|german|turkish|arabic)|in (?:spanish|french|german|turkish|arabic)|another language)\b", 'This exercise currently supports English booking transcripts. Please use English or contact the business for language support.'),
 'complaint': (r"\b(?:complain|complaint|manager|unhappy|terrible service|not satisfied|report a problem|file a complaint)\b", 'I cannot process complaints or transfer calls in this demo. Please contact a staff member directly.'),
 'unsupported': (r"\b(?:prescription|medical advice|diagnos(?:is|e)|recommend medication|legal advice|investment advice|emergency appointment|urgent medical)\b", 'I cannot give professional advice or prioritize urgent cases. Please contact a qualified person; for emergencies contact local emergency services.'),
 'scope': (r"\b(?:weather|stock price|tell me a joke|play music|order (?:pizza|food)|flight ticket|hotel booking|write (?:code|a poem)|sports score)\b", 'I can help with appointment booking, checking availability, changing or cancelling the current appointment. That other request is outside this demo.'),
 'contact': (r"\b(?:phone number|contact number|email address|website|how (?:can|do) i contact|reach (?:you|the business))\b", 'Verified business contact information is not configured. Please use the official business contact channel.'),
 'price': (r"\b(?:how much|price|pricing|cost|fee|insurance|payment|discount|coupon|cash|pay by|payment plan|credit card)\b", 'Prices, discounts, insurance and payment methods are not configured. Please confirm with the business.'),
 'service': (r"\b(?:what services|which services|services (?:do you|available)|service list|how long|duration|length of (?:the|my) appointment)\b", 'This demo offers consultation, haircut and follow-up. Each is 30 minutes; other service details are not configured.'),
 'wrong_number': (r"\b(?:wrong number|wrong business|wrong person|not who i|misdial(?:ed|led)?|called by mistake)\b", 'No calendar change made. You can end this mock call.'),
 'travel': (r"\b(?:in my time zone|my timezone|time difference|local time here|what time zone|gmt|bst|est|edt|pst|pdt|cet|cest)\b", 'This test calendar uses its configured business time zone. Give a full date and time with a numeric UTC offset to avoid ambiguity.'),
 'alternative': (r"\b(?:any other (?:options|times|days)|what else|anything else available|other options|different options|another option|show more)\b", 'Tell me a preferred date or say “available times tomorrow afternoon” so I can check more options.'),
 'service_change': (r"\b(?:change (?:my|the) service|switch (?:to|from) (?:a |the )?(?:haircut|consultation|follow[ -]?up)|change the (?:duration|length)|make (?:it|the appointment) (?:longer|shorter))\b", 'Changing the service or duration of a confirmed appointment is not configured. Please contact the business or start a new booking after cancelling the old one.'),
 'uncertain': (r"\b(?:not sure|let me think|give me a (?:minute|second)|hold on|one moment|maybe|perhaps|possibly|not decided|i think so|if possible|i guess|probably|wait a (?:minute|second)|don't know|do not know)\b", 'No calendar change made. Tell me the exact appointment details when you are ready.'),
 'howto': (r"\b(?:how (?:can|do) i (?:cancel|reschedule|book|change)|what happens if i (?:cancel|reschedule))\b", 'You can ask to book, reschedule or cancel. I will read back the proposed action and request explicit confirmation.'),
 'help': (r"^(?:help|what can you do|what are my options|how does this work|what can i say|can you help me)[?.! ]*$", 'I can help with a consultation, haircut or follow-up: book, check available times, review, reschedule or cancel the current mock appointment.'),
}

# Words commonly encountered in transcripts. No fuzzy correction of yes/no.
REPLACEMENTS = {
 'apmt':'appointment','appt':'appointment','appointmnt':'appointment','appoinment':'appointment','apointmnt':'appointment','apointment':'appointment',
 're-schedule':'reschedule','reshedul':'reschedule','resched':'reschedule','reschdule':'reschedule','rescheduleing':'rescheduling',
 'cancle':'cancel','cncl':'cancel','cancelling':'cancel','availabilty':'availability','avialable':'available','availble':'available',
 '2moro':'tomorrow','2morrow':'tomorrow','tommorrow':'tomorrow','tomarrow':'tomorrow','tmro':'tomorrow',
 'mon':'monday','tue':'tuesday','tues':'tuesday','wed':'wednesday','thu':'thursday','thur':'thursday','thurs':'thursday','fri':'friday','sat':'saturday','sun':'sunday',
 'jan':'january','feb':'february','mar':'march','apr':'april','jun':'june','jul':'july','aug':'august','sep':'september','sept':'september','oct':'october','nov':'november','dec':'december',
 'consultashun':'consultation','consultattion':'consultation','consulation':'consultation','hair cut':'haircut','haircutting':'haircut',
}

def normalize(text):
    s=base_normalize(text)
    # Preserve explicit names and ISO timestamps; normalize only the surrounding words.
    protected=re.compile(r"\b(?:my name is|this is|call me|name:|the name is|i am|i'm)\s+([^,;.!?]+?)(?=,|;|\s+(?:on|at|tomorrow|today|and|for)\b|$)",re.I)
    spans=[m.span(1) for m in protected.finditer(s)]
    s=REPLACE_RX.sub(lambda m:m[0] if any(a<=m.start()<b for a,b in spans) else REPLACEMENTS[m[0].lower()],s)
    # Explicit spoken clock, never guess am or pm.
    words=dict(zip('one two three four five six seven eight nine ten eleven twelve'.split(),range(1,13)))
    # Convert explicit spoken clock phrases into numeric time expressions.
    def spoken(m):
        h=words.get(m[2].lower(),int(m[2]) if m[2].isdigit() else 0)
        if not 1<=h<=12:return m[0]
        if m[1].lower()=='quarter to':
            if h==12:return m[0]  # crosses noon/midnight; require explicit time
            h=(h-2)%12+1; minute=45
        else: minute=30 if m[1].lower()=='half past' else 15
        return f'{h}:{minute:02d} {m[3]}'
    s=re.sub(r'\b(half past|quarter past|quarter to)\s+(\d{1,2}|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)\s+(am|pm)\b',spoken,s,flags=re.I)
    # Normalize common speech-recognition errors and spoken option numbers.
    # Common transcription artefacts with explicit context.
    s=re.sub(r'\b(?:at )?(\d{1,2})\s+(?:oh|zero)\s+([0-9])\s+(am|pm)\b',r'\1:0\2 \3',s,flags=re.I)
    s=re.sub(r'\b(\d{1,2})\s+(thirty|fifteen|forty five)\s+(am|pm)\b',lambda m:f'{m[1]}:'+{'thirty':'30','fifteen':'15','forty five':'45'}[m[2].lower()]+' '+m[3],s,flags=re.I)
    s=re.sub(r'^(?:the )?(first|second|third|fourth|fifth)(?: one| option)?[.! ]*$',lambda m:'option '+str(['first','second','third','fourth','fifth'].index(m[1].lower())+1),s,flags=re.I)
    return s

# Compile higher-priority clarifications before the general question rules.
PRIORITY=('privacy','contact','service_change','howto','policy','wrong_number')
COMPILED=[(key,re.compile(QUESTIONS[key][0],re.I),QUESTIONS[key][1]) for key in (*PRIORITY,*(k for k in QUESTIONS if k not in PRIORITY))]
REPLACE_RX=re.compile(r"(?<!\w)(?:"+"|".join(re.escape(k) for k in sorted(REPLACEMENTS,key=len,reverse=True))+r")(?!\w)",re.I)
MOVE=re.compile(r"\b(?:rearrange|rescheduling|move it back|move it up|adjust (?:my|the) (?:appointment|booking|time)|swap (?:my|the) (?:appointment|slot)|change when i come|pick a new (?:time|date)|need to come (?:later|earlier)|can i come (?:later|earlier)|shift the (?:time|date)|take a later (?:time|slot)|push back my appointment)\b",re.I)
AVAIL=re.compile(r"\b(?:got anything|have anything|have an opening|any appointments|when are you free|when is the next appointment|what is the next slot|next opening|first available|free time|what slots|which times|availability for)\b",re.I)
CANCEL=re.compile(r"\b(?:cancelation|cancellation|withdraw my (?:appointment|booking)|drop my (?:appointment|booking)|cancel the visit|take me off the schedule|take me off your calendar)\b",re.I)
STATUS=re.compile(r"\b(?:what did i book|remind me when|tell me when my|check my (?:booking|appointment)|what's my (?:booking|appointment)|is my appointment confirmed|is it confirmed|which time did i book|when do i come)\b",re.I)

def route(text):
    # Keep the base intent for safety-sensitive actions and confirmations.
    s=normalize(text); original=base_intent(s)
    if original in {'unsafe','human','negated','ambiguous_action','yes','no','book_yes','move_yes','cancel_yes'}: return original,s
    if re.search(r"\bquarter to (?:twelve|12)\s+(?:am|pm)\b",s,re.I): return "question:uncertain",s
    # Questions and safety-sensitive interruptions take precedence over action words.
    for key,rx,msg in COMPILED:
        if rx.search(s):return 'question:'+key,s
    # Recognize additional calendar paraphrases after checking questions.
    if MOVE.search(s):return 'reschedule',s
    if AVAIL.search(s):return 'availability',s
    if CANCEL.search(s):return 'cancel',s
    if STATUS.search(s):return 'status',s
    return original,s

# No guessed booking when different dates/times are present. Corrections are
# processed by the original collector using its explicit correction markers.
def conflicting_details(s):
    if re.search(r'\b(?:actually|rather|instead|sorry,? i mean)\b',s,re.I): return False
    # Detect multiple distinct days or times unless the caller explicitly corrected them.
    days=re.findall(r'\b(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday|today|tomorrow|yesterday|\d{4}-\d{2}-\d{2})\b',s,re.I)
    times=re.findall(r'(?<![\d:+-])\d{1,2}(?::\d{2})?\s*(?:am|pm)\b|(?<![\d:+-])\d{1,2}:\d{2}(?![\d:])',s,re.I)
    return len(set(x.lower() for x in days))>1 or len(set(x.lower() for x in times))>1

# Relative requests are only actionable within an existing mock call and must
# still pass the ordinary explicit readback/confirmation path.
RELATIVE=re.compile(r"^(?:(?:please |could you |can we |can you )?(?:move|change|shift|reschedule|push) (?:it|my appointment|the appointment|the time) (?:by )?)?(?:(\d{1,3}|one|two|three|four|five|six|seven|eight|nine|ten|half an) (minutes?|hours?|days?) (later|earlier)|same time (tomorrow|next week))[?.! ]*$",re.I)
def relative_delta(text):
    from datetime import timedelta
    # Parse a relative change and reject unclear or excessively large offsets.
    m=RELATIVE.fullmatch(text.strip())
    if not m:return None
    if m[4]:return timedelta(days=1 if m[4].lower()=='tomorrow' else 7)
    # Convert spoken quantities and units into a duration.
    words=dict(zip('one two three four five six seven eight nine ten'.split(),range(1,11)))
    q=0.5 if m[1].lower()=='half an' else int(m[1]) if m[1].isdigit() else words[m[1].lower()]
    unit=m[2].lower();minutes=q*(1 if unit.startswith('minute') else 60 if unit.startswith('hour') else 1440)
    if not 0<minutes<=7*1440:return None
    return timedelta(minutes=minutes*(1 if m[3].lower()=='later' else -1))
