"""Same-input controlled G7 scan account assembly comparison; no real data or network."""
import os, sys, time, threading, tracemalloc, resource
from statistics import median, quantiles
import test_o0_exceptional_account as o0
from src.data import account_service
from src.data.models import DecisionResult, MarketState, SignalType
from src.scanner import scanner_engine as sm

RUNS, N = 21, 30

def test_g7_scan_account_assembly_perf(tmp_path, monkeypatch, capsys):
    o0._isolate(tmp_path, monkeypatch)
    monkeypatch.setenv('MUYUN_NAV_QUOTES','0')
    codes=[f'{600000+i:06d}' for i in range(N)]
    svc=account_service.AccountService(account_service.DEFAULT_LEDGER_PATH)
    assert all(r.ok for r in svc.opening_import(opening_cash=100000., trade_date='2026-09-20',lots=[{'security_id':c,'quantity':100,'cost_price':10.,'acquired_at':'2026-09-20'} for c in codes]))
    version=svc.account_version(); reads=[]; market=[]; states=[]
    old=account_service.AccountService.snapshot
    def read(s):
        snap=old(s); reads.append(snap.account_version); return snap
    monkeypatch.setattr(account_service.AccountService,'snapshot',read)
    def stock(c):
        market.append(c); return o0._stub_market(c)
    monkeypatch.setattr(sm.AKShareClient,'calculate_indicators',staticmethod(stock))
    class Terminal:
        def analyze(self,data,**kw):
            states.append((data.stock_code,kw['has_position'],kw['strategy_state'].current_position_ratio))
            return DecisionResult(stock=data,state=MarketState.TRANSITION,decision=SignalType.HOLD,score=.5,data_gaps=[]), o0._sd(), o0._eval(), None
    scanner=sm.ScannerEngine.__new__(sm.ScannerEngine); scanner._orchestrator=Terminal()
    expected=int(os.environ['EXPECTED_READS']); base_threads=threading.active_count()
    samples=[]; max_peak=0
    for iteration in range(RUNS+1):
        reads.clear(); market.clear(); states.clear()
        tracemalloc.start(); t=time.perf_counter()
        try:
            rows=scanner.deep_analyze(codes,ai_enabled=False,ranking_config={'enabled':False})
            elapsed=time.perf_counter()-t; current,peak=tracemalloc.get_traced_memory()
        finally: tracemalloc.stop()
        assert all(r['success'] for r in rows) and [r['stock_code'] for r in rows]==codes
        assert reads==[version]*expected and market==codes
        assert states==[(c,True,None) for c in codes]
        if iteration:
            samples.append(elapsed); max_peak=max(max_peak,peak)
    assert len(samples)==RUNS and svc.account_version()==version
    assert threading.active_count()<=base_threads+1
    print(f'G7_SCAN runs={RUNS} stocks={N} snapshots_per_round={expected} candidate_input_calls={N} p50_s={median(samples):.6f} p95_s={quantiles(samples,n=100)[94]:.6f} max_s={max(samples):.6f} peak_python_bytes={max_peak} threads_before={base_threads} threads_after={threading.active_count()} peak_rss_kib={resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}',flush=True)
    sys.stderr.write(capsys.readouterr().out)
