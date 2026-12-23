from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo
import json
import httpx
import pytest
from fastapi.testclient import TestClient
from app.main import create_app
from app.dialogue import parse_time
from app.calendar import CalCalendar, Rejected, UnknownOutcome

NOW=datetime(2027,1,1,8,tzinfo=timezone.utc)
PHONE='+12025550101'
START='2027-01-02T10:00:00Z'

@pytest.fixture
def client(tmp_path):
    return TestClient(create_app(tmp_path/'book.sqlite3',mode='local',clock=lambda: NOW))

def event(client, text, call='c1', event_id='e1', phone=PHONE):
    return client.post('/webhooks/inbound-call',json={'call_id':call,'event_id':event_id,'caller_number':phone,'transcript':text})

def ready(client,call='c1', start=START):
    return event(client,'My name is Alex, consultation, '+start,call,'first')

def book(client,call='c1',start=START):
    assert ready(client,call,start).json()['status']=='awaiting_confirmation'
    return event(client,'yes',call,'confirm')

def test_three_turn(client):
    # Exercise the full three-turn workflow before checking the stored booking.
    assert event(client,'I need a consultation').json()['status']=='collecting'
    r=event(client,'My name is Alex, tomorrow at 10 am',event_id='e2').json()
    assert r['status']=='awaiting_confirmation' and r['turn']==2
    assert client.get('/demo/bookings').json()==[]
    r=event(client,'yes',event_id='e3').json()
    assert r['status']=='booked' and r['turn']==3 and r['provider']=='local'
    assert len(client.get('/demo/bookings').json())==1

def test_duplicate_confirm(client):
    # Resending a confirmed event must not create another appointment.
    a=book(client).json(); b=event(client,'yes',event_id='confirm').json()
    assert a==b and len(client.get('/demo/bookings').json())==1

def test_new_event_after_confirm(client):
    a=book(client).json(); b=event(client,'yes',event_id='again').json()
    assert a['booking_id']==b['booking_id'] and len(client.get('/demo/bookings').json())==1

def test_id_collision(client):
    event(client,'hello'); assert event(client,'different').status_code==409

def test_identity_binding(client):
    event(client,'hello'); assert event(client,'yes',event_id='e2',phone='+12025550102').status_code==409

def test_overlap(client):
    # Use overlapping appointments to exercise the local conflict check.
    book(client)
    r=book(client,'c2','2027-01-02T10:15:00Z').json()
    assert r['status']=='collecting' and r['start'] is None

def test_adjacent_slots(client):
    book(client); assert book(client,'c2','2027-01-02T10:30:00Z').json()['status']=='booked'

def test_cancel(client):
    ready(client); assert event(client,'no',event_id='cancel').json()['status']=='cancelled'
    assert client.get('/demo/bookings').json()==[]
    assert event(client,'yes',event_id='late').json()['status']=='cancelled'

def test_yes_without_details(client):
    # Confirming without collected details must not create a booking.
    assert event(client,'yes').json()['status']=='collecting'

def test_no_unconfirmed_booking(client):
    ready(client); assert event(client,'maybe',event_id='e2').json()['status']=='collecting'
    assert not client.get('/demo/bookings').json()
    assert event(client,'yes',event_id='e3').json()['status']=='collecting'
    assert not client.get('/demo/bookings').json()

def test_correction(client):
    ready(client); r=event(client,'2027-01-02T11:00:00Z',event_id='e2').json()
    assert r['status']=='awaiting_confirmation' and r['start']=='2027-01-02T11:00:00+00:00'
    assert not client.get('/demo/bookings').json()

def test_ambiguous_service(client):
    r=event(client,'My name is Alex, haircut and consultation, '+START).json()
    assert r['status']=='collecting'

def test_expired_confirmation(tmp_path):
    # Advance the injected clock to test an expired proposal.
    t=[NOW]; c=TestClient(create_app(tmp_path/'t.db',mode='local',clock=lambda:t[0]))
    ready(c);t[0]=NOW+timedelta(days=2)
    assert event(c,'yes',event_id='confirm').json()['status']=='collecting'

def test_restart(tmp_path):
    db=tmp_path/'x.db'; a=TestClient(create_app(db,mode='local',clock=lambda:NOW)); ready(a)
    b=TestClient(create_app(db,mode='local',clock=lambda:NOW)); assert event(b,'yes',event_id='confirm').json()['status']=='booked'
    c=TestClient(create_app(db,mode='local',clock=lambda:NOW)); assert len(c.get('/demo/bookings').json())==1

