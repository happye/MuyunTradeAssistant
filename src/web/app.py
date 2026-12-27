"""暮云思辨 web UI（flask + Jinja2 + Tailwind + htmx）

Phase 1+2: scan + analyze + pos + backtest（threading 后台 + htmx 轮询）。
_init_engines 在 work 函数内（不阻塞请求，progress 立即显示）。
"""

import logging
import threading
import time
from datetime import datetime
from pathlib import Path

from flask import Flask, make_response, render_template, request

from src.web.tasks import get_task, latest_task, start_task

logger = logging.getLogger(__name__)

app = Flask(__name__, template_folder=str(Path(__file__).parent / "templates"))
app.secret_key = "muyun-dev"

_ANALYSIS_CACHE_SECONDS = 5 * 60
_SCAN_RULES = {
    "healthy_pullback": "健康回调（缩量小跌）",
    "steady_advance": "温和上涨（放量上涨）",
    "shrink_pullback": "缩量回调（深跌缩量）",
    "value_pick": "低估值（按 PE / PB 和流动性筛选）",
}

_scanner = None
_orchestrator = None
_portfolio = None
# v0.8.9.5（彻查批 A-3）：init 加锁——原 check-then-init 无锁，docstring 声称
# "线程安全"与实测不符，两个并发请求可同时通过检查并双重 init_engines
_init_lock = threading.Lock()


def _init_engines() -> bool:
    """lazy 初始化引擎（加锁后线程安全：多线程调时只 init 一次，后续 return True）"""
    global _scanner, _orchestrator, _portfolio
    with _init_lock:
        if _scanner is not None:
            return True
        try:
            from src.chat import tools as chat_tools
            from src.config import load_config
            from src.data.portfolio import PortfolioManager

            config = load_config()
            chat_tools.init_engines(config)
            _scanner = chat_tools._scanner_engine
            _orchestrator = chat_tools._orchestrator
            _portfolio = PortfolioManager()
            return True
        except Exception as e:
            logger.error(f"web 引擎初始化失败: {e}")
            return False


def _scan_work(rule="healthy_pullback", theme=None):
    """后台：_init_engines + quick_scan（不阻塞请求）"""
    if not _init_engines():
        return {"error": "引擎初始化失败"}
    exclude = set()
    account_warnings = []
    try:
        facts = _portfolio.request_account_facts()
        entries, incomplete = facts.holding_entries()
        exclude = {p.stock_code for p in entries}
        if incomplete:
            account_warnings.append("账户清单可能不全，本次候选可能仍含已有持仓，请先对账。")
    except Exception as e:
        logger.warning(f"持仓读取失败，本次扫描无法排除已持仓股: {e}")
        account_warnings.append(f"账户清单读取失败，本次候选可能仍含已有持仓: {e}")
    candidates, info = _scanner.quick_scan(
        rule_name=rule, market_query=theme, exclude_codes=exclude
    )
    result = {"candidates": candidates, "info": info, "count": len(candidates),
              "account_warnings": account_warnings, "scan_rule": rule, "scan_theme": theme}
    if "error" in info:
        result["error"] = info["error"]
    return result


