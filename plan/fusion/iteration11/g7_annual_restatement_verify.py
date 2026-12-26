"""Verify real issuer restatement in a temporary research store, without claiming PIT complete."""
from pathlib import Path
from datetime import datetime
from tempfile import TemporaryDirectory
from decimal import Decimal
import hashlib,re,sys
from pypdf import PdfReader
from src.data.research_store import ResearchStore
from src.data.research_snapshot import EvidenceRecord,EvidenceSnapshot,RequiredEvidence
base=Path(sys.argv[1]); defs=[
 ('2022FY','2023-03-31','2023-04-01',59,(31,31),'https://static.cninfo.com.cn/finalpage/2023-03-31/1216281757.PDF','YTD',0,'de394171306b9f2c7d79f54990de2a9e9c99feb54413150180179e24f0d83358','65375136766.75'),
 ('2023FY','2024-04-03','2024-04-04',64,(15,17),'https://static.cninfo.com.cn/finalpage/2024-04-03/1219506510.PDF','COMPARATIVE',1,'2125ff97a452ea79b0d784e2432f7d224b6aecc330b644b593477d69e22f4ed1','65376039957.88')]
with TemporaryDirectory(prefix='muyun-annual-revision-') as tmp:
 store=ResearchStore(Path(tmp)); records=[]; entries=[]; orig_ids=[]; evidence_archives=[]
 for name,pub,safe,page,lines,url,basis,col,sha,expected in defs:
    p=base/f'600519_{name}.pdf'; data=p.read_bytes(); assert hashlib.sha256(data).hexdigest()==sha
    rd=PdfReader(p,strict=True); cover=rd.pages[0].extract_text(); assert '600519' in cover and '贵州茅台酒股份有限公司' in cover and name[:4] in cover
    text=' '.join(rd.pages[page-1].extract_text().splitlines()[lines[0]:lines[1]+1]); assert '五、净利润' in text
    nums=re.findall(r'\d{1,3}(?:,\d{3})+\.\d{2}',text); assert len(nums)==2
    v=Decimal(nums[col].replace(',','')); assert str(v)==expected
    raw_pdf=store.save_cash_material_bytes('blobs',data); assert raw_pdf==sha and store.load_cash_material_bytes('blobs',sha)==data
    row=dict(security_id='600519',period_end='2022-12-31',metric='netProfit',source_uri=url,pdf_sha256=sha,publication_date=pub,physical_page=page,lines_0based=list(lines),column=col,period_basis=basis,raw_line=text,value=str(v),unit='元')
    if col:
      note=' '.join(rd.pages[4].extract_text().splitlines()[46:51]); assert '企业会计准则解释16号' in note and '追溯调整' in note; row['restatement_explanation']=note;row['supersedes_original_id']=orig_ids[0]
    rid,created=store.archive_raw(row);assert created and store.load_raw(rid)['content']==row; evidence_archives.append(rid)
    entry=dict(security_id='600519',period_end='2022-12-31',file_hash=sha,field='netProfit',unit='元',source_url=url,disclosure_date=pub,report_period_basis=basis,raw_evidence_ref=rid,issuer_value=str(v),verification_level='pending',correction_search_status='not_performed',page_table=f'physical p{page}, lines{lines}, column{col}',**({'supersedes_ref':orig_ids[0]} if col else {})); entries.append(entry)
    original=store.save_original_verification(entry); orig_ids.append(original['verification_id'])
    at=datetime.fromisoformat(safe+'T00:00:00+08:00')
    rec=EvidenceRecord(evidence_id=rid,source_kind='financial',source_uri=url,source_document_hash=sha,security_id='600519',subject_scope='security',metric_or_claim='netProfit',value=float(v),raw_value=str(v),unit='元',raw_unit='元',currency='CNY',period_kind='cumulative',period_end='2022-12-31',period_start='2022-01-01',available_at=at,knowledge_basis='AS_PUBLISHED_ARCHIVE',version_available_at=at,document_version_id=sha,revision_id=sha,timestamp_precision='day',source_version='issuer_annual_report_original',semantic_status='VERIFIED',value_kind='FLOW',period_basis=basis,metric_definition_version='issuer_annual_consolidated_np_v1',column_role='current' if col==0 else 'comparative',publication_date=pub,provenance_evidence_ids=[rid,original['verification_id']]);records.append(rec)
    assert store.append_observation({'security_id':'600519','metric':'netProfit','period_end':'2022-12-31','source_version':rec.source_version,'raw_sha256':rid,'source_uri':url,'document_version_id':sha,'revision_id':sha,'publication_date':pub})
    if not col:
      t=datetime.fromisoformat('2023-09-01T15:00:00+08:00'); old=EvidenceSnapshot.build('600519',t,records,strict=True); assert store.save_snapshot_manifest(old.snapshot_id,old.model_dump(mode='json'))
      manifest=Path(tmp)/'snapshots'/f'{old.snapshot_id}.json'; old_snap_bytes=manifest.read_bytes(); orig_path=Path(tmp)/'originals'/f'{orig_ids[0]}.json'; old_original_bytes=orig_path.read_bytes(); old_row_bytes=store.raw_path(rid).read_bytes()
 reopened=ResearchStore(Path(tmp)); assert len(reopened.list_original_verifications(security_id='600519',period_end='2022-12-31'))==2 and len(set(orig_ids))==2
 assert reopened.save_original_verification(entries[0])['verification_id']==orig_ids[0] and orig_path.read_bytes()==old_original_bytes and reopened.raw_path(evidence_archives[0]).read_bytes()==old_row_bytes
 assert len(reopened.query_observations(security_id='600519',metric='netProfit',period_end='2022-12-31'))==2
 old2=EvidenceSnapshot.build('600519',old.as_of,records,strict=True); assert old2.snapshot_id==old.snapshot_id and not reopened.save_snapshot_manifest(old2.snapshot_id,old2.model_dump(mode='json')) and manifest.read_bytes()==old_snap_bytes
 for date,count,latest in [('2023-03-31T15:00:00+08:00',0,None),('2023-04-01T00:00:00+08:00',1,'65375136766.75'),('2024-04-03T15:00:00+08:00',1,'65375136766.75'),('2024-04-04T00:00:00+08:00',2,'65376039957.88')]:
   s=EvidenceSnapshot.build('600519',datetime.fromisoformat(date),records,strict=True); assert len(s.records)==count; assert (s.latest('netProfit').raw_value if count else None)==latest
   if count==2: assert [x.raw_value for x in s.revisions_of('netProfit','2022-12-31')]==['65375136766.75','65376039957.88'] and s.qualify([RequiredEvidence(metric='netProfit',period_kind='cumulative')])[0].value=='COMPLETE'
   print(date,count,latest,s.dropped_pit)
 correction=reopened.append_invalidation(cause_kind='restatement',security_id='600519',metric='netProfit',period_end='2022-12-31',description='2023年报披露会计准则变化追溯调整：仅未来使用新版；旧原件/历史快照仍保留，不声称独立更正公告',affected_refs=[{'kind':'evidence','id':evidence_archives[0]}]); assert ResearchStore(Path(tmp)).list_invalidations(security_id='600519',metric='netProfit')[0]['invalidation_id']==correction['invalidation_id']; assert manifest.read_bytes()==old_snap_bytes and orig_path.read_bytes()==old_original_bytes
 print('PASS: real source pair appended, same historical snapshot preserved, later version admitted only after conservative date boundary')
