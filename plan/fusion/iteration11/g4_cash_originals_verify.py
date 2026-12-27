"""Read-only ORIGINAL evidence verification for the frozen 600519 12-report-period set.

Not a general table parser, not a history registration path, no network or strategy.
Run with the original private ZIP extracted, using the project's pinned pypdf.
"""
import hashlib
import json
import re
import sys
import tempfile
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from pypdf import PdfReader

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO))

# Physical PDF pages (1-based), pypdf text lines (0-based, inclusive).
# Each tuple identifies (header page, header line, row page, row first/last line).
LOCATORS = {
    "2022Q1": ((7, 40, 9, 3, 3), (10, 3, 10, 40, 42)),
    "2022H1": ((30, 10, 31, 15, 17), (33, 22, 34, 3, 3)),
    "2022Q3": ((7, 40, 8, 40, 40), (9, 38, 10, 23, 23)),
    "2022FY": ((58, 34, 59, 31, 31), (61, 26, 62, 6, 6)),
    "2023Q1": ((7, 39, 9, 6, 6), (10, 7, 10, 38, 38)),
    "2023H1": ((30, 36, 31, 40, 42), (34, 15, 35, 10, 12)),
    "2023Q3": ((8, 9, 9, 22, 23), (10, 34, 11, 18, 18)),
    "2023FY": ((63, 12, 64, 15, 17), (66, 36, 67, 12, 12)),
    "2024Q1": ((8, 21, 9, 33, 33), (10, 34, 11, 22, 23)),
    "2024H1": ((30, 33, 31, 43, 45), (34, 18, 35, 14, 16)),
    "2024Q3": ((8, 3, 9, 10, 10), (10, 9, 10, 43, 43)),
    "2024FY": ((63, 16, 64, 18, 18), (66, 36, 67, 17, 17)),
}
MONTH = {"Q1": 3, "H1": 6, "Q3": 9, "FY": 12}
COLUMN = {"Q1": "第一季度", "H1": "半年度", "Q3": "前三季度", "FY": "度"}
COVER = {"Q1": "第一季度报告", "H1": "半年度报告", "Q3": "第三季度报告", "FY": "年度报告"}
Q1_PAGES = {"2022Q1": [0, 6, 7, 8, 9], "2023Q1": [0, 6, 7, 8, 9],
            "2024Q1": [0, 7, 8, 9, 10]}


def compact(value):
    return re.sub(r"\s+", "", value)


def read_field(reader, period, locator, *, kind):
    year, suffix = int(period[:4]), period[-2:]
    hp, hl, rp, start, end = locator
    head = reader.pages[hp - 1].extract_text().splitlines()
    assert head[hl].strip() == ("合并利润表" if kind == "netProfit" else "合并现金流量表")
    header = compact(" ".join(head[hl + 1:hl + 10]))
    assert re.search(fr"{year}年1[—–至-]{MONTH[suffix]}月", header)
    assert re.search(r"单位[:：]元", header) and re.search(r"币种[:：]人民币", header)
    assert f"{year}年{COLUMN[suffix]}" in header and f"{year-1}年{COLUMN[suffix]}" in header
    assert header.index(f"{year}年{COLUMN[suffix]}") < header.index(f"{year-1}年{COLUMN[suffix]}")
    raw = " ".join(reader.pages[rp - 1].extract_text().splitlines()[start:end + 1])
    tokens = re.findall(r"-?(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)\.[0-9]{2}", raw)
    assert len(tokens) == 2
    label = compact(raw)
    for token in tokens:
        label = label.replace(token, "", 1)
    if kind == "netProfit":
        assert re.fullmatch(r"五、净利润（净亏损以.*?填列）", label)
    else:
        assert label == "经营活动产生的现金流量净额"
    current, previous = [str(Decimal(v.replace(",", ""))) for v in tokens]
    return {"header_page": hp, "header_line": hl, "row_page": rp, "first_line": start, "last_line": end,
            "current_ytd_cny": current, "comparative_previous_ytd_cny": previous}


def collect(root):
    manifests = json.loads((Path(__file__).with_name("G4_12_PERIOD_ORIGINAL_MANIFEST.json")).read_text(encoding="utf-8"))["periods"]
    values = {}
    for row in manifests:
        p = row["report_period"]
        file = root / row["file"]
        assert hashlib.sha256(file.read_bytes()).hexdigest() == row["sha256"]
        reader = PdfReader(file, strict=True)
        assert len(reader.pages) == row["pages"]
        cover = compact(reader.pages[0].extract_text())
        assert re.search(r"(?:证券|公司)代码[:：]600519", cover)
        assert "贵州茅台酒股份有限公司" in cover and (p[:4] + "年" + COVER[p[-2:]]) in cover
        fields = {key: read_field(reader, p, loc, kind=key) for key, loc in zip(
                  ("netProfit", "operatingCashFlow"), LOCATORS[p])}
        values[p] = {"report_period": p, "source": row["source"], "sha256": row["sha256"],
                     "published_date": row["published_date"], "published_time": None,
                     "period_basis": "YTD_ORIGINAL_CURRENT_COLUMN", **fields}
    assert set(values) == set(LOCATORS)
    comparisons = []
    deltas = []
    ordered_suffix = list(MONTH)
    for p, record in values.items():
        y, s = p[:4], p[-2:]
        previous_period = str(int(y) - 1) + s
        if previous_period in values:
            for key in ("netProfit", "operatingCashFlow"):
                before = Decimal(values[previous_period][key]["current_ytd_cny"])
                later = Decimal(record[key]["comparative_previous_ytd_cny"])
                comparisons.append({"subject_period": previous_period, "newer_document": p,
                    "field": key, "original_cny": str(before), "later_comparative_cny": str(later),
                    "difference_cny": str(later - before)})
        predecessor = y + ordered_suffix[ordered_suffix.index(s) - 1] if s != "Q1" else None
        delta = {"quarter": y + {"Q1": "Q1", "H1": "Q2", "Q3": "Q3", "FY": "Q4"}[s],
                 "source_reports": [p] if predecessor is None else [predecessor, p],
                 "as_of_no_earlier_than_declared_date": record["published_date"],
                 "qualification": "OBSERVATION_ONLY_NOT_PIT_OR_SAME_VERSION_PROOF"}
        for key in ("netProfit", "operatingCashFlow"):
            start = Decimal(values[predecessor][key]["current_ytd_cny"]) if predecessor else Decimal(0)
            delta[key + "_cny"] = str(Decimal(record[key]["current_ytd_cny"]) - start)
        deltas.append(delta)
    assert len(comparisons) == 16
    unequal = [r for r in comparisons if Decimal(r["difference_cny"]) != 0]
    assert len(unequal) == 1 and unequal[0]["subject_period"] == "2022FY"
    assert unequal[0]["field"] == "netProfit" and unequal[0]["difference_cny"] == "903191.13"
    return values, comparisons, deltas