def _analyze_work(code):
    """后台：_init_engines + _orchestrator.analyze"""
    if not _init_engines():
        return {"error": "引擎初始化失败"}
    from src.data.akshare_client import AKShareClient
    from src.data.models import StockData

    stock_data = AKShareClient.calculate_indicators(code)
    if not stock_data:
        quote = AKShareClient.get_realtime_quote(code)
        if quote:
            # v0.8.7.8 审查修复 E02（第五轮，原 R4 延后项 D-TC-02）：
            # get_realtime_quote 三条策略全部返回 open/high/low/volume，
            # 兜底构造此前只映射 price/change_pct，指标与量能分析全拿 None。
            # quote 缺字段/为 0 时落 None（0 元价格是脏数据不是真值）。
            stock_data = StockData(
                stock_code=quote.get("stock_code", code),
                stock_name=quote.get("stock_name", code),
                price=quote.get("price", 0),
                open=quote.get("open") or None,
                high=quote.get("high") or None,
                low=quote.get("low") or None,
                change_pct=quote.get("change_pct"),
                volume=quote.get("volume") or None,
            )
    if not stock_data:
        return {"error": f"无法获取 {code} 数据"}
    strategy_state = None
    try:
        # N0（R13 X1 同类点）：ctx 装配不以投影存在为前置——账本有仓无投影不按空仓
        acct_facts = _portfolio.request_account_facts(estimate_nav=True)
        acct_ctx = acct_facts.context_for(
            code, price=getattr(stock_data, "price", None),
            price_as_of=(str(getattr(stock_data, "quote_as_of", "") or "") or None))
    except Exception as e:
        logger.warning(f"web 账户资格不可核({code})，本次不生成分析建议: {e}")
        return {"error": f"账户资格不可核，{code} 本次不生成分析建议，请对账后重试: {e}"}
    pos = acct_ctx.projection
    _, incomplete = acct_facts.holding_entries()
    account_warnings = [f"{key} {reason}" for key, reason in acct_facts.projection_gaps.items()]
    if incomplete:
        account_warnings.append("账户清单可能不全，请先对账；不能据此证明空仓。")
    try:
        strategy_state = _portfolio.to_strategy_state(
            code, price=getattr(stock_data, "price", None),
            price_as_of=getattr(stock_data, "quote_as_of", None),
            nav=acct_facts.nav, nav_as_of=acct_facts.nav_day,
            account_context=acct_ctx)
    except Exception as e:
        # 独立账户事实/计划已核定，状态元数据失败不抹掉持仓方向或原计划。
        logger.warning(f"web 策略状态元数据读取失败({code})，保留账户事实和独立计划: {e}")
        account_warnings.append(f"策略状态元数据读取失败，保留账户事实和独立计划: {e}")
    # N0：有仓判定 ctx 三态（HELD/UNKNOWN 保守 True；无投影账本有仓不漏）
    has_position = acct_ctx.position_state in ("HELD", "UNKNOWN")
    dr, sd, ee, ai = _orchestrator.analyze(
        stock_data,
        current_position_ratio=acct_ctx.confirmed_weight,
        strategy_state=strategy_state,
        ai_enabled=True,
        has_position=has_position,
        entry_price=pos.entry_price if pos else None,
        high_since_entry=pos.high_since_entry if pos else None,
        trade_plan=acct_ctx.trade_plan,
    )
    packet = None
    try:
        from src.core.analysis_service import build_decision_packet
        packet = build_decision_packet(dr, sd, ee, confirmed_ratio=acct_ctx.confirmed_weight,
            position_state=acct_ctx.position_state, account_version=acct_ctx.account_version, source="web")
    except Exception as e:
        logger.info("web 统一决策包构造失败，仅展示诊断: %s", e)
    if packet is not None:
        from src.cli.evidence import record_evidence
        record_evidence(dr, sd, source="web", packet=packet,
                        position_state=acct_ctx.position_state, account_version=acct_ctx.account_version)
    # v0.8.9.5（彻查批 A-4）：持仓股回写观察量（chat/CLI 同款行为平价）——
    # F1（plan/fusion ADR-F03）：不再把建议当持仓回写；只写观察量+建议入账，
    # 用户确认成交才改持仓事实
    if has_position and pos is not None:
        storage_key = pos.raw_storage_key or pos.stock_code
        try:
            # M5：保存失败如实告警（record_analysis_observation 返回 bool）
            if not _portfolio.record_analysis_observation(
                    storage_key, stock_data.stock_name or pos.stock_code, sd, stock_data):
                logger.warning(f"web 观察量未落盘({pos.stock_code}): 持仓文件被外部修改或写入失败")
            if packet is not None:
                _portfolio.record_proposal(storage_key, stock_data.stock_name or pos.stock_code,
                                           sd, source="web", packet=packet)
        except Exception as e:
            logger.warning(f"web 回写策略状态失败({pos.stock_code}): {e}")
    from src.cli.action_view import packet_lines
    return {"stock_data": stock_data, "dr": dr, "sd": sd, "ee": ee, "ai": ai,
            "account_context": acct_ctx, "account_warnings": account_warnings,
            "packet_lines": packet_lines(packet)}


