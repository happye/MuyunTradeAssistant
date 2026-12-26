"""G2-PACKET phase2-A: native analysis must persist the same terminal packet as evidence."""
import json
from io import StringIO
import pytest
from rich.console import Console
import start
from src.cli import main as cli
from src.cli.today_service import build_today_view, render_today
from src.chat import tools as chat
from src.core.decision_contract import ExecutionStatus
from src.core.execution_layer import ExecutionEvaluation
from src.data.models import DecisionResult, MarketState, PositionAction, SignalType
from src.data.portfolio import PortfolioManager
from src.data.proposals import Proposal
import test_o0_exceptional_account as o0
import test_p_action_explanation as gold


@pytest.fixture
def harness(tmp_path, monkeypatch):
    o0._isolate(tmp_path, monkeypatch)
    pm = PortfolioManager()
    assert pm.add_position(o0.CODE, stock_name='fixture', entry_price=10., ratio=.3)
    stock = o0._stub_market(o0.CODE)
    situation = {}
    class Engine:
        def analyze(self, data, **kwargs):
            assert kwargs['has_position'] is True
            _, dr, sd, ev, _ = gold.case(situation['action'], situation['status'], .3, situation['target'])
            dr.stock = data
            return dr, sd, ev, None
    monkeypatch.setattr(cli, 'build_live_orchestrator', lambda *a, **k: Engine())
    monkeypatch.setattr(cli, '_cli_rag', lambda: None)
    monkeypatch.setattr(cli, '_print_benzong_summary', lambda *a: None)
    monkeypatch.setattr(cli, '_cached_benzong_brief', lambda *a: None)
    monkeypatch.setattr(cli, '_watch_pool_touch', lambda *a: None)
    monkeypatch.setattr(o0.akshare_module, 'get_stock_data', lambda c: stock)
    monkeypatch.setattr(chat, '_orchestrator', Engine())
    monkeypatch.setattr(chat, '_portfolio_manager', pm)
    monkeypatch.setattr(chat, '_get_stock_data_with_timeout', lambda c: stock)
    def run(which, *, action, status, target):
        situation.update(action=action, status=status, target=target)
        if which == 'chat':
            text = chat.analyze_stock(o0.CODE)
            assert chat.TOOL_ERROR_MARK not in text, text
        else:
            text = o0._repl('l '+o0.CODE if which == 'l' else which)
        row = json.loads((tmp_path/'analysis_evidence.jsonl').read_text(encoding='utf-8').splitlines()[-1])
        return text,row
    return pm, run


@pytest.mark.parametrize('which', ['l','la','chat'])
def test_native_hold_packet_does_not_create_add_proposal(harness, which):
    pm,run=harness
    text,row = run(which,action='ADD',status='ELIGIBLE',target=.3)
    assert row['desired_action']=='HOLD' and row['execution_status']=='NOT_NEEDED'
    assert PortfolioManager().pending_proposals(o0.CODE)==[]
    assert '建议加仓' not in render_today(build_today_view(PortfolioManager()))
    assert PortfolioManager().get_position(o0.CODE).current_ratio == .3


@pytest.mark.parametrize('which', ['l','la','chat'])
def test_native_blocked_exit_persists_same_packet_for_today(harness, tmp_path, which):
    pm,run=harness
    text,row=run(which,action='EXIT',status='BLOCKED',target=0.)
    assert row['desired_action']=='EXIT' and row['execution_status']=='BLOCKED'
    ledger=json.loads((tmp_path/'proposals.json').read_text(encoding='utf-8'))
    pending=PortfolioManager().pending_proposals(o0.CODE)
    assert len(pending)==1 and pending[0].position_action=='CLOSE_ALL'
    packet=ledger['proposals'][-1].get('decision_packet')
    assert packet is not None and packet['decision_id']==row['decision_id']
    assert packet['desired_action']=='EXIT' and packet['execution_status']=='BLOCKED'
    assert packet['target_weight']==0 and packet['executable_action'] is None
    before=(tmp_path/'proposals.json').read_bytes()
    today=render_today(build_today_view(PortfolioManager()))
    assert 'fixture execution block' in today and '动作意图保留' in today
    assert packet['decision_id'] in today
    assert (tmp_path/'proposals.json').read_bytes()==before
    assert PortfolioManager().get_position(o0.CODE).current_ratio==.3


