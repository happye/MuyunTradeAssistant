"""G2-PACKET: one terminal answer through native CLI, Web worker/route and TUI Pilot."""
import json
import re
import time
from types import SimpleNamespace
import pytest
from src.cli import main as cli
from src.data.portfolio import PortfolioManager
from src.data.akshare_client import AKShareClient
from src.web import app as web
from src.tui.app import MuyunTUI
from test_g2_packet_proposals import harness
import test_o0_exceptional_account as o0
import test_p_action_explanation as gold


@pytest.mark.parametrize('which',['l','la','scan'])
def test_cli_detailed_and_batch_headline_follow_real_terminal_packet(harness, which):
    _,run=harness
    text,row=run(which,action='ADD',status='ELIGIBLE',target=.3)
    assert row['desired_action']=='HOLD'
    assert row['decision_id'] in text and '终态: HOLD' in text
    assert '技术聚合（诊断）: BUY' in text
    if which=='scan':
        assert '持仓×1' in text and '加仓×1' not in text
    text,row=run(which,action='EXIT',status='BLOCKED',target=0.)
    assert row['execution_status']=='BLOCKED'
    assert 'fixture execution block' in text and '终态: EXIT' in text
    assert row['decision_id'] in text


def equip(monkeypatch,tmp_path,action,status):
    o0._isolate(tmp_path,monkeypatch)
    pm=PortfolioManager(); assert pm.add_position(o0.CODE,entry_price=10.,ratio=.3)
    stock=o0._stub_market(o0.CODE)
    monkeypatch.setattr(AKShareClient,'calculate_indicators',lambda _:stock)
    _,dr,sd,ev,_=gold.case(action,status,.3,.3 if action=='ADD' else 0.)
    dr.stock=stock
    engine=SimpleNamespace(analyze=lambda data,**kw:(dr,sd,ev,None))
    return pm, stock, engine


def check_output(text,tmp_path,action):
    row=json.loads((tmp_path/'analysis_evidence.jsonl').read_text(encoding='utf-8').splitlines()[-1])
    assert row['decision_id'] in text
    assert '技术聚合（诊断）' in text
    if action=='ADD':
        assert row['desired_action']=='HOLD' and '当前没有增减仓建议' in text
        assert PortfolioManager().pending_proposals(o0.CODE)==[]
    else:
        assert row['desired_action']=='EXIT' and row['execution_status']=='BLOCKED'
        assert 'fixture execution block' in text and '动作意图保留' in text
        pending=PortfolioManager().pending_proposals(o0.CODE)
        assert len(pending)==1 and pending[0].decision_packet.decision_id==row['decision_id']
    assert PortfolioManager().get_position(o0.CODE).current_ratio==.3


@pytest.mark.parametrize('action,status',[('ADD','ELIGIBLE'),('EXIT','BLOCKED')])
def test_web_real_task_poll_uses_packet_and_writes_consistent_proposal(tmp_path,monkeypatch,action,status):
    pm,stock,engine=equip(monkeypatch,tmp_path,action,status)
    monkeypatch.setattr(web,'_init_engines',lambda:True)
    monkeypatch.setattr(web,'_orchestrator',engine); monkeypatch.setattr(web,'_portfolio',pm)
    with web.app.test_client() as client:
        html=client.post('/analyze/'+o0.CODE).get_data(as_text=True)
        task_id=re.search(r'/analyze-task/([a-f0-9]+)',html).group(1)
        for _ in range(50):
            task=web.get_task(task_id)
            if task['status']!='running':break
            time.sleep(.02)
        assert task['status']=='done',task
        text=client.get('/analyze-task/'+task_id).get_data(as_text=True)
        check_output(text,tmp_path,action)
        assert '手工持仓登记' in text  # still an explicit accounting entry, never an implicit recommendation


