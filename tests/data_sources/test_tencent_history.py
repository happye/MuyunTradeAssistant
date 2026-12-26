import math
import time
import pandas as pd
import pytest

from src.data import tencent_history as tx
from src.data.akshare_client import AKShareClient


def row(d, o=10, c=11, h=12, l=9, v=5, amount=1.2):
    return [d, o, c, h, l, v, "", 1, amount, ""]


def payload(rows, symbol="sh600519", key="qfqday"):
    return {"data": {symbol: {key: rows}}}


def test_strict_rich_columns_window_and_units():
    raw = payload([row("2026-10-08"), row("2026-10-09"), row("2026-10-12")])
    frame = tx.parse_daily(raw, "sh600519", "qfq", "2026-10-09", "2026-10-09")
    assert frame["日期"].tolist() == ["2026-10-09"]
    assert frame["成交量"].tolist() == [500.0]
    assert frame["成交额"].tolist() == [12000.0]
    kc = tx.parse_daily(payload([row("2026-10-09")], "sh688001"), "sh688001", "qfq", "2026-10-09", "2026-10-09")
    assert kc["成交量"].tolist() == [5.0]
    index = tx.parse_daily(payload([row("2026-10-09")], "sh000300", "day"), "sh000300", "", "2026-10-09", "2026-10-10")
    assert index["日期"].tolist() == ["2026-10-09"]
    assert index["成交量"].tolist() == [500.0]


@pytest.mark.parametrize("raw", [
    payload([row("2026-10-09")], symbol="sh600000"),
    payload([row("2026-10-09")], key="day"),
    payload([row("2026-10-09")[:6]]),
    payload([row("2026-10-09", amount=float("nan"))]),
    payload([row("2026-10-09"), row("2026-10-09")]),
    payload([row("2026-10-12")]),
])
def test_missing_symbol_adjust_amount_duplicate_or_range_is_not_success(raw):
    with pytest.raises(ValueError):
        tx.parse_daily(raw, "sh600519", "qfq", "2026-10-09", "2026-10-12")


def test_stale_tail_cannot_claim_fresh_history(monkeypatch):
    monkeypatch.setattr(tx, "expected_tail", lambda *_: "2026-10-13")
    raw = payload([row("2026-10-09")])
    df = tx.parse_daily(raw, "sh600519", "qfq", "2026-10-09", "2026-10-13")
    with pytest.raises(ValueError):
        tx.select_period(df, "daily", "2026-10-09", "2026-10-13")


def test_unknown_calendar_reports_actual_date(monkeypatch):
    monkeypatch.setattr(tx, "expected_tail", lambda *_: None)
    df = tx.parse_daily(payload([row("2026-10-09")]), "sh600519", "qfq", "2026-10-09", "2026-10-13")
    got = tx.select_period(df, "daily", "2026-10-09", "2026-10-13")
    assert got.attrs["history_last_date"] == "2026-10-09"
    assert got.attrs["history_freshness"] == "UNKNOWN"


def test_strict_calendar_accepts_actual_holiday_without_weekday_guess(monkeypatch):
    from src.core.fear_index import history
    def calendar(*, allow_refresh):
        assert allow_refresh is False
        days = {"2025-09-30": 1, "2025-10-09": 1}
        days.update({f"2025-10-{n:02d}": 0 for n in range(1, 9)})
        return {"qualified": True, "start": "2025-09-30", "end": "2025-10-09", "days": days}
    monkeypatch.setattr(history, "trading_days", calendar)
    assert tx.expected_tail("2025-10-08") == "2025-09-30"
    df = tx.parse_daily(payload([row("2025-09-30")]), "sh600519", "qfq", "2025-09-30", "2025-10-08")
    got = tx.select_period(df, "daily", "2025-09-30", "2025-10-08")
    assert got.attrs["history_last_date"] == "2025-09-30"
    assert got.attrs["history_freshness"] == "TRADING_DAY_COVERED"
    with pytest.raises(ValueError):
        tx.select_period(df, "daily", "2025-09-30", "2025-10-09")


def daily_frame():
    raw = payload([row("2026-10-09"), row("2026-10-12", o=11, c=12, h=13, l=10),
                   row("2026-10-13", o=12, c=13, h=14, l=11)])
    return tx.parse_daily(raw, "sh600519", "qfq", "2026-10-09", "2026-10-13")