def test_same_day_refresh_and_legacy_history_keep_correct_packet_identity(harness,tmp_path):
    pm,run=harness
    old=Proposal(proposal_id='historical',stock_code='000001',position_action='REDUCE',target_ratio=.1)
    pm._proposals.add_proposal(old); assert pm._proposals._save()
    before=json.loads((tmp_path/'proposals.json').read_text(encoding='utf-8'))['proposals'][0]
    _,first=run('l',action='EXIT',status='BLOCKED',target=0.)
    prop=PortfolioManager().pending_proposals(o0.CODE)[0]
    _,second=run('chat',action='EXIT',status='UNKNOWN',target=0.)
    raw=json.loads((tmp_path/'proposals.json').read_text(encoding='utf-8'))['proposals']
    assert raw[0]==before
    assert raw[-1]['proposal_id']==prop.proposal_id
    assert first['decision_id']!=second['decision_id']
    assert raw[-1].get('decision_packet',{}).get('decision_id')==second['decision_id']
    assert raw[-1]['decision_packet']['execution_status']=='UNKNOWN'
    today=render_today(build_today_view(PortfolioManager()))
    assert '成交资格待确认' in today and '历史未记录统一决策包' in today
    assert first['decision_id'] not in today and second['decision_id'] in today


def test_packet_build_failure_does_not_publish_an_unqualified_new_proposal(harness, monkeypatch):
    import src.core.analysis_service as analysis
    # Actual tool still returns diagnostic intent; no valid terminal packet to register.
    monkeypatch.setattr(analysis, 'build_decision_packet', lambda *a, **k: None)
    _,run = harness
    _,row=run('chat',action='EXIT',status='BLOCKED',target=0.)
    assert 'decision_id' not in row and PortfolioManager().pending_proposals(o0.CODE)==[]


def test_unknown_confirmed_weight_keeps_direction_without_fabricating_target(harness,tmp_path):
    _,run=harness
    svc=o0._seed_ledger_only(quantity=100,cash=10000.)
    before=svc.log.path.read_bytes()
    _,row=run('chat',action='REDUCE',status='UNKNOWN',target=.1)
    assert row['desired_action']=='REDUCE' and row['target_weight'] is None
    prop=PortfolioManager().pending_proposals(o0.CODE)[0]
    assert prop.target_ratio is None and prop.current_ratio is None
    assert prop.decision_packet.portfolio_revision == svc.account_version()
    assert '目标仓位 10%' not in render_today(build_today_view(PortfolioManager()))
    # User action changes account version later; today's historical packet isn't rewritten.
    assert svc.opening_import(opening_cash=20000.,trade_date='2026-09-21')[0].ok
    raw=(tmp_path/'proposals.json').read_bytes()
    assert svc.log.path.read_bytes()!=before
    today=render_today(build_today_view(PortfolioManager()))
    assert '原建议账户版本与当前不一致' in today
    assert (tmp_path/'proposals.json').read_bytes()==raw


@pytest.mark.parametrize('which',['l','chat'])
def test_packet_missing_is_diagnostic_only(harness,monkeypatch,which):
    import src.core.analysis_service as analysis
    monkeypatch.setattr(analysis,'build_decision_packet',lambda *a,**k:None)
    _,run=harness
    text,row=run(which,action='EXIT',status='BLOCKED',target=0.)
    assert 'decision_id' not in row
    assert '统一决策包未生成' in text
    assert '当前建议：退出/卖出' not in text and '退出待办保留' not in text
    assert PortfolioManager().pending_proposals(o0.CODE)==[]


@pytest.mark.parametrize('cmd,expected,n',[('l','l 600519',1),('l 600519 000001','live_multi',2),('la','la',1),('l all -f','l all',1),('scan','scan',1),('chat','chat',1)])
def test_iss131_actual_evidence_source(harness, tmp_path,monkeypatch,cmd,expected,n):
    from datetime import datetime
    from src.cli import session_state as ss
    pm,run=harness
    for attr,filename in {'_STATE_DIR':None,'_BATCH_TASKS_FILE':'batch_tasks.json','_DEEP_ANALYZED_FILE':'deep_analyzed.json','_LAST_SCAN_FILE':'last_scan.json','_SCAN_HISTORY_FILE':'scan_history.jsonl','_WATCH_FILE':'watchlist.jsonl'}.items():
        monkeypatch.setattr(ss,attr,tmp_path if filename is None else tmp_path/filename)
    monkeypatch.setenv('MUYUN_NAV_QUOTES','0')
    monkeypatch.setattr(o0.akshare_module.AKShareClient,'prefetch_realtime_quotes',staticmethod(lambda codes:0))
    if n==2:
        assert pm.add_position('000001',stock_name='fixture2',entry_price=10,ratio=.3)
        monkeypatch.setattr(o0.akshare_module,'get_stock_data',lambda c:o0._stub_market(c))
    if cmd.startswith('l all'):
        monkeypatch.setattr(ss,'get_last_scan',lambda:{'items':[{'code':o0.CODE,'name':'fixture'}], 'source':'fixture scan','timestamp':datetime.now().isoformat(timespec='seconds')})
        monkeypatch.setattr('builtins.input',lambda prompt='':'y')
    _,row=run(cmd,action='ADD',status='ELIGIBLE',target=.3)
    rows=[json.loads(x) for x in (tmp_path/'analysis_evidence.jsonl').read_text(encoding='utf-8').splitlines()]
    assert len(rows)==n and all(r['source']==expected for r in rows)
    assert all(r['desired_action']=='HOLD' for r in rows)
