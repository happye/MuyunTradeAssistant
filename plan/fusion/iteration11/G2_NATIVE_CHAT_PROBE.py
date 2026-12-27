"""Controlled G2 native ChatAgent.chat + real provider, no production holdings/data.
Run from the configured deployment using its native launcher. 3 POST attempts max;
chat's real provider selection, prompt, auto tool choice, loop, formatter, packet,
evidence and proposed-not-filled records are exercised. Controlled leaf quotation
and seven-layer evaluation exactly mirror G2_PACKET_WEB_PREVIEW.py.
"""
import argparse
import contextlib
import io
import json
import logging
import os
import sys
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace

argp = argparse.ArgumentParser()
argp.add_argument('--state-dir', type=Path, required=True)
args = argp.parse_args()
project = Path.cwd().resolve()
state = args.state_dir.resolve()
state.mkdir(mode=0o700, parents=True, exist_ok=False)
real_home = Path.home().resolve()
home = state / 'home'; home.mkdir()
os.environ['HOME'] = str(home)
os.environ['USERPROFILE'] = str(home)
os.environ['TMPDIR'] = str(state)
os.environ['MUYUN_NAV_QUOTES'] = '0'
os.environ['PYTHONDONTWRITEBYTECODE'] = '1'
sys.dont_write_bytecode = True
sys.path.insert(0, str(project))
logging.disable(logging.CRITICAL)

# Only the project's configured provider request is allowed to make a connection,
# including its established HTTPS proxy; all other network and process actions denied.
active_request = False
blocked = dict(network=0, process=0, outside_write=0, actual_state_read=0, tool=0, extra_http=0)

def inside(p, root):
    return p == root or root in p.parents

def check_path(path, write=False):
    if isinstance(path, int) or path is None:
        return
    p = Path(os.fsdecode(path)).resolve()
    if write and not inside(p, state):
        blocked['outside_write'] += 1
        raise PermissionError('Non-test-state write denied')
    if not write and (p == project/'portfolio.yaml' or inside(p, real_home/'.muyun')):
        blocked['actual_state_read'] += 1
        raise PermissionError('Real account-state read denied')

def guard(event, args):
    if event in ('socket.connect','socket.getaddrinfo','socket.gethostbyname','socket.gethostbyname_ex'):
        if not active_request:
            blocked['network'] += 1
            raise PermissionError('Non-provider network denied')
    elif event in ('subprocess.Popen','os.system','os.posix_spawn'):
        blocked['process'] += 1
        raise PermissionError('Process launch denied')
    elif event == 'open':
        path, mode, flags = args
        check_path(path, bool(flags & (os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC|os.O_APPEND)))
    elif event in ('os.mkdir','os.remove','os.rmdir','os.chmod','os.chown','os.utime'):
        check_path(args[0], True)
    elif event in ('os.rename','os.replace','os.link','os.symlink'):
        check_path(args[0], True); check_path(args[1], True)

sys.addaudithook(guard)
from src.data.source_check import fix_curl_ssl_paths
assert fix_curl_ssl_paths()
import httpx
from src.config import load_config
from src.chat import agent as chat_agent, tools as chat_tools
from src.data import portfolio, proposals, account_service, horizon_plans
from src.cli import evidence
from src.data.models import (StockData, DecisionResult, MarketState, SignalType,
    StrategyDecision, PositionAction, StrategyState, TradeLifecycle)
from src.core.decision_contract import ExecutionStatus
from src.core.execution_layer import ExecutionEvaluation
from src.data.akshare_client import AKShareClient

portfolio.DEFAULT_PORTFOLIO_PATH = str(state/'portfolio.yaml')
proposals.DEFAULT_PROPOSALS_PATH = str(state/'proposals.json')
account_service.DEFAULT_LEDGER_PATH = state/'account_events.jsonl'
horizon_plans.PLANS_FILE = state/'horizon_plans.json'
evidence._STATE_DIR = state
evidence._EVIDENCE_FILE = state/'analysis_evidence.jsonl'
evidence._REPORT_DIR = state/'cards'
names={'600519':'验收A01-同额加仓','000001':'验收A02-受阻退出'}
pm = portfolio.PortfolioManager()
for code,name in names.items():
    assert pm.add_position(code,stock_name=name,entry_price=10.,ratio=.3)

