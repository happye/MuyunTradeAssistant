from threading import Event, Lock
from urllib.parse import parse_qs, urlparse

import pandas as pd
import pytest
import requests

import src.scanner.market_cache as module
from src.scanner.market_cache import MarketCache


class Response:
    def __init__(self, page, fault):
        self.page = page
        self.fault = fault
        self.status_code = 503 if page == 17 and fault == 'http503' else 200

    def json(self):
        n, fault = self.page, self.fault
        if n == 17:
            if fault == 'badjson':
                raise ValueError('Expecting value')
            if fault == 'hole':
                return []
            if fault == 'nullhole':
                return None
            if fault == 'badshape':
                return {}
            if fault == 'baditem':
                return ['not-row']
        if n > 70:
            return None if n % 2 else []
        return [{'code': f'{600000 + (n-1)*80 + i:06d}', 'trade': '10.00'}
                for i in range(64 if n == 70 else 80)]


@pytest.fixture
def cache(monkeypatch, tmp_path):
    for attr, val in [('_shared_stock_df', None), ('_shared_stock_ts', 0.0),
                      ('_shared_stock_count', 0), ('_shared_fail_ts', 0.0)]:
        monkeypatch.setattr(MarketCache, attr, val)
    monkeypatch.setattr(module, '_DISK_CACHE_DIR', tmp_path)
    monkeypatch.setattr(module, '_disk_enabled', lambda: True)
    monkeypatch.setattr('time.sleep', lambda *_: None)
    monkeypatch.setattr(MarketCache, '_fetch_efinance_market', lambda self: None)
    return MarketCache()


def wire_transport(monkeypatch, fault):
    def get(self, url, **kwargs):
        page = int(parse_qs(urlparse(url).query)['page'][0])
        if page == 17 and fault == 'connerror':
            raise OSError('fixture disconnected')
        return Response(page, fault)
    monkeypatch.setattr(requests.Session, 'get', get)


@pytest.mark.parametrize('fault', ['http503', 'badjson', 'hole', 'nullhole', 'badshape', 'baditem', 'connerror'])
def test_partial_sina_pages_are_not_returned_or_cached(cache, monkeypatch, tmp_path, caplog, fault):
    wire_transport(monkeypatch, fault)
    assert cache.get_all_stocks().empty
    assert MarketCache._shared_stock_df is None
    assert MarketCache._shared_stock_count == 0
    assert not (tmp_path / 'stocks_df.pkl').exists()
    assert '拒绝本轮不完整快照' in caplog.text
    assert '第17页' in caplog.text


def test_successful_sina_pages_allow_empty_tail(cache, monkeypatch, tmp_path):
    wire_transport(monkeypatch, 'healthy')
    rows = cache.get_all_stocks()
    assert len(rows) == rows['代码'].nunique() == 5584
    assert MarketCache._shared_stock_df is rows
    assert len(pd.read_pickle(tmp_path/'stocks_df.pkl')['data']) == 5584


def test_partial_sina_pages_switch_to_existing_backup(cache, monkeypatch, tmp_path):
    wire_transport(monkeypatch, 'http503')
    backup = pd.DataFrame({'代码': [f'{300000+i:06d}' for i in range(30)], '最新价': [20.0]*30})
    calls = []
    monkeypatch.setattr(MarketCache, '_fetch_efinance_market', lambda self: calls.append(1) or backup)
    assert cache.get_all_stocks() is backup
    assert calls == [1]
    assert pd.read_pickle(tmp_path/'stocks_df.pkl')['data'].equals(backup)


@pytest.fixture
def counted_sina(cache, monkeypatch):
    def configure(fault):
        state = {'sweeps': 0, 'requests': 0, 'backup': 0, 'sleeps': 0}
        lock = Lock()

        class Session:
            def __init__(self):
                state['sweeps'] += 1
                self.number = state['sweeps']
                self.pages = 0
                self.all_started = Event()

            def get(self, url, **kwargs):
                page = int(parse_qs(urlparse(url).query)['page'][0])
                with lock:
                    state['requests'] += 1
                    self.pages += 1
                    if self.pages == 73:
                        self.all_started.set()
                if page == 73:
                    assert self.all_started.wait(3)
                    if fault == 'readtimeout':
                        raise requests.exceptions.ReadTimeout('fixture')
                    if isinstance(fault, int):
                        r = Response(page, None)
                        r.status_code = fault
                        return r
                if fault == 'empty' or (fault == 'empty_then_success' and self.number < 3):
                    return type('EmptyPage', (), {'status_code': 200, 'json': lambda self: []})()
                return Response(page, 'healthy')

        backup = pd.DataFrame({'代码': [f'{300000+i:06d}' for i in range(30)], '最新价': [20.0]*30})

        def fetch_backup(self):
            state['backup'] += 1
            return backup

        def sleep(seconds):
            assert seconds == 1.5
            state['sleeps'] += 1

        monkeypatch.setattr(requests, 'Session', Session)
        monkeypatch.setattr(MarketCache, '_fetch_efinance_market', fetch_backup)
        monkeypatch.setattr('time.sleep', sleep)
        return state, backup

    return configure


@pytest.mark.parametrize('fault', [403, 429, 503, 'readtimeout'])
def test_explicit_sina_failure_skips_second_sweep(cache, counted_sina, caplog, fault):
    state, backup = counted_sina(fault)
    assert cache.get_all_stocks() is backup
    assert state == {'sweeps': 1, 'requests': 73, 'backup': 1, 'sleeps': 0}
    assert '本次不重复全量分页' in caplog.text


@pytest.mark.parametrize('fault', ['empty', 'empty_then_success'])
def test_valid_empty_sina_response_still_retries(cache, counted_sina, fault):
    state, backup = counted_sina(fault)
    df = cache.get_all_stocks()
    successful = fault == 'empty_then_success'
    assert state == {'sweeps': 3, 'requests': 219, 'backup': int(not successful), 'sleeps': 2}
    assert len(df) == (5584 if successful else 30)
    assert (df is backup) == (not successful)


def test_sina_total_timeout_skips_second_sweep(cache, counted_sina, monkeypatch, caplog):
    from src.data import timeout_call
    state, backup = counted_sina('healthy')

    def timed_out(fns, **kwargs):
        raise timeout_call.ParallelTimeout(0, len(fns))

    monkeypatch.setattr(timeout_call, 'run_parallel_with_deadline', timed_out)
    assert cache.get_all_stocks() is backup
    assert state == {'sweeps': 1, 'requests': 0, 'backup': 1, 'sleeps': 0}
    assert '本次不重复全量分页' in caplog.text
