"""盘后一次采集的资格与持久快照；不联网、不改普通市场缓存。"""
import hashlib
import json
import os
import tempfile
from datetime import date, datetime, time as dtime
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

VALUE_FIELDS = ("最新价", "市盈率-动态", "市净率", "换手率", "成交额")
_DATE_FIELDS = ("source_date", "source_trade_date", "source_tradedate", "source_tradeDate", "source_day")


def _valid_date(value):
    if not isinstance(value, str):
        return False
    try:
        return date.fromisoformat(value).isoformat() == value
    except ValueError:
        return False


def _after_close_capture(receipt, trade_date):
    if not _valid_date(trade_date):
        return False
    try:
        start = datetime.fromisoformat(receipt['fetched_at_start'])
        end = datetime.fromisoformat(receipt['fetched_at_end'])
        if start.utcoffset() is None or end.utcoffset() is None:
            return False
        tz = ZoneInfo('Asia/Shanghai')
        start, end = start.astimezone(tz), end.astimezone(tz)
        day = date.fromisoformat(trade_date)
        return start.date() == end.date() == day and start.time() >= dtime(15, 0) and end >= start
    except (KeyError, TypeError, ValueError):
        return False


def _market_code(value):
    return isinstance(value, str) and len(value) == 6 and value.isascii() and value.isdecimal()


def _valid_code(value):
    return _market_code(value) and value[0] in "036"


def qualify_daily_snapshot(df, receipt, *, trade_date, universe):
    """名册须由调用方独立取得，来源字段是追溯信息而非真实性证明。"""
    reasons = []
    if not _valid_date(trade_date):
        reasons.append("invalid_trade_date")
    if not isinstance(universe, dict):
        universe = {}
    universe_source = universe.get("source")
    if (not isinstance(universe_source, str) or not universe_source.strip()
            or "sina" in universe_source.casefold()
            or universe_source.strip().casefold() in {"unknown", "none"}):
        reasons.append("universe_not_independent")
    if universe.get("trade_date") != trade_date:
        reasons.append("universe_trade_date_mismatch")
    codes = universe.get("codes")
    if (not isinstance(codes, list) or not codes or not all(map(_valid_code, codes))
            or len(set(codes)) != len(codes)):
        reasons.append("universe_codes_invalid")
        codes = []
    expected = set(codes)
    if not isinstance(receipt, dict):
        receipt = {}
    if receipt.get("source") != "sina_market" or receipt.get("completed") is not True or receipt.get("error"):
        reasons.append("collector_incomplete")
    if not _after_close_capture(receipt, trade_date):
        reasons.append("capture_not_after_close")
    if (not isinstance(df, pd.DataFrame) or not df.columns.is_unique or "代码" not in df):
        reasons.append("quotes_columns_invalid")
        df = pd.DataFrame(columns=["代码"])
    raw_codes = df["代码"].tolist()
    raw_unique = {c for c in raw_codes if _market_code(c)}
    if not all(map(_market_code, raw_codes)):
        reasons.append("quotes_codes_invalid")
    if len(raw_codes) != len(raw_unique):
        reasons.append("quotes_codes_duplicate_or_invalid")
    page_counts = receipt.get("page_counts")
    if (receipt.get("duplicate_codes") != [] or receipt.get("invalid_code_rows") != 0
            or receipt.get("row_count") != len(df) or receipt.get("unique_codes") != len(raw_unique)
            or not isinstance(page_counts, list) or not page_counts
            or not all(type(n) is int and n >= 0 for n in page_counts)
            or sum(page_counts) != len(df)
            or receipt.get("requests_started") != len(page_counts)
            or receipt.get("pages_completed") != len(page_counts)):
        reasons.append("collector_integrity")
    df = df[df["代码"].map(_valid_code).astype(bool)]
    actual_codes = df["代码"].tolist()
    actual = set(actual_codes)
    out_of_scope_codes = sorted(raw_unique - actual)
    missing = sorted(expected - actual)
    unexpected = sorted(actual - expected)
    if missing or unexpected:
        reasons.append("universe_coverage_mismatch")
    date_fields = [c for c in _DATE_FIELDS if c in df.columns]
    if not date_fields:
        reasons.append("quote_date_missing")
    elif not all(df[c].map(lambda v: isinstance(v, str) and v == trade_date).all()
                 for c in date_fields):
        reasons.append("quote_date_mismatch")
    missing_fields = [c for c in VALUE_FIELDS if c not in df.columns]
    if missing_fields:
        reasons.append("missing_value_fields")
    valid = pd.Series(True, index=df.index, dtype=bool)
    field_valid_counts = {}
    for column in VALUE_FIELDS:
        if column not in df:
            valid[:] = False
            field_valid_counts[column] = 0
            continue
        raw = df[column]
        v = pd.to_numeric(raw, errors="coerce")
        ok = v.notna() & (v.abs() < float("inf"))
        ok &= ~raw.map(lambda x: isinstance(x, bool) or type(x).__name__ == "bool_")
        if column == "最新价":
            ok &= v > 0
        elif column in ("换手率", "成交额"):
            ok &= v >= 0
        else:
            ok &= v != 0
        field_valid_counts[column] = int(ok.sum())
        valid &= ok
    valid_codes = {c for c, ok in zip(actual_codes, valid.tolist()) if ok and _valid_code(c)}
    if not valid_codes:
        reasons.append("no_valid_value_rows")
    return {"qualified": not reasons, "reasons": reasons, "trade_date": trade_date,
            "source": receipt.get("source"), "universe_source": universe_source,
            "expected_count": len(expected), "covered_count": len(expected & actual),
            "raw_row_count": len(raw_codes), "raw_unique_codes": len(raw_unique),
            "scope_row_count": len(actual_codes), "out_of_scope_count": len(out_of_scope_codes),
            "out_of_scope_codes": out_of_scope_codes,
            "missing_codes": missing, "unexpected_codes": unexpected,
            "date_fields": date_fields, "missing_fields": missing_fields,
            "field_valid_counts": field_valid_counts, "valid_value_rows": len(valid_codes),
            "valid_value_codes": sorted(valid_codes), "invalid_value_codes": sorted(actual - valid_codes)}


