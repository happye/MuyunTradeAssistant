"""Every completed trading day's one-sweep snapshot and next morning replay."""
import argparse
import hashlib
import json
import math
import sys
from datetime import date, datetime
from zoneinfo import ZoneInfo
from pathlib import Path

import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.scanner.daily_snapshot import _canonical, load_daily_snapshot, qualify_daily_snapshot, save_daily_snapshot
from src.scanner.market_cache import MarketCache
from src.scanner.scanner_filter import ScannerFilter


def screen_value_leads(df, receipt, *, qualified):
    """Use the unchanged native value_pick and exclude rules; no network or stock picking advice."""
    cfg = yaml.safe_load((ROOT / 'src/scanner/scan_rules.yaml').read_text(encoding='utf-8-sig'))
    rule = cfg['rules']['value_pick']
    filters, excludes = rule['filters'], cfg['global_exclude']
    col = ScannerFilter.FIELD_MAP[rule['sort_by']]
    fields = list(dict.fromkeys(['代码', '名称', col] + [
        ScannerFilter.FIELD_MAP[f['field']] for f in [*filters, *excludes]]))
    report = {'status': 'QUALIFIED_SNAPSHOT' if qualified else 'PROVISIONAL',
              'rule': 'value_pick', 'input_rows': len(df), 'eligible_rows': 0,
              'matched_rows': 0, 'leads': [],
              'missing_fields': [f for f in fields if f not in df.columns]}
    if report['missing_fields'] or df.empty:
        report['status'] = 'UNAVAILABLE'
        return report
    work = df.copy()
    codes = work['代码'].astype(str)
    valid = (codes.str.fullmatch(r'[036][0-9]{5}') & ~codes.duplicated(keep=False)
             & ~codes.isin(receipt.get('duplicate_codes', []))
             & work['名称'].notna() & work['名称'].astype(str).str.strip().ne(''))
    for field in fields:
        if field in ('代码', '名称'):
            continue
        val = pd.to_numeric(work[field], errors='coerce')
        valid &= val.notna() & (val.abs() < float('inf')) & ~work[field].map(lambda x: isinstance(x, bool) or type(x).__name__ == 'bool_')
        work[field] = val
    work = work[valid]
    report['eligible_rows'] = len(work)
    work = ScannerFilter.apply_global_exclude(work, excludes)
    work = ScannerFilter.apply(work, filters)
    report['matched_rows'] = len(work)
    work = work.sort_values(col, ascending=not rule['sort_desc'], kind='stable')
    keep = fields + [f for f in work.columns if f.startswith('source_') and f not in fields]
    report['leads'] = json.loads(work[keep].head(min(5, rule['max_candidates'])).to_json(orient='records', force_ascii=False))
    return report


def _read_attempt(path, trade_date):
    try:
        box = json.loads(path.read_text(encoding='utf-8'))
        obj = box['payload']
        if hashlib.sha256(_canonical(obj)).hexdigest() != box['sha256']:
            return None
        if (obj.get('trade_date') != trade_date or obj.get('status') != 'COMPLETE'
                or not isinstance(obj.get('receipt'), dict) or not isinstance(obj.get('qualification'), dict)):
            return None
        if 'provisional_rows' in obj:
            rows = obj['provisional_rows']
            if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
                return None
            codes = [r.get('代码') for r in rows]
            if (len(rows) != obj['receipt'].get('unique_codes', 0)
                    or not all(isinstance(c, str) and len(c) == 6 and c.isascii() and c.isdecimal() for c in codes)
                    or len(set(codes)) != len(codes)):
                return None
        return obj
    except (OSError, ValueError, AttributeError, KeyError, TypeError):
        return None


def _summary(trade_date, receipt, gate, screen, *, network, reused):
    return {'trade_date_expected': trade_date, 'network_requests_this_run': network,
            'reused': reused,
            'collection': {k: receipt.get(k) for k in (
                'completed', 'error', 'requests_started', 'pages_completed', 'unique_codes',
                'field_valid_counts', 'source_time_fields')},
            'qualification': {k: gate.get(k) for k in (
                'qualified', 'reasons', 'covered_count', 'expected_count',
                'valid_value_rows', 'raw_row_count', 'scope_row_count', 'out_of_scope_count', 'saved', 'loaded')},
            'screen': screen}


