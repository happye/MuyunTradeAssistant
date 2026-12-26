from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from types import SimpleNamespace
import time
import pytest
import test_o0_exceptional_account as o0
from src.data.account_service import AccountService
from src.data.models import (StockData, ScanCandidate, DecisionResult, SignalType, MarketState,
    PositionAction, StrategyDecision, StrategyState, TradeLifecycle)
from src.core.decision_contract import DesiredAction, ExecutionStatus
from src.core.execution_layer import ExecutionEvaluation
from src.core import portfolio_policy
from src.scanner import scanner_engine as sm
from src.scanner.market_cache import MarketCache
from src.data import account_valuation

H = '000001'
A = '600001'
B = '600002'

@pytest.fixture
def joint_env(tmp_path, monkeypatch):
    o0._isolate(tmp_path, monkeypatch)
    monkeypatch.setenv('MUYUN_NAV_QUOTES','1')
    day = datetime.now(ZoneInfo('Asia/Shanghai')).date()
    env = SimpleNamespace(day=day.isoformat(), quote_day=day.isoformat(), held=H,codes=[A,B],
        profile={'per_stock_max':.2,'industry_max':.5,'default_pressure_loss_rate':.4},
        reads=[],quotes=[],solve_calls=[],mutate=False,blocked=set(),held_indicator_price=100.)
    env.svc = AccountService(o0.account_module.DEFAULT_LEDGER_PATH)
    opening=(day-timedelta(days=3)).isoformat()
    assert all(r.ok for r in env.svc.opening_import(opening_cash=60000.,trade_date=opening,
        lots=[{'security_id':H,'quantity':400,'cost_price':100.,'acquired_at':opening}]))
    env.version=env.svc.account_version()
    original_snapshot=AccountService.snapshot
    def read_snapshot(self):
        result=original_snapshot(self)
        env.reads.append(result.account_version)
        return result
    monkeypatch.setattr(AccountService,'snapshot',read_snapshot)
    def quotes(codes):
        env.quotes.append(list(codes))
        return {H:{'price':100.,'effective_at':env.quote_day}} if H in codes else {}
    monkeypatch.setattr(account_valuation,'default_quote_fn',quotes)
    monkeypatch.setattr(MarketCache,'_shared_industry_stocks',{'受控同组':[H,A,B]})
    monkeypatch.setattr(MarketCache,'_shared_industry_stocks_ts',{'受控同组':time.time()})
    def stock(code):
        if env.mutate and code==B:
            assert all(r.ok for r in env.svc.opening_import(opening_cash=1000.,trade_date=opening))
        return StockData(stock_code=code,stock_name='测试'+code,price=env.held_indicator_price if code==H else 10.,
            volume=100000,ma5=9.,ma20=9.,ma60=9.,quote_as_of=env.quote_day)
    monkeypatch.setattr(sm.AKShareClient,'calculate_indicators',staticmethod(stock))
    class Engine:
        def analyze(self,data,**kwargs):
            code=data.stock_code
            held=code==H
            action=PositionAction.ADD if held else PositionAction.OPEN
            ratio=.4 if held else .08
            dr=DecisionResult(stock=data,state=MarketState.TRANSITION,decision=SignalType.BUY,
                score=.9 if code==A else .8,data_gaps=[])
            sd=StrategyDecision(decision=SignalType.BUY,position_action=action,position_ratio=ratio,
                lifecycle_before=TradeLifecycle.OPEN if held else TradeLifecycle.FLAT,
                lifecycle_after=TradeLifecycle.OPEN,new_state=StrategyState())
            blocked=code in env.blocked
            ev=ExecutionEvaluation(action,action,blocked,'受控停牌' if blocked else '',0.,0.,0.,
                execution_status=ExecutionStatus.BLOCKED if blocked else ExecutionStatus.UNKNOWN)
            return dr,sd,ev,None
    env.engine=sm.ScannerEngine.__new__(sm.ScannerEngine)
    env.engine._orchestrator=Engine()
    env.candidates=[ScanCandidate(stock_code=c,stock_name='测试'+c,price=10.,turnover_rate=2.,
        volume_ratio=1.,amplitude=2.,amount=1e8) for c in env.codes]
    real_solve=portfolio_policy.solve_budget
    def actual_solve(proposals,holdings,constraints,**kw):
        env.solve_calls.append((proposals,holdings,constraints,kw))
        return real_solve(proposals,holdings,constraints,**kw)
    monkeypatch.setattr(portfolio_policy,'solve_budget',actual_solve)
    return env