def native_q1(root, values):
    from src.core import cash_numeric_verification as numeric
    from src.core.research_application import ResearchApplicationService
    from src.data.research_store import ResearchStore

    # Existing supplier *payloads*, not fabricated matches. 2021/22 not supplied.
    sources = REPO / "tests/artifacts/probe_fin_semantics_raw/raw"
    raw_records = [(path, json.loads(path.read_text(encoding="utf-8"))) for path in sorted(sources.glob("*.json"))]
    observations = []
    with tempfile.TemporaryDirectory(prefix="muyun-g4-receipts-") as temp:
        directory = Path(temp)
        app = ResearchApplicationService(store=ResearchStore(directory / "store"),
                                         plans_store=None, assessment_store=None)
        for period, pages in Q1_PAGES.items():
            y = int(period[:4])
            original = values[period]
            pdf = root / f"600519_{period}.pdf"
            payloads = [str(path) for path, record in raw_records
                        if record["metadata"].get("stock_code") == "600519"
                        and record["content"].get("metric") in ("netProfit", "CFOToNP")
                        and record["content"].get("period_end") in (f"{y}-03-31", f"{y-1}-03-31")]
            manifest = directory / f"{period}.json"
            manifest.write_text(json.dumps({"schema": "cash_materials.v1",
                "original": {"path": str(pdf.resolve()), "source_uri": original["source"],
                             "published_at": original["published_date"]},
                "supplier_raw_paths": payloads, "pages": pages}), encoding="utf-8")
            receipt = app.intake_cash_materials("600519", manifest, as_of=datetime.now().astimezone())
            proof = app.verify_cash_material("600519", receipt["material_id"], as_of=datetime.now().astimezone())
            assert proof["arithmetic_check"] == "CHECKED" and len(proof["locations"]) == 4
            raw = json.loads(app.store.load_cash_material_bytes("proofs", proof["reference"]))
            for row in raw["rows"]:
                field = original["netProfit" if row["table"] == "NP" else "operatingCashFlow"]
                value = field["current_ytd_cny" if row["role"] == "current" else "comparative_previous_ytd_cny"]
                assert Decimal(row["token"].replace(",", "")) == Decimal(value)
                assert row["period_end"] == f"{y - row['column']}-03-31"
                assert (row["page"] + 1, row["line"], row["end_line"]) == (
                        field["row_page"], field["first_line"], field["last_line"])
            assert proof["result"] == ("LOCAL_NUMERIC_CONSISTENT" if y == 2024 else "PENDING_REVIEW")
            assert proof["parser_version"] == (numeric.THREE_LINE_PARSER_VERSION if y == 2022 else numeric.PARSER_VERSION)
            assert proof["cash_sustainability"] == "UNKNOWN" and proof["comparable_periods"] == 0
            observations.append({"report_period": period, "source_sha256": original["sha256"],
                                 "parser_version": proof["parser_version"], "native_result": proof["result"],
                                 "matched_original_values": 4, "existing_supplier_payload_count": len(payloads),
                                 "native_rows": raw["rows"], "cash_sustainability": proof["cash_sustainability"]})
        result = app.get_cash_observations("600519", as_of=datetime.now().astimezone())["cash_numeric_proofs"]
        assert not result["read_errors"] and len(result["proofs"]) == 3
        assert result["cash_sustainability"] == "UNKNOWN" and result["comparable_periods"] == 0
    return observations


if __name__ == "__main__":
    root = Path(sys.argv[1]).resolve()
    values, comparisons, deltas = collect(root)
    output = {"schema": "g4.original_cash_observation.v1", "security_id": "600519",
              "qualification": "ORIGINAL_TABLE_OBSERVATIONS_ONLY_NOT_PIT_OR_LONG_TERM_AUTHORIZATION",
              "cumulative_reports": list(values.values()), "cross_year_comparisons": comparisons,
              "quarter_arithmetic_candidates": deltas, "native_q1": native_q1(root, values)}
    print(json.dumps(output, ensure_ascii=False, indent=2))