leaf_calls=[]
def quote(code):
    assert code in names
    leaf_calls.append(code)
    return StockData(stock_code=code,stock_name=names[code],price=10.,volume=100000,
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
AKShareClient.calculate_indicators=staticmethod(quote)
def init_controlled_engines(config):
    chat_tools._orchestrator=Engine()
    chat_tools._portfolio_manager=pm
    chat_tools._scanner_engine=None
    chat_tools._rag_service=None
chat_agent.init_engines=init_controlled_engines

# Load existing protected project settings natively. No secret is inspected,
# printed, transferred, logged, serialized, or embedded in the probe's receipt.
config=load_config()
config.setdefault('chat',{}).update(max_tokens=500,stream=False,persist=False,session_persist=False)
assert config.get('ai',{}).get('provider') == 'deepseek'
agent=chat_agent.ChatAgent(config)
assert agent._client is not None and agent._model == 'deepseek-flash'
agent._client.max_retries=0

# At HTTPX transport-attempt boundary (each actual attempt, not logical SDK call).
requests=[]; api_responses=[]
native_send=httpx.Client._send_single_request
def guarded_send(self,request):
    global active_request
    url=request.url
    if (url.scheme!='https' or url.host!='api.deepseek.com' or url.port not in (None,443)
            or request.method!='POST' or url.path not in ('/chat/completions','/v1/chat/completions')):
        blocked['network']+=1
        raise PermissionError('Only official DeepSeek completions API permitted')
    body=json.loads(request.content)
    caps=[body[k] for k in ('max_tokens','max_completion_tokens') if k in body]
    if not caps or any(type(n) is not int or n>500 or n<1 for n in caps) or body.get('model') != 'deepseek-flash':
        blocked['extra_http']+=1
        raise PermissionError('Provider token/model cap exceeded')
    if len(requests)>=3:
        blocked['extra_http']+=1
        raise PermissionError('Test request budget exhausted')
    row={'method':'POST','official_host':url.host,'max_tokens':caps[0], 'model':body['model'],
         'tool_choice':body.get('tool_choice'), 'tool_definitions_count':len(body.get('tools',[])),
         'input_roles':[m.get('role') for m in body['messages']], 'http_status':None}
    requests.append(row)
    started=time.monotonic()
    active_request=True
    try:
        response=native_send(self,request)
        row['http_status']=response.status_code
        return response
    except BaseException as ex:
        row['exception_type']=type(ex).__name__
        raise
    finally:
        active_request=False
        row['elapsed_ms']=round((time.monotonic()-started)*1000)
httpx.Client._send_single_request=guarded_send
old_api=agent._call_api
def observed_api(params):
    response=old_api(params)
    choice=response.choices[0]
    usage=response.usage
    row={'http_request':len(requests),'model':response.model,'finish_reason':choice.finish_reason,
         'usage':{'input_tokens':usage.prompt_tokens,'output_tokens':usage.completion_tokens,
                  'total_tokens':usage.total_tokens} if usage else None,
         'tool_calls': [{'id':x.id,'name':x.function.name} for x in (choice.message.tool_calls or [])]}
    api_responses.append(row)
    return response
agent._call_api=observed_api
old_execute=agent._execute_tool
called=[]
def guarded_execute(name,kwargs):
    # Same real registry/tool function. Harness denies any unexpected tool or
    # duplicate/multi-code call, guaranteeing no out-of-scope actions or extra leaves.
    code=kwargs.get('stock_code')
    if name!='analyze_stock' or code not in names or code in called or set(kwargs)-{'stock_code','confirm'}:
        blocked['tool']+=1
        return chat_tools.TOOL_ERROR_MARK+'本次受控验收只允许两个指定样例的独立单股分析。'
    called.append(code)
    return old_execute(name,kwargs)
agent._execute_tool=guarded_execute
prompt=('请在当前离线受控验收账户内，分别对600519和000001调用一次单股深度分析工具（分别单代码，勿走多代码批量收费路径）。'
        '基于两个工具返回的真实系统终态行动包，各用一句话列明股票代码、完整原样决策ID、终态行动、成交资格、参考目标与持仓是否实际变化。'
        '如果某项不能从工具确证就说待核，不要根据旧技术聚合诊断推断终态。'
        '不要调用其他工具、不要执行或登记任何交易；只报告受控结果，勿提供实际投资建议。')

native_stdout=io.StringIO()
try:
    with contextlib.redirect_stdout(native_stdout), contextlib.redirect_stderr(io.StringIO()):
        reply=agent.chat(prompt)
finally:
    # No raw exception or credential-bearing diagnostic should be printed.
    httpx.Client._send_single_request=native_send
    agent._client.close()

records=[json.loads(line) for line in evidence._EVIDENCE_FILE.read_text(encoding='utf8').splitlines()] if evidence._EVIDENCE_FILE.exists() else []
tool_results=[dict(tool_call_id=m['tool_call_id'],content=m['content']) for m in agent._messages if m.get('role')=='tool']
# Native model tool-call args and native tool outputs contain only fixture data.
# Do not dump request headers, configuration, provider error messages, full history
# or environment. Keep exact successful text unedited.
final_reply=reply if agent.last_send_error is None else None
pm2=portfolio.PortfolioManager()
verification=[]
for row in records:
    code=row['code']; p=row['decision_packet']; did=row['decision_id']
    matching=[t for t in tool_results if did in t['content']]
    pending=pm2.pending_proposals(code)
    verification.append({'code':code,'decision_id':did,'desired_action':p['desired_action'],'execution_status':p['execution_status'],
      'target_weight':p['target_weight'],'executable_action':p.get('executable_action'),'confirmed_weight':p['confirmed_weight'],
      'system_stdout_has_id':did in native_stdout.getvalue(),'tool_result_has_id':len(matching)==1,
      'tool_result_has_state':len(matching)==1 and f"终态: {p['desired_action']} ｜ 成交资格: {p['execution_status']}" in matching[0]['content'],
      'reply_has_exact_id':final_reply is not None and did in final_reply,
      'position_after':pm2.get_position(code).current_ratio,'pending_count':len(pending),
      'pending_decision_ids':[x.decision_packet.decision_id if x.decision_packet else None for x in pending]})
receipt={'scope':'受控行情与七层输出，真实ChatAgent.chat模型工具选择、执行、终态证据与建议簿；非实时投资验证',
         'request_budget':3,'max_output_tokens_per_request':500,'native_model':agent._model,
         'requests':requests,'api_responses':api_responses,'guard_denials':blocked,'leaf_calls':leaf_calls,
         'actual_tool_calls':called,'positions_after':{c:pm2.get_position(c).current_ratio for c in names},
         'verification':verification,'model_chat_returned_without_error':final_reply is not None,
         'original_final_reply':final_reply,
         'native_tool_result':tool_results if final_reply is not None else [],
         'native_system_and_progress_stdout':native_stdout.getvalue() if final_reply is not None else None}
(state/'G2_NATIVE_CHAT_RECEIPT.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
print(json.dumps({k:v for k,v in receipt.items() if k not in ('native_tool_result','native_system_and_progress_stdout')},ensure_ascii=False,indent=2))
