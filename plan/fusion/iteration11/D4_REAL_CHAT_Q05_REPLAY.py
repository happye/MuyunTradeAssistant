"""One bounded native Q05 conversation. Never print configuration, secrets or HTTP headers.
Invoke from deployed runtime using .cloud-run/run-native.sh -B <this script> <output dir>.
Test-only scope guards: no other tools, external endpoints, account state, retries, or >500 output tokens.
Actual ChatAgent.chat, model auto tool choice and real BGE/FAISS search remain unchanged.
"""
import contextlib
import hashlib
import io
import json
import logging
import os
from pathlib import Path
import shutil
import sys
import time
from unittest.mock import patch

ROOT = Path.cwd().resolve()
OUT = Path(sys.argv[1]).resolve()
HOME = OUT / 'home'
STATE = OUT / 'state'
assert Path.home().resolve() == HOME.resolve()
sys.path.insert(0, str(ROOT))
logging.disable(logging.CRITICAL)
# SDK transport sends are counted before submission. No headers or private config are recorded.
import httpx
import requests
from src.data.source_check import fix_curl_ssl_paths
from src.config import load_config, resolve_under_root
from src.chat.agent import ChatAgent
from src.chat import tools as chat_tools
from src.data import portfolio

QUERY = '所有股票都定同一个百分比止损，为什么容易被正常波动洗掉？'
HTTP_LIMIT = 2
TOKEN_LIMIT = 500
requests_seen = []
sdk_responses = []
blocked = []

def digest(data):
    return hashlib.sha256(data).hexdigest()

original_send = httpx.Client._send_single_request

def bounded_send(self, request):
    uri = request.url
    if (uri.scheme != 'https' or uri.host != 'api.deepseek.com' or request.method != 'POST'
            or uri.path.rstrip('/') not in ('/chat/completions', '/v1/chat/completions')):
        blocked.append({'type': 'outside_httpx_endpoint'})
        raise RuntimeError('test endpoint not permitted')
    if len(requests_seen) >= HTTP_LIMIT:
        blocked.append({'type': 'http_attempt_limit'})
        raise RuntimeError('test request budget exhausted')
    body = json.loads(request.content)
    mt = body.get('max_tokens', body.get('max_completion_tokens'))
    if type(mt) is not int or mt < 1 or mt > TOKEN_LIMIT:
        blocked.append({'type': 'token_limit', 'requested': mt})
        raise RuntimeError('test output budget exceeded')
    if body.get('stream'):
        raise RuntimeError('test uses native non-streaming API')
    rec = {'attempt': len(requests_seen) + 1, 'max_tokens': mt, 'model': body.get('model'),
           'tool_choice': body.get('tool_choice'), 'tools_advertised': len(body.get('tools', [])),
           'message_roles': [m.get('role') for m in body.get('messages', [])],
           'tool_message_hashes': [digest(m['content'].encode()) for m in body.get('messages', [])
                                   if m.get('role') == 'tool']}
    requests_seen.append(rec)
    t = time.monotonic()
    try:
        response = original_send(self, request)
        rec['http_status'] = response.status_code
        return response
    except Exception as exc:
        rec['transport_error_type'] = type(exc).__name__
        raise
    finally:
        rec['elapsed_seconds'] = round(time.monotonic() - t, 3)


def deny_requests(*args, **kwargs):
    blocked.append({'type': 'outside_requests_endpoint'})
    raise RuntimeError('other HTTP requests not permitted')


def sha_source(relative):
    return digest((ROOT / relative).read_bytes())

receipt = {'schema': 'd4.real_chat_q05.v1', 'query': QUERY,
           'started_at': time.strftime('%Y-%m-%dT%H:%M:%S%z'),
           'source_commit': (ROOT / '.cloud-run' / 'source-commit').read_text().strip(),
           'program_files_sha256': {n: sha_source(n) for n in ('src/chat/agent.py', 'src/chat/tools.py',
                'src/chat/prompts.py', 'src/rag/service.py', 'src/rag/retrieval.py', 'src/rag/models.py')},
           'http_attempts': requests_seen, 'sdk_responses': sdk_responses, 'blocked': blocked,
           'scope': 'Native ChatAgent.chat with full native tool definitions; only search_knowledge allowed to execute; no external source except DeepSeek; no actual account or order.'}
