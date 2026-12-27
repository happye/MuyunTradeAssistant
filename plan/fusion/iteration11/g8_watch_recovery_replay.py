"""Run the recovery drill in an isolated deployment with template portfolio only."""
import json, os, shutil, subprocess, sys, tempfile
from pathlib import Path
repo = Path(sys.argv[1]).resolve()
portfolio = repo / "portfolio.yaml"
if (repo / "configs/settings.local.yaml").exists() or (
    portfolio.exists() and portfolio.read_bytes() != (repo / "portfolio.yaml.template").read_bytes()
):
    raise SystemExit("Use a clean, isolated deployment with no local configuration and template portfolio; never run against the real account.")
with tempfile.TemporaryDirectory(prefix='muyun-g8-') as d:
    a, b = Path(d)/'before', Path(d)/'restored'
    a.mkdir(); b.mkdir()
    def invoke(home, *, code=None, cli=None):
        env = {**os.environ, 'HOME':str(home), 'USERPROFILE':str(home), 'PYTHONPATH':str(repo), 'PYTHONIOENCODING':'utf-8', 'TZ':'Asia/Shanghai'}
        env = {k:v for k,v in env.items() if 'API_KEY' not in k.upper()}
        guard = "import sys; sys.addaudithook(lambda event,args: (_ for _ in ()).throw(RuntimeError('unexpected network')) if event in ('socket.connect','socket.getaddrinfo') else None); "
        if cli is not None:
            code = "import runpy; runpy.run_path("+repr(str(repo/'start.py'))+",run_name='__main__')"
        result = subprocess.run([sys.executable,'-B','-X','utf8','-c',guard+code], cwd=repo, env=env, input=cli, capture_output=True, text=True, timeout=30)
        if 'unexpected network' in result.stderr+result.stdout: raise AssertionError(result.stderr+result.stdout)
        return result
    first=invoke(a,cli='watch add 600519 测试样本1 100.00\nq\n'); assert first.returncode==0 and '已入观察池' in first.stdout, first.stdout + first.stderr
    seed=invoke(a,code="from src.cli import session_state as s; assert s.save_last_scan([{'code':'600519','name':'fixture1'}], 'old_scan')")
    assert seed.returncode==0, seed.stderr
    names=['watchlist.jsonl','scan_history.jsonl','last_scan.json']
    state=a/'.muyun'
    before={name:(state/name).read_bytes() for name in names}
    crash=invoke(a,code="import os; from pathlib import Path; paths=[Path.home()/'.muyun'/n for n in ('watchlist.jsonl','scan_history.jsonl')]; files=[p.open('ab',buffering=0) for p in paths]; [f.write(b'{\"cut\":') for f in files]; [os.fsync(f.fileno()) for f in files]; os._exit(91)")
    assert crash.returncode==91, crash.stderr
    captured={name:(state/name).read_bytes() for name in names}
    for name in names[:2]: assert captured[name].startswith(before[name]) and not captured[name].endswith(b'\n')
    target=b/'.muyun';target.mkdir()
    for name in names:
        shutil.copy2(state/name,target/name); assert (target/name).read_bytes()==captured[name]
    new=invoke(b,cli='watch add 000001 测试样本2 12.34\nq\n'); assert new.returncode==0 and '已入观察池' in new.stdout, new.stdout+new.stderr
    scan=invoke(b,code="from src.cli import session_state as s; assert s.save_last_scan([{'code':'000001','name':'fixture2'}], 'new_scan')")
    assert scan.returncode==0, scan.stderr
    read=invoke(b,code="import json; from src.cli import session_state as s; print(json.dumps({'watch':sorted((x['items'][0]['code'],x['items'][0]['price']) for x in s.get_watch_active()),'history':sorted([r['items'][0]['code'] for r in s.get_scan_history()]),'snapshot':s.get_last_scan()['items'][0]['code']}))")
    assert read.returncode==0, read.stderr
    result=json.loads(read.stdout.strip().splitlines()[-1]); print('crash_exit=91; user_display_success=true; fresh_home_readback=',result)
    for name in names[:2]: assert (target/name).read_bytes().startswith(captured[name]) and (state/name).read_bytes()==captured[name]
    assert result=={'watch':[['000001',12.34],['600519',100.0]],'history':['000001','600519'],'snapshot':'000001'}, result
