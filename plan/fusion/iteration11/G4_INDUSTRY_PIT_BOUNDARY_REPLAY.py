"""Replays dates from indexed industry tables + issuer attestations, not new qualification.
No network/API, no archive promotion; explicit conditional gate is separate.
"""
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import os
import sys

# The script is invoked from a project root. Product imports see only an
# ephemeral HOME; actual account/config files remain forbidden even in that root.
repo=Path.cwd().resolve()
old_state=(Path.home()/".muyun").resolve()
home=TemporaryDirectory(prefix="g4-pit-review-home-")
os.environ.update(HOME=home.name, USERPROFILE=home.name)
os.environ["MUYUN_NAV_QUOTES"]="0"
protected={repo/"portfolio.yaml", repo/"portfolio.yaml.bak", repo/"configs/settings.local.yaml",
           repo/"configs/network.local.yaml"}
blocked_connections=[]
blocked_private=[]
def audit(event,args):
    if event in ("socket.connect","socket.getaddrinfo"):
        blocked_connections.append(event)
        raise RuntimeError("network use forbidden in industry PIT replay")
    if event == "open" and isinstance(args[0], (str, bytes, os.PathLike)):
        path=Path(os.fsdecode(args[0])).resolve()
        if path in protected or path.is_relative_to(old_state):
            blocked_private.append(str(path))
            raise RuntimeError("account/local configuration access forbidden in industry PIT replay")
sys.addaudithook(audit)
from io import StringIO
from contextlib import redirect_stdout
from src.data.research_snapshot import EvidenceRecord, EvidenceSnapshot
from src.data.research_store import ResearchStore
from src.core.research_application import ResearchApplicationService

SH=timezone(timedelta(hours=8))
def cutoff(day):
    return datetime.fromisoformat(day).replace(tzinfo=SH)
def safe(day):
    return cutoff(day) + timedelta(days=1)
# These URLs were read in indexed public copies by the Dreamer. Raw historical versions
# and exact association publication times were not verified in this review.
TABLES={
 "2023H2": ("2023-12-31","2024-04-03",
  "https://capcofile.oss-cn-beijing.aliyuncs.com/2024/file/GwFj/2023%E5%B9%B4%E4%B8%8B%E5%8D%8A%E5%B9%B4%E4%B8%8A%E5%B8%82%E5%85%AC%E5%8F%B8%E8%A1%8C%E4%B8%9A%E5%88%86%E7%B1%BB%E7%BB%93%E6%9E%9C%EF%BC%88%E6%8C%89%E8%A1%8C%E4%B8%9A%E6%8E%92%E5%BA%8F%EF%BC%89.pdf",
  "https://vip.stock.finance.sina.com.cn/corp/view/vCB_AllBulletinDetail.php?id=10163778&stockid=600540"),
 "2024H2": ("2024-12-31","2025-04-18",
  "https://capcofile.oss-cn-beijing.aliyuncs.com/2025/file/2024%E5%B9%B4%E4%B8%8B%E5%8D%8A%E5%B9%B4%E4%B8%8A%E5%B8%82%E5%85%AC%E5%8F%B8%E8%A1%8C%E4%B8%9A%E5%88%86%E7%B1%BB%E7%BB%93%E6%9E%9C%EF%BC%88%E6%8C%89%E8%A1%8C%E4%B8%9A%E6%8E%92%E5%BA%8F%EF%BC%89.pdf",
  "https://static.cninfo.com.cn/finalpage/2025-08-30/1224626073.pdf#page=10"),
}
ROWS={"600519": ("CA15", "CA15"), "000002": ("K70", "K70"), "002299": ("A03", "CA13")}
def row(code,edition,value,*,conditional=False):
    period,pub,url,attests=TABLES[edition]
    base=dict(evidence_id=f"{code}:{edition}", security_id=code, subject_scope="security",
         metric_or_claim="industry_classification", value=value, source_kind="announcement", source_uri=url,
         source_version="indexed_table_only", period_end=period, publication_date=pub,
         publication_attestation=attests, timestamp_precision="day", knowledge_basis="UNKNOWN",
         semantic_status="UNKNOWN", available_at=datetime.now(SH), period_basis="POINT_IN_TIME")
    if conditional:
        # Test exactly the existing shared gate IF source/coverage were later qualified.
        # No archive hash, no source status assertion, no invented actual intraday time.
        base.update(knowledge_basis="AS_PUBLISHED_ARCHIVE", available_at=safe(pub),
                    version_available_at=safe(pub), source_version="conditional_control_only")
    return EvidenceRecord(**base)

