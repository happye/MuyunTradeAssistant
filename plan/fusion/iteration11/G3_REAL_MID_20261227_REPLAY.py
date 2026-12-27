"""Actual 002957 official originals; preserve historical cutoff and unconfirmed checkpoint.
Run from project root: python -B /path/to/G3_REAL_MID_20261227_REPLAY.py /path/to/new_sources /tmp/g3-new-state
Second process (stored-result replay): same args plus --read-only.
Requires project environment + poppler pdftotext. No download, paid model, or trade.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import socket
import subprocess
from datetime import datetime, timezone

p=argparse.ArgumentParser()
p.add_argument("originals", type=Path)
p.add_argument("state", type=Path)
p.add_argument("--read-only", action="store_true")
args=p.parse_args()
source=args.originals.resolve()
state=args.state.resolve()
if not args.read_only:
    state.mkdir(parents=True,exist_ok=False)
    (state/"home").mkdir()
os.environ["HOME"]=str(state/"home")
os.environ["USERPROFILE"]=str(state/"home")
as_of=datetime.fromisoformat("2026-10-15T19:42:03.441465+08:00")
security="002957"
meta_hash="4f8e68957a7e0e911c4e4270ec7046a64696ff26de8d6802162359034173ea42"
sources={
    "H1":("1225519666","2026-08-28",203,"551627686806bedefda32c6f22db3e668937fb777c016a1d7c1c8b980ddc6ab3","2026年半年度报告"),
    "ISSUE":("1225577767","2026-09-23",40,"4a02b99a6dacba9ae6ad84da5a01b4b8ab06eec1e5940269d5ae96d1cf98e21d","2026年度向特定对象发行股票预案"),
    "IR":("1225285119","2026-05-08",7,"f9e50ccdc240ae0f0454a616740911c40046a91f075a395c6683be5c2ad2f89a","2025年度网络业绩说明会交流活动记录表"),
}
def sha(b):
    return hashlib.sha256(b).hexdigest()
attempts=[]
def blocked(*a,**kw):
    attempts.append("network")
    raise OSError("G3 replay is offline")
socket.socket.connect=blocked
socket.socket.connect_ex=blocked
socket.getaddrinfo=blocked

from src.core.research_application import ResearchApplicationService
from src.data.research_store import ResearchStore,AssessmentStore
from src.data.horizon_plans import HorizonPlanStore
from src.cli.main import _load_research_claims_file
from src.core.claim_extraction import ClaimRecord,SourceDocument,verify_claim_tiered
from src.core.research import CheckpointCondition

def app():
    return ResearchApplicationService(store=ResearchStore(state/"research"),
        plans_store=HorizonPlanStore(state/"horizon_plans.json"),
        assessment_store=AssessmentStore(state/"research"))

def state_hashes():
    return {str(path.relative_to(state)):sha(path.read_bytes())
            for path in state.rglob("*") if path.is_file()}

if args.read_only:
    before=state_hashes()
    result=json.loads((state/"result.json").read_bytes())
    view=app().get_daily_view(security,as_of=as_of)
    for h in ("MID","LONG"):
        actual=view["horizons"][h]
        assert actual["assessment_id"]==result["evaluation"]["assessment_ids"][h]
        assert actual["assessment_status"]==result["evaluation"]["assessments"][h]["status"]
        assert not actual["accepted"] and not actual["activated"]
    assert state_hashes()==before and not attempts
    print(json.dumps({"read_only_hashes_unchanged":True,"assessment_ids":result["evaluation"]["assessment_ids"],
                      "statuses":{h:view["horizons"][h]["assessment_status"] for h in ("MID","LONG")}},ensure_ascii=False,indent=2))
    raise SystemExit(0)

meta_bytes=(source/"metadata-response.json").read_bytes()
assert sha(meta_bytes)==meta_hash
metadata={str(r["announcementId"]):r for r in json.loads(meta_bytes)["announcements"]}
bodies={}
manifest={}
for key,(ann,day,pages,digest,title) in sources.items():
    pdf=source/(ann+".PDF")
    assert sha(pdf.read_bytes())==digest
    text=subprocess.check_output(["pdftotext","-layout",str(pdf),"-"]).decode("utf8")
    parts=text.split("\f")
    assert len(parts)==pages+1 and not parts[-1].strip()
    assert "深圳科瑞技术股份有限公司" in parts[0]
    assert "002957" in parts[7 if key=="H1" else 0]
    bodies[key]=parts[:-1]
    uri=f"https://static.cninfo.com.cn/finalpage/{day}/{ann}.PDF"
    pub=None
    if key!="IR":
        row=metadata[ann]
        assert row["secCode"]==security and row["adjunctUrl"]==f"finalpage/{day}/{ann}.PDF"
        pub=datetime.fromtimestamp(row["announcementTime"]/1000,timezone.utc)
        assert pub<as_of
    manifest[key]={"uri":uri,"sha256":digest,"pages":pages,"bytes":pdf.stat().st_size,"title":title,
                   "published_at":pub.isoformat() if pub else None,
                   "publication_precision":"official announcement epoch" if pub else "activity/official URL date; exact publication not obtained"}

def segment(body,start,end,include_end=False):
    i=body.index(start)
    j=body.index(end,i+len(start))
    return body[i:j+(len(end) if include_end else 0)].strip()

claims=[]
def add(cid,key,page,start,end,statement,kind,value=None,unit="",stage="",include_end=False):
    body=bodies[key][page-1]
    quote=segment(body,start,end,include_end)
    info=manifest[key]
    claims.append({"claim_id":cid,"security_id":security,"statement":statement,
        "event_type":kind,"value":value,"unit":unit,"quote_text":quote,
        "fact_stage":stage,"published_at":info["published_at"],
        "source_uri":info["uri"]+f"#page={page}","title":info["title"],"body":body})

# Different reported business categories, not the same 17,421.56万元 repeated as three propositions.
add("002957_h1_parts_exposure","H1",16,"报告期内，公司实现营业收入","报告期内，公司实现归属于",
    "2026年上半年公司半导体和光模块零部件业务收入17055.32万元",
    "exposure",17055.32,"万元","revenue_recognized")
add("002957_h1_equipment_revenue","H1",16,"报告期内，公司实现营业收入","报告期内，公司实现归属于",
    "2026年上半年公司半导体和光模块设备业务收入7897.29万元",
    "earnings",7897.29,"万元","revenue_recognized")
add("002957_h1_recognition_mechanism","H1",105,"①商品销售合同","②提供服务合同",
    "公司相关设备和零配件的收入确认依合同约定、交付签收或安装调试验收；尚不能从订单金额推断净利润","other")
add("002957_ir_delivering","IR",2,"2、请问公司跟头部光产业公司的订单","3、贵公司",
    "公司在2026年5月8日业绩说明会上披露正在有序交付前期订单并推动新增订单","order",stage="delivering")
claims[-1]["occurred_at"]="2026-05-08T17:00:00+08:00"
add("002957_issue_demand","ISSUE",12,"近年来，公司半导体及光通信相关业务","（二）本次发行的目的",
    "公司发行预案称AI算力建设带动下游头部客户对精密零部件与设备采购需求增长","other")
add("002957_issue_risk","ISSUE",27,"非标自动化设备公司的下游应用领域广泛","（二）发行风险",
    "公司预案风险条件包括产业化延后、下游资本开支缩减导致在手订单延期或取消；这些是风险条件而非已发生损失","other")
assert "预计" in bodies["ISSUE"][21] and "11,879.62" in bodies["ISSUE"][21]
assert "6,752.12" in bodies["IR"][5] and "5,362.07" in bodies["IR"][5]
assert "17,055.32" in bodies["H1"][15] and "7,897.29" in bodies["H1"][15] and "16,122.70" in bodies["H1"][15]
assert "120,702,526.29" in bodies["H1"][8] and "102,333,006.19" in bodies["H1"][8]
claims_path=state/"claims.json"
claims_path.write_text(json.dumps(claims,ensure_ascii=False,indent=2),encoding="utf8")
docs=_load_research_claims_file(claims_path,security)
verified=[]
for item in docs:
    doc=SourceDocument(**item["document"],content_hash=sha(item["document"]["body"].encode("utf8")))
    claim=ClaimRecord(**item["claim"],citation_uri=doc.canonical_uri,citation_hash=doc.content_hash)
    check=verify_claim_tiered(claim,[doc],as_of=as_of)
    verified.append({"claim_id":claim.claim_id,"level":check.level.value,"checks":check.checks,"failures":check.failures,
                     "uri":doc.canonical_uri,"body_sha256":doc.content_hash})
# This is a proposed historic check, not user risk consent or known future outcome.
cp=CheckpointCondition(security_id=security,horizon="MID",proposition_type="window_and_refutation",
    description="历史样板暂拟：按深交所上市规则2026版5.2.2，在前三季度报告披露窗口核可归属光模块/半导体的订单交付、收入确认和利润影响。",
    review_at="2026-10-31T23:59:59+08:00",
    refute_if="后续公司正式披露明确证实前期相关订单取消或延期、相应收入验收未兑现；若只披露总公司利润而无业务归属信息，保留待复核，不推定产业逻辑证实或证伪。",
    expiry_action="REVIEW_REQUIRED",derived_from="disclosure_schedule",
    evidence_refs=["002957_h1_parts_exposure","002957_h1_equipment_revenue"],
    user_confirmed=False)
evaluation=app().run(security,as_of=as_of,capture=False,documents=docs,checkpoints=[cp])
assert evaluation.assessments["MID"]["status"]!="VALID"
assert not attempts
output={"sources":manifest,"metadata_response_sha256":meta_hash,"as_of":as_of.isoformat(),
        "typed_verification":verified,"evaluation":evaluation.model_dump(mode="json"),
        "blocked_network_attempts":len(attempts),"user_risk_confirmed":False}
(state/"result.json").write_text(json.dumps(output,ensure_ascii=False,indent=2),encoding="utf8")
print(json.dumps({"verification":verified,"mid":evaluation.assessments["MID"],
                  "verified_count":evaluation.verified_claims,"run_id":evaluation.run_id,
                  "assessment_ids":evaluation.assessment_ids},ensure_ascii=False,indent=2))