def test_week_month_rollup_and_real_preclose(monkeypatch):
    monkeypatch.setattr(tx, "expected_tail", lambda *_: None)
    df = daily_frame()
    daily = tx.select_period(df, "daily", "20261009", "20261013")
    assert math.isnan(daily["preclose"].iloc[0])
    assert daily["preclose"].iloc[1] == 11
    weekly = tx.select_period(df, "weekly", "20261009", "20261013")
    assert weekly["日期"].tolist() == ["2026-10-09", "2026-10-13"]
    month = tx.select_period(df, "monthly", "20261009", "20261013")
    assert month.iloc[0][tx.COLUMNS].tolist() == ["2026-10-13", 10.0, 13.0, 14.0, 9.0, 1500.0, 36000.0]


def test_native_entry_reuses_source_specific_daily_cache(monkeypatch):
    monkeypatch.setenv("MUYUN_HISTORY_SOURCE", "tencent")
    monkeypatch.setattr(tx, "expected_tail", lambda *_: None)
    store = {}
    calls = []
    monkeypatch.setattr(AKShareClient, "_kline_disk_load", lambda key: store.get(key))
    monkeypatch.setattr(AKShareClient, "_kline_disk_save", lambda key, frame: store.__setitem__(key, frame.copy()))
    def fetch(*args):
        calls.append(args)
        return daily_frame()
    monkeypatch.setattr(tx, "fetch_daily", fetch)
    def wrong_source(*args, **kwargs):
        raise AssertionError("explicit tencent history must not access legacy sources")
    monkeypatch.setattr(AKShareClient, "_get_historical_kline_uncached", wrong_source)
    for p, n in [("daily", 3), ("weekly", 2), ("monthly", 1)]:
        got = AKShareClient.get_historical_kline("600519", period=p, start_date="20261009", end_date="20261013")
        assert len(got) == n
    assert len(calls) == 1 and all(k.startswith("txsh600519_daily_qfq_") for k in store)


def test_benchmark_index_uses_unadjusted_rows_and_isolated_cache(monkeypatch):
    monkeypatch.setenv("MUYUN_HISTORY_SOURCE", "tencent")
    monkeypatch.setattr(tx, "expected_tail", lambda *_: None)
    dates = pd.bdate_range(end="2026-12-25", periods=260).strftime("%Y-%m-%d")
    frame = pd.DataFrame({"日期": dates, "开盘": range(1, 261), "收盘": range(2, 262),
                          "最高": range(2, 262), "最低": range(1, 261), "成交量": 1000, "成交额": 10000})
    def fetch(symbol, adjust, *rest):
        assert symbol == "sh000300" and adjust == ""
        return frame
    monkeypatch.setattr(tx, "fetch_daily", fetch)
    old = {"sh.000300": (time.time(), {"trend": "LEGACY"})}
    monkeypatch.setattr(AKShareClient, "_index_trend_cache", old)
    got = AKShareClient._get_index_trend()
    assert got["trend"] == "BULLISH" and got["ma250"] is not None
    assert old["sh.000300"][1]["trend"] == "LEGACY"
    assert old[("tencent", "sh.000300")][1] == got



def test_daily_failure_does_not_refetch_for_week_month_or_index(monkeypatch):
    monkeypatch.setenv("MUYUN_HISTORY_SOURCE", "tencent")
    calls = []
    monkeypatch.setattr(AKShareClient, "get_realtime_quote", lambda _: {
        "stock_code": "600519", "stock_name": "fixture", "price": 10.0, "volume": 1000,
    })
    monkeypatch.setattr(AKShareClient, "get_historical_kline",
                        lambda _, **kwargs: calls.append(kwargs["period"]) or None)
    monkeypatch.setattr(AKShareClient, "_get_index_trend",
                        lambda: pytest.fail("should not fetch index when daily is absent"))
    data = AKShareClient._calculate_indicators_uncached("600519")
    assert calls == ["daily"]
    assert data is not None and data.ma5 is None and data.macd_hist is None



def test_request_daily_cache_works_when_disk_unavailable(monkeypatch):
    monkeypatch.setenv("MUYUN_HISTORY_SOURCE", "tencent")
    monkeypatch.setattr(tx, "expected_tail", lambda *_: None)
    calls = []
    monkeypatch.setattr(AKShareClient, "_kline_disk_load", lambda key: None)
    monkeypatch.setattr(AKShareClient, "_kline_disk_save", lambda key, frame: None)
    monkeypatch.setattr(tx, "fetch_daily", lambda *args: calls.append(args) or daily_frame())
    request_daily = {}
    for period in ("daily", "weekly", "monthly"):
        assert not AKShareClient.get_historical_kline(
            "600519", period=period, start_date="20261009", end_date="20261013",
            _request_daily=request_daily,
        ).empty
    assert len(calls) == 1
