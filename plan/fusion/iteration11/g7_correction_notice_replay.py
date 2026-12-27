"""Replay the real 603322 2024Q1 correction into a fresh, isolated store."""
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

from pypdf import PdfReader

from src.data.research_snapshot import EvidenceRecord, EvidenceSnapshot
from src.data.research_store import ResearchStore


SECURITY = "603322"
PERIOD = "2024-03-31"
METRIC = "revenue"
TZ = timezone(timedelta(hours=8))
DOCS = {
    "original": (
        "603322-2024Q1-original.pdf", "2024-04-30", "1219911591",
        "69d8b0e801d4cdaeaa9b9a8b0ac549ca52fafb906034ce432e147f9624bde964",
    ),
    "notice": (
        "603322-2025-028-correction.pdf", "2025-05-01", "1223451893",
        "dbbb5acd038367a07e6dbeb7dd7af446ec124d5095d48c87b2693e569301224c",
    ),
    "tables": (
        "603322-2025-028-tables.pdf", "2025-05-01", "1223451890",
        "e9a9d18d27649f73566b25daa282e8a290534d50899d046b02ab6b9ac7a12622",
    ),
}
OLD = Decimal("813602191.78")
CHANGE = Decimal("-346175880.37")
NEW = Decimal("467426311.41")


def amounts(line):
    return [Decimal(n.replace(",", "")) for n in
            re.findall(r"-?\d{1,3}(?:,\d{3})+\.\d{2}", line)]


