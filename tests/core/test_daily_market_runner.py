import json
import pandas as pd
import pytest
from src.cli import session_state
from src.scanner.market_cache import MarketCache
from scripts.daily_market_snapshot import screen_value_leads, run

DAY='2026-12-28'

def good(code, **extra):
    return dict({'代码':code,'名称':'离线'+code,'最新价':10.,'市盈率-动态':12.,'市净率':1.2,'换手率':1.2,'成交额':90000000.,'成交量':200,'source_date':DAY,'source_ticktime':'15:00:00'}, **extra)

@pytest.mark.parametrize('qualified,status',[(True,'QUALIFIED_SNAPSHOT'),(False,'PROVISIONAL')])
def test_only_fully_meets_native_value_rule_as_leads_and_no_watch_side_effect(qualified,status,monkeypatch):
    def forbidden(*args,**kwargs):pytest.fail('筛选线索时不得写观察池')
    monkeypatch.setattr(session_state,'append_watch_event',forbidden)
    df=pd.DataFrame([good('600001'),good('000002',**{'市盈率-动态':-5.}),good('000003',**{'市净率':None}),good('000004',**{'最新价':2.}),good('000005',**{'成交量':0}),good('830001'),good('200001'),good('900001'),good('000006',**{'名称':'已退市'}),good('000007',**{'市净率':2.5}),good('000008',**{'成交额':40000000}),good('000009',**{'换手率':0.1}),good('000010'),good('000010')])
    result=screen_value_leads(df,{'duplicate_codes':['000010']},qualified=qualified)
    assert result['status']==status and [r['代码'] for r in result['leads']]==['600001']
    result=screen_value_leads(df.drop(columns=['市净率']),{},qualified=False)
    assert result['status']=='UNAVAILABLE' and result['leads']==[]


@pytest.mark.parametrize('dated',[True, False])
def test_collect_once_then_reuse_prior_trade_date_no_network(dated,tmp_path,monkeypatch):
    df=pd.DataFrame([good('600001'),good('000001')])
    if not dated:df.drop(columns=['source_date'],inplace=True)
    r={'source':'sina_market','completed':True,'error':None,'requests_started':2,'pages_completed':2,'pages_planned':73,'page_counts':[2,0],'terminal_reason':'empty_page','row_count':2,'unique_codes':2,'duplicate_codes':[],'invalid_code_rows':0,'source_time_fields':['date','ticktime'] if dated else ['ticktime'],'missing_fields':[],'field_valid_counts':{k:2 for k in ('最新价','市盈率-动态','市净率','换手率','成交额')}, 'fetched_at_start':DAY+'T18:45:00+08:00','fetched_at_end':DAY+'T18:45:02+08:00'}
    u={'source':'exchange_roster_fixture','trade_date':DAY,'codes':['600001','000001']}
    calls=[]
    def fetch(*a,**k):
        calls.append(1)
        if len(calls)>1:pytest.fail('同日重复collect/次晨reuse不得再采全市')
        return df,r
    monkeypatch.setattr(MarketCache,'fetch_sina_daily_snapshot',fetch)
    monkeypatch.setattr(session_state,'append_watch_event',lambda *a,**k:pytest.fail('runner仅筛线索，不直接入池'))
    first=run('collect', DAY, tmp_path,u)
    assert first['network_requests_this_run']==2 and first['qualification']['qualified'] is dated
    assert first['screen']['status']==('QUALIFIED_SNAPSHOT' if dated else 'PROVISIONAL')
    assert (tmp_path/f'{DAY}-snapshot.json').exists() is dated
    assert (tmp_path/f'{DAY}-attempt.json').is_file()
    again=run('collect', DAY,tmp_path,u)
    morning=run('reuse', DAY,tmp_path,u)
    for result in (again,morning):
        assert result['network_requests_this_run']==0 and result['reused']
        assert result['screen']['status']==first['screen']['status']
        assert result['screen']['leads']==first['screen']['leads']
    assert calls==[1]


def test_failed_collection_not_retried(tmp_path,monkeypatch):
    calls=[]
    def fetch(*a,**k):
        calls.append(1)
        return pd.DataFrame(),{'source':'sina_market','completed':False,'error':'DNS failure fixture','requests_started':1,'pages_completed':0,'page_counts':[]}
    monkeypatch.setattr(MarketCache,'fetch_sina_daily_snapshot',fetch)
    first=run('collect',DAY,tmp_path,{})
    assert first['network_requests_this_run']==1 and first['screen']['status']=='UNAVAILABLE'
    for phase in ('collect','reuse'):
        r=run(phase,DAY,tmp_path,{})
        assert r['network_requests_this_run']==0 and r['collection']['error']=='DNS failure fixture'
    assert calls==[1] and not (tmp_path/f'{DAY}-snapshot.json').exists()


def test_interrupted_attempt_stops_restart(tmp_path,monkeypatch):
    (tmp_path/f'{DAY}-attempt.json').write_text('{"status":"STARTED","trade_date":"2026-12-28"}',encoding='utf8')
    monkeypatch.setattr(MarketCache,'fetch_sina_daily_snapshot',lambda *a,**k:pytest.fail('中断后不得重试'))
    r=run('collect',DAY,tmp_path,{})
    assert r['network_requests_this_run']==0 and '中断' in r['screen']['reason']

def test_bad_or_unsealed_attempt_is_not_reused(tmp_path,monkeypatch):
    df=pd.DataFrame([good('600001')])
    df.drop(columns=['source_date'],inplace=True)
    r={'source':'sina_market','completed':True,'error':None,'requests_started':2,'pages_completed':2,'page_counts':[1,0],'row_count':1,'unique_codes':1,'duplicate_codes':[],'invalid_code_rows':0,'fetched_at_start':DAY+'T18:45:00+08:00','fetched_at_end':DAY+'T18:45:01+08:00'}
    monkeypatch.setattr(MarketCache,'fetch_sina_daily_snapshot',lambda *a,**k:(df,r))
    run('collect',DAY,tmp_path,{})
    path=tmp_path/f'{DAY}-attempt.json'
    box=json.loads(path.read_text())
    box['payload']['provisional_rows'][0]['市盈率-动态']=1.01
    path.write_text(json.dumps(box,ensure_ascii=False),encoding='utf8')
    monkeypatch.setattr(MarketCache,'fetch_sina_daily_snapshot',lambda *a,**k:pytest.fail('坏文件不能触发重复采集'))
    assert run('reuse',DAY,tmp_path,{})['screen']['status']=='UNAVAILABLE'
    path.write_text(json.dumps(box['payload'],ensure_ascii=False),encoding='utf8')
    assert run('collect',DAY,tmp_path,{})['screen']['status']=='UNAVAILABLE'