def run(phase, trade_date, state_dir, universe, *, timeout_s=180.0):
    snapshot = state_dir / f'{trade_date}-snapshot.json'
    attempt = state_dir / f'{trade_date}-attempt.json'
    if phase == 'collect':
        state_dir.mkdir(parents=True, exist_ok=True)
        try:
            with attempt.open('x', encoding='utf-8') as f:
                json.dump({'trade_date': trade_date, 'status': 'STARTED'}, f, ensure_ascii=False)
        except FileExistsError:
            phase = 'reuse'
    if phase == 'collect':
        df, receipt = MarketCache().fetch_sina_daily_snapshot(timeout_s=timeout_s)
        gate = save_daily_snapshot(snapshot, df, receipt, trade_date=trade_date, universe=universe)
        screen = screen_value_leads(df, receipt, qualified=bool(gate['qualified']))
        data = {'trade_date': trade_date, 'status': 'COMPLETE', 'receipt': receipt,
                'qualification': gate, 'screen': screen}
        if not gate.get('saved'):
            data['provisional_rows'] = json.loads(df.to_json(orient='records', force_ascii=False))
        temp = attempt.with_suffix('.tmp')
        box = {'payload': data, 'sha256': hashlib.sha256(_canonical(data)).hexdigest()}
        temp.write_text(json.dumps(box, ensure_ascii=False, allow_nan=False), encoding='utf-8')
        temp.replace(attempt)
        return _summary(trade_date, receipt, gate, screen,
                        network=receipt['requests_started'], reused=False)
    df, gate = load_daily_snapshot(snapshot, trade_date=trade_date, universe=universe)
    previous = _read_attempt(attempt, trade_date)
    receipt = previous['receipt'] if previous else {}
    if df is not None:
        return _summary(trade_date, receipt, gate,
                        screen_value_leads(df, receipt, qualified=True), network=0, reused=True)
    if previous is not None and 'provisional_rows' in previous:
        rows = pd.DataFrame(previous['provisional_rows'])
        prior_gate = qualify_daily_snapshot(rows, receipt, trade_date=trade_date, universe=universe)
        if prior_gate['qualified']:
            prior_gate['reasons'].append('previously_saved_as_provisional')
        prior_gate.update(qualified=False, loaded=False)
        return _summary(trade_date, receipt, prior_gate,
                        screen_value_leads(rows, receipt, qualified=False), network=0, reused=True)
    reason = ('上次采集中断或记录不可读取；不会重拉' if attempt.exists()
              else '没有该交易日可复用的有效快照或已完成线索记录；不会重拉')
    return _summary(trade_date, receipt, gate, {'status': 'UNAVAILABLE', 'leads': [],
                    'reason': reason}, network=0, reused=True)


def main():
    p = argparse.ArgumentParser(description='盘后单轮采集、次晨离线复用')
    p.add_argument('phase', choices=['collect', 'reuse'])
    p.add_argument('--trade-date', type=date.fromisoformat, required=True)
    p.add_argument('--state-dir', type=Path, default=Path.home()/'.muyun'/'daily_market')
    p.add_argument('--universe', type=Path, help='来自独立且日期匹配的沪深证券名册JSON')
    p.add_argument('--timeout', type=float, default=180.0, help='盘后单轮启动预算（秒）')
    a = p.parse_args()
    if not math.isfinite(a.timeout) or a.timeout <= 0:
        p.error('--timeout须为正数')
    if a.phase == 'collect':
        now = datetime.now(ZoneInfo('Asia/Shanghai'))
        if a.trade_date != now.date() or now.hour < 15 or now.weekday() >= 5:
            p.error('collect仅限北京时间当日交易日15点以后，历史日请用reuse')
    universe = json.loads(a.universe.read_text(encoding='utf-8')) if a.universe else {}
    print(json.dumps(run(a.phase, a.trade_date.isoformat(), a.state_dir, universe, timeout_s=a.timeout), ensure_ascii=False))


if __name__ == '__main__':
    main()