@pytest.mark.asyncio
@pytest.mark.parametrize('action,status',[('ADD','ELIGIBLE'),('EXIT','BLOCKED')])
async def test_tui_real_worker_uses_packet_and_writes_consistent_proposal(tmp_path,monkeypatch,action,status):
    pm,stock,engine=equip(monkeypatch,tmp_path,action,status)
    def init(app):
        app._portfolio=pm; app._orchestrator=engine
        app._scanner=SimpleNamespace(quick_scan=lambda **kw:([SimpleNamespace(stock_code=o0.CODE,
          stock_name='fixture',price=10.,change_pct=0.,turnover_rate=0.,volume_ratio=0.)],{}))
        app._engines_ready=True
    monkeypatch.setattr(MuyunTUI,'_init_engines',init)
    app=MuyunTUI()
    async with app.run_test(size=(180,50)) as pilot:
        await app.action_scan().wait(); await pilot.pause()
        await app.action_analyze().wait(); await pilot.pause()
        text='\n'.join(line.text for line in app.query_one('#analysis-panel').lines)
        check_output(text,tmp_path,action)


def test_actual_chat_user_sees_system_packet_before_model_interpretation(harness,capsys):
    _,run=harness
    _,row=run('chat',action='EXIT',status='BLOCKED',target=0.)
    shown=capsys.readouterr().out
    assert '系统终态行动包（非 AI 解读）' in shown
    assert row['decision_id'] in shown and 'fixture execution block' in shown
    assert '行情源时点: 2026-09-30' in shown
    assert row['decision_packet']['quote_as_of']=='2026-09-30'


def test_valid_packet_evidence_conflict_and_trigger_survive_every_view(tmp_path,monkeypatch):
    """Only a controlled legal packet: view fidelity, not actual issuer/evidence verification."""
    from src.core.decision_contract import DecisionPacket, sample_exit_blocked_packet
    from src.cli.action_view import packet_lines
    from src.cli import evidence
    from src.cli.today_service import build_today_view, render_today
    from src.chat.formatter import format_analysis_result
    from flask import render_template
    from io import StringIO
    from rich.console import Console
    o0._isolate(tmp_path,monkeypatch)
    pm=PortfolioManager(); assert pm.add_position(o0.CODE, entry_price=10., ratio=.2)
    stock,dr,sd,ev,_=gold.case('EXIT','BLOCKED',.2,0.)
    stock.avg_volume_20=100000
    raw=sample_exit_blocked_packet().model_dump(mode='json')
    raw.update(security_id=o0.CODE, quote_as_of='2026-09-25T14:30:00+08:00',
               evidence_ids=['fixture-support'],dissent_ids=['fixture-dissent'],
               invalidation_rules=[dict(rule_id='fixture-rule',condition='fixture-trigger',evaluation='UNKNOWN')],
               data_gaps=['fixture-gap'])
    packet=DecisionPacket.model_validate(raw)
    old=evidence.record_evidence(dr,sd,source='legacy'); assert 'decision_packet' not in old
    new=evidence.record_evidence(dr,sd,source='test',packet=packet)
    diff=evidence.diff_evidence(o0.CODE)
    assert 'decision_packet' not in diff['old']
    assert DecisionPacket.model_validate(diff['new']['decision_packet'])==packet
    card=pm.record_proposal(o0.CODE,'fixture',sd,source='test',packet=packet)
    assert card.decision_packet==packet
    out=StringIO(); monkeypatch.setattr(cli,'console',Console(file=out,width=240,color_system=None))
    cli.display_result(dr,sd,ev,None,packet=packet)
    cli_view=out.getvalue()
    chat_view=format_analysis_result(stock,dr,sd,ev,None,packet=packet)
    with web.app.test_request_context('/'):
        web_view=render_template('fragments/analysis_panel.html',stock_data=stock,dr=dr,sd=sd,ee=ev,ai=None,
                                 packet_lines=packet_lines(packet),account_context=None,account_warnings=[])
    tui_view=MuyunTUI()._render_analysis(stock,dr,sd,ev,None,packet=packet)
    today=render_today(build_today_view(PortfolioManager()))
    saved='\n'.join(p.read_text(encoding='utf-8') for p in (tmp_path/'cards').glob('*.md'))
    for label,text in zip(('cli','chat','web','tui','today','saved'), (cli_view,chat_view,web_view,tui_view,today,saved)):
        missing=[token for token in (packet.decision_id,'fixture-support','fixture-dissent',
                   'fixture-trigger','fixture-gap','下一交易时段开盘','2026-09-25T14:30:00+08:00') if token not in text]
        assert not missing, (label,missing,text)
