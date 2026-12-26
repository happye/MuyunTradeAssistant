"""Reproduce actual public-report numeric verification without network or state writes."""
from pathlib import Path
from src.core import cash_numeric_verification as n
from src.core.cash_source_qualification import _supplier_checks
from src.core.cash_material_intake import _document
import hashlib,json
blobs={};descriptors=[]
for p in Path('tests/artifacts/probe_fin_semantics_raw/raw').glob('*.json'):
    raw=p.read_bytes();d=json.loads(raw);c=d.get('content',{});m=d.get('metadata',{})
    if m.get('stock_code')=='600519' and c.get('period_end') in ('2023-03-31','2024-03-31') and c.get('metric') in ('netProfit','CFOToNP'):
        digest=hashlib.sha256(raw).hexdigest();blobs[digest]=raw;descriptors.append({'blob_sha256':digest,'status':'LOCAL_PAYLOAD_CHECKED'})
assert len(descriptors)==4
for fn,ids,expected in [(Path('tests/artifacts/g4_original_pilot/600519_2023Q1.pdf'),[0,6,7,8,9],'70cc980307009fad33d485d6bd570dc1e7f03507b5e13dc56d7fad652d8d7f73'),(Path('tests/artifacts/k3_original_pilot/600519_2024Q1.pdf'),[0,7,8,9,10],'b706e237e25ff54a0bde7070a13b019a5e1eec7f412eb9d0baf33e750a7c32e2')]:
    data=fn.read_bytes();assert hashlib.sha256(data).hexdigest()==expected
    pages=n._extract_pdf(data,ids);rows,gaps,year=n._parse(pages,'600519',partial=True)
    print(fn,expected,year,gaps,_document('\n'.join(p['text'] for p in pages),'600519'),rows)
    assert not gaps and len(rows)==4
    print(_supplier_checks({'suppliers':descriptors},blobs,rows,'600519'))
    print('ROE raw line',pages[0]['text'].splitlines()[35])
    for period in sorted({r['period_end'] for r in rows}):
        g={r['table']:r for r in rows if r['period_end']==period};print(period,n._ratio(n._number(g['CFO']['token']),n._number(g['NP']['token'])))
