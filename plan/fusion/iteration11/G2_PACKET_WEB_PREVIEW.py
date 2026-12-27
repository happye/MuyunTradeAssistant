"""Run the real project Flask application for a loopback-only controlled G2 preview.
Usage: python -B G2_PACKET_WEB_PREVIEW.py --project <candidate checkout> --state-dir <new temp dir> --port 18765
Open http://127.0.0.1:18765; load fixtures, select 600519 (A01 HOLD), and explicitly analyze it,
then do the same with 000001 (A02 blocked EXIT). Actual Flask/HTMX/routes/workers/proposals/evidence.
Only controlled external leaves and seven-layer output are synthetic; no paid AI/market request.
"""
import argparse
import os
import sys
from pathlib import Path
from types import SimpleNamespace

argp=argparse.ArgumentParser()
argp.add_argument('--project',required=True,type=Path)
argp.add_argument('--state-dir',required=True,type=Path)
argp.add_argument('--port',type=int,default=18765)
args=argp.parse_args()
project=args.project.resolve(); state=args.state_dir.resolve()
state.mkdir(parents=True,exist_ok=False)
home=state/'home'; home.mkdir()
os.environ['HOME']=str(home); os.environ['USERPROFILE']=str(home); os.environ['MUYUN_NAV_QUOTES']='0'
if os.name == 'nt':
    os.environ['USERPROFILE']=str(home)
sys.path.insert(0,str(project))
os.chdir(project)

from src.web import app as web
from src.data import portfolio, proposals, account_service, horizon_plans
from src.cli import evidence
from src.data.models import (StockData, ScanCandidate, DecisionResult, MarketState, SignalType,
    StrategyDecision, PositionAction, StrategyState, TradeLifecycle)
from src.core.decision_contract import ExecutionStatus
from src.core.execution_layer import ExecutionEvaluation
from src.data.akshare_client import AKShareClient
from src.data.news_client import NewsClient

portfolio.DEFAULT_PORTFOLIO_PATH=str(state/'portfolio.yaml')
proposals.DEFAULT_PROPOSALS_PATH=str(state/'proposals.json')
account_service.DEFAULT_LEDGER_PATH=state/'account_events.jsonl'
horizon_plans.PLANS_FILE=state/'horizon_plans.json'
evidence._STATE_DIR=state
evidence._EVIDENCE_FILE=state/'analysis_evidence.jsonl'
evidence._REPORT_DIR=state/'cards'
pm=portfolio.PortfolioManager()
assert pm.add_position('600519',stock_name='验收A01-同额加仓',entry_price=10.,ratio=.3)
assert pm.add_position('000001',stock_name='验收A02-受阻退出',entry_price=10.,ratio=.3)
NAMES={'600519':'验收A01-同额加仓','000001':'验收A02-受阻退出'}

def quote(code):
    assert code in NAMES
    return StockData(stock_code=code,stock_name=NAMES[code],price=10.,volume=100000,
                     avg_volume_20=100000.,ma5=9.8,ma20=9.5,ma60=9.,change_pct=1.,
                     quote_as_of='2026-09-25T14:30:00+08:00')

class Engine:
    def analyze(self,data,**kwargs):
        assert kwargs['has_position'] is True and kwargs['current_position_ratio']==.3
        add=data.stock_code=='600519'
        dr=DecisionResult(stock=data,state=MarketState.TRANSITION,
            decision=SignalType.BUY if add else SignalType.SELL,score=.6,data_gaps=[])
        sd=StrategyDecision(decision=dr.decision,
            position_action=PositionAction.ADD if add else PositionAction.CLOSE_ALL,
            position_ratio=.3 if add else 0.,
            lifecycle_before=TradeLifecycle.HOLD,lifecycle_after=TradeLifecycle.HOLD,
            new_state=StrategyState(current_position_ratio=.3),
            strategy_reasons=['受控确认验收场景'],decision_basis=['受控采用依据'])
        ee=ExecutionEvaluation(original_action=sd.position_action,effective_action=sd.position_action,
            blocked=not add,block_reason='' if add else 'fixture execution block',
            execution_status=ExecutionStatus.ELIGIBLE if add else ExecutionStatus.BLOCKED,
            slippage_pct=0.,impact_cost_pct=0.,total_cost_pct=0.)
        return dr,sd,ee,None

# Existing native scan route supplies controlled candidate results. Deliberately includes
# held fixture securities to exercise the two analyzed holdings, not scanner recall/exclusion.
web._scanner=SimpleNamespace(quick_scan=lambda **kw:([ScanCandidate(stock_code=c,stock_name=n,price=10.,
    change_pct=1.,turnover_rate=0.,volume_ratio=0.) for c,n in NAMES.items()],{'total_stocks':2}))
web._orchestrator=Engine();web._portfolio=pm  # native _init_engines short-circuits on ready engines
web.app.config["G2_CONTROLLED_PREVIEW"] = True
AKShareClient.calculate_indicators=staticmethod(quote)
NewsClient.get_macro_news_with_status=staticmethod(lambda **kw:([], 'empty'))

# Preview may only connect to localhost. Preserve Flask's real socket server.
import socket, ipaddress
native_connect=socket.socket.connect
native_connect_ex=socket.socket.connect_ex
native_getaddrinfo=socket.getaddrinfo

def allowed_host(host):
    if host in ('localhost',None,''):return True
    try:return ipaddress.ip_address(host).is_loopback
    except (ValueError,TypeError):return False

def ensure_address(address):
    if isinstance(address,tuple) and not allowed_host(address[0]):
        raise OSError('G2 preview blocks external connectivity')

def connect(self,address):
    ensure_address(address);return native_connect(self,address)

def connect_ex(self,address):
    ensure_address(address);return native_connect_ex(self,address)

def getaddrinfo(host,*a,**kw):
    if not allowed_host(host):raise OSError('G2 preview blocks external name resolution')
    return native_getaddrinfo(host,*a,**kw)

socket.socket.connect=connect;socket.socket.connect_ex=connect_ex;socket.getaddrinfo=getaddrinfo
print(f'G2 controlled preview (fixed test securities, no live scanner): http://127.0.0.1:{args.port} state={state}',flush=True)
web.app.run(host='127.0.0.1',port=args.port,debug=False,use_reloader=False,threaded=True)
