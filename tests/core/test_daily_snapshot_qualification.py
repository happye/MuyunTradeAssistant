import pandas as pd
import pytest
import requests
from src.scanner.market_cache import MarketCache
from src.scanner.daily_snapshot import qualify_daily_snapshot, save_daily_snapshot, load_daily_snapshot

DAY='2026-12-28'
CODES=['600001','000001']

@pytest.fixture
def payload():
    df = pd.DataFrame({'代码': CODES, '名称':['离线A','离线B'], '最新价':[10.,20.], '市盈率-动态':[12.,15.], '市净率':[1.2,1.5], '换手率':[1.0,1.2], '成交额':[90000000.,80000000.], '成交量':[200,300], 'source_date':[DAY,DAY], 'source_ticktime':['15:00:00','15:00:00']})
    receipt={'source':'sina_market','completed':True,'error':None,'requests_started':2,'pages_completed':2,'pages_planned':73,'page_counts':[2,0],'terminal_reason':'empty_page','row_count':2,'unique_codes':2,'duplicate_codes':[],'invalid_code_rows':0,'source_time_fields':['date','ticktime'],'missing_fields':[],'field_valid_counts':{k:2 for k in ('最新价','市盈率-动态','市净率','换手率','成交额')}, 'fetched_at_start': DAY+'T18:45:00+08:00', 'fetched_at_end': DAY+'T18:45:02+08:00'}
    universe={'source':'exchange_roster_fixture','trade_date':DAY,'codes':CODES.copy()}
    return df,receipt,universe


def gate(payload):
    df,r,u=payload
    return qualify_daily_snapshot(df,r,trade_date=DAY,universe=u)


def test_complete_exact_universe_and_dates(payload):
    report=gate(payload)
    assert report['qualified'],report
    assert report['expected_count']==report['covered_count']==2
    assert report['missing_codes']==report['unexpected_codes']==[]
    assert set(report['valid_value_codes'])==set(CODES)


@pytest.mark.parametrize('broken', ['partial','missing_code','unexpected_code','duplicates','invalid_identity','wrong_date','mixed_dates','absent_date','empty_date','conflicting_dates','wrong_roster_date','same_source_roster','absent_field','no_valid_values','naive_time','intraday','wrong_collection_day','reversed_collection_time'])
def test_ineligible_never_saved_as_valid(payload,broken,tmp_path):
    df,r,u=payload
    if broken=='partial':r['completed']=False
    elif broken=='missing_code':u['codes'].append('600003')
    elif broken=='unexpected_code':u['codes'].pop()
    elif broken=='duplicates':r['duplicate_codes']=['600001']
    elif broken=='invalid_identity':r['invalid_code_rows']=1
    elif broken=='wrong_date':df['source_date']='2026-12-25'
    elif broken=='mixed_dates':df.loc[0,'source_date']='2026-12-25'
    elif broken=='absent_date':df.drop(columns=['source_date'],inplace=True)
    elif broken=='empty_date':df.loc[0,'source_date']=''
    elif broken=='conflicting_dates':df['source_trade_date']='2026-12-25'
    elif broken=='wrong_roster_date':u['trade_date']='2026-12-25'
    elif broken=='same_source_roster':u['source']='sina_market'
    elif broken=='absent_field':df.drop(columns=['市净率'],inplace=True)
    elif broken=='naive_time':r['fetched_at_start']=DAY+'T18:45:00'
    elif broken=='intraday':r['fetched_at_start']=DAY+'T14:59:00+08:00'
    elif broken=='wrong_collection_day':r['fetched_at_start']='2026-12-27T18:45:00+08:00'
    elif broken=='reversed_collection_time':r['fetched_at_end']=DAY+'T18:40:00+08:00'
    else:df['市盈率-动态']=['--','--']
    assert not gate(payload)['qualified']
    p=tmp_path/'latest.json'
    result=save_daily_snapshot(p,df,r,trade_date=DAY,universe=u)
    assert not result['qualified'] and not result.get('saved',False) and not p.exists()


def test_per_row_invalid_fields_and_zero_liquidity_explicit(payload):
    df,r,u=payload
    df['市净率']=df['市净率'].astype(object)
    df.loc[0,'市净率']='--'
    df.loc[1,'成交额']=0
    report=gate(payload)
    assert report['qualified']
    assert report['valid_value_codes']==['000001']
    assert report['invalid_value_codes']==['600001']


def test_persist_roundtrip_next_morning_reuses_last_trade_without_network(payload,tmp_path,monkeypatch):
    df,r,u=payload
    p=tmp_path/'2026-12-28.json'
    def forbid(*a,**k):pytest.fail('存取和离线资格不可请求行情')
    monkeypatch.setattr(MarketCache,'get_all_stocks',forbid)
    monkeypatch.setattr(MarketCache,'fetch_sina_daily_snapshot',forbid)
    monkeypatch.setattr(requests,'Session',forbid)
    assert save_daily_snapshot(p,df,r,trade_date=DAY,universe=u)['saved']
    old=p.read_bytes()
    bad=df.copy();bad['source_date']='2026-12-25'
    assert not save_daily_snapshot(p,bad,r,trade_date=DAY,universe=u).get('saved',False)
    assert p.read_bytes()==old
    restored,result=load_daily_snapshot(p,trade_date=DAY,universe=u)
    assert result['loaded'] and result['qualified']
    assert restored is not None and set(restored['代码'])==set(CODES)
    assert sorted(restored['最新价'])==[10.,20.]
    restored,result=load_daily_snapshot(p,trade_date='2026-12-29',universe=dict(u,trade_date='2026-12-29'))
    assert restored is None and not result.get('loaded',False)
    p.write_text('{}',encoding='utf8')
    restored,result=load_daily_snapshot(p,trade_date=DAY,universe=u)
    assert restored is None and not result.get('loaded',False)

def test_valid_out_of_scope_rows_are_not_bad_codes(payload):
    df,r,u=payload
    extra=df.iloc[[0]].copy()
    extra['代码']='920001'
    extra['source_date']=''  # excluded venue does not determine沪深日资格
    df=pd.concat([df,extra],ignore_index=True)
    r.update(row_count=3,unique_codes=3,page_counts=[3,0])
    report=qualify_daily_snapshot(df,r,trade_date=DAY,universe=u)
    assert report['qualified'], report
    assert report['scope_row_count']==2 and report['raw_row_count']==3
    assert report['out_of_scope_codes']==['920001'] and report['out_of_scope_count']==1
    assert report['covered_count']==2
