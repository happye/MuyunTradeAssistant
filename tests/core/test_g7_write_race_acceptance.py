"""D2: abandoned workers which have passed the initial guard must not replace newer cache data."""
import json
import threading
import pandas as pd
import pytest
from src.data.timeout_call import call_with_timeout, is_call_abandoned
from src.data.akshare_client import AKShareClient
from src.scanner import market_cache as mc


def paused_after_guard(operation, reached, resume):
    """Real timeout wrapper; no network, deterministic gates, wait for worker cleanup."""
    done=threading.Event(); timed_out=[]; results=[]
    def worker():
        try: results.append(operation())
        finally: done.set()
    def caller():
        try: call_with_timeout(worker,timeout=.25)
        except TimeoutError: timed_out.append(True)
    thread=threading.Thread(target=caller)
    thread.start()
    assert reached.wait(3)
    thread.join(3)
    assert timed_out==[True]
    return done,results


def test_d2_market_disk_guard_to_publish_does_not_replace_new(tmp_path,monkeypatch):
    monkeypatch.setattr(mc,'_DISK_CACHE_DIR',tmp_path)
    monkeypatch.setattr(mc,'_disk_enabled',lambda:True)
    reached=threading.Event();resume=threading.Event();abandoned=[]
    original=pd.to_pickle
    def gate(payload,*args,**kwargs):
        if payload['data']=='old':
            reached.set();assert resume.wait(3)
            abandoned.append(is_call_abandoned())
        return original(payload,*args,**kwargs)
    monkeypatch.setattr(pd,'to_pickle',gate)
    done,ret=paused_after_guard(lambda:mc._disk_save('stocks_df','old'),reached,resume)
    try:
        assert mc._disk_save('stocks_df','new')
        before=(tmp_path/'stocks_df.pkl').read_bytes()
    finally:
        resume.set();assert done.wait(3)
    assert abandoned==[True]
    assert (tmp_path/'stocks_df.pkl').read_bytes()==before
    assert mc._disk_load('stocks_df')['data']=='new' and ret==[False]
    assert list(tmp_path.glob('*.tmp'))==[]


def test_d2_market_snapshot_guard_after_quality_does_not_replace_new(tmp_path,monkeypatch):
    monkeypatch.setattr(mc,'_DISK_CACHE_DIR',tmp_path)
    monkeypatch.setattr(mc,'_disk_enabled',lambda:True)
    for field in ('_shared_stock_df','_shared_stock_ts','_shared_stock_count','_shared_fail_ts'):
        monkeypatch.setattr(mc.MarketCache, field, getattr(mc.MarketCache,field))
    cache=mc.MarketCache()
    old=pd.DataFrame({'代码':[f'{600000+i:06d}' for i in range(12)],'最新价':[10.]*12})
    new=old.assign(最新价=12.)
    reached=threading.Event();resume=threading.Event();abandoned=[]
    original=cache._snapshot_quality_ok
    def quality(df):
        if df is old:
            reached.set();assert resume.wait(3)
            abandoned.append(is_call_abandoned())
        return original(df)
    monkeypatch.setattr(cache,'_snapshot_quality_ok',quality)
    done,ret=paused_after_guard(lambda:cache._accept_snapshot(old,'old'),reached,resume)
    try:
        assert cache._accept_snapshot(new,'new')
        before=mc.MarketCache._shared_stock_ts
    finally:
        resume.set();assert done.wait(3)
    assert abandoned==[True] and ret==[False]
    assert mc.MarketCache._shared_stock_df.equals(new)
    assert mc.MarketCache._shared_stock_ts==before
    assert mc._disk_load('stocks_df')['data'].equals(new)


def test_d2_kline_serialization_guard_and_unique_temp_keep_new(tmp_path,monkeypatch):
    monkeypatch.setattr(AKShareClient,'_kline_cache_dir',classmethod(lambda cls:tmp_path))
    old=pd.DataFrame({'收盘':[10.]}); new=pd.DataFrame({'收盘':[12.]})
    reached=threading.Event();resume=threading.Event();abandoned=[]
    original=json.dump
    def gate(entry,*args,**kwargs):
        if entry.get('data')==[[10.]]:
            reached.set();assert resume.wait(3)
            abandoned.append(is_call_abandoned())
        return original(entry,*args,**kwargs)
    monkeypatch.setattr(json,'dump',gate)
    key='600000_daily_qfq_guard'
    done,_=paused_after_guard(lambda:AKShareClient._kline_disk_save(key,old),reached,resume)
    dest=tmp_path/(key+'.json')
    try:
        AKShareClient._kline_disk_save(key,new)
        before=dest.read_bytes()
        assert json.loads(before)['data']==[[12.]]
    finally:
        resume.set();assert done.wait(3)
    assert abandoned==[True]
    assert dest.read_bytes()==before
    assert list(tmp_path.glob('*.tmp'))==[]


