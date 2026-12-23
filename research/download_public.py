"""Opt-in public research data acquisition, capped at 20 decimal GB on disk.
No credentials, no calendar calls, no training. Audio is evaluation-only.
Public endpoints may move or rate limit; the manifest records actual outcomes.
"""
import argparse, hashlib, json, shutil, urllib.request, urllib.parse, time, http.client
from pathlib import Path

TEXT=[
 ('clinc','https://raw.githubusercontent.com/clinc/oos-eval/master/data/data_full.json','clinc.json'),
 ('sgd','https://codeload.github.com/google-research-datasets/dstc8-schema-guided-dialogue/zip/refs/heads/master','sgd.zip'),
 ('taskmaster','https://codeload.github.com/google-research-datasets/Taskmaster/zip/refs/heads/master','taskmaster.zip'),
 ('presto','https://storage.googleapis.com/gresearch/presto/presto_v1.zip','presto.zip'),
]
HF='https://huggingface.co'; REPO='apptek-com/apptek_callcenter_dialogues'

def open_url(url):
    return urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Voqua-candidate-research/3.0'}),timeout=60)

def sha(path):
    # Compute a file checksum by reading bounded chunks.
    h=hashlib.sha256()
    with path.open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''): h.update(b)
    return h.hexdigest()

def hf_files():
    # Single long-form test subset, not duplicate diarization/shortform audio.
    # Resolve the dataset to a fixed revision before listing its files.
    with open_url(f'{HF}/api/datasets/{REPO}') as f: revision=json.load(f)['sha']
    base=f'{HF}/datasets/{REPO}/resolve/{revision}/'
    yield 'apptek',base+'README.md','apptek/README.md',None
    yield 'apptek',base+'metadata.jsonl','apptek/metadata.jsonl',None
    url=f'{HF}/api/datasets/{REPO}/tree/{revision}/test?recursive=true&expand=false'
    from collections import defaultdict, deque
    # Group files by accent and follow only valid pagination URLs.
    groups=defaultdict(deque)
    while url:
        with open_url(url) as r:
            items=json.load(r);links=r.headers.get('Link','')
        for it in items:
            path=it.get('path','')
            if it.get('type')=='file' and path.startswith('test/') and path.lower().endswith(('.wav','.flac','.mp3','.parquet')):
                groups[path.split('/')[1]].append(('apptek',base+urllib.parse.quote(path,safe='/'),'apptek/'+path,it.get('size')))
        import re
        m=re.search(r'<([^>]+)>;\s*rel="next"',links);url=m[1] if m else None
        if url and urllib.parse.urlparse(url).netloc!='huggingface.co': raise ValueError('Invalid pagination host')
    # Round robin across accent directories to avoid consuming the entire
    # budget on the alphabetically first accent.
    # Iterate through accent groups in round-robin order.
    while any(groups.values()):
        for accent in sorted(groups):
            if groups[accent]: yield groups[accent].popleft()

def run(out,limit,audio):
    out.mkdir(parents=True,exist_ok=True); ledger=out/'manifest.jsonl'
    def emit(obj):
        obj['time_utc']=time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()); print(json.dumps(obj,ensure_ascii=False),flush=True)
        with ledger.open('a',encoding='utf-8') as f:f.write(json.dumps(obj,ensure_ascii=False)+'\n')
    used=sum(p.stat().st_size for p in out.rglob('*') if p.is_file())
    def fetch(src,url,rel,size=None):
        nonlocal used
        path=out/rel
        # Keep every destination inside the requested dataset directory.
        if not path.resolve().is_relative_to(out.resolve()):raise ValueError('Invalid destination')
        path.parent.mkdir(parents=True,exist_ok=True)
        if path.exists():
            emit({'source':src,'file':rel,'status':'existing','bytes':path.stat().st_size,'sha256':sha(path)});return
        # Limit each download using the configured budget and free disk space.
        available=min(limit-used-1_000_000,shutil.disk_usage(out).free-2_000_000_000)
        if available<1 or (size is not None and size>available):return
        # Write to a temporary file and record the checksum before completion.
        part=path.with_name(path.name+'.part');n=0;h=hashlib.sha256()
        try:
            with open_url(url) as r,part.open('wb') as f:
                declared=r.headers.get('Content-Length');declared=int(declared) if declared and declared.isdigit() else None
                if declared is not None and declared>available:raise ValueError('File exceeds remaining budget')
                for b in iter(lambda:r.read(1024*1024),b''):
                    if n+len(b)>available:raise ValueError('Budget exceeded')
                    f.write(b);h.update(b);n+=len(b)
            if (declared is not None and n!=declared) or (size is not None and n!=size):raise ValueError('Incomplete file')
            part.replace(path);used+=n;emit({'source':src,'url':url,'file':rel,'status':'downloaded','bytes':n,'sha256':h.hexdigest()})
        except (OSError,ValueError,http.client.HTTPException) as e:
            part.unlink(missing_ok=True);emit({'source':src,'url':url,'file':rel,'status':'failed','error':str(e)[:300]})
    # Download public text sources; audio downloads are optional.
    for src,url,path in TEXT:fetch(src,url,path)
    if audio:
        try:
            for src,url,path,size in hf_files():
                if limit-used<5_000_000:break
                fetch(src,url,path,size)
        except (OSError,ValueError,KeyError) as e:emit({'source':'apptek','status':'failed','error':str(e)[:300]})
    print(json.dumps({'total_data_bytes':used,'budget_bytes':limit,'manifest':str(ledger)},indent=2))

def main():
    p=argparse.ArgumentParser();p.add_argument('--max-gb',type=float,default=20);p.add_argument('--out',default='data/public');p.add_argument('--include-audio',action='store_true');a=p.parse_args()
    if not 0<a.max_gb<=20:p.error('Use a positive budget no larger than 20 GB')
    run(Path(a.out),int(a.max_gb*1e9),a.include_audio)
if __name__=='__main__':main()