def _backtest_work(code, start, end, capital):
    """后台：_init_engines + BacktestEngine.run"""
    if not _init_engines():
        return {"error": "引擎初始化失败"}
    from src.core.backtest_engine import BacktestEngine
    from src.config import load_config
    from src.cli.main import normalize_stock_code

    config = load_config()
    eng = BacktestEngine(
        stock_code=normalize_stock_code(code),
        start_date=start, end_date=end, initial_capital=capital,
        execution_mode="framework_strict",
        layer_mode="decision_strategy_execution",
        skills_dir=config.get("skills", {}).get("dir", "./src/skills"),
        signal_weights=config.get("decision", {}).get("signal_weights"),
        skill_types=config.get("skills", {}).get("types"),
        entry_exit_config=config.get("entry_exit"),
    )
    res = eng.run()
    return {
        "code": code,
        "total_return": res.total_return_pct,
        "benchmark": res.benchmark_return_pct,
        "trades": getattr(res, "total_trades", 0) or 0,
    }


@app.route("/")
def index():
    return render_template("index.html", scan_rules=_SCAN_RULES)


@app.route("/api/ping")
def ping():
    return "pong"


@app.route("/scan", methods=["POST"])
def scan():
    """触发扫描（后台线程，progress 立即返回，_init_engines 在后台）"""
    rule = request.form.get("rule", "healthy_pullback")
    theme = request.form.get("theme") or None
    task_id = start_task(_scan_work, rule, theme)
    message = "加载固定验收样例…" if app.config.get("G2_CONTROLLED_PREVIEW") else "扫描中（全市场行情，约4分钟）"
    return render_template("fragments/progress.html", status="running", task_id=task_id,
                           action="scan", target="scan-panel", message=message)


@app.route("/scan/<task_id>")
def scan_status(task_id):
    task = get_task(task_id)
    if task is None:
        return render_template("fragments/progress.html", status="error",
                               action="scan", target="scan-panel", error="任务不存在"), 404
    if task["status"] == "running":
        message = "加载固定验收样例…" if app.config.get("G2_CONTROLLED_PREVIEW") else "扫描中（约4分钟）"
        return render_template("fragments/progress.html", status="running", task_id=task_id,
                               action="scan", target="scan-panel", message=message)
    if task["status"] == "error":
        return render_template("fragments/progress.html", status="error",
                               action="scan", target="scan-panel", error=task["error"])
    result = task["result"] or {}
    if result.get("error"):
        return render_template("fragments/progress.html", status="error",
                               action="scan", target="scan-panel", error=result["error"])
    candidates = result.get("candidates", [])
    info = result.get("info", {})
    rule = info.get("rule_name") or result.get("scan_rule")
    return render_template("fragments/scan_table.html", candidates=candidates,
                           scan_rule=rule, scan_rule_label=_SCAN_RULES.get(rule, rule),
                           scan_theme=result.get("scan_theme"),
                           scan_theme_fallback=info.get("fallback_unfiltered"),
                           account_warnings=result.get("account_warnings", []))


def _analysis_progress(task_id, message):
    return render_template("fragments/progress.html", status="running", task_id=task_id,
                           action="analyze-task", target="analysis-panel", message=message)


def _analysis_result(result, code, task, *, cached=False):
    finished_ts = task.get("finished_ts")
    finished = datetime.fromtimestamp(finished_ts).astimezone().isoformat(
        sep=" ", timespec="seconds") if finished_ts is not None else None
    return render_template("fragments/analysis_selection.html", selected_code=code,
                           analysis_cached=cached, analysis_finished=finished,
                           analysis_result=True, **result)


@app.route("/analysis-selection/<code>")
def analysis_selection(code):
    """只切换股票视图；不用行情接口、不新增分析或证据。"""
    task_id, task = latest_task(("web-analysis", code))
    if task is None:
        html = render_template("fragments/analysis_selection.html", selected_code=code,
                               selection_message="尚未开始分析。")
    elif task["status"] == "running":
        html = _analysis_progress(task_id, f"{code} 正在分析，继续查看同一次分析。")
    elif task["status"] == "error" or not task["result"] or task["result"].get("error"):
        html = render_template("fragments/analysis_selection.html", selected_code=code,
                               selection_message="上次分析未成功。")
    elif time.time() - task["finished_ts"] > _ANALYSIS_CACHE_SECONDS:
        html = render_template("fragments/analysis_selection.html", selected_code=code,
                               selection_message="上次分析已超过缓存时限。")
    else:
        html = _analysis_result(task["result"], code, task, cached=True)
    response = make_response(html)
    response.headers["Cache-Control"] = "no-store"
    return response