def test_d2_final_publication_orders_newer_valid_write_without_blocking_timeout(tmp_path,monkeypatch):
    """If timeout occurs *inside* atomic publication, a later valid writer must win."""
    monkeypatch.setattr(mc,'_DISK_CACHE_DIR',tmp_path)
    monkeypatch.setattr(mc,'_disk_enabled',lambda:True)
    reached=threading.Event();resume=threading.Event();new_staged=threading.Event();new_done=threading.Event()
    original_replace=mc.os.replace;original_pickle=pd.to_pickle
    def replace(src,dst):
        if pd.read_pickle(src)['data']=='old':
            reached.set();assert resume.wait(3)
        return original_replace(src,dst)
    def pickle(payload,*a,**kw):
        original_pickle(payload,*a,**kw)
        if payload['data']=='new':new_staged.set()
    monkeypatch.setattr(mc.os,'replace',replace)
    monkeypatch.setattr(pd,'to_pickle',pickle)
    done,_=paused_after_guard(lambda:mc._disk_save('stocks_df','old'),reached,resume)
    result=[]
    def newer():
        try:result.append(mc._disk_save('stocks_df','new'))
        finally:new_done.set()
    writer=threading.Thread(target=newer);writer.start()
    try:
        assert new_staged.wait(3)
        # On the old unsynchronized path, B may publish immediately while A is waiting.
        new_done.wait(.25)
    finally:
        resume.set();assert done.wait(3);assert new_done.wait(3);writer.join(3)
    assert result==[True] and mc._disk_load('stocks_df')['data']=='new'


def test_d2_abandoned_kline_cleanup_cannot_delete_new_day_publication(tmp_path,monkeypatch):
    """Old day worker timed out during publish; later cleanup must not erase new day."""
    from datetime import datetime
    from pathlib import Path
    from src.data import akshare_client as aks
    monkeypatch.setattr(AKShareClient,'_kline_cache_dir',classmethod(lambda cls:tmp_path))
    old_key='600000_daily_qfq_2026-12-25';new_key='600000_daily_qfq_2026-12-26'
    old_worker=[];old_abandoned=[]
    reached=threading.Event();resume=threading.Event();new_published=threading.Event()
    original_replace=aks.os.replace;original_glob=Path.glob
    class MarketDay:
        @staticmethod
        def now():
            return datetime(2026,12,25 if threading.get_ident() in old_worker else 26,23,0)
    def replace(src,dst):
        if dst.name==old_key+'.json':
            reached.set();assert resume.wait(3)
            old_abandoned.append(is_call_abandoned())
        original_replace(src,dst)
        if dst.name==new_key+'.json':new_published.set()
    def glob(path,pattern):
        if threading.get_ident() in old_worker and pattern=='600000_daily_qfq_*.json':
            assert new_published.wait(3)
        return original_glob(path,pattern)
    def old_operation():
        old_worker.append(threading.get_ident())
        AKShareClient._kline_disk_save(old_key,pd.DataFrame({'收盘':[10.]}))
    monkeypatch.setattr(aks,'datetime',MarketDay)
    monkeypatch.setattr(aks.os,'replace',replace)
    monkeypatch.setattr(Path,'glob',glob)
    done,_=paused_after_guard(old_operation,reached,resume)
    resume.set()
    try:
        AKShareClient._kline_disk_save(new_key,pd.DataFrame({'收盘':[12.]}))
    finally:
        assert done.wait(3)
    assert old_abandoned==[True]
    assert json.loads((tmp_path/(new_key+'.json')).read_bytes())['data']==[[12.]]
    assert not (tmp_path/(old_key+'.json')).exists()  # Normal new-day cleanup remains.
    assert list(tmp_path.glob('*.tmp'))==[]
