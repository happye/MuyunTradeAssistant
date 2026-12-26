"""回测无行情不可报成零收益；测试仅替换历史数据源，不替换引擎和用户入口。"""

import json
import re
import sys
import time

import pandas as pd
import pytest

from src.cli import main as cli
from src.core.backtest_engine import BacktestEngine
from src.data import akshare_client, baostock_session
from src.data.data_feeder import DataFeeder
from src.web import app as web

_START = "2024-02-01"
_END = "2024-04-01"
_MISSING = "600519"
_VALID = "000001"


@pytest.fixture
def historical_source(monkeypatch):
    """给指定证券提供平盘的合成日线；另一只证券的数据源失败。"""
    days = pd.bdate_range("2023-12-01", _END).strftime("%Y-%m-%d")
    bars = pd.DataFrame({
        "date": days, "open": 10.0, "high": 10.0, "low": 10.0,
        "close": 10.0, "volume": 1_000_000, "amount": 10_000_000,
    })
    monkeypatch.setattr(baostock_session, "run", lambda query, **_: query())
    monkeypatch.setattr(akshare_client, "_ensure_baostock_login", lambda: True)
    monkeypatch.setattr(akshare_client, "_baostock_logout", lambda: None)
    monkeypatch.setattr(DataFeeder, "_fetch_stock_kline",
                        lambda feeder, *_: None if feeder.stock_code == _MISSING else bars.copy())
    monkeypatch.setattr(DataFeeder, "_fetch_index_kline", lambda *_: bars.copy())


def test_cli_data_failure_is_nonzero_and_does_not_export(
        historical_source, monkeypatch, capsys, tmp_path):
    report = tmp_path / "missing.json"
    monkeypatch.setattr(sys, "argv", [
        "muyun", "-b", _MISSING, "--start", _START, "--end", _END,
        "--export-analysis-json", str(report),
    ])
    with pytest.raises(SystemExit) as stopped:
        cli.main()
    assert stopped.value.code == 1
    out = capsys.readouterr().out
    assert "历史K线加载失败" in out
    assert "回测结果" not in out
    assert not report.exists()


def test_repl_data_failure_returns_to_prompt(historical_source, monkeypatch, capsys):
    import start

    inputs = iter([f"b {_MISSING} {_START} {_END}", "q"])
    monkeypatch.setattr(sys, "argv", ["start.py"])
    monkeypatch.setattr("builtins.input", lambda _: next(inputs))
    start.main()
    out = capsys.readouterr().out
    assert "历史K线加载失败" in out
    assert "回测结果" not in out
    assert "再见" in out


@pytest.mark.parametrize("code", [_MISSING, _VALID])
def test_web_poll_has_distinct_failure_and_zero_trade_states(
        historical_source, monkeypatch, code):
    # 既有冷启动测试独立覆盖引擎初始化；此处保留真实回测、后台线程与HTML。
    monkeypatch.setattr(web, "_scanner", object())
    with web.app.test_client() as client:
        start = client.post(f"/backtest/{code}", data={"start": _START, "end": _END})
        assert start.status_code == 200
        url = re.search(r'hx-get="(/backtest-task/[a-f0-9]+)"', start.get_data(as_text=True)).group(1)
        deadline = time.monotonic() + 5
        while True:
            poll = client.get(url)
            assert poll.status_code == 200
            body = poll.get_data(as_text=True)
            if 'hx-trigger="every 2s"' not in body:
                break
            assert time.monotonic() < deadline, "回测后台未在约定时间终止"
            time.sleep(0.02)
    if code == _MISSING:
        assert "历史K线加载失败" in body
        assert "回测结果" not in body
    else:
        assert "回测结果" in body
        assert "+0.00%" in body
        assert "交易次数: 0" in body


def test_backtest_empty_window_is_not_a_zero_trade_success(historical_source):
    after_bars = BacktestEngine(_VALID, "2024-04-02", "2024-04-05")
    with pytest.raises(RuntimeError, match="无可回放的交易日行情"):
        after_bars.run()

    real_window = BacktestEngine(_VALID, _START, _END).run()
    assert real_window.daily_snapshots
    assert real_window.total_trades == 0


def test_no_history_does_not_enter_monte_carlo(historical_source):
    eng = BacktestEngine(_MISSING, _START, _END)
    with pytest.raises(RuntimeError, match="历史K线加载失败"):
        eng.run_monte_carlo(n_simulations=2)


def test_batch_excludes_failed_symbol_and_retains_good_zero_trade(
        historical_source, capsys):
    payload = cli.run_batch_validation([_MISSING, _VALID], _START, _END)
    assert payload["summary"]["failure_count"] == payload["summary"]["success_count"] == 1
    assert [stock["stock_code"] for stock in payload["stocks"]] == [_VALID]
    assert payload["stocks"][0]["total_trades"] == 0
    assert payload["summary"]["average_return_pct"] == 0.0
    assert "历史K线加载失败" in payload["failures"][0]["error"]
    assert "历史K线加载失败" in capsys.readouterr().out


def test_batch_all_failed_does_not_export_zero_average(
        historical_source, monkeypatch, capsys, tmp_path):
    report = tmp_path / "batch.json"
    monkeypatch.setattr(sys, "argv", [
        "muyun", "--batch-backtest-codes", _MISSING, "--start", _START, "--end", _END,
        "--export-batch-validation-json", str(report),
    ])
    with pytest.raises(SystemExit) as stopped:
        cli.main()
    assert stopped.value.code == 1
    payload = json.loads(report.read_text(encoding="utf-8"))
    assert payload["summary"]["success_count"] == 0
    assert payload["summary"]["failure_count"] == 1
    assert payload["summary"]["average_return_pct"] is None
    assert payload["summary"]["average_excess_return_pct"] is None
    assert "无可统计的成功回测" in capsys.readouterr().out
