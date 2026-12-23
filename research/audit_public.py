"""Read downloaded dialogue text locally, report aggregate routing coverage only.
No calendar calls, no training, no verbatim corpus exports.
"""
import argparse, collections, json, zipfile
from pathlib import Path
from app.coverage import route

def texts(obj):
    # Walk nested transcript records and yield supported text fields.
    if isinstance(obj,list):
        for x in obj:
            if isinstance(x,dict): yield from texts(x)
    elif isinstance(obj,dict):
        for k in ('turns','utterances'):
            if k in obj and isinstance(obj[k],list):
                for t in obj[k]:
                    if isinstance(t,dict) and str(t.get('speaker','')).lower() in ('user','human','customer'):
                        val=t.get('utterance',t.get('text'))
                        if isinstance(val,str):yield val
        if isinstance(obj.get('inputs'),str) and str(obj.get('metadata',{}).get('locale','')).startswith('en'):
            yield obj['inputs']

def source_rows(path):
    # Handle CLINC JSON splits separately from archived dialogue datasets.
    if path.name=='clinc.json':
        with path.open(encoding='utf-8') as f: obj=json.load(f)
        for k in ('test','oos_test','val','oos_val'):
            for r in obj.get(k,[]):
                if isinstance(r,list) and r and isinstance(r[0],str):yield r[0]
    elif path.suffix=='.zip':
        with zipfile.ZipFile(path) as z:
            for item in z.infolist():
                name=item.filename.lower()
                if not name.endswith(('.json','.jsonl')):continue
                # Avoid duplicates and training examples where the source supplies splits.
                if 'presto' in path.name and not name.endswith('presto_test.jsonl'):continue
                if 'sgd' in path.name and ('/test/' not in name or 'dialogues_' not in name):continue
                if 'taskmaster' in path.name and not ('/data/' in name or name.endswith(('self-dialogs.json','woz-dialogs.json'))):continue
                with z.open(item) as f:
                    if name.endswith('.jsonl'):
                        for line in f:
                            try:yield from texts(json.loads(line))
                            except (ValueError,UnicodeError):continue
                    elif item.file_size<=64*1024*1024:
                        try:yield from texts(json.load(f))
                        except (ValueError,UnicodeError):continue

def main():
    p=argparse.ArgumentParser();p.add_argument('--root',default='data/public');p.add_argument('--limit-per-source',type=int,default=50000);a=p.parse_args();reports=[]
    # Scan public data files and aggregate rule-based routing results.
    for file in sorted(Path(a.root).glob('*')):
        if file.suffix not in ('.json','.zip'):continue
        count=collections.Counter();n=0
        try:
            for text in source_rows(file):
                if not text or len(text)>1000:continue
                label,_=route(text);count[label]+=1;n+=1
                if n>=a.limit_per_source:break
            reports.append({'file':file.name,'utterances_routed':n,'distribution':dict(count),'metric':'coverage only; labels not independently adjudicated'})
        # Record unreadable data as failures instead of silently discarding them.
        except (OSError,ValueError,zipfile.BadZipFile) as e:reports.append({'file':file.name,'error':str(e)})
    result={'reports':reports,'warning':'No claim of intent accuracy; no real appointments; audio not processed.'}
    out=Path(a.root)/'routing_audit.json';out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(result,indent=2),encoding='utf-8');print(json.dumps(result,indent=2))
if __name__=='__main__':main()
