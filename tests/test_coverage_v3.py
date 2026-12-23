from datetime import datetime,timezone,timedelta
import pytest
from fastapi.testclient import TestClient
from app.main import create_app
from app.coverage import route
from research.scenarios import QUESTIONS, MOVES, CANCELS, AVAIL, STATUSES, SERVICES, NAMES, OPENERS, DETAILS, CONFIRMS
from test_booking import NOW, event, ready, book

@pytest.fixture
def c(tmp_path): return TestClient(create_app(tmp_path/'v3.db',mode='local',clock=lambda:NOW))
Q=[(k,p) for k,phrases in QUESTIONS.items() for p in phrases]
@pytest.mark.parametrize('key,phrase',Q)
def test_question_routing(key,phrase):
    assert route(phrase)[0]=='question:'+key

# Test interruptions under two distinct pending writes, not just regexes.
@pytest.mark.parametrize('key,phrase',Q)
@pytest.mark.parametrize('phase',['booking','moving','cancelling'])
def test_interruptions_revoke_confirmation(c,key,phrase,phase):
    # Check that an interruption cannot accidentally approve a pending operation.
    if phase=='booking': ready(c)
    else:
        book(c)
        event(c,'reschedule to Sunday at 2 pm' if phase=='moving' else 'cancel my appointment',event_id='prepare')
    before=c.get('/demo/bookings').json()
    r=event(c,phrase,event_id='question').json()
    assert 'No calendar change made' in r['message'],r
    assert c.get('/demo/bookings').json()==before
    event(c,'yes',event_id='stale_yes')
    assert c.get('/demo/bookings').json()==before

@pytest.mark.parametrize('phrase',MOVES)
def test_more_move(c,phrase):
    b=book(c).json(); r=event(c,phrase,event_id='move').json(); assert r['status']=='rescheduling',r
    assert event(c,'Sun at half past two pm',event_id='time').json()['status']=='awaiting_reschedule_confirmation'
    assert c.get('/demo/bookings').json()[0]['start']==b['start']
    r=event(c,'yes',event_id='yes').json(); assert r['start']=='2027-01-03T11:30:00+00:00',r

@pytest.mark.parametrize('phrase',CANCELS)
def test_more_cancel(c,phrase):
    book(c); assert event(c,phrase,event_id='cancel').json()['status']=='awaiting_cancel_confirmation'
    assert len(c.get('/demo/bookings').json())==1
    assert event(c,'yes',event_id='confirm_cancel').json()['status']=='cancelled'

@pytest.mark.parametrize('phrase',AVAIL)
def test_more_avail(c,phrase):
    event(c,'My name is Alex, consultation')
    r=event(c,phrase,event_id='available').json();assert '1)' in r['message'],r
    assert event(c,'the second one',event_id='pick').json()['status']=='awaiting_confirmation'
    assert c.get('/demo/bookings').json()==[]

@pytest.mark.parametrize('phrase',STATUSES)
def test_more_status(c,phrase):
    book(c); assert 'current appointment' in event(c,phrase,event_id='status').json()['message']

@pytest.mark.parametrize('phrase,expected',[
('tmro at quarter past ten am','2027-01-02T07:15:00+00:00'),('Jan 3 at 2 thirty pm','2027-01-03T11:30:00+00:00'),
('Sun at quarter to two pm','2027-01-03T10:45:00+00:00'),('2moro at 10 oh 5 am','2027-01-02T07:05:00+00:00'),
('Sat at half past three pm','2027-01-02T12:30:00+00:00')])
def test_spoken_clock(c,phrase,expected):
    event(c,'My name is Alex, consultation'); r=event(c,phrase,event_id='time').json();assert r['start']==expected,r
    assert r['status']=='awaiting_confirmation'

@pytest.mark.parametrize('phrase',['Monday and Tuesday at 10 am','tomorrow 10:00 and 11:00','tomorrow at 10 am and 11 am','2027-01-03 or 2027-01-04 at 10 am','maybe tomorrow at 10 am','tomorrow at 10 am EST'])
def test_multiple_or_unknown_times(c,phrase):
    event(c,'My name is Alex, consultation');r=event(c,phrase,event_id='time').json();assert r['status']=='collecting',r
    event(c,'yes',event_id='yes');assert not c.get('/demo/bookings').json()

# Balanced deterministic combinations with varying names, services and dates.
@pytest.mark.parametrize('i',range(240))
def test_booking_combinations(c,i):
    # Generate varied deterministic booking cases with expected outcomes.
    service=SERVICES[i%3]; name=NAMES[(i//3)%len(NAMES)]; day=(NOW+timedelta(days=1+i%60)).date().isoformat(); time=f'{9+i%7}:00'
    assert event(c,OPENERS[(i//3)%len(OPENERS)].format(service=service)).json()['status']=='collecting'
    text=DETAILS[(i//7)%len(DETAILS)].format(name=name,date=day,time=time)
    r=event(c,text,event_id='details').json(); assert r['status']=='awaiting_confirmation',r
    assert name in r['message'] and service in r['message'] and day in r['message'],r
    assert not c.get('/demo/bookings').json()
    r=event(c,CONFIRMS[i%len(CONFIRMS)],event_id='yes').json(); assert r['status']=='booked',r
    assert len(c.get('/demo/bookings').json())==1

@pytest.mark.parametrize('phrase,expected',[
    ('move it 30 minutes later','2027-01-02T10:30:00+00:00'),('one hour earlier','2027-01-02T09:00:00+00:00'),
    ('same time tomorrow','2027-01-03T10:00:00+00:00'),('same time next week','2027-01-09T10:00:00+00:00'),
    ('change my appointment by two hours later','2027-01-02T12:00:00+00:00')])
def test_relative_move(c,phrase,expected):
    b=book(c).json();r=event(c,phrase,event_id='move').json();assert r['status']=='awaiting_reschedule_confirmation',r
    assert c.get('/demo/bookings').json()[0]['start']==b['start']
    r=event(c,'yes',event_id='yes').json();assert r['start']==expected,r

def test_relative_without_booking(c):
    ready(c);r=event(c,'one hour earlier',event_id='move').json();assert r['status']=='collecting'
    event(c,'yes',event_id='yes');assert not c.get('/demo/bookings').json()

def test_scenario_library(c):
    r=c.get('/demo/scenarios'); assert r.status_code==200 and len(r.json()['questions'])==25
    assert 'Conversation scenario library' in c.get('/').text