@app.route("/analyze/<code>", methods=["POST"])
def analyze(code):
    """显式开始或重新分析；相同股票正在跑时沿用原任务。"""
    task_id = start_task(_analyze_work, code, task_key=("web-analysis", code))
    return _analysis_progress(task_id, f"正在深度分析 {code}（通常 30–60 秒）")


@app.route("/analyze-task/<task_id>")
def analyze_status(task_id):
    task = get_task(task_id)
    if task is None:
        return render_template("fragments/progress.html", status="error",
                               action="analyze-task", target="analysis-panel", error="任务不存在"), 404
    code = (task.get("key") or ("", ""))[1]
    if task["status"] == "running":
        return _analysis_progress(task_id, f"正在深度分析 {code}（通常 30–60 秒）")
    error = task["error"] if task["status"] == "error" else (task["result"] or {}).get("error")
    if error:
        return render_template("fragments/analysis_selection.html", selected_code=code,
                               analysis_error=error)
    result = task["result"] or {}
    return _analysis_result(result, code or result["stock_data"].stock_code, task)


@app.route("/backtest/<code>", methods=["POST"])
def backtest(code):
    """触发回测（后台，progress 立即，结果去 #backtest-panel 不覆盖分析）"""
    from datetime import datetime, timedelta
    end = request.form.get("end") or datetime.now().strftime("%Y-%m-%d")
    start = request.form.get("start") or (datetime.now() - timedelta(days=365)).strftime("%Y-%m-%d")
    capital = float(request.form.get("capital", "100000"))
    task_id = start_task(_backtest_work, code, start, end, capital)
    return render_template("fragments/progress.html", status="running", task_id=task_id,
                           action="backtest-task", target="backtest-panel",
                           message=f"回测 {code} 中（1-3分钟）")


@app.route("/backtest-task/<task_id>")
def backtest_status(task_id):
    task = get_task(task_id)
    if task is None:
        return render_template("fragments/progress.html", status="error",
                               action="backtest-task", target="backtest-panel", error="任务不存在"), 404
    if task["status"] == "running":
        return render_template("fragments/progress.html", status="running", task_id=task_id,
                               action="backtest-task", target="backtest-panel", message="回测中（1-3分钟）")
    if task["status"] == "error":
        return render_template("fragments/progress.html", status="error",
                               action="backtest-task", target="backtest-panel", error=task["error"])
    result = task["result"] or {}
    if result.get("error"):
        return render_template("fragments/progress.html", status="error",
                               action="backtest-task", target="backtest-panel", error=result["error"])
    return render_template("fragments/backtest_result.html", **result)


@app.route("/pos/add", methods=["POST"])
def pos_add():
    """加仓（接 PortfolioManager.add_position）"""
    code = request.form.get("code", "")
    name = request.form.get("name", "")
    price_str = request.form.get("price", "")
    if not code:
        return '<div class="text-red-600 p-2">加仓失败：无代码</div>'
    if not _init_engines():
        return '<div class="text-red-600 p-2">引擎未初始化</div>'
    try:
        price = float(price_str) if price_str else None
        # M5：保存失败（文件被其他会话修改/磁盘异常）必须如实提示，不报假成功
        if not _portfolio.add_position(stock_code=code, stock_name=name,
                                       entry_price=price, ratio=0.20):
            return ('<div class="text-red-600 p-2">加仓未保存：持仓文件可能被'
                    '其他会话修改（详见服务端日志），请刷新后重试</div>')
        positions = _portfolio.list_positions()
        return render_template("fragments/positions.html", positions=positions,
                               msg=f"已加仓 {code}（20%）")
    except Exception as e:
        return f'<div class="text-red-600 p-2">加仓失败: {e}</div>'


@app.route("/pos", methods=["GET"])
def pos_list():
    if not _init_engines():
        return '<div class="text-red-600 p-2">引擎未初始化</div>'
    positions = _portfolio.list_positions()
    return render_template("fragments/positions.html", positions=positions)