for code,values in ROWS.items():
    observed=[row(code,e,v) for e,v in zip(TABLES,values)]
    hypothetical=[row(code,e,v,conditional=True) for e,v in zip(TABLES,values)]
    for when, expected in [
          ("2023-12-31T23:59:59",[]),("2024-04-03T15:00:00",[]),
          ("2024-04-04T00:00:00",["2023H2"]),
          ("2024-12-31T23:59:59",["2023H2"]),("2025-04-03T15:00:00",["2023H2"]),
          ("2025-04-18T15:00:00",["2023H2"]),("2025-04-19T00:00:00",["2023H2","2024H2"])]:
        actual=EvidenceSnapshot.build(code,cutoff(when),observed,strict=True)
        assert not actual.records and len(actual.dropped_ids)==2
        controlled=EvidenceSnapshot.build(code,cutoff(when),hypothetical,strict=True)
        assert sorted(r.evidence_id.split(":")[1] for r in controlled.records)==expected
        assert (controlled.latest("industry_classification").value if controlled.records else None)==(
            values[list(TABLES).index(expected[-1])] if expected else None)
        print("strict_gate",code,when,"actual_qualified=0","conditional_versions=",expected,
              "conditional_values=", [r.value for r in controlled.records])

# Real fiscal annual-report issuer value recorded in the project's verified existing receipt.
# The review copies the observation declaration only, not an actual new supplier capture.
data=json.loads(Path("plan/fusion/iteration11/G4_ROE_ORIGINALS_OBSERVATIONS.json").read_text())["reports"]["2024FY"]
assert data["published_date"]=="2025-04-03" and data["published_time"] is None
fin=dict(metric="netProfit",security_id="600519",period_end="2024-12-31",period_start="2024-01-01",
 value=float(data["net_profit_parent_ytd_cny"]),unit="元",period_kind="cumulative",
 period_basis="YTD",value_kind="FLOW",source_uri=data["source"],published_at=data["published_date"],
 source_version="issuer_receipt_replay_not_supplier_return",source_document_hash=data["sha256"],
 knowledge_basis="LATEST_WITH_PUBLICATION_DATE",semantic_status="UNKNOWN")
with TemporaryDirectory(prefix="g4-pit-review-") as d:
    store=ResearchStore(Path(d)/"research")
    rid,_=store.archive_raw(fin)
    store.append_observation(dict(fin,raw_sha256=rid))
    for edition,v in zip(TABLES,ROWS["600519"]):
        r=row("600519",edition,v).model_dump(mode="json")
        raw=dict(r,metric="industry_classification", source_version=f"indexed:{edition}")
        rid,_=store.archive_raw(raw)
        store.append_observation(dict(raw, raw_sha256=rid))
    app=ResearchApplicationService(store=store,plans_store=None,assessment_store=None)
    saved={p.relative_to(store.dir):p.read_bytes() for p in store.dir.rglob("*") if p.is_file()}
    for when,count in [
       ("2025-04-02T15:00:00",0),("2025-04-03T15:00:00",1),
       ("2025-04-04T00:00:00",1),("2025-04-18T15:00:00",1),("2025-04-19T00:00:00",1)]:
        r=app.get_cash_observations("600519",as_of=cutoff(when))
        assert r["inventory"]["counts"]["netProfit"]==count
        assert r["qualification"]["industry_status"]=="UNKNOWN" and r["qualification"]["comparable_periods"]==0
        assert r["cash_sustainability"]=="UNKNOWN"
        if when.startswith("2025-04-03"):
            assert "来源同日时序未核定" in r["qualification"]["gaps"]
        print("native_service",when,"annual_declarations",count,
              "industry",r["qualification"]["industry_status"],"comparable_periods",r["qualification"]["comparable_periods"])
    assert saved=={p.relative_to(store.dir):p.read_bytes() for p in store.dir.rglob("*") if p.is_file()}
    # Real REPL invokes the native production application, with ONLY the isolated temporary store.
    import src.data.research_store as stores
    import start
    stores.RESEARCH_DIR = store.dir
    # Isolated HOME is set before product imports. The audit hook blocks any
    # account and local configuration reads from the project root.
    text=StringIO()
    with redirect_stdout(text):
        start.run_cli(*start.parse_input("research 600519 --json"))
    result=json.loads(text.getvalue())
    v=result["financial_observations"]
    assert v["qualification"]["industry_status"]=="UNKNOWN" and v["qualification"]["comparable_periods"]==0
    assert v["cash_sustainability"]=="UNKNOWN"
    assert result["assessments"]["LONG"]["status"]!="VALID"
    print("native_REPL",v["summary"],"LONG",result["assessments"]["LONG"]["status"])
assert not blocked_connections and not blocked_private
print("NETWORK_ATTEMPTS",len(blocked_connections), "PRIVATE_ACCOUNT_OR_CONFIG_ATTEMPTS",len(blocked_private))
print("PASS: no historical qualification inferred from labels, indexed declarations or known current fields.")