def test_ics(client):
    book(client);r=client.get('/demo/calendar.ics');assert 'DTSTART:20270102T100000Z' in r.text and 'BEGIN:VEVENT' in r.text
    assert PHONE not in r.text and 'Alex' not in r.text

def test_health_and_ui(client):
    assert client.get('/health').json()['calendar_mode']=='local';assert 'Call simulator' in client.get('/').text
    assert '/webhooks/inbound-call' in client.get('/openapi.json').json()['paths']

@pytest.mark.parametrize('patch',[{'caller_number':'123'},{'transcript':''},{'event_id':'bad id'},{'transcript':'x'*1001},{'unknown':True}])
def test_schema(client,patch):
    payload={'call_id':'c','event_id':'e','caller_number':PHONE,'transcript':'hello'};payload.update(patch)
    assert client.post('/webhooks/inbound-call',json=payload).status_code==422

@pytest.mark.parametrize('text',['tomorrow at 10','yesterday at 10 am','2026-01-01T10:00Z','2027-02-30T10:00Z','tomorrow at 25:30','tomorrow at 13 pm','2028-01-01T10:00Z','2027-03-14T02:30:00'])
def test_invalid_time(text):
    assert parse_time(text,NOW,ZoneInfo('America/New_York')) is None

def test_timezone():
    assert parse_time('tomorrow at 10 am',NOW,ZoneInfo('Europe/Istanbul')).isoformat()=='2027-01-02T07:00:00+00:00'

def adapter(handler): return CalCalendar(123,'demo@example.invalid',transport=httpx.MockTransport(handler))
def success(req):
    payload=json.loads(req.content); assert payload['eventTypeId']==123
    assert payload['attendee']['email']=='demo@example.invalid' and 'phoneNumber' not in payload['attendee']
    assert req.headers['cal-api-version']=='2024-08-13'; assert payload['start']==START
    return httpx.Response(201,json={'status':'success','data':{'uid':'remote-1','status':'accepted','start':START,'end':'2027-01-02T10:30:00Z'}})

def test_remote_success(tmp_path):
    c=TestClient(create_app(tmp_path/'r.db',mode='calcom',remote=adapter(success),clock=lambda:NOW))
    r=book(c).json(); assert r['status']=='booked' and r['booking_id']=='remote-1' and r['provider']=='calcom'
    assert len(c.get('/demo/bookings').json())==1

def test_remote_reject(tmp_path):
    c=TestClient(create_app(tmp_path/'r.db',mode='calcom',remote=adapter(lambda r:httpx.Response(409)),clock=lambda:NOW))
    assert book(c).json()['status']=='collecting'; assert not c.get('/demo/bookings').json()

def test_remote_timeout_no_retry(tmp_path):
    # Simulate a provider timeout and verify that no automatic retry occurs.
    attempts=[]
    def handler(r):
        attempts.append(r);raise httpx.ReadTimeout('timeout',request=r)
    c=TestClient(create_app(tmp_path/'r.db',mode='calcom',remote=adapter(handler),clock=lambda:NOW))
    assert book(c).json()['status']=='needs_review'
    assert event(c,'yes',event_id='confirm').json()['status']=='needs_review'
    assert event(c,'yes',event_id='retry').json()['status']=='needs_review'
    assert len(attempts)==1 and not c.get('/demo/bookings').json()

@pytest.mark.parametrize('body',[{}, {'status':'success','data':{'uid':'x','status':'pending','start':START,'end':'2027-01-02T10:30:00Z'}},{'status':'success','data':{'uid':'x','status':'accepted','start':START,'end':'2027-01-02T11:00:00Z'}}])
def test_remote_malformed_or_unconfirmed(tmp_path,body):
    c=TestClient(create_app(tmp_path/'r.db',mode='calcom',remote=adapter(lambda r:httpx.Response(201,json=body)),clock=lambda:NOW))
    assert book(c).json()['status']=='needs_review';assert not c.get('/demo/bookings').json()

def test_concurrent_overlap(client):
    # Exercise concurrent requests against the same local time slot.
    from concurrent.futures import ThreadPoolExecutor
    ready(client,'c1');ready(client,'c2')
    with ThreadPoolExecutor(max_workers=2) as pool:
        results=list(pool.map(lambda c:event(client,'yes',c,'confirm').json()['status'],['c1','c2']))
    assert sorted(results)==['booked','collecting']
    assert len(client.get('/demo/bookings').json())==1
