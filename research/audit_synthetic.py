"""Cheap all-record language audit; not full HTTP replay, not independent accuracy."""
import argparse,gzip,json,time,collections
from datetime import datetime
from zoneinfo import ZoneInfo
from pathlib import Path
from app.coverage import route, conflicting_details
from app.language import collect

EXPECTED={'move':'reschedule','cancel':'cancel','availability':'availability','status':'status'}

def main():
    p=argparse.ArgumentParser();p.add_argument('--input',default='research/sample/synthetic-100k.jsonl.gz');p.add_argument('--output',default='data/corpus/language-audit.json');a=p.parse_args()
    count=collections.Counter();fail=[];started=time.perf_counter()
    # Use a fixed clock and timezone so generated test cases are repeatable.
    zone=ZoneInfo('Europe/Istanbul');now=datetime.fromisoformat('2027-01-01T08:00:00+00:00')
    # Stream the compressed corpus one record at a time instead of loading it all.
    with gzip.open(a.input,'rt',encoding='utf-8') as fp:
        for line in fp:
            r=json.loads(line);turns=r['turns'];err=[]
            action,text=route(turns[0]['text']);state=collect({},text,now,zone)
            if action!='details' or state.get('service') not in ('consultation','haircut','follow-up'):err.append('opener')
            action,text=route(turns[1]['text']);state=collect(state,text,now,zone)
            if action!='details' or conflicting_details(text) or not all(state.get(k) for k in ('name','service','start')):err.append('details')
            family=r['family'];idx=2 if turns[2]['expect']=='collecting' else 3
            if family!='book' and idx<len(turns):
                action,_=route(turns[idx]['text']);expected=EXPECTED.get(family,family)
                if action!=expected:err.append('followup')
            count['failed' if err else 'passed']+=1
            if err and len(fail)<25:fail.append({'id':r['id'],'issues':err,'family':family})
    # Write aggregate results and a bounded set of failures for inspection.
    result={'records':sum(count.values()),**count,'seconds':round(time.perf_counter()-started,2),'failures':fail,'scope':'routing and presence of slots on generated records; no HTTP calls, no external or real-model accuracy claim'}
    path=Path(a.output);path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(result,indent=2),encoding='utf-8');print(json.dumps(result,indent=2));raise SystemExit(bool(count['failed']))
if __name__=='__main__':main()