def main(source):
    responses = {
        kind: json.loads((source / name).read_bytes())["announcements"]
        for kind, name in (("original", "cn-603322-original.json"),
                           ("notice", "cn-603322.json"))
    }
    docs = {}
    lines = {}
    for kind, (name, day, aid, digest) in DOCS.items():
        path = source / name
        data = path.read_bytes()
        assert sha256(data).hexdigest() == digest
        relative_url = f"finalpage/{day}/{aid}.PDF"
        listing, = [row for row in responses["original" if kind == "original" else "notice"]
                    if row["secCode"] == SECURITY and row["announcementId"] == aid]
        assert listing["adjunctUrl"] == relative_url
        assert datetime.fromtimestamp(listing["announcementTime"] / 1000, TZ).date().isoformat() == day
        docs[kind] = (data, "https://static.cninfo.com.cn/" + relative_url, digest, day, listing)
        reader = PdfReader(path, strict=True)
        lines[kind] = [page.extract_text().splitlines() for page in reader.pages[:2]]

    assert "603322" in lines["original"][0][3] and "第一季度报告" in lines["original"][0][6]
    assert lines["original"][0][26].startswith("营业收入 ") and amounts(lines["original"][0][26]) == [OLD]
    assert "603322" in lines["notice"][0][0] and "2025-028" in lines["notice"][0][0]
    assert "2024 年第一季度" in lines["notice"][1][10]
    assert lines["notice"][1][15].startswith("其中：营业收入 ")
    assert amounts(lines["notice"][1][15]) == [OLD, CHANGE, NEW] and OLD + CHANGE == NEW
    assert lines["notice"][1][17].startswith("其中：营业成本 ")
    cost_before, cost_change, cost_after = amounts(lines["notice"][1][17])
    assert cost_change == CHANGE and cost_before + cost_change == cost_after
    assert OLD - cost_before == NEW - cost_after
    assert "更正前" in lines["tables"][0][8] and amounts(lines["tables"][0][12]) == [OLD]
    assert "更正后" in lines["tables"][1][0] and amounts(lines["tables"][1][4]) == [NEW]

    with TemporaryDirectory(prefix="muyun-g7-official-correction-") as tmp:
        root = Path(tmp) / ".muyun" / "research"
        store = ResearchStore(root)
        records, registration = [], []
        for kind, value, page, line in (("original", OLD, 1, 26), ("notice", NEW, 2, 15)):
            data, url, digest, day, listing = docs[kind]
            assert store.save_cash_material_bytes("blobs", data) == digest
            row = {
                "security_id": SECURITY, "period_end": PERIOD, "metric": METRIC,
                "raw_value": str(value), "unit": "元", "document_hash": digest,
                "source_url": url, "announcement_id": listing["announcementId"],
                "publication_date": day, "physical_page": page, "line_0based": line,
                "raw_line": lines[kind][page - 1][line],
            }
            if kind == "notice":
                attachment = docs["tables"]
                assert store.save_cash_material_bytes("blobs", attachment[0]) == attachment[2]
                row.update(supersedes_ref=registration[0]["verification_id"],
                           attachment_url=attachment[1], attachment_hash=attachment[2])
            raw_id, created = store.archive_raw(row)
            assert created
            item = store.save_original_verification(dict(
                row, file_hash=digest, raw_evidence_ref=raw_id, verification_level="pending",
                correction_search_status="verified_notice_found" if kind == "notice" else "not_performed",
            ))
            registration.append(item)
            assert store.append_observation(dict(row, raw_sha256=raw_id, source_version=kind))
            # Listing timestamp denotes a publication date only; next midnight is a conservative boundary.
            at = datetime.fromisoformat(day).replace(tzinfo=TZ) + timedelta(days=1)
            records.append(EvidenceRecord(
                evidence_id=raw_id, source_kind="financial", source_uri=url,
                source_document_hash=digest, security_id=SECURITY, subject_scope="security",
                metric_or_claim=METRIC, value=float(value), raw_value=str(value),
                raw_unit="元", unit="元", period_kind="cumulative", period_end=PERIOD,
                period_start="2024-01-01", available_at=at, version_available_at=at,
                timestamp_precision="day", document_version_id=listing["announcementId"],
                revision_id=digest, knowledge_basis="AS_PUBLISHED_ARCHIVE",
                semantic_status="VERIFIED", value_kind="FLOW", period_basis="YTD",
                metric_definition_version="issuer_consolidated_revenue_v1",
                provenance_evidence_ids=[raw_id, item["verification_id"]],
                source_version=kind, column_role="current", publication_date=day,
            ))
            if kind == "original":
                cutoff = datetime.fromisoformat("2025-04-30T15:00:00+08:00")
                prior_snap = EvidenceSnapshot.build(SECURITY, cutoff, records, strict=True)
                assert store.save_snapshot_manifest(prior_snap.snapshot_id, prior_snap.model_dump(mode="json"))
                unchanged_paths = [store.raw_path(raw_id),
                                   root / "originals" / f'{item["verification_id"]}.json',
                                   root / "snapshots" / f"{prior_snap.snapshot_id}.json"]
                unchanged = [p.read_bytes() for p in unchanged_paths]

        corrected = store.append_invalidation(
            cause_kind="restatement", security_id=SECURITY, metric=METRIC, period_end=PERIOD,
            description="2025-028 official notice; preserves original history",
            affected_refs=[{"kind": "evidence", "id": records[0].evidence_id},
                           {"kind": "evidence", "id": records[1].evidence_id}],
        )
        reread = ResearchStore(root)
        items = reread.list_original_verifications(security_id=SECURITY, period_end=PERIOD)
        assert {i["verification_id"] for i in items} == {i["verification_id"] for i in registration}
        obs = reread.query_observations(security_id=SECURITY, metric=METRIC, period_end=PERIOD)
        assert len(obs) == 2 and {r["raw_sha256"] for r in obs} == {r.evidence_id for r in records}
        assert all(reread.load_raw(r["raw_sha256"])["content"]["raw_value"] == r["raw_value"] for r in obs)
        assert reread.list_invalidations(security_id=SECURITY, metric=METRIC) == [corrected]
        for data, _, digest, *_ in docs.values():
            assert reread.load_cash_material_bytes("blobs", digest) == data
        assert reread.save_original_verification(registration[0]) == registration[0]
        replay = EvidenceSnapshot.build(SECURITY, cutoff, records, strict=True)
        assert replay.snapshot_id == prior_snap.snapshot_id
        assert not reread.save_snapshot_manifest(replay.snapshot_id, replay.model_dump(mode="json"))
        assert [p.read_bytes() for p in unchanged_paths] == unchanged
        assert not reread.list_original_verifications(security_id="600519", period_end=PERIOD)
        for day, expect in (
            ("2024-04-30T15:00:00+08:00", []),
            ("2024-05-01T00:00:00+08:00", [OLD]),
            ("2025-05-01T15:00:00+08:00", [OLD]),
            ("2025-05-02T00:00:00+08:00", [OLD, NEW]),
        ):
            snap = EvidenceSnapshot.build(SECURITY, datetime.fromisoformat(day), records, strict=True)
            versions = [Decimal(r.raw_value) for r in snap.revisions_of(METRIC, PERIOD)]
            assert versions == expect
            assert (Decimal(snap.latest(METRIC).raw_value) if versions else None) == (expect[-1] if expect else None)
            print(day, [str(v) for v in versions])
        command = "import start; start.run_cli(*start.parse_input('research 603322 --corrections --json'))"
        names = {p.relative_to(root): sha256(p.read_bytes()).hexdigest()
                 for p in root.rglob("*") if p.is_file()}
        native = subprocess.check_output(
            [sys.executable, "-B", "-c", command],
            env={**os.environ, "HOME": tmp, "USERPROFILE": tmp}, text=True, encoding="utf-8",
        )
        output = json.loads(native)
        correction, = output["corrections"]
        assert output["security_id"] == SECURITY and correction["period_end"] == PERIOD
        for label, expected, item, record in zip(
            ("previous", "current"), (OLD, NEW), registration, records,
        ):
            version = correction[label]
            assert Decimal(version["value"]) == expected
            assert version["verification_id"] == item["verification_id"]
            assert version["evidence_id"] == record.evidence_id
            assert version["verification_level"] == item["verification_level"] == "pending"
            assert version["correction_search_status"] == item["correction_search_status"]
            assert version["source_url"] == record.source_uri
        assert {p.relative_to(root): sha256(p.read_bytes()).hexdigest()
                for p in root.rglob("*") if p.is_file()} == names
        print("Native REPL read-only:", native.strip())
        print("PASS:", prior_snap.snapshot_id, [i["verification_id"] for i in registration])


if __name__ == "__main__":
    main(Path(sys.argv[1]))