@app.route("/events")
def events():
    """事件预警（宏观新闻）"""
    if not _init_engines():
        return '<div class="text-red-600 p-2">引擎未初始化</div>'
    try:
        from src.data.news_client import NewsClient
        news, data_status = NewsClient.get_macro_news_with_status(max_count=15)
        return render_template("fragments/events.html", events=news, data_status=data_status)
    except Exception as e:
        return f'<div class="text-red-600 p-2">事件获取失败: {e}</div>'


@app.route("/calendar")
def calendar():
    """预期事件日历 + 预期透支度（v0.8.7 预期管理 Phase 1，纯展示不进决策链）

    不调 _init_engines()：本路由只用 EventCalendar + ExpectationOverdrawCalculator，
    不依赖 RAG/AI 引擎，避免 HF 模型加载卡住（huggingface.co 超时）。
    """
    try:
        from src.core.expectation import EventCalendar, ExpectationOverdrawCalculator
        from src.data.portfolio import PortfolioManager
        cal = EventCalendar()
        codes = None
        account_warnings = []
        try:
            pm = PortfolioManager()
            facts = pm.request_account_facts()
            entries, incomplete = facts.holding_entries()
            if entries:
                codes = sorted({p.stock_code for p in entries})
            if incomplete:
                account_warnings.append("账户过滤不完整，清单可能不全；日历不能覆盖全部持仓相关事件。")
        except Exception as e:
            account_warnings.append(f"账户过滤不完整，账户清单读取失败: {e}")
        events = cal.get_upcoming_events(days=30, codes=codes)
        stale = cal.check_stale_static_events()
        overdraw = ExpectationOverdrawCalculator().calculate()
        return render_template("fragments/calendar.html", events=events, stale=stale,
                               overdraw=overdraw, account_warnings=account_warnings,
                               general_calendar=codes is None)
    except Exception as e:
        return render_template("fragments/analysis_panel.html", error=f"日历获取失败: {e}")


@app.route("/reports")
def reports():
    """列分析报告（bz/scan markdown，持久化整合）"""
    from pathlib import Path
    report_dir = Path(__file__).resolve().parents[2] / "分析报告"
    reports = []
    if report_dir.exists():
        for sub in ["bz", "scan"]:
            sub_dir = report_dir / sub
            if sub_dir.exists():
                for f in sorted(sub_dir.glob("*.md"), reverse=True)[:10]:
                    reports.append({"type": sub, "name": f.stem})
    return render_template("fragments/reports.html", reports=reports)


def _bz_work(code):
    """后台：笨总6维评分 auto_score"""
    if not _init_engines():
        return {"error": "引擎初始化失败"}
    from src.core.benzong import auto_score
    result = auto_score(code, force_refresh=False)
    bs = result.score
    return {
        "code": code,
        "name": getattr(bs, "stock_name", code) or code,
        "norm": bs.normalized_score(),
        "grade": bs.effective_grade(),
        "raw_grade": bs.grade(),
        "confidence": result.overall_confidence,
        "dims": result.dimensions_meta,
        "warnings": result.warnings,
    }


@app.route("/bz", methods=["POST"])
def bz():
    """触发笨总评分（code 在 form，结果去 #bz-panel）"""
    code = request.form.get("code", "")
    if not code:
        return '<div class="text-red-600 p-2">无代码</div>'
    task_id = start_task(_bz_work, code)
    return render_template("fragments/progress.html", status="running", task_id=task_id,
                           action="bz-task", target="bz-panel",
                           message=f"笨总评分 {code} 中（30-60s，6维AI）")


@app.route("/bz-task/<task_id>")
def bz_status(task_id):
    task = get_task(task_id)
    if task is None:
        return render_template("fragments/progress.html", status="error",
                               action="bz-task", target="bz-panel", error="任务不存在"), 404
    if task["status"] == "running":
        return render_template("fragments/progress.html", status="running", task_id=task_id,
                               action="bz-task", target="bz-panel", message="评分中（30-60s）")
    if task["status"] == "error":
        return render_template("fragments/progress.html", status="error",
                               action="bz-task", target="bz-panel", error=task["error"])
    result = task["result"] or {}
    if result.get("error"):
        return render_template("fragments/progress.html", status="error",
                               action="bz-task", target="bz-panel", error=result["error"])
    return render_template("fragments/bz_result.html", **result)


if __name__ == "__main__":
    import os
    app.run(debug=True, use_reloader=False, port=int(os.environ.get("PORT", 5000)))
