from concurrent.futures import ThreadPoolExecutor
from fastapi.testclient import TestClient
from app.main import create_app
from test_booking import NOW, PHONE, START, event, ready

def test_local_host_and_origin_boundaries(tmp_path):
    # Exercise browser host and origin restrictions for the loopback demo.
    client=TestClient(create_app(tmp_path/'demo.db', mode='local', clock=lambda: NOW))
    data={'call_id':'c','event_id':'e','caller_number':PHONE,'transcript':'hello'}
    assert client.get('/health',headers={'Host':'attacker.invalid'}).status_code==400
    assert client.post('/webhooks/inbound-call',json=data,headers={'Origin':'https://attacker.invalid'}).status_code==403
    assert client.post('/webhooks/inbound-call',json=data,headers={'Origin':'null'}).status_code==403
    assert client.post('/webhooks/inbound-call',json=data,headers={'Sec-Fetch-Site':'cross-site'}).status_code==403
    r=client.post('/webhooks/inbound-call',json=data,headers={'Origin':'http://testserver'})
    assert r.status_code==200 and r.json()['turn']==1
    assert r.headers['Cache-Control']=='no-store'
    assert r.headers['X-Content-Type-Options']=='nosniff'
    assert client.get('/demo/bookings').json()==[]

def test_concurrent_confirmation_only_one_booking(tmp_path):
    # Verify that simultaneous confirmation requests cannot create two bookings.
    client=TestClient(create_app(tmp_path/'demo.db',mode='local',clock=lambda:NOW))
    ready(client,'a',START); ready(client,'b',START)
    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes=list(pool.map(lambda cid: event(client,'yes',call=cid,event_id='confirm').json()['status'], ['a','b']))
    assert sorted(outcomes)==['booked','collecting']
    assert len(client.get('/demo/bookings').json())==1