def _run(e, codes=None):
    return e.engine.deep_analyze(codes or e.codes,candidates=e.candidates,ai_enabled=False,
        portfolio_risk_profile=e.profile)

def _bundle(rows):
    bundles=[r['portfolio_budget'] for r in rows if 'portfolio_budget' in r]
    assert len(bundles)==1
    return bundles[0]

def test_native_deep_reads_account_once(joint_env):
    e=joint_env
    rows=e.engine.deep_analyze(e.codes,candidates=e.candidates,ai_enabled=False)
    assert all(r['success'] for r in rows)
    assert e.reads == [e.version]

def test_g5_shared_budget_applies_single_industry_cap(joint_env):
    e=joint_env; before=e.svc.log.path.read_bytes()
    rows=_run(e); b=_bundle(rows)
    assert all(r['success'] and r['decision_packet'].portfolio_revision==e.version for r in rows)
    assert b['status']=='INDICATIVE' and b['account_version']==e.version and b['group']=='受控同组'
    assert e.reads==[e.version] and e.quotes==[[H]] and len(e.solve_calls)==1
    props, holdings, constraints, kwargs=e.solve_calls[0]
    assert {p.stock_code for p in props}=={A,B}
    assert len(holdings)==1 and holdings[0].stock_code==H and holdings[0].weight==pytest.approx(.4)
    assert constraints.cash_nav==pytest.approx(.6) and constraints.industry_max==.5
    assert kwargs['sell_eligible_nav']==0.
    sol=b['solution']
    assert sorted(x.add_weight for x in sol.adds)==pytest.approx([.02,.08])
    assert sum(x.add_weight for x in sol.adds)==pytest.approx(.1)
    assert sol.committed_industry_exposure['受控同组']==pytest.approx(.5)
    assert e.svc.log.path.read_bytes()==before

def test_g5_account_change_during_deep_is_stale(joint_env):
    e=joint_env; e.mutate=True
    rows=_run(e); b=_bundle(rows)
    assert e.reads==[e.version]
    assert all(r['success'] and r['decision_packet'].portfolio_revision==e.version for r in rows)
    assert e.svc.account_version()!=e.version
    assert b['status']=='STALE' and b['account_version']==e.version and 'solution' not in b

@pytest.mark.parametrize('gap', ['group','quote_date','legacy_holding'])
def test_g5_unknown_combination_never_allocates(joint_env, gap):
    e=joint_env
    if gap=='group': MarketCache._shared_industry_stocks['受控同组']=[H,A]
    elif gap=='quote_date': e.quote_day=(datetime.fromisoformat(e.day).date()-timedelta(days=1)).isoformat()
    else: assert o0.PortfolioManager().add_position('000003',entry_price=10,ratio=.1)
    before=e.svc.log.path.read_bytes()
    b=_bundle(_run(e))
    assert b['status']=='CONDITIONAL' and 'solution' not in b and b['reason']
    assert e.solve_calls==[] and e.svc.log.path.read_bytes()==before

