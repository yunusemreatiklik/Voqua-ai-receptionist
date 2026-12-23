import io,json,gzip
from research.build_corpus import record, SPACE
from research.audit_public import source_rows
from research import download_public

def test_corpus_mixed_radix():
    # Check the deterministic corpus generator without collecting real conversations.
    rows=[record(i) for i in range(2000)]
    assert len({r['id'] for r in rows})==2000
    assert len({r['family'] for r in rows})>=25
    assert all(r['source']=='generated-v3' and r['turns'] for r in rows)
    assert SPACE>100000

def test_clinc_audit_fixture(tmp_path):
    p=tmp_path/'clinc.json';p.write_text(json.dumps({'train':[['training','irrelevant']], 'test':[['test question','label']], 'oos_test':[['out of scope','oos']]}))
    assert list(source_rows(p))==['test question','out of scope']

def test_download_budget_and_manifest(tmp_path,monkeypatch):
    # Use mocked downloads to verify storage limits and manifest behavior.
    class R(io.BytesIO):
        headers={'Content-Length':'5'}
    monkeypatch.setattr(download_public,'TEXT',[('sample','https://example.invalid/file','small.json')]);monkeypatch.setattr(download_public,'open_url',lambda url:R(b'abcde'))
    download_public.run(tmp_path,2_000_000,False)
    assert (tmp_path/'small.json').read_bytes()==b'abcde'
    manifest=json.loads((tmp_path/'manifest.jsonl').read_text().splitlines()[0]);assert manifest['status']=='downloaded' and len(manifest['sha256'])==64
