import re
from types import SimpleNamespace
import pandas as pd
import pytest
import requests
import src.scanner.market_cache as module
from src.scanner.market_cache import MarketCache


def row(code, **changes):
    return dict({'code': code, 'name': '离线用例', 'trade': '10', 'per': '12', 'pb': '1.3', 'turnoverratio': '1', 'amount': '90000000', 'volume': 100, 'date': '2026-12-28', 'ticktime': '15:00:00'}, **changes)


class Response:
    def __init__(self, rows, status=200):
        self.rows, self.status_code = rows, status
    def json(self):
        if isinstance(self.rows, Exception):
            raise self.rows
        return self.rows


@pytest.fixture
def transport(monkeypatch):
    args = SimpleNamespace(now=0., calls=[], responses=[], closed=0)
    def sleep(delay):
        args.now += delay
    monkeypatch.setattr(module, 'time', SimpleNamespace(monotonic=lambda: args.now, sleep=sleep))
    monkeypatch.setattr(MarketCache, 'SINA_PAGE_SIZE', 2)
    monkeypatch.setattr(MarketCache, 'SINA_TOTAL_PAGES', 3)
    def get(url, **kwargs):
        assert kwargs['allow_redirects'] is False
        args.calls.append((int(re.search(r'[?&]page=(\d+)', url)[1]), args.now, kwargs['timeout']))
        response = args.responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return response
    def close():
        args.closed += 1
    monkeypatch.setattr(requests, 'Session', lambda: SimpleNamespace(get=get, close=close))
    def forbid(*a, **k):
        pytest.fail('单轮不得调用旧全量重试、备用或缓存写入')
    monkeypatch.setattr(MarketCache, 'get_all_stocks', forbid)
    monkeypatch.setattr(MarketCache, '_fetch_efinance_market', forbid)
    monkeypatch.setattr(MarketCache, '_accept_snapshot', forbid)
    monkeypatch.setattr(module, '_disk_save', forbid)
    return args


def test_one_sequential_sweep_keeps_source_times_and_no_legacy_cache(transport):
    transport.responses = [Response([row('600001'), row('600002')]), Response([row('000001')]), Response([])]
    df, r = MarketCache().fetch_sina_daily_snapshot(page_interval_s=1.0)
    assert r['completed'] and r['error'] is None
    assert r['terminal_reason'] == 'empty_page'
    assert r['requests_started'] == r['pages_completed'] == 3
    assert r['page_counts'] == [2,1,0]
    assert [(p,t) for p,t,_ in transport.calls] == [(1,0),(2,1),(3,2)]
    assert transport.closed == 1
    assert set(df['代码']) == {'600001','600002','000001'}
    assert set(df['source_date']) == {'2026-12-28'}
    assert set(df['source_ticktime']) == {'15:00:00'}
    assert r['unique_codes'] == 3 and r['missing_fields'] == []


@pytest.mark.parametrize('failure', [Response([],302), Response([],403), Response([],429), Response([],503), Response([],500), requests.Timeout(), requests.ConnectionError(), Response(ValueError('bad json')), Response({'bad':'object'})])
def test_first_error_stops_no_retry_or_fallback(transport, failure):
    transport.responses = [Response([row('600001'),row('600002')]), failure, Response([row('000001')])]
    _, r = MarketCache().fetch_sina_daily_snapshot()
    assert not r['completed'] and r['error']
    assert r['requests_started'] == 2 and r['pages_completed'] == 1
    assert r['row_count'] == 2
    assert [p for p,_,_ in transport.calls] == [1,2]
    assert len(transport.responses) == 1 and transport.closed == 1


def test_empty_first_page_not_success(transport):
    transport.responses = [Response([])]
    df,r=MarketCache().fetch_sina_daily_snapshot()
    assert df.empty and not r['completed'] and r['error']
    assert r['requests_started']==1 and transport.closed==1


def test_late_nonempty_after_short_page_rejected(transport):
    transport.responses=[Response([row('600001')]),Response([row('600002')])]
    _,r=MarketCache().fetch_sina_daily_snapshot()
    assert not r['completed'] and r['error'] and r['requests_started']==2


def test_full_page_limit_is_not_end_proof(transport):
    transport.responses=[Response([row(f'600{i:03d}'),row(f'000{i:03d}')]) for i in range(1,4)]
    _,r=MarketCache().fetch_sina_daily_snapshot()
    assert r['requests_started']==3 and not r['completed'] and r['terminal_reason']=='page_limit'


def test_elapsed_budget_prevents_next_request(transport):
    transport.responses=[Response([row('600001'),row('600002')])]
    _,r=MarketCache().fetch_sina_daily_snapshot(page_interval_s=1, timeout_s=.5)
    assert not r['completed'] and r['error'] and r['requests_started']==1
    assert transport.calls==[(1,0,.5)] and transport.closed==1


def test_preserves_only_real_dates_and_reports_field_and_identity_gaps(transport):
    a=row('600001'); b=row('600001'); c=row('000001',pb='--',trade='0'); d=row('bad')
    for r in (a,b,c,d):
        del r['date']; del r['per']
    transport.responses=[Response([a,b]),Response([c,d]),Response([])]
    df,r=MarketCache().fetch_sina_daily_snapshot()
    assert r['row_count']==4 and r['unique_codes']==2 and r['duplicate_codes']==['600001'] and r['invalid_code_rows']==1
    assert 'source_date' not in df and r['source_time_fields']==['ticktime']
    assert '市盈率-动态' in r['missing_fields'] and r['field_valid_counts']['市盈率-动态']==0
    assert r['field_valid_counts']['最新价']==1 and r['field_valid_counts']['市净率']==1