def test_g5_only_real_terminal_new_intent_enters_pool(joint_env):
    e=joint_env; e.blocked.add(B)
    rows=_run(e,[H,A,B]); b=_bundle(rows)
    by={r['stock_code']:r['decision_packet'] for r in rows}
    assert by[H].desired_action is DesiredAction.HOLD
    assert by[B].execution_status is ExecutionStatus.BLOCKED
    assert b['status']=='INDICATIVE' and len(e.solve_calls)==1
    assert [p.stock_code for p in e.solve_calls[0][0]]==[A]
    assert [a.stock_code for a in b['solution'].adds]==[A]


def test_native_repl_joint_budget_receives_profile_and_renders(monkeypatch, joint_env):
    from io import StringIO
    from rich.console import Console
    import start
    from src.cli import main as cli, session_state
    from src.scanner import scanner_engine as scanner
    from src.data import akshare_client
    from test_scan_market_budget import Clock, CONFIG, FakeConfig, fake_load_config, FakeEngine, FakeSaves
    e = joint_env
    FakeConfig.reset(); FakeEngine.reset(); FakeSaves.reset()
    FakeConfig.value = {**CONFIG, 'fusion': {'risk_profile': e.profile}}
    FakeEngine.quick_result = (e.candidates, {'total_stocks': 100, 'after_exclude': 100, 'elapsed_seconds': .1})
    received = []
    def real_deep(self, **kwargs):
        received.append(kwargs)
        return e.engine.deep_analyze(**kwargs)
    monkeypatch.setattr(FakeEngine, 'deep_analyze', real_deep)
    monkeypatch.setattr(scanner, 'ScannerEngine', FakeEngine)
    monkeypatch.setattr(cli, 'load_config', fake_load_config)
    monkeypatch.setattr(akshare_client.AKShareClient, '_get_index_trend', staticmethod(lambda: None))
    monkeypatch.setattr(session_state, 'save_last_scan', FakeSaves().save_last_scan)
    monkeypatch.setattr(session_state, 'persist_scan_report', FakeSaves().persist_scan_report)
    clock = Clock()
    monkeypatch.setattr(time, 'monotonic', clock)
    text = StringIO()
    monkeypatch.setattr(cli, 'console', Console(file=text, width=300, color_system=None))
    start.run_cli(*start.parse_input('scan market deep --budget 600'))
    assert len(received) == 1
    assert received[0]['portfolio_risk_profile'] == e.profile
    assert received[0]['deadline'] == clock.now + 600
    out = text.getvalue()
    assert out.count('本轮统一组合研究额度') == 1
    assert '同一账户版本' in out and '不是可买股数' in out and '10.0%' in out
    assert '候选快照已保存' in out and '分析返回成功 2 只' in out
    assert e.version in out and len(e.solve_calls)==1


def test_new_joint_budget_expired_before_business(monkeypatch, joint_env):
    from src.data import portfolio
    from src.scanner import scanner_engine as scanner
    from test_scan_market_budget import Clock, _boom
    e = joint_env
    clock = Clock()
    monkeypatch.setattr(time, 'monotonic', clock)
    monkeypatch.setattr(e.engine, '_get_orchestrator', _boom)
    monkeypatch.setattr(portfolio, 'PortfolioManager', _boom)
    monkeypatch.setattr(scanner, 'AKShareClient', _boom)
    rows = e.engine.deep_analyze(e.codes, candidates=e.candidates,
        portfolio_risk_profile=e.profile, deadline=clock.now-1)
    assert [r['stock_code'] for r in rows] == e.codes
    assert all(r.get('not_started') is True and r['stop_reason']=='budget_exhausted' and r.get('portfolio_budget') is None for r in rows)
    assert not e.solve_calls and not e.quotes


def test_held_candidate_uses_same_frozen_weight_as_portfolio(joint_env):
    e=joint_env
    e.held_indicator_price=75.
    rows=_run(e,[H,A,B])
    held=next(r for r in rows if r['stock_code']==H)
    assert held['account_context'].confirmed_weight==pytest.approx(.4)
    assert held['decision_packet'].desired_action is DesiredAction.HOLD
    assert {p.stock_code for p in e.solve_calls[0][0]}=={A,B}