agent = None
try:
    assert fix_curl_ssl_paths(), 'SSL PATH preparation failed'
    # Only the project's configuration loader opens the private override, and this script never serializes it.
    config = load_config()
    assert config['ai']['provider'] == 'deepseek'
    cfg = config['chat']
    cfg.update(max_tokens=TOKEN_LIMIT, stream=False, persist=False, session_persist=False)
    rag = config['rag']
    source_index = resolve_under_root(rag['index_dir'])
    shutil.copytree(source_index, STATE / 'index')
    rag['index_dir'] = str(STATE / 'index')
    rag['knowledge_dir'] = str(resolve_under_root(rag['knowledge_dir']))
    receipt['index_sha256'] = {f: digest((source_index / f).read_bytes()) for f in ('index.faiss', 'docs.json')}
    # Isolate state without reading or copying the actual account. The portfolio engine opens a nonexistent temp path.
    portfolio.DEFAULT_PORTFOLIO_PATH = str(STATE / 'no-holdings.yaml')
    for section, key in (('skills', 'dir'), ('scanner', 'rules_path'), ('event', 'rules_path')):
        if key in config.get(section, {}): config[section][key] = str(resolve_under_root(config[section][key]))
    os.chdir(STATE)
    with patch.object(httpx.Client, '_send_single_request', bounded_send), \
         patch.object(requests.sessions.Session, 'request', deny_requests):
        # Dependent library warnings are not sent or retained; the actual tool messages are recorded below.
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            agent = ChatAgent(config)
            svc = chat_tools._rag_service
            assert svc is not None and svc.is_available()
            receipt['rag'] = {'doc_count': svc.doc_count, 'embedder_class': type(svc._embedder).__name__,
                              'model_cache_basename': str(svc._embedder._model_name).split('/')[-1],
                              'embedding_dimension': svc._embedder.dimension,
                              'store_class': type(svc._store).__name__, 'store_dimension': svc._store._dimension,
                              'retrieval_method': svc.retrieval_method}
            assert (svc.doc_count == 837 and svc._embedder.dimension == 512 and svc._store._dimension == 512
                    and type(svc._store).__name__ == 'FAISSVectorStore'
                    and 'bge-small-zh-v1.5' in svc._embedder._model_name and 'Sentence' in type(svc._embedder).__name__)
            assert agent._client is not None
            assert str(agent._client.base_url).split('/')[2] == 'api.deepseek.com'
            agent._client.max_retries = 0
            original_create = agent._client.chat.completions.create
            def capture_create(*args, **kwargs):
                response = original_create(*args, **kwargs)
                choice = response.choices[0]
                usage = response.usage
                sdk_responses.append({'model': response.model, 'finish_reason': choice.finish_reason,
                    'usage': {k: getattr(usage, k, None) for k in ('prompt_tokens','completion_tokens','total_tokens')},
                    'tool_calls': [{'id': t.id, 'name': t.function.name, 'arguments': t.function.arguments}
                                   for t in (choice.message.tool_calls or [])]})
                return response
            original_tool = agent._execute_tool
            def bounded_tool(name, args):
                if name != 'search_knowledge':
                    blocked.append({'type': 'out_of_scope_tool', 'name': name})
                    return chat_tools.TOOL_ERROR_MARK + '该工具不属于本次策略知识复验范围'
                return original_tool(name, args)
            agent._client.chat.completions.create = capture_create
            agent._execute_tool = bounded_tool
            reply = agent.chat(QUERY)
            receipt['last_send_error'] = bool(agent.last_send_error)
            # Successful output is verbatim. Do not serialize error text; API errors might include a secret.
            receipt['final_answer'] = reply if not agent.last_send_error else None
            receipt['messages'] = [m for m in agent._messages if m.get('role') in ('tool', 'assistant')]
            receipt['actual_tool_results'] = [{'tool_call_id': m['tool_call_id'], 'text': m['content'],
                'sha256': digest(m['content'].encode())} for m in agent._messages if m.get('role') == 'tool']
            receipt['native_account_state_read'] = 'temporary empty path only'
except Exception as exc:
    receipt['error_type'] = type(exc).__name__
finally:
    if agent is not None:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            agent._client.close()
            chat_tools.shutdown_engines()
    receipt['completed_at'] = time.strftime('%Y-%m-%dT%H:%M:%S%z')
    receipt['index_original_unchanged'] = all(digest((source_index / f).read_bytes()) == h
        for f,h in receipt.get('index_sha256', {}).items())
    (OUT/'D4_REAL_CHAT_Q05_RAW_RECEIPT.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({k: receipt.get(k) for k in ('http_attempts','sdk_responses','blocked','rag','last_send_error','error_type','index_original_unchanged')},ensure_ascii=False))
