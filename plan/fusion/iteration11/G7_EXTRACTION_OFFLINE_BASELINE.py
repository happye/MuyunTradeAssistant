"""G7/E5b offline preparation, not a labelled or independent LLM quality test.

Run from repository root using existing Python environment:
  python /path/G7_EXTRACTION_OFFLINE_BASELINE.py freeze --extra /path/600519_2023Q1.pdf --out /path/inputs.json
  python /path/G7_EXTRACTION_OFFLINE_BASELINE.py baseline --out /path/inputs.json --results /path/results.json
Preserves input bytes/page spans, uses native DeterministicExtractor+cv6 only. No model client is constructed.
"""
import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib,json,re,sys,time
from pathlib import Path

from pypdf import PdfReader
from src.core.claim_extraction import DeterministicExtractor, SourceDocument, verify_claim_tiered

ROOT=Path.cwd(); AS_OF='2026-12-26T13:00:00+00:00'
NEW_HASH='70cc980307009fad33d485d6bd570dc1e7f03507b5e13dc56d7fad652d8d7f73'
NEW_URI='https://static.cninfo.com.cn/finalpage/2023-04-26/1216595064.PDF'

def digest(blob):return hashlib.sha256(blob).hexdigest()
def dump(path,data):path.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')

def freeze(extra,out):
    manifest=json.loads((ROOT/'tests/evidence/k3_original_pilot/evidence_manifest.json').read_text())
    rows=[]
    all_points=list(manifest['points'])+[{'key':'600519_2023Q1','security_id':'600519','security_name':'贵州茅台','period_end':'2023-03-31','pdf_path':str(extra),'file_hash':NEW_HASH,'source_url':NEW_URI,'balance_sheet_pages_0based':[0,2]}]
    for item in all_points:
        p=Path(item['pdf_path']); h=digest(p.read_bytes());assert h==item['file_hash']
        # Existing K3 archival pages, plus report header page; no output-dependent page choice.
        # 2024Q1 + 2023Q1 issuer platform disclosure page (3) as explicit cross-period case.
        pages=sorted(set([0,*item['balance_sheet_pages_0based'], *([2] if item['key'] in ('600519_2024Q1','600519_2023Q1') else [])]))
        reader=PdfReader(p)
        snippets=[{'page_0based':i,'text':reader.pages[i].extract_text()} for i in pages]
        content='\n\f\n'.join(s['text'] for s in snippets)
        # Archive URI dates are recorded disclosure dates, NOT independently checked historical availability.
        date=re.search(r'/([0-9]{4}-[0-9]{2}-[0-9]{2})/',item['source_url']).group(1)
        doc={'title':f"{item['security_name']} {item['key'].split('_')[-1]}定期报告（预选原文页）",'content':content,'date':date,'source':item['source_url'],'security_id':item['security_id'],'event_type':'other'}
        rows.append({'id':item['key'],'report_period':item['period_end'],'source':item['source_url'],'source_hash':h,'pages':pages,'source_segments':[{k:v for k,v in s.items() if k!='text'} | {'text_sha256':digest(s['text'].encode('utf-8')),'characters':len(s['text'])} for s in snippets],'input_hash':digest(content.encode('utf-8')),'doc':doc})
    data={'schema':'g7-extraction-source-prep.v1','status':'DEVELOPMENT_SOURCE_PACK_NOT_LABELED_HOLDOUT','as_of':AS_OF,'limitations':['Actual issuer PDF bytes; selected pages only','K3 six documents already used in prior experiments, new 2023Q1 has now been inspected; none is independent unseen quality holdout','No claim truth labels generated, no retrospective permission claims, no provider response/cost'], 'sources':rows}
    dump(out,data);print('Frozen',len(rows),'documents;',sum(len(r['pages']) for r in rows),'selected pages;',digest(out.read_bytes()))

def baseline(inp,out):
    collection=json.loads(inp.read_text()); native=DeterministicExtractor(); start=time.perf_counter(); rows=[]
    for sample in collection['sources']:
        doc=sample['doc']; assert sample['input_hash']==digest(doc['content'].encode('utf-8'))
        claims=native.extract(doc); source=SourceDocument.from_source_doc(doc)
        results=[verify_claim_tiered(claim,[source],as_of=datetime.fromisoformat(collection['as_of'])) for claim in claims]
        rows.append({'id':sample['id'],'input_characters':len(doc['content']),'claim_count':len(claims),'numeric_claims':sum(c.value is not None for c in claims),'claims':[{'statement':r.claim.statement,'value':r.claim.value,'unit':r.claim.unit,'confidence':r.claim.model_confidence,'excerpt_length':len(r.claim.quote_text),'level':r.level.value,'checks':r.checks,'failures':r.failures} for r in results]})
    first_calls=native.calls
    for sample in collection['sources']:native.extract(sample['doc'])
    summary={'schema':'g7-extraction-baseline.v1','status':'OFFLINE_DIAGNOSTIC_ONLY','input_sha256':digest(inp.read_bytes()),'n_documents':len(rows),'total_chars':sum(r['input_characters'] for r in rows),'claims':sum(r['claim_count'] for r in rows),'numeric_claims':sum(r['numeric_claims'] for r in rows),'level_counts':dict(Counter(c['level'] for r in rows for c in r['claims'])),'native_cache_miss_calls_first_pass':first_calls,'native_cache_miss_calls_after_repeat':native.calls,'elapsed_s':round(time.perf_counter()-start,4),'provider_requests':0,'paid_tokens':0,'paid_cost':0,'cost_per_correct_new_fact':None,'accuracy':None,'rows':rows}
    dump(out,summary);print(json.dumps({k:v for k,v in summary.items() if k!='rows'},ensure_ascii=False,indent=2))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('mode',choices=['freeze','baseline']);p.add_argument('--extra',type=Path);p.add_argument('--out',required=True,type=Path);p.add_argument('--results',type=Path);a=p.parse_args()
    if a.mode=='freeze':freeze(a.extra,a.out)
    else:baseline(a.out,a.results)
