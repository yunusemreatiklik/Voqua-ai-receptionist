"""Replay generated dialogue records through actual local FastAPI endpoint.
One isolated database per scenario; no Cal.com or model calls. Records
assert status at every turn and final booking count, not NLU accuracy.
"""
import argparse, collections, gzip, json, tempfile, time
from datetime import datetime
from pathlib import Path
from fastapi.testclient import TestClient
from app.main import create_app

def run(path,limit,stride):
    start=time.perf_counter(); stats=collections.defaultdict(lambda:{'passed':0,'failed':0});failures=[];total=turns=0
    # Isolate the evaluation database and stream compressed or plain JSONL.
    with tempfile.TemporaryDirectory() as root, (gzip.open(path,'rt',encoding='utf-8') if str(path).endswith('.gz') else open(path,encoding='utf-8')) as f:
        # Select scenarios using the requested stride and limit.
        for i,line in enumerate(f):
            if i%stride:continue
            if total>=limit:break
            r=json.loads(line);total+=1;now=datetime.fromisoformat(r['clock'].replace('Z','+00:00'));db=Path(root)/'case.sqlite3';db.unlink(missing_ok=True)
            problems=[]
            with TestClient(create_app(db_path=db,mode='local',clock=lambda:now,tz=r['timezone'])) as client:
                for j,turn in enumerate(r['turns']):
                    response=client.post('/webhooks/inbound-call',json={'call_id':'sample','event_id':f'e{j}','caller_number':'+12025550101','transcript':turn['text']});turns+=1
                    actual=response.json().get('status') if response.status_code==200 else f'HTTP {response.status_code}'
                    if actual!=turn['expect']:problems.append({'turn':j+1,'expected':turn['expect'],'actual':actual,'text':turn['text']});break
                got=len(client.get('/demo/bookings').json()); expected=r['expected_final_booking_count']
                if got!=expected:problems.append({'expected_booking_count':expected,'actual_booking_count':got})
            stats[r['family']]['failed' if problems else 'passed']+=1
            if problems and len(failures)<50: failures.append({'id':r['id'],'family':r['family'],'problems':problems})
    # Aggregate results by scenario family and report failed cases.
    passed=sum(v['passed'] for v in stats.values());return {'scenarios':total,'passed':passed,'failed':total-passed,'http_turns':turns,'seconds':round(time.perf_counter()-start,2),'stride':stride,'by_family':dict(stats),'failure_examples':failures,'scope':'generated scenarios, local SQLite, actual HTTP in-process, not independent natural language accuracy'}

def main():
    p=argparse.ArgumentParser();p.add_argument('--input',default='research/sample/synthetic-100k.jsonl.gz');p.add_argument('--limit',type=int,default=1000);p.add_argument('--stride',type=int,default=97);p.add_argument('--output',default='data/corpus/replay-report.json');a=p.parse_args()
    if a.limit<1 or a.stride<1:p.error('limit/stride must be positive')
    result=run(a.input,a.limit,a.stride);out=Path(a.output);out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(result,indent=2),encoding='utf-8'); print(json.dumps({k:v for k,v in result.items() if k not in ('by_family','failure_examples')},indent=2));raise SystemExit(bool(result['failed']))
if __name__=='__main__':main()
