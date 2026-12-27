"""web UI 测试（flask test client）

Phase 1 scan + analyze：mock 引擎验证 threading 后台 + htmx 轮询。
不接真引擎（避免真 scan 4分钟 / analyze 60s）。
"""

import re
import time

import pytest


class _FakeCand:
    def __init__(self, code, name):
        self.stock_code = code
        self.stock_name = name
        self.price = 100.0
        self.change_pct = 2.5
        self.turnover_rate = 1.5
        self.volume_ratio = 1.2
        self.amplitude = 3.0
        self.amount = 10e8


class _FakeScanner:
    def quick_scan(self, **kw):
        return [_FakeCand("600519", "贵州茅台"), _FakeCand("002230", "科大讯飞")], {
            "total_stocks": 3
        }


class _FakePM:
    def __init__(self):
        self._positions = []

    def list_positions(self):
        return self._positions

    def add_position(self, stock_code, stock_name="", entry_price=None, ratio=0.20, lifecycle="OPEN"):
        # M5 起真实现返回 bool（保存成败），替身对齐返回 True=已保存
        class _Pos:
            def __init__(self, code, name, ratio):
                self.stock_code = code
                self.stock_name = name
                self.current_ratio = ratio
                self.entry_price = None
                self.lifecycle = "OPEN"
        self._positions.append(_Pos(stock_code, stock_name, ratio))
        return True

    def to_strategy_state(self, code):
        return None


# analyze mock 对象
class _FakeStockData:
    stock_code = "600519"
    stock_name = "贵州茅台"
    price = 1800.0
    change_pct = 2.5
    ma5 = 1790.0
    ma20 = 1750.0
    ma60 = 1700.0


class _FakeDR:
    class state:
        value = "bullish"
    class decision:
        value = "BUY"
    score = 82.5
    signals = []


class _FakeSD:
    class position_action:
        value = "OPEN"


class _FakeAI:
    adjusted = False


@pytest.fixture
def client(monkeypatch):
    from src.web import app as app_mod, tasks

    monkeypatch.setattr(tasks, "_tasks", {})
    monkeypatch.setattr(app_mod, "_scanner", _FakeScanner())
    monkeypatch.setattr(app_mod, "_orchestrator", None)
    monkeypatch.setattr(app_mod, "_portfolio", _FakePM())

    # mock _analyze_work 返回假结果（避免真 AKShareClient/orchestrator）
    def _fake_analyze(code):
        return {"stock_data": _FakeStockData(), "dr": _FakeDR(),
                "sd": _FakeSD(), "ee": None, "ai": _FakeAI()}
    monkeypatch.setattr(app_mod, "_analyze_work", _fake_analyze)

    app_mod.app.config["TESTING"] = True
    with app_mod.app.test_client() as c:
        yield c


def test_index_renders(client):
    r = client.get("/")
    assert r.status_code == 200
    assert "暮云".encode("utf-8") in r.data
    assert b"hx-post" in r.data
    assert b"scan-panel" in r.data
    assert b"analysis-panel" in r.data
    assert b"/static/htmx.min.js" in r.data


def test_static_htmx_served(client):
    r = client.get("/static/htmx.min.js")
    assert r.status_code == 200
    assert b"htmx" in r.data


def test_scan_returns_progress(client):
    r = client.post("/scan")
    assert r.status_code == 200
    assert "扫描中".encode("utf-8") in r.data
    assert b"hx-get" in r.data
    assert b"every 2s" in r.data


def test_scan_completes_to_table(client):
    r = client.post("/scan")
    assert r.status_code == 200
    time.sleep(0.3)
    m = re.search(r"/scan/([a-f0-9]+)", r.data.decode("utf-8"))
    assert m, f"task_id 未找到: {r.data}"
    task_id = m.group(1)
    r2 = client.get(f"/scan/{task_id}")
    assert r2.status_code == 200
    assert "贵州茅台".encode("utf-8") in r2.data
    assert "600519".encode("utf-8") in r2.data
    assert b'hx-get="/analysis-selection/600519"' in r2.data
    assert b'/analyze/600519' not in r2.data  # 选中不发分析 POST


def test_analyze_returns_progress(client):
    r = client.post("/analyze/600519")
    assert r.status_code == 200
    assert "分析".encode("utf-8") in r.data  # progress running
    assert b"analyze-task" in r.data  # 轮询 /analyze-task/<id>
    assert b"analysis-panel" in r.data  # target


