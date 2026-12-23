"""Build synthetic multi-turn regression records. No padding or raw user data.
Records are generated, not independent real conversations or a training dataset.
Run from project root: python -m research.build_corpus --rows 100000
"""
import argparse, gzip, json, math
from datetime import date,timedelta
from pathlib import Path
from .scenarios import QUESTIONS, MOVES, CANCELS, AVAIL, STATUSES, SERVICES,NAMES,OPENERS,DETAILS,CONFIRMS

FOLLOWUPS=[('book',None), *[('move',x) for x in MOVES], *[('cancel',x) for x in CANCELS], *[('availability',x) for x in AVAIL], *[('status',x) for x in STATUSES], *[('question:'+k,x) for k,ps in QUESTIONS.items() for x in ps]]
RADICES=(len(FOLLOWUPS),len(SERVICES),len(NAMES),len(OPENERS),len(DETAILS),60,16,len(CONFIRMS),2)
SPACE=math.prod(RADICES)
STEP=1000003
while math.gcd(STEP,SPACE)!=1: STEP+=2

def record(index):
    # Permutation across the Cartesian space, so the first small sample covers
    # many families. Index is unique in a run; not a claim of semantic independence.
    # Use mixed-radix indexing to select combinations of scenario parameters.
    n=(index*STEP)%SPACE; a=[]
    for radix in RADICES: a.append(n%radix);n//=radix
    f,s,nm,o,d,day,clock,y,phase=a
    kind,utterance=FOLLOWUPS[f];service=SERVICES[s]; name=NAMES[nm]; date0=date(2027,1,2)+timedelta(days=day); hour,minute=9+clock//2,30*(clock%2)
    # Construct a synthetic dialogue with explicit expected states.
    turns=[{'text':OPENERS[o].format(service=service),'expect':'collecting'}, {'text':DETAILS[d].format(name=name,date=date0.isoformat(),time=f'{hour:02}:{minute:02}'),'expect':'awaiting_confirmation'}]
    if kind.startswith('question:') and phase==0:
        turns += [{'text':utterance,'expect':'collecting'},{'text':'yes','expect':'collecting'}]
        final=0
    else:
        turns += [{'text':CONFIRMS[y],'expect':'booked'}];final=1
        if kind=='move':
            new_day=date0+timedelta(days=1);turns += [{'text':utterance,'expect':'rescheduling'},{'text':f'{new_day.isoformat()} at {hour:02}:{minute:02}','expect':'awaiting_reschedule_confirmation'},{'text':'yes' if phase else 'no','expect':'booked'}]
        elif kind=='cancel':
            turns += [{'text':utterance,'expect':'awaiting_cancel_confirmation'},{'text':'yes' if phase else 'no','expect':'cancelled' if phase else 'booked'}];final=0 if phase else 1
        elif kind=='availability': turns += [{'text':utterance,'expect':'rescheduling'}]
        elif kind=='status' or kind.startswith('question:'): turns += [{'text':utterance,'expect':'booked'}]
    return {'id':f'syn-{index:09d}','source':'generated-v3','family':kind,'clock':'2027-01-01T08:00:00Z','timezone':'Europe/Istanbul','turns':turns,'expected_final_booking_count':final}

def main():
    p=argparse.ArgumentParser();p.add_argument('--rows',type=int,default=100000);p.add_argument('--out',default='data/corpus/synthetic.jsonl.gz');p.add_argument('--plain',action='store_true');p.add_argument('--max-gb',type=float,default=20);a=p.parse_args()
    # Reject invalid corpus size or storage budgets before writing.
    if not 1<=a.rows<=SPACE or not 0<a.max_gb<=20: p.error('Invalid row count or budget (max 20 GB)')
    path=Path(a.out);path.parent.mkdir(parents=True,exist_ok=True); tmp=path.with_name(path.name+'.part'); written=count=0
    from shutil import disk_usage
    # Enforce both the requested storage budget and a free-space reserve.
    budget=min(int(a.max_gb*1e9),max(0,disk_usage(path.parent).free-2_000_000_000))
    with (open(tmp,'wb') if a.plain else gzip.open(tmp,'wb',compresslevel=5)) as fp:
        for i in range(a.rows):
            line=(json.dumps(record(i),ensure_ascii=False,separators=(',',':'))+'\n').encode()
            # Budget based on uncompressed bytes; gzip is smaller.
            if written+len(line)>budget: break
            fp.write(line);written+=len(line);count+=1
    tmp.replace(path);print(json.dumps({'records':count,'uncompressed_bytes':written,'file_bytes':path.stat().st_size,'path':str(path),'space':SPACE,'synthetic':True},indent=2))
if __name__=='__main__':main()
