"""Local-first FastAPI call simulator. Synthetic data only."""
import hashlib, json, os, sqlite3, uuid
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, PlainTextResponse, JSONResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware
from pydantic import BaseModel, Field, ConfigDict
from .dialogue import prompt
from .language import collect, intent, day_hint, time_hint, has_date, normalize
import re
from .calendar import CalCalendar, Rejected, UnknownOutcome
from .coverage import route, QUESTIONS, conflicting_details, relative_delta, RELATIVE

class Inbound(BaseModel):
    # Validate IDs, phone format and transcript length before processing requests.
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    call_id: str = Field(min_length=1,max_length=80,pattern=r'^[a-zA-Z0-9_-]+$')
    event_id: str = Field(min_length=1,max_length=80,pattern=r'^[a-zA-Z0-9_-]+$')
    caller_number: str = Field(pattern=r'^\+[1-9]\d{6,14}$')
    transcript: str = Field(min_length=1,max_length=1000)

class IntentPreview(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    transcript: str = Field(min_length=1, max_length=1000)

class Reply(BaseModel):
    # Return a structured JSON response, with booking details only when available.
    call_id: str
    status: str
    message: str
    turn: int
    provider: str
    booking_id: str | None = None
    start: str | None = None


def create_app(db_path=None, mode=None, remote=None, clock=None, tz=None, nlu=None, voice=None, allow_external_voice=False):
    # Load an optional intent advisor; core booking rules also work without a model.
    if nlu is None and os.getenv("VOQUA_CLINC_MODEL"):
        from .clinc_nlu import ClincNlu
        nlu=ClincNlu.from_path(os.environ["VOQUA_CLINC_MODEL"])
    if nlu is None and os.getenv("VOQUA_OLLAMA", "0")=="1":
        from .local_nlu import LocalNlu
        nlu=LocalNlu(os.getenv("VOQUA_OLLAMA_MODEL", "qwen2.5:3b"))
    # Select the database path and calendar provider from runtime configuration.
    path = Path(db_path or os.getenv('BOOKING_DB','data/local-v3.sqlite3'))
    path.parent.mkdir(parents=True,exist_ok=True)
    mode = mode or os.getenv('CALENDAR_MODE','local')
    if mode not in ('local','calcom'): raise ValueError('Invalid CALENDAR_MODE')
    if voice is not None and mode!='local' and not allow_external_voice:
        raise ValueError('Voice demo is local-calendar only unless explicitly enabled for a controlled external test')
    # Keep timestamps timezone-aware; inject a fixed clock for repeatable tests.
    zone = ZoneInfo(tz or os.getenv('BOOKING_TIMEZONE','Europe/Istanbul'))
    now = clock or (lambda: datetime.now(timezone.utc))
    # Only the external mode needs a configured Cal.com event and test attendee.
    if mode == 'calcom' and remote is None:
        remote = CalCalendar(int(os.environ['CALCOM_EVENT_TYPE_ID']),os.environ['CALCOM_TEST_EMAIL'],os.getenv('CALCOM_API_KEY',''))
    @contextmanager
    def tx():
        # Open a separate SQLite connection for each transaction.
        con = sqlite3.connect(path, timeout=15)
        con.row_factory = sqlite3.Row
        try:
            # Reserve the SQLite write lock before checking or changing booking state.
            con.execute('BEGIN IMMEDIATE'); yield con; con.commit()
        except BaseException: con.rollback(); raise
        finally: con.close()
    # Store conversation state, processed event replies and confirmed bookings separately.
    with tx() as c:
        c.execute('CREATE TABLE IF NOT EXISTS calls (id TEXT PRIMARY KEY, caller TEXT, state TEXT, status TEXT, turn INTEGER, provider TEXT)')
        c.execute('CREATE TABLE IF NOT EXISTS events (call_id TEXT, event_id TEXT, digest TEXT, reply TEXT, PRIMARY KEY(call_id,event_id))')
        c.execute('CREATE TABLE IF NOT EXISTS bookings (id TEXT PRIMARY KEY, call_id TEXT UNIQUE, start TEXT, end TEXT, service TEXT, provider TEXT)')
    api = FastAPI(title='Voqua-inspired receptionist demo',version='3.0.0',description='Candidate exercise. Mock calls, sample data only.')
    # The demo handles synthetic transcripts and may access a real test calendar.
    # Deny DNS-rebinding hosts and cross-origin browser writes; this is NOT
    # production authentication and the application must remain loopback-only.
    api.add_middleware(TrustedHostMiddleware, allowed_hosts=['localhost','127.0.0.1','testserver'])
    @api.middleware('http')
    async def local_browser_boundary(request: Request, call_next):
        # Reject browser writes from other origins; this is not user authentication.
        if request.method not in ('GET','HEAD','OPTIONS'):
            origin = request.headers.get('origin')
            if (origin is not None and origin != str(request.base_url).rstrip('/')) or request.headers.get('sec-fetch-site') == 'cross-site':
                return JSONResponse({'detail':'Cross-origin calendar write denied'},status_code=403)
        # Apply response headers to prevent caching and content-type sniffing.
        response = await call_next(request)
        response.headers['Cache-Control'] = 'no-store'
        response.headers['X-Content-Type-Options'] = 'nosniff'
        return response

    def save(c, req, caller, state, status, turn, message, digest, booking_id=None):
        # Save the new call state and the exact reply for safe event replay.
        reply = Reply(call_id=req.call_id,status=status,message=message,turn=turn,provider=mode,booking_id=booking_id,start=state.get('start'))
        c.execute('INSERT OR REPLACE INTO calls VALUES (?,?,?,?,?,?)',(req.call_id,caller,json.dumps(state),status,turn,mode))
        c.execute('INSERT OR REPLACE INTO events VALUES (?,?,?,?)',(req.call_id,req.event_id,digest,reply.model_dump_json()))
        return reply
    def record(c, req, state, uid):
        # Store the confirmed 30-minute time range and its provider identifier.
        end = (datetime.fromisoformat(state['start'])+timedelta(minutes=30)).isoformat()
        c.execute('INSERT INTO bookings VALUES (?,?,?,?,?,?)',(uid,req.call_id,state['start'],end,state['service'],mode))
    @api.get('/demo/scenarios')
    def scenario_examples():
        from research.scenarios import QUESTIONS as sample_questions, MOVES, CANCELS, AVAIL, STATUSES
        return {'questions':sample_questions,'reschedule':MOVES,'cancel':CANCELS,'availability':AVAIL,'status':STATUSES}
    # Expose model diagnostics only when a classifier is available in the permitted mode.
    inspect_intent = (mode == 'local' or allow_external_voice) and callable(getattr(nlu, 'classify', None))
    @api.get('/health')
    def health():
        return {'status':'ok','calendar_mode':mode,'timezone':str(zone),
                'language_mode':getattr(nlu,'mode','rules+local-ollama-hints') if nlu else 'rules',
                'intent_inspection':inspect_intent,
                'intent_classes':len(nlu.labels) if inspect_intent else None,
                'voice_enabled':voice is not None,
                'voice_device':getattr(voice,'stt_device',None),
                'version':'3.0.0'}
    @api.post('/demo/intent')
    def intent_preview(body: IntentPreview):
        # Read-only diagnostic for the local interview. A label is never a command.
        if not inspect_intent:
            raise HTTPException(409, 'CLINC intent inspection is only available in local model mode')
        # Run read-only classification; never use the returned label to perform a booking.
        label, score, margin = nlu.classify(body.transcript)
        if score is None or margin is None:
            raise HTTPException(503, 'Model inference unavailable; no action taken')
        from .clinc_nlu import LABEL_HINTS, CONFIDENCE_THRESHOLD, MARGIN_THRESHOLD
        return {'label':label,'decision_score':score,'top_two_margin':margin,
                'decision_score_threshold':CONFIDENCE_THRESHOLD,'margin_threshold':MARGIN_THRESHOLD,
                'abstained':label=='oos','supported_advice':label in LABEL_HINTS and label!='oos',
                'calendar_write':False,'note':'Decision scores are not probabilities. Advisory only.'}

    # Register speech endpoints only when a voice engine was supplied.
    if voice is not None:
        from .voice import register_voice_routes
        register_voice_routes(api,voice)
    @api.get('/',response_class=HTMLResponse)
    def home(): return Path(__file__).with_name('demo.html').read_text(encoding='utf-8')
    @api.post('/webhooks/inbound-call',response_model=Reply)
    def inbound(req: Inbound):
        # Hash the caller number and payload to check identity consistency and exact retries.
        caller = hashlib.sha256(req.caller_number.encode()).hexdigest()
        digest = hashlib.sha256(req.model_dump_json().encode()).hexdigest()
        with tx() as c:
            # Load the current call; reject a different caller or provider for the same call ID.
            row = c.execute('SELECT * FROM calls WHERE id=?',(req.call_id,)).fetchone()
            if row and (row['caller'] != caller or row['provider'] != mode): raise HTTPException(409,'Call identity or provider mismatch')
            # Idempotency: replay the saved response for an identical event instead of booking again.
            previous = c.execute('SELECT * FROM events WHERE call_id=? AND event_id=?',(req.call_id,req.event_id)).fetchone()
            if previous:
                if previous['digest'] != digest: raise HTTPException(409,'Event ID reused with different payload')
                return Reply.model_validate_json(previous['reply'])
            # Restore the conversation state or start collecting details for a new call.
            state = json.loads(row['state']) if row else {}
            status = row['status'] if row else 'collecting'
            turn = (row['turn'] if row else 0)+1
            # An interrupted external write must be reconciled before another attempt.
            if status == 'pending':
                raise HTTPException(409,'Booking in progress or interrupted; reconcile before retrying')
            # Keep the currently confirmed booking separate from parsed transcript details.
            prior = c.execute('SELECT * FROM bookings WHERE call_id=?',(req.call_id,)).fetchone()
            uid = prior['id'] if prior else None
            action, transcript = route(req.transcript)
            # For a new appointment, a day offset is relative to today's local
            # date, never the current clock time. Read back the exact date.
            # Existing bookings retain the original relative-move rules.
            if not prior and action in ('details','reschedule'):
                from .language import resolve_new_day_offset
                transcript, ambiguous = resolve_new_day_offset(transcript, now(), zone)
                if ambiguous:
                    action = 'question:uncertain'
            # Resolve relative changes against the existing appointment, not the current clock.
            if RELATIVE.fullmatch(transcript) and action in ('details','reschedule'):
                delta=relative_delta(transcript)
                if prior and delta:
                    local=(datetime.fromisoformat(prior['start']).astimezone(zone)+delta).replace(tzinfo=None)
                    transcript=local.isoformat();action='reschedule'
                else:
                    action='question:uncertain'
            # Conflicting dates or times must be clarified rather than guessed.
            if action in ('details','reschedule') and conflicting_details(transcript):
                action = 'question:uncertain'
            # Action-specific affirmations may not authorize a different pending action.
            confirmation={'book_yes':'awaiting_confirmation','move_yes':'awaiting_reschedule_confirmation','cancel_yes':'awaiting_cancel_confirmation'}
            if action in confirmation:
                action='yes' if status==confirmation[action] else 'mismatched_confirmation'
            # Helper functions format responses and preserve the current booking reference.
            def respond(st,msg,booking=uid):
                return save(c,req,caller,state,st,turn,msg,digest,booking)
            def local_time(value):
                return datetime.fromisoformat(value).astimezone(zone).strftime('%Y-%m-%d %H:%M %Z')
            def current():
                return ('Your current appointment is a 30-minute '+prior['service']+' at '+local_time(prior['start'])+'.') if prior else 'No confirmed appointment in this call.'
            # Two time intervals overlap when the existing start is before the new end and vice versa.
            def conflict(start, exclude=''):
                end=(datetime.fromisoformat(start)+timedelta(minutes=30)).isoformat()
                return c.execute('SELECT 1 FROM bookings WHERE start < ? AND end > ? AND provider=? AND id<>?',(end,start,mode,exclude)).fetchone()
            def suggestions(text):
                # Build a bounded date range for read-only availability suggestions.
                state.pop('offered',None)
                day=day_hint(text,now(),zone)
                base=now().astimezone(zone).date()
                if day and not base<=day<=base+timedelta(days=90): return 'Choose a future date within 90 days.'
                first=day or base
                lo=datetime.combine(first,datetime.min.time(),tzinfo=zone).astimezone(timezone.utc)
                hi=min(lo+timedelta(days=1 if day else 7),now()+timedelta(days=90))
                lo=max(lo,now())
                if hi<=lo: return 'That date has passed. Please choose a future date.'
                # Use the external provider's slots or generate local half-hour options.
                try:
                    if mode=='calcom': slots=remote.slots(lo,hi,str(zone))
                    else:
                        slots=[]; d=lo.astimezone(zone).date()
                        while d<=hi.astimezone(zone).date():
                            for hour in range(9,17):
                                for minute in (0,30):
                                    t=datetime.combine(d,datetime.min.time(),tzinfo=zone).replace(hour=hour,minute=minute).astimezone(timezone.utc)
                                    if lo<=t<hi and t>now() and not conflict(t.isoformat()): slots.append(t)
                            d+=timedelta(days=1)
                    # Filter the requested part of the day, then remember up to five options.
                    text=normalize(text).lower()
                    if 'afternoon' in text: slots=[t for t in slots if 12<=t.astimezone(zone).hour<17]
                    if 'morning' in text: slots=[t for t in slots if t.astimezone(zone).hour<12]
                    if 'evening' in text: slots=[t for t in slots if t.astimezone(zone).hour>=17]
                    slots=[t for t in slots if t>now()][:5]
                    state['offered']=[t.isoformat() for t in slots]
                    if not slots: return 'No available times found in that range. Please try another day.'
                    return ('Local simulation slots: ' if mode=='local' else 'Calendar currently offers: ')+ '; '.join(f'{i+1}) {local_time(t.isoformat())}' for i,t in enumerate(slots))+'. Say a date/time or option number. Availability may change before confirmation.'
                except (Rejected,UnknownOutcome):
                    state.pop('offered',None); return 'I could not check availability. Please choose a time from the test calendar; no change was made.'
            def selected_time():
                # Convert the caller's option number into a previously offered timestamp.
                m=re.fullmatch(r'(?:option |number )?([1-5])[.! ]*',normalize(transcript),re.I)
                if m and int(m[1])<=len(state.get('offered',[])):
                    return state['offered'][int(m[1])-1]
                return None
            def update_details(base):
                # Merge newly extracted slots into the conversation and clear old suggestions.
                candidate=collect(base,transcript,now(),zone)
                chosen=selected_time()
                if chosen and datetime.fromisoformat(chosen)>now(): candidate['start']=chosen
                candidate.pop('offered',None)
                return candidate
            # Stop processing a call with an uncertain external outcome or a cancelled session.
            if status=='needs_review': return respond(status,'Calendar outcome uncertain. Check the test calendar before any new attempt.')
            if status=='cancelled': return respond(status,'This call was cancelled. Start a new call to book.')
            # A question during confirmation invalidates the pending proposal.
            if action.startswith('question:'):
                key=action.split(':',1)[1]
                if status=='awaiting_confirmation':
                    status='collecting';state.pop('start',None);state.pop('clock',None)
                elif prior and status!='booked':
                    status='booked';state.pop('proposal',None);state['start']=prior['start']
                state.pop('offered',None)
                return respond(status,QUESTIONS[key][1]+' No calendar change made.')
            if action in ('unsafe','negated','ambiguous_action','human','mismatched_confirmation'):
                # Withdraw pending confirmation on interruptions, especially ambiguous/negative requests.
                if status=='awaiting_confirmation': status='collecting'
                elif prior and status!='booked': status='booked'; state.pop('proposal',None); state['start']=prior['start']
                messages={'mismatched_confirmation':'That is not the operation I asked you to confirm. No change made. Please state your request again.','unsafe':'I can only act on validated appointment details and explicit confirmation. No change made.','negated':'Understood. No change made. Tell me what you would prefer.','ambiguous_action':'Do you want to cancel or reschedule? No change made.','human':'I cannot transfer this demo call. Please contact a human directly. If this is an emergency, contact local emergency services.'}
                return respond(status,messages[action])
            # Answer only configured facts; never invent prices, addresses or policies.
            if action=='faq':
                if status=='awaiting_confirmation': status='collecting'
                elif status in ('awaiting_cancel_confirmation','awaiting_reschedule_confirmation'):
                    status='booked';state.pop('proposal',None)
                msg='Appointments in this demo last 30 minutes. Services: consultation, haircut and follow-up. Pricing, address, insurance and payment details are not configured.'
                return respond(status,msg+' No calendar change made.')
            # A status query reports the already committed appointment, not a proposed change.
            if action=='status':
                if status=='awaiting_confirmation': status='collecting'
                elif status in ('awaiting_cancel_confirmation','awaiting_reschedule_confirmation'):
                    status='booked';state.pop('proposal',None)
                return respond(status,current())
            # Greetings and filler words do not authorize a booking operation.
            if action=='social':
                if status=='awaiting_cancel_confirmation': return respond(status,'Would you like to cancel your current appointment? Please say yes or no.')
                if status=='awaiting_reschedule_confirmation': return respond(status,'Proposed new time: '+local_time(state['proposal']['start'])+'. Say yes to change it or no to keep the original.')
                if prior: return respond(status,current()+' How can I help?')
                st,msg=prompt(state,zone);return respond(st,msg)
            if prior:
                # The committed booking stays unchanged until a separately confirmed mutation succeeds.
                proposal=state.get('proposal',{})
                # Cancellation is a separate operation and needs its own confirmation.
                if status=='awaiting_cancel_confirmation':
                    if action=='yes': operation='cancel'
                    elif action=='no':
                        state.pop('proposal',None); return respond('booked','Cancellation abandoned. '+current())
                    elif action=='reschedule':
                        status='rescheduling'; state.pop('proposal',None); proposal={}
                    else: return respond(status,'Please explicitly confirm cancellation with yes, or say no to keep it.')
                # Request confirmation before deleting or moving a confirmed appointment.
                if status!='awaiting_cancel_confirmation':
                    if action=='cancel':
                        state.pop('proposal',None); return respond('awaiting_cancel_confirmation','Cancel your confirmed appointment at '+local_time(prior['start'])+'? Say yes or no.')
                    if action=='no' and status in ('rescheduling','awaiting_reschedule_confirmation'):
                        state.pop('proposal',None);state.pop('offered',None);return respond('booked','Change abandoned. '+current())
                    if action=='yes' and status=='awaiting_reschedule_confirmation': operation='reschedule'
                    elif action=='availability':
                        msg=suggestions(transcript);state.pop('proposal',None);return respond('rescheduling',msg+' Your original appointment is unchanged.')
                    # Collect a new date and time into a proposal without changing the existing booking.
                    elif action=='reschedule' or (status=='booked' and action=='details' and (has_date(transcript) or time_hint(transcript))) or status in ('rescheduling','awaiting_reschedule_confirmation') and action not in ('social','yes'):
                        base=dict(proposal); base['offered']=state.get('offered',[])
                        if not base.get('day') and time_hint(transcript) and not has_date(transcript):
                            base['day']=datetime.fromisoformat(prior['start']).astimezone(zone).date().isoformat()
                        # A date-only follow-up can retain the proposed clock, never the old booking clock.
                        proposal=update_details(base); state.pop('offered',None);state['proposal']=proposal
                        # Ask for missing information or available slots until the new time is complete.
                        if not proposal.get('start'):
                            if re.search(r'\b(?:afternoon|morning|evening)\b',transcript,re.I): return respond('rescheduling',suggestions(transcript)+' Your original appointment is unchanged.')
                            return respond('rescheduling',current()+' What new date and time would you prefer?')
                        # Avoid a pointless reschedule when the proposed time equals the current time.
                        if proposal['start']==prior['start']:
                            state.pop('proposal',None);return respond('booked','That is already your appointment time. '+current())
                        return respond('awaiting_reschedule_confirmation','Move your appointment from '+local_time(prior['start'])+' to '+local_time(proposal['start'])+'? Say yes to confirm or no to keep the original.')
                    else:
                        # Optional AI advice is only a clarification message, not a calendar command.
                        hint=nlu.hint(req.transcript,True) if nlu and action=='details' else 'You can ask to reschedule or cancel.'
                        return respond(status,current()+' '+hint)
                # Revalidate the proposed time and check local conflicts before rescheduling.
                if operation=='reschedule':
                    new_start=proposal['start']
                    if datetime.fromisoformat(new_start)<=now(): state.pop('proposal',None);return respond('rescheduling','That time has passed. Choose another time.')
                    if mode=='local' and conflict(new_start,uid): state.pop('proposal',None);return respond('rescheduling','That time is occupied. Your original booking is unchanged. Choose another time.')
                # For the local provider, update or delete the booking within the SQLite transaction.
                if mode=='local':
                    state.pop('proposal',None);state.pop('offered',None)
                    if operation=='cancel':
                        c.execute('DELETE FROM bookings WHERE id=?',(uid,));state.pop('start',None);return respond('cancelled','Your appointment was cancelled.',None)
                    state['start']=new_start
                    c.execute('UPDATE bookings SET start=?,end=? WHERE id=?',(new_start,(datetime.fromisoformat(new_start)+timedelta(minutes=30)).isoformat(),uid))
                    return respond('booked','Your appointment has been rescheduled in the local calendar.')
                # Record a pending external operation before leaving the transaction.
                state['pending_operation']=operation
                respond('pending','Calendar operation pending; do not retry.')
            else:
                # No existing appointment: handle a new booking flow.
                operation='book'
                if action in ('no','cancel'): return respond('cancelled','Cancelled. No appointment was created.')
                if action=='availability':
                    # Invalidate prior confirmation until a specific choice is made.
                    state.pop('start',None);state.pop('clock',None)
                    msg=suggestions(transcript);return respond('collecting',msg)
                # A new appointment can be written only after an explicit matching confirmation.
                if status=='awaiting_confirmation' and action=='yes':
                    start=datetime.fromisoformat(state['start'])
                    if start<=now(): state.pop('start');return respond('collecting','That time has passed. Please choose a new time.')
                    # Check for an overlap and insert the booking atomically in local mode.
                    if mode=='local':
                        if conflict(state['start']):
                            state.pop('start');state.pop('clock',None);return respond('collecting','That slot is taken. Please choose another time.')
                        uid='local-'+uuid.uuid4().hex;record(c,req,state,uid)
                        return respond('booked','Confirmed in the LOCAL simulation calendar.',uid)
                    # Persist a pending state before calling the external calendar.
                    state['pending_operation']='book';respond('pending','Booking pending; do not retry.')
                else:
                    if action=='reschedule' and not (has_date(transcript) or time_hint(transcript)):
                        for k in ('start','day','clock','offered'): state.pop(k,None)
                    # Collect missing details; use the advisor only if rule-based collection made no progress.
                    old_state=dict(state)
                    state=update_details(state)
                    status,message=prompt(state,zone)
                    if nlu and action=='details' and state==old_state and status=='collecting':
                        message=nlu.hint(req.transcript,False)+' '+message
                    return respond(status,message)
        # Call the external provider outside the SQLite write transaction.
        try:
            if operation=='book': new_uid=remote.book(state,req.call_id,str(zone))
            elif operation=='reschedule': new_uid=remote.reschedule(uid,new_start)
            else: remote.cancel(uid);new_uid=None
        # A known provider rejection allows a new proposal without claiming success.
        except Rejected:
            with tx() as c:
                state.pop('pending_operation',None);state.pop('proposal',None)
                if operation=='book': state.pop('start',None);state.pop('clock',None)
                return respond('collecting' if operation=='book' else 'booked','Test calendar rejected the request. No confirmed change. Check configuration or choose another time.')
        # An unknown outcome requires manual review; never blindly retry a write.
        except UnknownOutcome:
            with tx() as c: return respond('needs_review','Calendar outcome uncertain. Check the test calendar; no automatic retry.')
        # Update the local ledger only after the remote operation returned a verified result.
        with tx() as c:
            state.pop('pending_operation',None);state.pop('proposal',None);state.pop('offered',None)
            if operation=='book': record(c,req,state,new_uid)
            elif operation=='reschedule':
                state['start']=new_start
                c.execute('UPDATE bookings SET id=?,start=?,end=? WHERE id=?',(new_uid,new_start,(datetime.fromisoformat(new_start)+timedelta(minutes=30)).isoformat(),uid))
            else:
                c.execute('DELETE FROM bookings WHERE id=?',(uid,));state.pop('start',None)
                return respond('cancelled','Cancellation confirmed by the external test calendar.',None)
            return respond('booked','Confirmed by the external test calendar.' if operation=='book' else 'Rescheduling confirmed by the external test calendar.',new_uid)
    @api.get('/demo/bookings')
    def bookings():
        with tx() as c: return [dict(r) for r in c.execute('SELECT id,start,end,service,provider FROM bookings ORDER BY start')]
    @api.get('/demo/calendar.ics',response_class=PlainTextResponse)
    def ics():
        # No phone numbers or attendee names are included.
        def stamp(t): return datetime.fromisoformat(t).astimezone(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
        # Export local bookings only, with UTC timestamps and no attendee names.
        with tx() as c: rows=c.execute("SELECT * FROM bookings WHERE provider='local'").fetchall()
        lines=['BEGIN:VCALENDAR','VERSION:2.0','PRODID:-//Candidate demo//EN']
        for r in rows:
            lines.extend(['BEGIN:VEVENT','UID:'+r['id']+'@local.invalid','DTSTAMP:'+now().strftime('%Y%m%dT%H%M%SZ'),'DTSTART:'+stamp(r['start']),'DTEND:'+stamp(r['end']),'SUMMARY:Demo '+r['service'],'END:VEVENT'])
        return PlainTextResponse('\r\n'.join(lines+['END:VCALENDAR','']),media_type='text/calendar',headers={'Content-Disposition':'attachment; filename="demo-calendar.ics"'})
    return api