def test_analyze_completes_to_panel(client):
    r = client.post("/analyze/600519")
    assert r.status_code == 200
    time.sleep(0.3)
    m = re.search(r"/analyze-task/([a-f0-9]+)", r.data.decode("utf-8"))
    assert m, f"task_id 未找到: {r.data}"
    task_id = m.group(1)
    r2 = client.get(f"/analyze-task/{task_id}")
    assert r2.status_code == 200
    assert "贵州茅台".encode("utf-8") in r2.data  # 分析栏含股票名
    assert "BUY".encode("utf-8") in r2.data  # 决策
    assert "试探建仓".encode("utf-8") in r2.data  # 仓位动作（OPEN 映射）
    assert b"hx-post" in r2.data  # 加仓按钮联动


def test_pos_add(client):
    r = client.post("/pos/add", data={"code": "600519", "name": "贵州茅台", "price": "1800"})
    assert r.status_code == 200
    assert "已加仓".encode("utf-8") in r.data
    assert "600519".encode("utf-8") in r.data  # positions 片段含


def test_pos_list(client):
    r = client.get("/pos")
    assert r.status_code == 200


def test_reports(client):
    r = client.get("/reports")
    assert r.status_code == 200  # 空或列表都 200


def test_events(client, monkeypatch):
    from src.data import news_client

    monkeypatch.setattr(
        news_client.NewsClient, "get_macro_news_with_status",
        classmethod(lambda cls, max_count=10: ([
            {"title": "测试事件", "time": "2026-07-18", "summary": "测试摘要"}
        ], "ok"))
    )
    r = client.get("/events")
    assert r.status_code == 200
    assert "测试事件".encode("utf-8") in r.data


def test_bz(client, monkeypatch):
    from src.web import app as app_mod

    def _fake_bz(code):
        return {"code": code, "name": "贵州茅台", "norm": 82.0, "grade": "B",
                "raw_grade": "B", "confidence": 0.75, "dims": {}, "warnings": []}
    monkeypatch.setattr(app_mod, "_bz_work", _fake_bz)

    r = client.post("/bz", data={"code": "600519"})
    assert r.status_code == 200
    assert "评分".encode("utf-8") in r.data
    time.sleep(0.3)
    m = re.search(r"/bz-task/([a-f0-9]+)", r.data.decode("utf-8"))
    assert m, f"task_id 未找到: {r.data}"
    r2 = client.get(f"/bz-task/{m.group(1)}")
    assert r2.status_code == 200
    assert "贵州茅台".encode("utf-8") in r2.data
    assert b"B" in r2.data  # grade


def test_backtest(client, monkeypatch):
    from src.web import app as app_mod

    def _fake_bt(code, start, end, capital):
        return {"code": code, "total_return": 15.5, "benchmark": 8.2, "trades": 5}
    monkeypatch.setattr(app_mod, "_backtest_work", _fake_bt)

    r = client.post("/backtest/600519")
    assert r.status_code == 200
    assert "回测".encode("utf-8") in r.data
    time.sleep(0.3)
    m = re.search(r"/backtest-task/([a-f0-9]+)", r.data.decode("utf-8"))
    assert m, f"task_id 未找到: {r.data}"
    r2 = client.get(f"/backtest-task/{m.group(1)}")
    assert r2.status_code == 200
    assert "15.50".encode("utf-8") in r2.data  # total_return
    assert "8.20".encode("utf-8") in r2.data  # benchmark


def _wait_web_task(client, path):
    from src.web.tasks import get_task

    task_id = path.rsplit("/", 1)[-1]
    deadline = time.monotonic() + 3
    while get_task(task_id)["status"] == "running":
        if time.monotonic() > deadline:
            pytest.fail(f"Web task did not finish: {path}")
        time.sleep(0.01)
    return client.get(path).get_data(as_text=True)


def test_same_quote_snapshot_yields_different_candidates_by_native_scan_rule(client, monkeypatch):
    from types import SimpleNamespace

    import pandas as pd

    from src.scanner.scanner_engine import ScannerEngine
    from src.web import app as web

    # Same source rows; only the selected rule changes. The actual scanner, rules,
    # filters, Flask route, worker and template run; live provider calls are replaced.
    rows = pd.DataFrame({
        "代码": ["600519", "000001"], "名称": ["健康回调案例", "低估值案例"],
        "最新价": [10.0, 10.0], "涨跌幅": [-1.0, 1.0], "量比": [0.7, 1.5],
        "换手率": [2.0, 2.0], "振幅": [3.0, 3.0], "成交额": [2e8, 2e8],
        "成交量": [1e7, 1e7], "市盈率-动态": [30.0, 10.0], "市净率": [4.0, 1.0],
        "60日涨跌幅": [5.0, 5.0],
    })
    engine = ScannerEngine()
    monkeypatch.setattr(engine, "market_cache", SimpleNamespace(
        get_all_stocks=lambda: rows, get_cache_status=lambda: {"stocks": {"cached": True}}))
    monkeypatch.setattr(engine, "_enrich_trend_data", lambda candidates: candidates)
    monkeypatch.setattr(web, "_scanner", engine)
    monkeypatch.setattr(web._portfolio, "request_account_facts",
                        lambda: SimpleNamespace(holding_entries=lambda: ([], False)), raising=False)
    for rule, expected, absent in [("healthy_pullback", "600519", "000001"),
                                   ("value_pick", "000001", "600519")]:
        html = client.post("/scan", data={"rule": rule}).get_data(as_text=True)
        html = _wait_web_task(client, re.search(r"/scan/[a-f0-9]+", html)[0])
        assert f'/analysis-selection/{expected}' in html
        assert f'/analysis-selection/{absent}' not in html
        assert rule in html


