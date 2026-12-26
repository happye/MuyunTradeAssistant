"""Explicit Tencent HTTP history provider for live technical analysis."""
import math
import os
import re
from datetime import date, datetime, timedelta, timezone

import pandas as pd
import requests

from src.data.net_guard import circuit_breaker, rate_limiter
from src.data.timeout_call import call_with_timeout

URL = "https://proxy.finance.qq.com/ifzqgtimg/appstock/app/newfqkline/get"
COLUMNS = ["日期", "开盘", "收盘", "最高", "最低", "成交量", "成交额"]
CN = timezone(timedelta(hours=8))


def enabled():
    return os.environ.get("MUYUN_HISTORY_SOURCE", "").strip().lower() == "tencent"


def window_start(start):
    # Shared daily input includes the first aggregation bucket.
    d = date.fromisoformat(str(start)).replace(day=1)
    return (d - timedelta(days=d.weekday())).isoformat()


def expected_tail(end):
    """Use only an independently qualified, cached trading calendar."""
    now = datetime.now(CN)
    wanted = date.fromisoformat(str(end))
    if wanted > now.date():
        raise ValueError("历史K线结束日不能晚于当前日期")
    # The provider's final daily bar may not be completed until evening.
    if wanted == now.date() and now.hour < 18:
        wanted -= timedelta(days=1)
    from src.core.fear_index.history import trading_days
    try:
        cal = trading_days(allow_refresh=False)
    except (RuntimeError, OSError, TypeError, ValueError):
        return None
    fmt = wanted.isoformat()
    if not cal.get("qualified") or not cal["start"] <= fmt <= cal["end"]:
        return None
    return max((d for d, flag in cal["days"].items() if d <= fmt and flag == 1), default=None)


def _volume_scale(symbol, adjust):
    if not re.fullmatch(r"(?:sh|sz)\d{6}", symbol):
        raise ValueError("腾讯历史行情暂不支持此市场或代码")
    is_index = symbol.startswith(("sh000", "sz399"))
    if is_index and adjust != "":
        raise ValueError("指数行情必须是不复权")
    if not is_index and not symbol.startswith(("sh60", "sh688", "sh689", "sz00", "sz30")):
        raise ValueError("腾讯历史行情本次限定沪深A股/指数，不支持该证券类别")
    # AKShare 1.20.26/1.20.36: STAR raw shares; other A shares/indices lots.
    return 1 if symbol.startswith(("sh688", "sh689")) else 100


def parse_daily(payload, symbol, adjust, start, end):
    lo, hi = date.fromisoformat(str(start)).isoformat(), date.fromisoformat(str(end)).isoformat()
    if lo > hi or adjust not in ("", "qfq", "hfq"):
        raise ValueError("历史日期或复权参数不合法")
    scale = _volume_scale(symbol, adjust)
    key = f"{adjust}day"
    rows = payload.get("data", {}).get(symbol, {}).get(key)
    if not isinstance(rows, list) or not rows:
        raise ValueError(f"腾讯历史缺少请求的 {key}，不得改用其他复权口径")
    parsed_dates = [date.fromisoformat(row[0]).isoformat() for row in rows]
    if lo < min(parsed_dates):
        raise ValueError("腾讯近期640根数据未覆盖所请求起日")
    records = {}
    for d, row in zip(parsed_dates, rows):
        if not lo <= d <= hi:
            continue
        if len(row) < 9 or d in records:
            raise ValueError("腾讯历史缺少真实量额字段或存在重复日期")
        o, c, h, l, v, a = map(float, (row[1], row[2], row[3], row[4], row[5], row[8]))
        if not all(math.isfinite(x) and x > 0 for x in (o, c, h, l, v, a)) or l > min(o, c) or h < max(o, c):
            raise ValueError("腾讯历史价量额字段无效")
        records[d] = (d, o, c, h, l, v * scale, a * 10000)
    if not records:
        raise ValueError("腾讯历史请求区间无可用交易日")
    return pd.DataFrame([records[d] for d in sorted(records)], columns=COLUMNS)


def fetch_daily(symbol, adjust, start, end):
    _volume_scale(symbol, adjust)
    if not circuit_breaker.allow("tencent_history"):
        raise ConnectionError("腾讯历史数据源冷却中")
    params = {"param": f"{symbol},day,{start},{end},640,{adjust}"}
    rate_limiter.wait("tencent_history")
    try:
        resp = call_with_timeout(
            lambda: requests.get(URL, params=params, timeout=15,
                                 headers={"Referer": "https://gu.qq.com/", "User-Agent": "Mozilla/5.0"}),
            timeout=25,
        )
        resp.raise_for_status()
        frame = parse_daily(resp.json(), symbol, adjust, start, end)
    except Exception:
        circuit_breaker.record_failure("tencent_history")
        raise
    circuit_breaker.record_success("tencent_history")
    return frame


def select_period(daily, period, start, end):
    lo, hi = date.fromisoformat(str(start)).isoformat(), date.fromisoformat(str(end)).isoformat()
    frame = daily.sort_values("日期").copy()
    dates = frame.loc[frame["日期"].between(lo, hi), "日期"]
    if dates.empty:
        raise ValueError("请求区间无真实日K")
    actual = dates.max()
    expected = expected_tail(hi)
    if expected and actual < expected:
        raise ValueError(f"腾讯日K仅到 {actual}，缺已证日历应有交易日 {expected}")
    if period in ("weekly", "monthly"):
        buckets = pd.to_datetime(frame["日期"]).dt.to_period("W-FRI" if period == "weekly" else "M")
        frame = frame.groupby(buckets, sort=True).agg({
            "日期": "last", "开盘": "first", "收盘": "last", "最高": "max", "最低": "min",
            "成交量": "sum", "成交额": "sum",
        }).reset_index(drop=True)
    elif period != "daily":
        raise ValueError(f"不支持历史周期：{period}")
    frame["preclose"] = frame["收盘"].shift(1)
    result = frame.loc[frame["日期"].between(lo, hi)].reset_index(drop=True)
    result.attrs["history_last_date"] = actual
    result.attrs["history_freshness"] = "TRADING_DAY_COVERED" if expected else "UNKNOWN"
    return result