def _canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"), allow_nan=False).encode("utf-8")


def _normalized_universe(universe):
    return {"trade_date": universe["trade_date"], "source": universe["source"],
            "codes": sorted(universe["codes"])}


def save_daily_snapshot(path, df, receipt, *, trade_date, universe):
    report = qualify_daily_snapshot(df, receipt, trade_date=trade_date, universe=universe)
    report["saved"] = False
    if not report["qualified"]:
        return report
    rows = json.loads(df.to_json(orient="records", force_ascii=False, double_precision=15))
    payload = {"schema": 1, "trade_date": trade_date, "universe": _normalized_universe(universe),
               "receipt": receipt, "rows": rows}
    data = _canonical({"payload": payload, "sha256": hashlib.sha256(_canonical(payload)).hexdigest()})
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, prefix=f".{path.name}.", delete=False) as fp:
            temp_path = Path(fp.name)
            fp.write(data)
        os.replace(temp_path, path)
    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)
    report["saved"] = True
    return report


def load_daily_snapshot(path, *, trade_date, universe):
    def failed(reason):
        return None, {"qualified": False, "loaded": False, "trade_date": trade_date,
                      "reasons": [reason]}
    try:
        container = json.loads(Path(path).read_text(encoding="utf-8"))
        payload = container["payload"]
        if hashlib.sha256(_canonical(payload)).hexdigest() != container["sha256"] or payload["schema"] != 1:
            return failed("cache_integrity")
        if payload["trade_date"] != trade_date:
            return failed("cache_trade_date_mismatch")
        if payload["universe"] != _normalized_universe(universe):
            return failed("cache_universe_mismatch")
        df = pd.DataFrame(payload["rows"])
        report = qualify_daily_snapshot(df, payload["receipt"], trade_date=trade_date, universe=universe)
    except FileNotFoundError:
        return failed("cache_missing")
    except (OSError, UnicodeError, ValueError, KeyError, TypeError):
        return failed("cache_invalid")
    report["loaded"] = report["qualified"]
    if not report["qualified"]:
        return None, report
    return df, report