def test_scan_passes_theme_and_reports_native_filter_failure(client, monkeypatch):
    from src.web import app as web

    seen = []
    def scan(**kwargs):
        seen.append(kwargs["market_query"])
        return [_FakeCand("600519", "测试候选")], {"fallback_unfiltered": True}
    monkeypatch.setattr(web._scanner, "quick_scan", scan)

    html = client.post("/scan", data={"rule": "value_pick", "theme": "测试主题"}).get_data(as_text=True)
    html = _wait_web_task(client, re.search(r"/scan/[a-f0-9]+", html)[0])
    assert seen == ["测试主题"]
    assert "主题：测试主题" in html and "主题未能用于筛选" in html


def test_select_switch_and_return_reuses_recent_analysis(client, monkeypatch):
    from types import SimpleNamespace
    from src.web import app as web, tasks

    calls = []
    def work(code):
        calls.append(code)
        stock = SimpleNamespace(stock_code=code, stock_name=f"测试{code}", price=10,
                                change_pct=1, ma5=None, quote_as_of="2026-12-25T15:00:00+08:00")
        return {"stock_data": stock, "dr": _FakeDR(), "sd": _FakeSD()}
    monkeypatch.setattr(web, "_analyze_work", work)

    selected = client.get("/analysis-selection/600519").get_data(as_text=True)
    assert "尚未开始分析" in selected and 'hx-post="/analyze/600519"' in selected
    assert calls == []

    first = client.post("/analyze/600519").get_data(as_text=True)
    path = re.search(r"/analyze-task/[a-f0-9]+", first)[0]
    result = _wait_web_task(client, path)
    assert "测试600519" in result and "行情时间" in result
    assert calls == ["600519"]

    other = client.get("/analysis-selection/000001").get_data(as_text=True)
    assert "尚未开始分析" in other and 'hx-post="/analyze/000001"' in other
    previous = client.get("/analysis-selection/600519").get_data(as_text=True)
    assert "上次分析 · 缓存" in previous and "2026-12-25T15:00:00+08:00" in previous
    assert "重新分析" in previous
    assert calls == ["600519"]

    task = tasks.get_task(path.rsplit("/", 1)[-1])
    task["finished_ts"] -= web._ANALYSIS_CACHE_SECONDS + 1
    expired = client.get("/analysis-selection/600519").get_data(as_text=True)
    assert "上次分析已超过缓存时限" in expired
    assert "测试600519" not in expired
    assert calls == ["600519"]
    refresh = client.post("/analyze/600519").get_data(as_text=True)
    assert re.search(r"/analyze-task/[a-f0-9]+", refresh)[0] != path
    _wait_web_task(client, re.search(r"/analyze-task/[a-f0-9]+", refresh)[0])
    assert calls == ["600519", "600519"]


def test_running_analysis_follows_selected_stock_and_deduplicates_post(client, monkeypatch):
    from threading import Event
    from src.web import app as web

    began, release = Event(), Event()
    calls = []
    def work(code):
        calls.append(code)
        began.set()
        release.wait(3)
        return {"error": "回归测试故障"}
    monkeypatch.setattr(web, "_analyze_work", work)
    try:
        first = client.post("/analyze/600519").get_data(as_text=True)
        path = re.search(r"/analyze-task/[a-f0-9]+", first)[0]
        assert began.wait(1)
        assert path not in client.get("/analysis-selection/000001").get_data(as_text=True)
        revisit = client.get("/analysis-selection/600519").get_data(as_text=True)
        assert path in revisit and "继续查看同一次分析" in revisit
        again = client.post("/analyze/600519").get_data(as_text=True)
        assert path in again and calls == ["600519"]
    finally:
        release.set()
    assert "回归测试故障" in _wait_web_task(client, path)
    selected = client.get("/analysis-selection/600519").get_data(as_text=True)
    assert "上次分析未成功" in selected
    assert path not in selected
