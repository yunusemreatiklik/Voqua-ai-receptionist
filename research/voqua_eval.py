"""Local V3 research extension. No calendar calls, no original data changes.
Sources: CLINC oos-eval (official splits), AppTek callcenter dialogues (test only).
Run from the V3 root. Outputs stay under data/research_eval/.
"""
import argparse, collections, hashlib, json, re, time, unicodedata, wave
from pathlib import Path

ROOT = Path('data/public')
OUT = Path('data/research_eval')

def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    # Write reports through a temporary file to avoid leaving partial JSON.
    tmp = path.with_suffix(path.suffix+'.tmp')
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')
    tmp.replace(path)

def digest(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()

def norm(text):
    return ' '.join(unicodedata.normalize('NFKC', text).casefold().split())

def read_jsonl(path):
    with path.open(encoding='utf-8-sig') as f:
        for n, line in enumerate(f, 1):
            if line.strip():
                try: yield json.loads(line)
                except ValueError as e: raise ValueError(f'{path}: invalid JSON line {n}') from e

def match():
    metadata = ROOT/'apptek/metadata.jsonl'
    rows = list(read_jsonl(metadata))
    # Index reference transcripts by accent and audio filename.
    by_key = collections.defaultdict(list)
    invalid = 0
    for r in rows:
        if not isinstance(r, dict): invalid += 1; continue
        accent, fn, text = (r.get(k) for k in ('accent','file_name','text'))
        if not all(isinstance(x, str) and x.strip() for x in (accent,fn,text)):
            invalid += 1; continue
        base = fn.replace('\\','/').rsplit('/',1)[-1]
        by_key[(accent.casefold(),base.casefold())].append(r)
    matches, missing, ambiguous, duration_warnings = [], [], [], []
    used = set(); counts = collections.Counter(); total_seconds=0
    # Match recordings to metadata and reject missing or duplicate matches.
    for p in sorted((ROOT/'apptek/test').rglob('*.wav')):
        rel = p.relative_to(ROOT).as_posix()
        accent = p.relative_to(ROOT/'apptek/test').parts[0]
        key = (accent.casefold(),p.name.casefold())
        candidates = by_key.get(key, [])
        if not candidates: missing.append(rel); continue
        if len(candidates) != 1 or key in used: ambiguous.append(rel); continue
        r = candidates[0]
        # Check the audio duration against the metadata before accepting it.
        with wave.open(str(p),'rb') as w:
            seconds = w.getnframes()/w.getframerate()
        if seconds <= 0: raise ValueError(f'Empty WAV: {rel}')
        ref_sec = r.get('audio_length_s')
        if isinstance(ref_sec,(int,float)) and abs(seconds-ref_sec)>max(1,seconds*.02):
            duration_warnings.append({'file':rel,'wav_seconds':seconds,'metadata_seconds':ref_sec})
        used.add(key); counts[accent]+=1; total_seconds+=seconds
        matches.append({'file':rel,'accent':accent,'domain':r.get('domain'),'role':r.get('role'),
                        'seconds':seconds,'reference':r['text'],'reference_id':r.get('id')})
    result = {'metadata_rows':len(rows),'invalid_metadata_rows':invalid,'audio_files':len(matches)+len(missing)+len(ambiguous),
              'matched_files':len(matches),'unmatched_audio':missing,'ambiguous_audio':ambiguous,
              'metadata_rows_not_matched':len(rows)-len(matches),'matched_hours':round(total_seconds/3600,3),
              'matches_by_accent':dict(counts),'duration_warnings':duration_warnings,
              'match_policy':'exact case-insensitive accent and basename; duplicate references excluded'}
    write_json(OUT/'matches.json',matches); write_json(OUT/'match_report.json',result)
    print(json.dumps(result,indent=2),flush=True)
    return matches

def train():
    import joblib, sklearn
    from sklearn.pipeline import Pipeline, FeatureUnion
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.svm import LinearSVC
    from sklearn.dummy import DummyClassifier
    from sklearn.metrics import accuracy_score, f1_score, classification_report
    # Load the official CLINC splits and their out-of-scope examples.
    path=ROOT/'clinc.json'; data=json.loads(path.read_text(encoding='utf-8-sig'))
    def split(a,b):
        return [(str(x),str(y)) for x,y in data[a]+data[b]]
    tr, va, te = split('train','oos_train'),split('val','oos_val'),split('test','oos_test')
    # Remove normalized duplicates across partitions from earlier splits; leave official test intact.
    testkeys={norm(x) for x,y in te}; valkeys={norm(x) for x,y in va}
    cleantr=[(x,y) for x,y in tr if norm(x) not in testkeys|valkeys]
    cleanva=[(x,y) for x,y in va if norm(x) not in testkeys]
    if not cleantr or not cleanva or not te: raise ValueError('Empty split')
    # Create the training inputs and labels after removing cross-split duplicates.
    X,y=zip(*cleantr)
    # Combine word and character TF-IDF features with a LinearSVC classifier.
    pipe=Pipeline([('features',FeatureUnion([
        ('word',TfidfVectorizer(ngram_range=(1,2),min_df=2,sublinear_tf=True,max_features=60000)),
        ('char',TfidfVectorizer(analyzer='char_wb',ngram_range=(3,5),min_df=2,sublinear_tf=True,max_features=90000))])),
        ('clf',LinearSVC(C=1.0,dual='auto',random_state=42,max_iter=5000))])
    print('Training TF-IDF + LinearSVC...',flush=True); t=time.perf_counter(); pipe.fit(X,y); elapsed=time.perf_counter()-t
    # Compare against a majority-class baseline rather than reporting accuracy alone.
    dummy=DummyClassifier(strategy='most_frequent').fit(X,y)
    def score(rows):
        # Predict the evaluation labels and measure accuracy, macro F1 and OOS metrics.
        xs,ys=zip(*rows); t=time.perf_counter(); pred=pipe.predict(xs); latency=time.perf_counter()-t
        report=classification_report(ys,pred,output_dict=True,zero_division=0)
        ins=[i for i,v in enumerate(ys) if v!='oos']
        return {'samples':len(rows),'accuracy':accuracy_score(ys,pred),'macro_f1':f1_score(ys,pred,average='macro',zero_division=0),
                'in_scope_accuracy':sum(pred[i]==ys[i] for i in ins)/len(ins) if ins else None,
                'oos_precision':report.get('oos',{}).get('precision'),'oos_recall':report.get('oos',{}).get('recall'),
                'oos_f1':report.get('oos',{}).get('f1-score'),'majority_baseline_accuracy':accuracy_score(ys,dummy.predict(xs)),
                'batch_inference_seconds':latency,'per_class':report}
    # Save the fitted pipeline and report the validation and test metrics separately.
    val=score(cleanva); test=score(te)
    OUT.mkdir(parents=True,exist_ok=True); joblib.dump(pipe,OUT/'clinc_intent.joblib',compress=3)
    result={'dataset_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'sklearn_version':sklearn.__version__,
            'model':'word+character TF-IDF / LinearSVC (fixed C=1.0)','train_samples':len(cleantr),
            'train_removed_cross_split_overlap':len(tr)-len(cleantr),'validation_removed_test_overlap':len(va)-len(cleanva),
            'train_labels':len(set(y)),'training_seconds':elapsed,'validation':val,'test':test,
            'warning':'CLINC benchmark only; no claim of Voqua task success. AppTek test data not used for training. Not connected to booking engine.'}
    write_json(OUT/'intent_report.json',result)
    print(json.dumps({**{k:v for k,v in result.items() if k not in ('validation','test')},'validation':{k:v for k,v in val.items() if k!='per_class'},'test':{k:v for k,v in test.items() if k!='per_class'}},indent=2),flush=True)

def words(s):
    # Simple fixed normalizer, not the official ASR leaderboard normalizer.
    s=unicodedata.normalize('NFKC',s).casefold().replace('’',"'")
    return ' '.join(re.findall(r"[^\W_]+(?:'[^\W_]+)*",s,flags=re.UNICODE))

def asr(model_name, per_accent, matches_file=None, local_files_only=True):
    import random
    from faster_whisper import WhisperModel
    from jiwer import process_words
    from importlib.metadata import version
    from .asr_compat import check_decoder
    check_decoder()
    # Read matched recordings and group them by accent for balanced sampling.
    rows=json.loads((Path(matches_file) if matches_file else OUT/'matches.json').read_text(encoding='utf-8-sig'))
    groups=collections.defaultdict(list)
    for r in rows: groups[r['accent']].append(r)
    # Use a fixed random seed so the same pilot subset can be reproduced.
    rng=random.Random(42); selected=[]
    for a, group in sorted(groups.items()):
        group=sorted(group,key=lambda r:r['file']); rng.shuffle(group)
        selected.extend(group if per_accent==0 else group[:per_accent])
    if not selected: raise ValueError('No matched audio')
    # Store scores per model/config; same manifest/reference and WAV identity required to reuse.
    config={'model':model_name,'device':'cpu','compute_type':'int8','beam_size':1,'language':'en','vad_filter':True,'normalizer':'simple-v1','cpu_threads':4,
            'faster_whisper':version('faster-whisper'),'pyav':version('av'),
            'ctranslate2':version('ctranslate2'),'jiwer':version('jiwer'),
            'local_files_only':local_files_only}
    # Key cached evaluations by model settings and input identity.
    ident=digest(json.dumps(config,sort_keys=True))[:12]; cache=OUT/f'asr_{ident}'
    cache.mkdir(parents=True,exist_ok=True)
    model=None; results=[]; errors=[]
    for i,r in enumerate(selected,1):
        try:
            # Reject paths outside the data root and identify the exact input file.
            p=(ROOT/r['file']).resolve()
            if not p.is_relative_to(ROOT.resolve()):
                raise ValueError('Audio path escapes data root')
            st=p.stat()
            key=digest(json.dumps([r['file'],st.st_size,st.st_mtime_ns,r['reference'],config],sort_keys=True))
            checkpoint=cache/(key+'.json')
        except (OSError,ValueError) as e:
            errors.append({'file':r['file'],'error':str(e)[:500]})
            print(f'ASR missing/invalid audio {r["file"]}: {e}',flush=True)
            continue
        try:
            # Reuse a verified checkpoint or lazily load the model and transcribe the sample.
            if checkpoint.exists(): result=json.loads(checkpoint.read_text(encoding='utf-8'))
            else:
                ref=words(r['reference'])
                if not ref: raise ValueError('Empty normalized reference')
                if model is None: model=WhisperModel(model_name,device='cpu',compute_type='int8',cpu_threads=4,num_workers=1,local_files_only=local_files_only)
                t=time.perf_counter()
                segments,_=model.transcribe(str(p),language='en',beam_size=1,vad_filter=True,condition_on_previous_text=False)
                hyp=' '.join(seg.text for seg in segments); elapsed=time.perf_counter()-t
                # Compute word error rate from substitutions, deletions and insertions.
                m=process_words(ref,words(hyp))
                n=m.hits+m.substitutions+m.deletions
                result={'file':r['file'],'accent':r['accent'],'seconds':r['seconds'],'reference_words':n,'edits':m.substitutions+m.deletions+m.insertions,
                        'substitutions':m.substitutions,'deletions':m.deletions,'insertions':m.insertions,'inference_seconds':elapsed,'wer':m.wer}
                write_json(checkpoint,result)
            results.append(result); print(f'ASR {i}/{len(selected)} {r["accent"]} WER={result["wer"]:.3f}',flush=True)
        except Exception as e:
            errors.append({'file':r['file'],'error':str(e)[:500]}); print(f'ASR ERROR {r["file"]}: {e}',flush=True)
            if model is None: break
    # Aggregate edit counts and audio duration rather than averaging per-file WER.
    def aggregate(rs):
        n=sum(r['reference_words'] for r in rs); s=sum(r['seconds'] for r in rs); t=sum(r['inference_seconds'] for r in rs)
        return {'files':len(rs),'reference_words':n,'wer':sum(r['edits'] for r in rs)/n if n else None,'audio_seconds':s,'inference_seconds':t,'real_time_factor':t/s if s else None}
    # Report incomplete runs and per-accent results without hiding errors.
    report={'config':config,'selected_files':len(selected),'complete':len(results)==len(selected),'errors':errors,'overall':aggregate(results),
            'by_accent':{a:aggregate([r for r in results if r['accent']==a]) for a in sorted(groups)},'sample_policy':'seed 42, fixed random order within accent; zero means all','warning':'Input manifest only; simple WER normalization, not official leaderboard WER; pilot is not representative of all calls.'}
    write_json(OUT/f'asr_report_{ident}.json',report); print(json.dumps(report,indent=2),flush=True)
    return report

def main():
    global ROOT, OUT
    ap=argparse.ArgumentParser(); ap.add_argument('stage',choices=['match','train','asr','all'])
    ap.add_argument('--model',default='base.en'); ap.add_argument('--per-accent',type=int,default=1)
    ap.add_argument('--data-root',type=Path,default=ROOT)
    ap.add_argument('--output-dir',type=Path,default=OUT)
    ap.add_argument('--matches-file',type=Path)
    ap.add_argument('--allow-model-download',action='store_true',help='Explicitly allow downloading missing model weights')
    a=ap.parse_args(); ROOT=a.data_root; OUT=a.output_dir
    if a.per_accent<0: ap.error('per-accent must be >=0')
    if a.stage in ('match','all'): match()
    if a.stage in ('train','all'): train()
    if a.stage=='asr':
        report=asr(a.model,a.per_accent,a.matches_file,not a.allow_model_download)
        if not report['complete']: raise SystemExit(1)

if __name__=='__main__': main()
