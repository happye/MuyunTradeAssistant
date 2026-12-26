from io import StringIO
from time import time
from types import SimpleNamespace as NS
import pandas as pd
import pytest
from rich.console import Console

from src.scanner import market_cache as mc, scanner_engine as se


@pytest.fixture
def prepared(monkeypatch, tmp_path):
    def setup(storage='memory', stale=True):
        frame = pd.DataFrame({
            '代码': [f'{600000+i:06d}' for i in range(20)], '名称': ['测试']*20,
            '最新价': [10.0]*20, '涨跌幅': [1.0]*20, '换手率': [2.0]*20,
            '市盈率-动态': [10.0]*20, '市净率': [0.8]*20, '成交额': [1e8]*20,
            '成交量': [10000000]*20, '振幅': [3.0]*20,
        })
        stamp = time() - (900 if stale else 60)
        monkeypatch.setattr(mc.MarketCache, '_shared_stock_df', frame if storage=='memory' else None)
        monkeypatch.setattr(mc.MarketCache, '_shared_stock_ts', stamp if storage=='memory' else 0.0)
        monkeypatch.setattr(mc.MarketCache, '_shared_stock_count', len(frame) if storage=='memory' else 0)
        monkeypatch.setattr(mc.MarketCache, '_shared_fail_ts', 0.0)
        monkeypatch.setattr(mc.MarketCache, 'is_trading_hours', lambda self: True)
        market_dir = tmp_path / 'market_cache'
        market_dir.mkdir()
        monkeypatch.setattr(mc, '_DISK_CACHE_DIR', market_dir)
        monkeypatch.setattr(mc, '_disk_enabled', lambda: True)
        if storage == 'disk':
            pd.to_pickle({'ts': stamp, 'data': frame}, market_dir/'stocks_df.pkl')
        seen = {'sina': 0, 'backup': 0, 'enrich': 0}
        def sina(self):
            seen['sina'] += 1
            return None
        def backup(self):
            seen['backup'] += 1
            return None
        def enrich(self, candidates):
            seen['enrich'] += len(candidates)
            return candidates
        monkeypatch.setattr(mc.MarketCache, '_fetch_sina_market', sina)
        monkeypatch.setattr(mc.MarketCache, '_fetch_efinance_market', backup)
        monkeypatch.setattr('time.sleep', lambda *_: None)
        monkeypatch.setattr(se.ScannerEngine, '_enrich_trend_data', enrich)
        engine = se.ScannerEngine()
        return engine, seen, market_dir
    return setup


@pytest.mark.parametrize('storage', ['memory', 'disk'])
@pytest.mark.parametrize('stale', [True, False])
def test_only_valid_market_cache_can_feed_new_scan(prepared, storage, stale):
    engine, seen, market_dir = prepared(storage, stale)
    before = {p.name: p.read_bytes() for p in market_dir.iterdir()}
    candidates, info = engine.quick_scan('value_pick')
    if stale:
        assert candidates == []
        assert '过期行情缓存' in info['error']
        assert seen == {'sina': 3, 'backup': 1, 'enrich': 0}
    else:
        assert len(candidates) == 20 and 'error' not in info
        assert seen == {'sina': 0, 'backup': 0, 'enrich': 20}
    assert info['cache_status']['stocks']['expired'] is stale
    assert {p.name: p.read_bytes() for p in market_dir.iterdir()} == before


@pytest.mark.parametrize('entry', ['cli', 'chat', 'web'])
def test_expired_snapshot_does_not_create_new_native_candidates(prepared, monkeypatch, tmp_path, entry):
    from src.cli import main as cli, session_state as ss
    from src.chat import tools as chat
    from src.web import app as web
    from src.data import portfolio
    from src.data.akshare_client import AKShareClient
    engine, seen, _ = prepared()
    state = tmp_path/'state'
    monkeypatch.setattr(ss, '_STATE_DIR', state)
    monkeypatch.setattr(ss, '_LAST_SCAN_FILE', state/'last_scan.json')
    monkeypatch.setattr(ss, '_SCAN_HISTORY_FILE', state/'scan_history.jsonl')
    monkeypatch.setattr(ss, '_REPORT_DIR', tmp_path/'reports')
    assert ss.save_last_scan([{'code':'000001','name':'原候选','price':9.0}], 'previous')
    before = {p.name:p.read_bytes() for p in state.iterdir()}
    empty_account = NS(request_account_facts=lambda: NS(holding_entries=lambda: ([], False)))
    monkeypatch.setattr(portfolio, 'PortfolioManager', lambda: empty_account)
    if entry == 'cli':
        output = StringIO()
        monkeypatch.setattr(cli, 'console', Console(file=output, width=200))
        monkeypatch.setattr(cli, 'load_config', lambda: {'ai': {'enabled':False}})
        monkeypatch.setattr(AKShareClient, '_get_index_trend', staticmethod(lambda:None))
        monkeypatch.setattr('builtins.input', lambda *_:'q')
        monkeypatch.setattr(se, 'ScannerEngine', lambda **_:engine)
        cli.scan_market('value_pick')
        msg = output.getvalue()
        assert '扫描失败' in msg and '候选股票池' not in msg
    elif entry == 'chat':
        monkeypatch.setattr(chat, '_scanner_engine', engine)
        monkeypatch.setattr(chat, '_portfolio_manager', empty_account)
        msg = chat.scan_market('value_pick')
        assert msg.startswith(chat.TOOL_ERROR_MARK)
    else:
        monkeypatch.setattr(web, '_scanner', engine)
        monkeypatch.setattr(web, '_portfolio', empty_account)
        result = web._scan_work('value_pick')
        monkeypatch.setattr(web, 'get_task', lambda _: {'status':'done','result':result})
        msg = web.app.test_client().get('/scan/fixture').get_data(as_text=True)
        assert '失败:' in msg and '无候选股' not in msg
    assert '过期行情缓存' in msg and '600000' not in msg
    assert seen['enrich'] == 0
    assert {p.name:p.read_bytes() for p in state.iterdir()} == before
    assert not (tmp_path/'reports').exists()


def test_web_returns_underlying_scanner_error_not_normal_empty(monkeypatch):
    from src.web import app as web
    account = NS(request_account_facts=lambda: NS(holding_entries=lambda: ([],False)))
    monkeypatch.setattr(web, '_portfolio', account)
    monkeypatch.setattr(web, '_scanner', NS(quick_scan=lambda **_: ([], {'error':'行情故障原始原因'})))
    result = web._scan_work()
    monkeypatch.setattr(web, 'get_task', lambda _: {'status':'done','result':result})
    html = web.app.test_client().get('/scan/fixture').get_data(as_text=True)
    assert '行情故障原始原因' in html and '无候选股' not in html
