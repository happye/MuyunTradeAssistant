"""CLI入口 - 主命令行界面"""

import sys
import os
import re
import json
import copy
import logging
from enum import Enum
from pathlib import Path

# Windows PowerShell 环境下设置 UTF-8（通过环境变量，不替换sys.stdout避免与Rich冲突）
if sys.platform == 'win32':
    os.environ.setdefault("PYTHONIOENCODING", "utf-8")

# 清代理 + NO_PROXY=*：开clash等代理时，金融API直连更稳（代理会拦截返回456）
# 命令行带参数直接走 main.py 不经 start.py，这里也要设
for _k in ["HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy", "ALL_PROXY", "all_proxy"]:
    os.environ.pop(_k, None)
os.environ["NO_PROXY"] = "*"
os.environ["no_proxy"] = "*"

import yaml
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich import print as rprint

# 添加项目根目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from src.data.models import StockData, SignalType, MarketState, StrategyState, TradeLifecycle, AIModifierResult, MarketEvent
from src.core.runtime import build_live_orchestrator
from src.data.portfolio import (
    POS_ALREADY_HELD, POS_INVALID_PRICE, POS_INVALID_RATIO, POS_MISSING_CODE, POS_NOT_HELD,
    POS_SAVE_FAILED, PortfolioManager, add_position_checked, remove_position_checked,
    OW_MISSING_CODE, OW_NOT_HELD, OW_NO_PLAN, OW_ALREADY_EXECUTED, OW_RISE_REJECTED,
    OW_SAVE_FAILED, OW_ACTIVATED, activate_overweight_checked,
)

# 配置日志（默认WARNING，只显示警告及以上；--verbose 开启INFO；--debug 开启DEBUG）
# 注意：必须在 import 其他模块前设置，否则子模块的 getLogger 会继承根 logger 级别
logging.basicConfig(
    level=logging.WARNING,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
# v0.8.7.3 人话告警翻译层（方案A）：命中映射表的 WARNING 改写为「⚠ 人话｜原始：…」
# 未命中原样透传。维护纪律：改告警必须同一 commit 同步 plain_errors.WARNING_PATTERNS
# 与 docs/报错速查手册.md（AGENTS.md §五）。
from src.cli.plain_errors import install as _install_plain_errors
from src.cli import evidence as _evidence
_install_plain_errors()
logger = logging.getLogger(__name__)

# Windows PowerShell 环境下禁用 legacy_windows 模式避免编码问题
console = Console(legacy_windows=False)


def normalize_stock_code(stock_code: str) -> str:
    """规范化股票代码，修复 PowerShell 数字参数吞掉前导零的问题。"""
    code = str(stock_code).strip()
    return code.zfill(6) if code.isdigit() and len(code) < 6 else code


def load_config(config_path: str = None) -> dict:
    """加载配置文件（ADR-02 兼容出口：实现已迁 src/config.py，路径不依赖 cwd）。"""
    from src.config import load_config as _load
    return _load(config_path)


def apply_ai_overrides(config: dict, ai_overrides: dict) -> dict:
    """应用AI参数覆盖到配置（v0.8.0）

    Args:
        config: 原始配置
        ai_overrides: 覆盖参数，如 {'disable_ai': True, 'provider': 'kimi'}

    Returns:
        修改后的配置
    """
    if not ai_overrides:
        return config

    ai_cfg = config.setdefault("ai", {})
    if ai_overrides.get('disable_ai'):
        ai_cfg['enabled'] = False
    if ai_overrides.get('provider'):
        ai_cfg['provider'] = ai_overrides['provider']

    return config


def create_sample_data() -> StockData:
    """创建示例股票数据"""
    console.print("\n[bold cyan]📊 手工数据输入模式[/bold cyan]")
    console.print("请输入以下数据（直接回车使用默认值示例）：\n")

    defaults = {
        "stock_code": "600519",
        "stock_name": "贵州茅台",
        "price": 1850.0,
        "ma5": 1820.0,
        "ma10": 1800.0,
        "ma20": 1780.0,
        "ma60": 1750.0,
        "volume": 85000000,
        "avg_volume_20": 72000000,
        "change_pct": 1.5,
        "high_60d": 1950.0,
        "low_60d": 1680.0
    }

    data = {}
    for key, default_val in defaults.items():
        if key in ["stock_code", "stock_name"]:
            val = console.input(f"  {key} [{default_val}]: ").strip()
            data[key] = val or default_val
        else:
            val = console.input(f"  {key} [{default_val}]: ").strip()
            data[key] = float(val) if val else default_val

    return StockData(**data)


def _cli_rag():
    """CLI/REPL/scan 分析路径的 RAG 门控（ISS-090 接线，MUYUN_CLI_RAG=0 关闭）。"""
    try:
        from src.rag.service import get_cli_rag_service
        return get_cli_rag_service()
    except Exception:
        return None


def analyze_interactive():
    """交互式分析模式"""
    console.print(Panel.fit(
        # ISS-093 之后：横幅版本与 --version/start.py/AGENTS.md 统一
        "[bold cyan]暮云思辨投资助手 v0.8.42[/bold cyan]\n"
        "AI驱动的A股交易行为约束系统",
        border_style="cyan"
    ))

    # 加载配置和初始化编排器
    try:
        config = load_config()
    except Exception as e:
        console.print(f"[red]配置文件加载失败: {e}[/red]")
        config = {"skills": {"dir": "./src/skills", "enabled": None}}

    enabled_skills = config.get("skills", {}).get("enabled", None)
    skills_dir = config.get("skills", {}).get("dir", "./src/skills")
    weights = config.get("decision", {}).get("signal_weights", None)
    skill_types = config.get("skills", {}).get("types", None)
    ai_config = config.get("ai", None)

    # v0.8.0 Phase 3: 事件层配置
    event_config = config.get("event", None)

    console.print(f"\n[green]✓[/green] 技能目录: {skills_dir}")
    if enabled_skills:
        console.print(f"[green]✓[/green] 启用的技能: {', '.join(enabled_skills)}")
    else:
        console.print("[yellow]⚠[/yellow] 将加载所有可用技能")

    entry_exit_config = config.get("entry_exit", None)
    # 创建编排器（含AI调节层+事件层）
    orchestrator = build_live_orchestrator(config, rag_service=_cli_rag())

    console.print(f"[green]✓[/green] 已加载技能: {', '.join(orchestrator.get_available_skills())}")
    if orchestrator.ai_modifier and orchestrator.ai_modifier.is_available():
        console.print(f"[green]✓[/green] AI调节层: 已启用 ({config.get('ai', {}).get('provider', 'deepseek')})")
    else:
        console.print(f"[dim]AI调节层: 未配置（可在 configs/settings.yaml 中启用）[/dim]")

    # 获取股票数据
    try:
        data = create_sample_data()
    except KeyboardInterrupt:
        console.print("\n[yellow]已取消输入[/yellow]")
        return None

    # 执行分析
    console.print("\n[bold yellow]🔄 正在分析...[/bold yellow]")
    decision_result, strategy_decision, execution_eval, ai_result = orchestrator.analyze(data, ai_enabled=True)

    # 显示结果（支持策略层与执行层信息）
    display_result(decision_result, strategy_decision, execution_eval, ai_result)

    return decision_result


def analyze_json(json_path: str):
    """从JSON文件分析股票数据"""
    with open(json_path, 'r', encoding='utf-8') as f:
        data = json.load(f)

    stock_data = StockData(**data)

    config = load_config()
    enabled_skills = config.get("skills", {}).get("enabled", None)
    skills_dir = config.get("skills", {}).get("dir", "./src/skills")
    weights = config.get("decision", {}).get("signal_weights", None)
    skill_types = config.get("skills", {}).get("types", None)
    ai_config = config.get("ai", None)
    event_config = config.get("event", None)
    entry_exit_config = config.get("entry_exit", None)
    orchestrator = build_live_orchestrator(config, rag_service=_cli_rag())

    decision_result, strategy_decision, execution_eval, ai_result = orchestrator.analyze(stock_data, ai_enabled=False)

    display_result(decision_result, strategy_decision, execution_eval, ai_result)
    return decision_result


def display_result(result, strategy_decision=None, execution_eval=None, ai_result=None, *, packet=None):
    """格式化显示分析结果（v0.8.0 含AI调节层信息）"""
    # 信号颜色映射
    signal_colors = {
        SignalType.BUY: "green",
        SignalType.SELL: "red",
        SignalType.HOLD: "yellow",
        SignalType.WATCH: "cyan"
    }

    # 状态颜色映射
    state_colors = {
        MarketState.RISK_ON: "green",
        MarketState.RISK_OFF: "yellow",
        MarketState.PANIC: "red",
        MarketState.TRANSITION: "blue"
    }

    signal_color = signal_colors.get(result.decision, "white")
    state_color = state_colors.get(result.state, "white")

    # 仓位动作中文映射
    pos_action_map = {
        "OPEN": "试探建仓", "ADD": "加仓", "REDUCE": "减仓",
        "CLOSE_ALL": "全部清仓", "HOLD_POSITION": "维持仓位", "STAY_OUT": "空仓观望"
    }
    pos_action_cn = pos_action_map.get(result.position_action.value, result.position_action.value)

    from src.cli.action_view import packet_lines
    from rich.text import Text
    console.print(Text("\n".join(packet_lines(packet))))
    # 旧聚合/仓位信号仅作诊断，不是第二个终态
    title_str = "[bold]技术诊断[/bold]"
    content_str = (
        f"[bold]股票:[/bold] {result.stock.stock_name} ({result.stock.stock_code})\n"
        f"[bold]当前价:[/bold] {result.stock.price}\n"
        f"[bold]市场状态:[/bold] [{state_color}]{result.state.value}[/{state_color}]\n"
        f"[bold {signal_color}]技术聚合（诊断）: {result.decision.value}[/]\n"
        f"[bold]综合评分:[/bold] {result.score:.2f}\n"
        f"[bold]旧聚合仓位动作（诊断）:[/bold] {pos_action_cn}"
    )
    console.print(Panel.fit(content_str, title=title_str, border_style=signal_color))

    # 各技能信号表格
    table = Table(title="各技能信号")
    table.add_column("技能", style="cyan")
    table.add_column("信号", style=signal_color)
    table.add_column("置信度", justify="right")
    table.add_column("理由", style="dim")

    for sig in result.signals:
        sig_color = signal_colors.get(sig.signal, "white")
        table.add_row(
            sig.skill_alias,
            f"[{sig_color}]{sig.signal.value}[/{sig_color}]",
            f"{sig.confidence:.0%}",
            ", ".join(sig.reason[:2]) if sig.reason else "-"
        )

    console.print(table)

    # 决策理由
    if result.reason:
        console.print("\n[bold]决策理由：[/bold]")
        for i, reason in enumerate(result.reason, 1):
            console.print(f"  {i}. {reason}")

    # v0.8.0: AI情绪信息
    if ai_result and ai_result.adjusted:
        sentiment_cn = {"bullish": "看多", "bearish": "看空", "neutral": "中性"}
        sentiment_color = {"bullish": "green", "bearish": "red", "neutral": "yellow"}
        sent_cn = sentiment_cn.get(ai_result.sentiment, ai_result.sentiment)
        sent_color = sentiment_color.get(ai_result.sentiment, "white")
        event_cn = {"policy": "政策", "war": "地缘冲突", "earnings": "财报", "macro": "宏观", "black_swan": "黑天鹅", "none": ""}
        evt_cn = event_cn.get(ai_result.event_type, ai_result.event_type)

        ai_line = f"🤖 AI情绪: [{sent_color}]{sent_cn}[/{sent_color}] (置信度: {ai_result.confidence:.0%})"
        if evt_cn:
            ai_line += f" | 事件: {evt_cn}"
        if ai_result.score_adjustment != 0:
            pct = abs(ai_result.score_adjustment) * 100
            direction = "下调" if ai_result.score_adjustment < 0 else "上调"
            ai_line += f" | 信号{direction}{pct:.0f}%"
        if ai_result.position_cap < 1.0:
            ai_line += f" | 仓位上限{ai_result.position_cap:.0%}"
        if ai_result.summary:
            ai_line += f"\n    {ai_result.summary}"

        console.print(f"\n[bold]AI调节：[/bold]")
        console.print(f"  {ai_line}")

        if ai_result.force_state:
            console.print(f"  [bold red]⚠ 状态干预: {ai_result.force_state}[/bold red]")

        # v0.8.3: 技术面感知状态
        if ai_result.tech_context_awareness:
            used_items = ", ".join(ai_result.tech_context_used) if ai_result.tech_context_used else "无具体要素"
            console.print(f"  [dim]📊 技术面感知: ✅ ({used_items})[/dim]")
        elif ai_result.adjusted:
            console.print(f"  [dim]📊 技术面感知: ❌ 未引用技术面[/dim]")

    # v0.8.3: 买卖点信息
    if strategy_decision and hasattr(strategy_decision, "entry_exit") and strategy_decision.entry_exit:
        ee = strategy_decision.entry_exit
        console.print(f"\n[bold yellow]买卖点（诊断）：[/bold yellow]")
        if ee.get("entry_triggered"):
            entry_ratio_pct = int(ee.get('entry_ratio', 0) * 100)
            console.print(f"  [green]▶ 买点·建仓{entry_ratio_pct}%:[/green] {ee.get('entry_reason', '')}")
        if ee.get("exit_triggered"):
            action_cn = _exit_action_cn(ee.get('exit_action', ''), ee.get('exit_ratio', 0), ee.get('exit_type', ''))
            exit_reason = ee.get('exit_reason', '')
            chandelier_stop = ee.get('chandelier_stop_price')
            if chandelier_stop:
                console.print(f"  [red]◀ 卖点·{action_cn}:[/red] 止损价 {chandelier_stop} | {exit_reason}")
            else:
                console.print(f"  [red]◀ 卖点·{action_cn}:[/red] {exit_reason}")
        if ee.get("override_decision"):
            action = ee.get('override_action', '')
            console.print(f"  [bold]买卖点覆盖决策 → {action}[/bold]")
        if not ee.get("entry_triggered") and not ee.get("exit_triggered"):
            console.print(f"  [dim]无触发 (价格在买卖点之间)[/dim]")
    
    # v0.8.3 ISS-030: 买卖点与AI情绪分歧
    if strategy_decision and strategy_decision.divergence:
        d = strategy_decision.divergence
        console.print(f"\n[bold yellow]⚠ 分歧提示：[/bold yellow]")
        console.print(f"  [yellow]技术面: {d['technical_signal']} | AI情绪: {d['ai_sentiment']}[/yellow]")
        console.print(f"  [dim]{d['warning']}[/dim]")

# v0.7.2: 策略层信息
    if strategy_decision:
        console.print(f"\n[bold magenta]旧策略层（诊断）：[/bold magenta]")
        lifecycle_colors = {
            TradeLifecycle.FLAT: "dim",
            TradeLifecycle.OPEN: "green",
            TradeLifecycle.HOLD: "cyan",
            TradeLifecycle.EXIT: "yellow",
            TradeLifecycle.COOLDOWN: "red",
        }
        lc_color = lifecycle_colors.get(strategy_decision.lifecycle_after, "white")
        console.print(f"  生命周期: [{lc_color}]{strategy_decision.lifecycle_before.value}[/{lc_color}] → [{lc_color}]{strategy_decision.lifecycle_after.value}[/{lc_color}]")
        if strategy_decision.action_semantic:
            console.print(f"  动作语义: {strategy_decision.action_semantic}")
        if strategy_decision.sell_path:
            console.print(f"  卖出路径: {strategy_decision.sell_path}")
        console.print(f"  信号稳定性: {strategy_decision.new_state.signal_stability_score:.0%}")
        console.print(f"  惯性: {strategy_decision.new_state.inertia_counter}天")
        if strategy_decision.strategy_reasons:
            console.print(f"  策略理由: {'; '.join(strategy_decision.strategy_reasons[:3])}")

    # v0.7.2: 执行层信息
    if execution_eval and execution_eval.blocked:
        console.print(f"\n[bold red]执行约束：[/bold red]")
        console.print(f"  ⚠ {execution_eval.block_reason}")
    elif execution_eval:
        console.print(f"\n[bold dim]执行评估：[/bold dim]")
        console.print(f"  滑点: {execution_eval.slippage_pct:.3%}  冲击成本: {execution_eval.impact_cost_pct:.3%}  总成本: {execution_eval.total_cost_pct:.3%}")

    if execution_eval:
        for diagnostic in getattr(execution_eval, "diagnostics", []):
            console.print(f"  [yellow]执行说明：{diagnostic}[/yellow]")
        if getattr(execution_eval, "simulated", False):
            console.print("  [dim]成本和撮合为模拟假设，不是实际成交[/dim]")

    # 风险提示
    if result.warnings:
        console.print("\n[bold yellow]风险提示：[/bold yellow]")
        for warning in result.warnings:
            console.print(f"  - {warning}")

    # 决策追溯
    if result.trace:
        console.print("\n[bold dim]决策追溯：[/bold dim]")
        for t in result.trace:
            console.print(f"  [{t.step}] {t.description}")
            # 展示关键数据
            for k, v in t.data.items():
                if isinstance(v, dict):
                    items = ", ".join(f"{kk}={vv}" for kk, vv in v.items())
                    console.print(f"    [dim]{k}: {items}[/dim]")
                elif isinstance(v, list) and len(v) <= 8:
                    console.print(f"    [dim]{k}: {', '.join(str(i) for i in v)}[/dim]")
                elif isinstance(v, list):
                    console.print(f"    [dim]{k}: ({len(v)} items)[/dim]")
                else:
                    console.print(f"    [dim]{k}: {v}[/dim]")

    # 详细数据
    console.print("\n[bold dim]当前数据：[/bold dim]")
    console.print(
        f"  MA5: {result.stock.ma5}, "
        f"MA20: {result.stock.ma20}, "
        f"MA60: {result.stock.ma60}"
    )
    console.print(
        f"  成交量: {result.stock.volume:,.0f}, "
        f"20日均量: {result.stock.avg_volume_20:,.0f}"
    )
    console.print(
        f"  60日高: {result.stock.high_60d}, "
        f"60日低: {result.stock.low_60d}, "
        f"涨跌幅: {result.stock.change_pct}%"
    )


def analyze_portfolio(ai_overrides: dict = None, ai_debug: bool = False, *, budget_seconds=None):
    """一键分析当前所有持仓股

    T05-P（顶层 scan/s 可选启动预算，budget_seconds=None 即不启用、不取时钟、行为不变）：
    - 只接受有限正数秒（bool/非数/nan/inf/<=0 在账户/配置/取数前固定文案拒绝）。
    - 入口（预算验证 import 之前）取一次 monotonic 换算绝对截止，不重起钟；模块导入/
      账户快照（含估值行情）/配置/编排器准备都计入。到期只阻止开始下一只持仓，取数线程
      一旦启动，该只走完整旧路径（30 秒取数门/降级/分析/证据/建议/展示），截止不下传。
    - 未开始集合只取调度器切片 positions[k:]（单独存放，不进 results、不从失败倒推）；
      汇总表/操作建议只含已处理项。非强制中断、非费用上限，不自动续跑。
    """
    import time

    # T05-P：入口时点早于预算验证 import（import 耗时同样计入），之后绝不重起钟
    _entry_at = time.monotonic() if budget_seconds is not None else None
    deadline = None
    if budget_seconds is not None:
        from src.core.benzong.batch_scorer import budget_descriptor
        _budget_desc = budget_descriptor(budget_seconds)
        if _budget_desc is None:
            console.print("  [red][!] 预算参数无效（需有限正数秒）；本次未开始持仓扫描"
                          "（不读取账户/持仓、不取数、不调用 AI）[/red]")
            return
        deadline = _entry_at + _budget_desc["budget_seconds"]
        console.print(
            f"[dim]  启动预算：{_budget_desc['budget_seconds']:g} 秒（scan 持仓扫描；从持仓扫描入口计时，"
            "不含命令分发前的公共模块加载；取数模块导入/账户快照（含估值行情）/配置/编排器准备都计入；"
            "到期不再开始下一只持仓，"
            "当前一只会跑完；准备阶段可能超出——非强制中断、非费用上限）[/dim]")

    def _expired() -> bool:
        return deadline is not None and time.monotonic() >= deadline

    def _stop_before_list(stage: str) -> None:
        console.print(f"  ⏱ 启动预算已到期：{stage}（尚未读取持仓清单）")
        console.print("  本次未读取账户/持仓清单——持仓名单未知（不代表空仓）；"
                      "未开始任何持仓分析（非强制中断）")

    if _expired():
        _stop_before_list("入口校验后")
        return

    from src.data.akshare_client import get_stock_data, AKShareClient, _baostock_logout

    if _expired():
        _stop_before_list("业务模块导入后")
        return

    pm = PortfolioManager()
    # O0/Y2：批量清单先经同一请求快照形成（账本确定有仓 ∪ 兼容投影代码，
    # 归一去重）——与 la 同口径；账本独有持仓不再在读快照前被"当前无持仓"吞掉
    acct_facts = pm.request_account_facts(estimate_nav=True)
    positions, _incomplete = acct_facts.holding_entries()

    if not positions:
        if _incomplete:
            console.print("\n[yellow]持仓清单读取异常（账本/持仓库）——清单不完整，待对账（不当作空仓）[/yellow]")
        else:
            console.print("\n[yellow]当前无持仓记录，请先使用 --pos-add 添加持仓[/yellow]")
        return

    # 调度器确证未开始的持仓（预算到期）：只取 positions[k:] 切片，与 results 分开存放
    not_started = []

    def _stop_after_list(stage: str) -> None:
        console.print(f"  ⏱ 启动预算已到期：{stage}，不再开始后续持仓")

    console.print(f"\n[bold cyan]🔍 持仓扫描模式[/bold cyan]")
    if _expired():
        not_started = list(positions)
        console.print(f"共 {len(positions)} 只持仓股（启动预算已到期，不开始逐个分析）")
    else:
        console.print(f"共 {len(positions)} 只持仓股，开始逐个分析...")
    if deadline is None:
        # T05-P：预算仅 REPL 顶层 scan 支持（CLI --portfolio 仍拒绝），提示限定 REPL 语境
        console.print("[dim]  可选时限：REPL 中可用 scan --budget 600（默认不启用；到期不再开始下一只持仓，"
                      "当前一只跑完；非强制中断、非费用上限）[/dim]")
    if _incomplete:
        console.print("[yellow]  ⚠ 账本/持仓库读取异常——持仓清单可能不完整，待对账（不当作空仓）[/yellow]")

    results = []
    packets = {}
    pos_action_map = {"OPEN": "建仓", "ADD": "加仓", "REDUCE": "减仓", "EXIT": "清仓",
                      "HOLD": "持仓", "WAIT": "观望", "REVIEW": "复核"}  # (pos, stock_data, decision_result, strategy_decision, ai_result)

    if not_started:
        _stop_after_list("持仓清单形成后（尚未加载配置/编排器）")
    else:
        # 数据时效性提示
        from datetime import datetime
        now = datetime.now()
        is_trading = (now.weekday() < 5
                      and ((9 <= now.hour < 12) or (13 <= now.hour < 15)))
        if is_trading:
            console.print("[dim]  ⏱ 盘中模式：数据来自最近交易日K线（Baostock约30秒延迟），技术指标准确[/dim]")
        else:
            console.print("[dim]  ⏱ 盘后模式：数据为最近交易日收盘数据，技术指标准确[/dim]")
        console.print()

        # 加载配置（所有股票共用一个编排器）
        config = load_config()
        config = apply_ai_overrides(config, ai_overrides or {})
        enabled_skills = config.get("skills", {}).get("enabled", None)
        skills_dir = config.get("skills", {}).get("dir", "./src/skills")
        weights = config.get("decision", {}).get("signal_weights", None)
        skill_types = config.get("skills", {}).get("types", None)
        ai_config = config.get("ai", None)
        # debug模式：覆盖配置中的debug开关
        if ai_debug and ai_config:
            ai_config["debug"] = True
        event_config = config.get("event", None)
        entry_exit_config = config.get("entry_exit", None)
        orchestrator = build_live_orchestrator(config, rag_service=_cli_rag())
        if _expired():
            not_started = list(positions)
            _stop_after_list("配置与编排器准备后（尚未开始逐只分析）")

    # 清单形成后/编排器准备后已到期（not_started 已定）则整段跳过逐只循环
    for i, pos in enumerate(positions if not not_started else [], 1):
        if _expired():
            not_started = list(positions[i - 1:])
            _stop_after_list(f"第 {i}/{len(positions)} 只开始前")
            break
        console.print(f"[dim]─── [{i}/{len(positions)}] {pos.stock_name or pos.stock_code} ({pos.stock_code}) ───[/dim]")
        if _expired():
            not_started = list(positions[i - 1:])
            _stop_after_list(f"第 {i}/{len(positions)} 只标题后、取数前")
            break

        # 获取数据（带超时保护，防止单只股票卡死整个扫描）
        stock_data = None
        has_indicators = False
        try:
            import threading
            result_container = [None]
            error_container = [None]

            def _fetch():
                try:
                    result_container[0] = get_stock_data(pos.stock_code)
                except Exception as e:
                    error_container[0] = e

            t = threading.Thread(target=_fetch, daemon=True)
            t.start()
            t.join(timeout=30)  # 30秒超时

            if t.is_alive():
                logger.warning(f"获取 {pos.stock_code} 超时(30s)，跳过")
                console.print(f"  [yellow]⚠ 获取超时，跳过[/yellow]")
                results.append((pos, None, None, None, None))
                continue

            if error_container[0]:
                raise error_container[0]

            stock_data = result_container[0]
            if stock_data:
                has_indicators = any([
                    stock_data.ma5, stock_data.macd_dif, stock_data.rsi_6,
                    stock_data.boll_upper, stock_data.kdj_k
                ])
        except Exception as e:
            error_msg = str(e)
            logger.warning(f"获取 {pos.stock_code} 完整数据失败: {e}")
            # 连接超时/网络错误的友好提示
            if '10060' in error_msg or 'timeout' in error_msg.lower() or '连接' in error_msg:
                console.print(f"  [yellow]⚠ 网络连接超时，正在尝试备用数据源...[/yellow]")

        # 降级：只获取实时行情
        if not stock_data:
            try:
                quote = AKShareClient.get_realtime_quote(pos.stock_code)
                if quote:
                    stock_data = StockData(
                        stock_code=quote["stock_code"],
                        stock_name=quote["stock_name"],
                        price=quote["price"],
                        open=quote.get("open"),
                        high=quote.get("high"),
                        low=quote.get("low"),
                        change_pct=quote.get("change_pct"),
                        volume=quote.get("volume"),
                    )
            except Exception as e:
                logger.warning(f"获取 {pos.stock_code} 实时行情也失败: {e}")

        if not stock_data:
            console.print(f"  [red]✗ 数据获取失败，跳过[/red]")
            results.append((pos, None, None, None, None))
            continue

        # 分析
        # L1（V3）：装配边界接估值输入（行情时点+账户 NAV）——数量账户权重资格统一判定
        # M0：同源账户上下文（HELD/NONE/UNKNOWN+合格权重+版本）一次装配逐股消费
        acct_ctx = acct_facts.context_for(
            pos.stock_code, price=getattr(stock_data, "price", None),
            price_as_of=(str(getattr(stock_data, "quote_as_of", "") or "") or None))
        strategy_state = pm.to_strategy_state(
            pos.stock_code, price=getattr(stock_data, "price", None),
            price_as_of=getattr(stock_data, "quote_as_of", None),
            nav=acct_facts.nav, nav_as_of=acct_facts.nav_day,
            account_context=acct_ctx)

        if not has_indicators:
            # 无技术指标，只显示行情
            console.print(f"  {stock_data.stock_name} 现价 {stock_data.price}  涨跌 {stock_data.change_pct}%  [yellow]⚠ 技术指标不可用，跳过分析[/yellow]")
            results.append((pos, stock_data, None, None, None))
            continue

        _analyzed = False  # ISS-135：分析成功已入 results，后续展示异常不得再追加一行
        try:
            # L1：有仓判定数量感知——重建仓（旧比例0、数量>0）不得按空仓分析
            # M0：HELD/UNKNOWN 都按有仓保守处理（未知不按空仓吞退出方向）
            has_position = acct_ctx.position_state in ("HELD", "UNKNOWN")
            decision_result, strategy_decision, execution_eval, ai_result = orchestrator.analyze(
                stock_data,
                current_position_ratio=strategy_state.current_position_ratio,
                strategy_state=strategy_state,
                ai_enabled=True,
                has_position=has_position,
                entry_price=pos.entry_price if pos else None,
                    high_since_entry=pos.high_since_entry if pos else None,
                trade_plan=acct_ctx.trade_plan,
            )
            results.append((pos, stock_data, decision_result, strategy_decision, ai_result))
            _analyzed = True
            # C1：分析证据落盘（JSONL + 证据卡），失败不影响主流程
            # F2：构造 DecisionPacket → 证据卡携带终态字段
            _packet = None
            try:
                from src.core.analysis_service import build_decision_packet
                _packet = build_decision_packet(
                    decision_result, strategy_decision, execution_eval,
                    confirmed_ratio=acct_ctx.confirmed_weight,
                    position_state=acct_ctx.position_state,
                    account_version=acct_ctx.account_version,
                    source="la")
            except Exception as e:
                logger.info(f"DecisionPacket 构造失败（证据卡将缺终态字段，不影响分析）: {e}")
            packets[pos.stock_code] = _packet
            try:
                _evidence.record_evidence(decision_result, strategy_decision,
                                          source="scan", packet=_packet,
                                          position_state=acct_ctx.position_state,
                                          account_version=acct_ctx.account_version)
            except Exception as e:
                logger.debug(f"分析证据钩子异常(不影响主流程): {e}")
            # 影子差异捕获（plan/fusion 影子阶段前置）：legacy 终态 vs fusion_mid/long
            # 决策表对照——纯读零 AI 不改主结论；开关 fusion.shadow_capture（默认开）
            try:
                from src.core.shadow_diff import capture_shadow
                capture_shadow(decision_result, strategy_decision, execution_eval,
                               pos, packet=_packet, source="la",
                               quote_as_of=str(getattr(stock_data, "quote_as_of", "") or ""),
                               quote_fetched_at=str(getattr(stock_data, "quote_fetched_at", "") or ""),
                               account_context=acct_ctx)
            except Exception as e:
                logger.warning(f"影子差异捕获失败(不影响分析主流程): {e}")
            # F1（plan/fusion ADR-F03）：观察量+建议持久化（la 此前 high_since_entry
            # 只更新内存不落盘；现随观察量落盘；建议入 pending，`pos confirm` 确认）
            # O0/Y2：账本独有持仓无投影记录可写——跳过观察量调用（必然 False，
            # 不打误导性"写入失败"告警）；建议照常入账（record_proposal 自身
            # 对无投影股安全返回 None）
            try:
                if not pos.from_ledger and not pm.record_analysis_observation(
                        acct_facts.storage_key_for(pos.stock_code) or pos.stock_code,
                        stock_data.stock_name or pos.stock_code,
                        strategy_decision, stock_data):
                    logger.warning(f"观察量未落盘({pos.stock_code}): 持仓文件被外部修改或写入失败")
                if _packet is not None:
                    pm.record_proposal(acct_facts.storage_key_for(pos.stock_code) or pos.stock_code,
                                       stock_data.stock_name or pos.stock_code,
                                       strategy_decision, source="la", packet=_packet)
            except Exception as e:
                logger.warning(f"观察量/建议记录失败(不影响分析主流程，持仓文件未改动): {e}")
            if hasattr(strategy_decision,'entry_exit') and strategy_decision.entry_exit:
                ee = strategy_decision.entry_exit
                if ee.get('highest_since_entry'):
                    if pos.high_since_entry is None or ee['highest_since_entry'] > pos.high_since_entry:
                        pos.high_since_entry = ee['highest_since_entry']

            # 单只股票简要输出
            from src.cli.action_view import packet_lines
            pos_action_cn = (pos_action_map[_packet.desired_action.value]
                             if _packet is not None else "终态未生成")
            # 不显示具体目标仓位数值——当前算法未考虑组合总仓位，
            # 单股目标仓位叠加后容易超过100%，展示这个数字会误导决策

            # 浮盈计算
            pnl_str = ""
            if pos.entry_price and stock_data.price:
                pnl_pct = (stock_data.price - pos.entry_price) / pos.entry_price * 100
                pnl_color = "green" if pnl_pct >= 0 else "red"
                pnl_str = f"  浮盈:[{pnl_color}]{pnl_pct:+.2f}%[/{pnl_color}]"

            # AI情绪行（v0.8.0）
            ai_str = ""
            if ai_result and ai_result.adjusted:
                sentiment_cn = {"bullish": "看多", "bearish": "看空", "neutral": "中性"}
                sentiment_color = {"bullish": "green", "bearish": "red", "neutral": "yellow"}
                sent_cn = sentiment_cn.get(ai_result.sentiment, ai_result.sentiment)
                sent_color = sentiment_color.get(ai_result.sentiment, "white")
                ai_str = f"  🤖[{sent_color}]{sent_cn}[/{sent_color}]({ai_result.confidence:.0%})"
                if ai_result.summary:
                    ai_str += f" {ai_result.summary}"
                if ai_result.tech_context_awareness:
                    used_short = ",".join(ai_result.tech_context_used[:3]) if ai_result.tech_context_used else ""
                    if used_short:
                        ai_str += f" [dim]📊{used_short}[/dim]"

            # 优先用portfolio.yaml中的stock_name（用户手动维护），备选stock_data
            display_name = pos.stock_name or stock_data.stock_name or stock_data.stock_code
            console.print(
                f"  {display_name} 现价 {stock_data.price}  "
                f"涨跌 {stock_data.change_pct}%{pnl_str}  "
                f"技术聚合（诊断）: {decision_result.decision.value}  "
                f"仓位:[bold]{pos_action_cn}[/bold]"
            )
            from rich.text import Text
            console.print(Text("\n".join(packet_lines(_packet))))
            if ai_str:
                console.print(f"  {ai_str}")
            # M1/N2（W2 用户收益）：降级行情如实说明来源时点（la 批量与 l 同口径）
            if getattr(stock_data, "price_source", None) in ("baostock", "kline_only"):
                _eff = str(getattr(stock_data, "quote_as_of", "") or "")[:10]
                _src_txt = ("Baostock 日线收盘" if getattr(stock_data, "price_source", None) == "baostock"
                            else "K 线收盘（实时行情未取得）")
                console.print(f"  [yellow]⚠ 行情降级：{_src_txt}"
                              f"{f'（{_eff}）' if _eff else ''}（非实时）——当前权重待重估[/yellow]")

            # 买卖点信息
            if strategy_decision and strategy_decision.entry_exit:
                console.print("  技术买卖点（诊断）：")
                ee = strategy_decision.entry_exit
                # 持仓分析里直接输出“建仓/清仓/减仓”的中文语义，不再把内部字段原样暴露给用户。
                # 用户关心的是“现在该怎么做”，不是内部动作枚举叫什么。
                if ee.get("entry_triggered"):
                    entry_ratio_pct = int(ee.get('entry_ratio', 0) * 100)
                    console.print(f"  [green]▶ 买点·建仓{entry_ratio_pct}%:[/green] {ee.get('entry_reason', '')}")
                elif ee.get("exit_triggered"):
                    action_cn = _exit_action_cn(ee.get('exit_action', ''), ee.get('exit_ratio', 0), ee.get('exit_type', ''))
                    chandelier_stop = ee.get('chandelier_stop_price')
                    if chandelier_stop:
                        console.print(f"  [red]◀ 卖点·{action_cn}:[/red] 止损价{chandelier_stop} | {ee.get('exit_reason', '')}")
                    else:
                        console.print(f"  [red]◀ 卖点·{action_cn}:[/red] {ee.get('exit_reason', '')}")

            # v0.8.3 ISS-030: 分歧提示（持仓扫描路径）
            if strategy_decision and strategy_decision.divergence:
                d = strategy_decision.divergence
                console.print(f"  [yellow]⚠ 分歧: 技术面{d['technical_signal']} vs AI情绪{d['ai_sentiment']} — AI仅作风险提示[/yellow]")

            # v0.8.5 阶段 1.4: TradePlan 动态调整建议
            if pos.trade_plan is not None:
                from src.core.trade_plan import TradePlanAdjuster
                adj = TradePlanAdjuster()
                suggestions = adj.suggest(
                    pos.trade_plan, stock_data,
                    high_since_entry=pos.high_since_entry,
                )
                if suggestions:
                    console.print(f"  [bold cyan]💡 计划调整建议（{len(suggestions)} 条）[/bold cyan]")
                    for i, s in enumerate(suggestions, 1):
                        marker = "📋" if s.get("actionable") else "⚠"
                        console.print(f"    {marker} [{s['trigger']}] {s['reason']}")
                    console.print(f"  [dim]💡 跑 `pos plan {pos.stock_code}` 查看完整计划，编辑 portfolio.yaml 应用调整[/dim]")

        except Exception as e:
            if _analyzed:
                # 分析已完成并入汇总；仅逐只展示出错——不报分析失败、不重复入表
                logger.info(f"展示 {pos.stock_code} 分析结果异常（分析已完成）: {e}")
                console.print(f"  [yellow]⚠ 逐只展示异常（分析已完成，汇总表保留结果）: {e}[/yellow]")
            else:
                logger.warning(f"分析 {pos.stock_code} 失败: {e}")
                console.print(f"  [red]✗ 分析失败: {e}[/red]")
                results.append((pos, stock_data, None, None, None))

    # ===== 汇总表格 =====
    # 扫描结束，清理baostock连接
    try:
        _baostock_logout()
    except Exception:
        pass

    console.print(f"\n[bold cyan]📊 持仓扫描汇总[/bold cyan]")

    summary_table = Table()
    summary_table.add_column("代码", style="cyan", width=8)
    summary_table.add_column("名称", width=10)
    summary_table.add_column("现价", justify="right", width=8)
    summary_table.add_column("涨跌%", justify="right", width=7)
    summary_table.add_column("浮盈%", justify="right", width=7)
    summary_table.add_column("仓位", justify="right", width=6)
    summary_table.add_column("终态", width=8)
    summary_table.add_column("动作", width=8)
    summary_table.add_column("资格", width=10)
    summary_table.add_column("AI情绪", width=12)


    for pos, stock_data, decision_result, strategy_decision, ai_result in results:
        if not stock_data:
            summary_table.add_row(
                pos.stock_code, pos.stock_name or "-",
                "-", "-", "-",
                (f"{pos.current_ratio:.0%}" if pos.current_ratio is not None else "-"),
                "-", "数据失败", "-", "-"
            )
            continue

        # 浮盈
        pnl_str = "-"
        if pos.entry_price and stock_data.price:
            pnl_pct = (stock_data.price - pos.entry_price) / pos.entry_price * 100
            pnl_color = "green" if pnl_pct >= 0 else "red"
            pnl_str = f"[{pnl_color}]{pnl_pct:+.2f}[/{pnl_color}]"

        # 涨跌幅颜色
        chg = stock_data.change_pct or 0
        chg_color = "green" if chg >= 0 else "red"
        chg_str = f"[{chg_color}]{chg:+.2f}[/{chg_color}]"

        # AI情绪
        ai_str = "[dim]无数据[/dim]"
        if ai_result and ai_result.adjusted:
            sentiment_cn = {"bullish": "看多", "bearish": "看空", "neutral": "中性"}
            sentiment_color = {"bullish": "green", "bearish": "red", "neutral": "yellow"}
            sent_cn = sentiment_cn.get(ai_result.sentiment, ai_result.sentiment)
            sent_color = sentiment_color.get(ai_result.sentiment, "white")
            ai_str = f"[{sent_color}]{sent_cn}[/{sent_color}]({ai_result.confidence:.0%})"
        elif ai_result and not ai_result.adjusted:
            ai_str = f"[dim]未生效({ai_result.summary or '未知'})[/dim]"
        if ai_result and ai_result.tech_context_awareness:
            ai_str += " [dim]📊[/dim]"

        if decision_result and strategy_decision:
            packet = packets.get(pos.stock_code)
            pos_action_cn = pos_action_map.get(packet.desired_action.value) if packet is not None else "终态未生成"
            # 优先用portfolio.yaml中的stock_name（用户手动维护），备选stock_data
            display_name = pos.stock_name or stock_data.stock_name or stock_data.stock_code
            summary_table.add_row(
                pos.stock_code, display_name,
                f"{stock_data.price:.2f}", chg_str, pnl_str,
                # O0/Y2：账本独有持仓无投影比例——显示 "-"（不伪造 0%）
                (f"{packet.confirmed_weight:.0%}" if packet is not None and packet.confirmed_weight is not None else "-"),
                (packet.desired_action.value if packet is not None else "未核"),
                pos_action_cn,
                (packet.execution_status.value if packet is not None else "未核"),
                ai_str
            )
        else:
            display_name = pos.stock_name or stock_data.stock_name or stock_data.stock_code
            summary_table.add_row(
                pos.stock_code, display_name,
                f"{stock_data.price:.2f}", chg_str, pnl_str,
                (f"{pos.current_ratio:.0%}" if pos.current_ratio is not None else "-"),
                "-", "无指标", "-", "-"
            )

    if results or not not_started:
        console.print(summary_table)
    else:
        # T05-P：全部为预算未开始——不打印空汇总表，也不称分析失败；清单不完整只称已枚举范围
        if _incomplete:
            console.print("[yellow]本次没有完成分析的持仓（已枚举的持仓均为预算未开始，不是分析失败；"
                          "清单不完整）[/yellow]")
        else:
            console.print("[yellow]本次没有完成分析的持仓（全部为预算未开始，不是分析失败）[/yellow]")

    # 操作建议汇总
    actions_summary = {"建仓": 0, "加仓": 0, "持仓": 0, "减仓": 0, "清仓": 0, "观望": 0, "复核": 0}
    for packet in packets.values():
        if packet is not None:
            actions_summary[pos_action_map[packet.desired_action.value]] += 1

    action_parts = []
    action_style = {"建仓": "green", "加仓": "green", "减仓": "yellow", "清仓": "red", "持仓": "cyan", "观望": "dim"}
    for action, count in actions_summary.items():
        if count > 0:
            style = action_style.get(action, "white")
            action_parts.append(f"[{style}]{action}×{count}[/{style}]")

    if action_parts:
        console.print(f"\n  操作建议: {'  '.join(action_parts)}")

    if not_started:
        # T05-P：未开始只来自调度器切片；未取数/未分析，不计失败、不进汇总表/操作建议
        _ns_text = "、".join(f"{p.stock_code} {p.stock_name}" if p.stock_name else str(p.stock_code)
                            for p in not_started)
        console.print(f"\n[yellow]⏱ 启动预算未开始 {len(not_started)} 只：{_ns_text}[/yellow]")
        console.print("[dim]  未取数/未分析，不计失败、不计入操作建议；如需继续可再次 scan 或 l <代码>"
                      "（会重新分析，可能产生 AI 费用），不自动续跑[/dim]")
        if _incomplete:
            console.print("[dim]  持仓清单不完整：以上仅为已枚举范围内的未开始项，"
                          "未枚举的持仓不在此列（待对账）[/dim]")


class LiveOutcome(Enum):
    """analyze_live 的正常返回（T05-L）。普通 Enum：字符串/bool/None 都不等于任一成员。

    - COMPLETE：取得技术指标并完整跑完编排器分析（批量才可记完成/当日已析）
    - QUOTE_ONLY：只取得行情、技术分析未进行（批量记降级，可重试）
    完全取不到数据仍按原样 sys.exit(1)（SystemExit），由批量入口计为失败。
    """
    COMPLETE = "complete"
    QUOTE_ONLY = "quote_only"


def _live_stock_config_copy(config) -> dict:
    """live 批冻结配置的逐股独立副本（T05-M）。

    fail-closed：非 dict / 复制失败时抛固定文案异常（不带配置内容与异常正文），由批
    入口记为单只失败；绝不复用批快照本体——否则本只的 debug/AI 覆盖会泄漏到后续股票。
    """
    if not isinstance(config, dict):
        raise RuntimeError("live 批配置不是字典")
    try:
        return copy.deepcopy(config)
    except Exception as e:
        # 只记异常类型：配置解析/复制异常可能带出配置正文（含密钥）
        logger.debug(f"live 批配置逐股副本创建失败（原因类型 {type(e).__name__}）")
        raise RuntimeError("live 批配置副本创建失败") from None


def analyze_live(stock_code: str, ai_overrides: dict = None, ai_debug: bool = False,
                 compact: bool = False, account_facts=None, config: dict = None, *, evidence_source=None):
    """实时行情分析模式（通过AKShare）

    compact=True 时只输出顶部"人话摘要"面板，跳过详细报告与笨总摘要
    （la 批量模式用；单只分析默认 False 保持完整输出）。

    T05-L：返回 LiveOutcome（COMPLETE / QUOTE_ONLY）；单只入口忽略返回值、输出不变。

    T05-M：可选 config——live 批入口把本批冻结的有效配置传进来（每只先 deepcopy，
    再 apply_ai_overrides/debug）。给定时不读盘、不跨股污染批快照或其它股票；
    默认 None 时保持既有行为（单只 l / -l / chat 照旧每次 load_config）。

    T05-M fix2：`_has_batch_config` 记录"本次分析是否带批冻结配置"，影子捕获据此把
    本股副本显式传给 capture_shadow —— 否则 _load_capture_switch 会逐股重新读盘，
    用磁盘 fusion.mode/shadow_capture 决定是否捕获（requested/effective 审计失真），
    却仍显示冻结 fusion 指纹。单只 config=None 仍保留旧的二次读盘路径。
    """
    
    _has_batch_config = config is not None

    stock_code = normalize_stock_code(stock_code)  # 统一缓存键口径（补前导零，不改其余格式）

    from src.data.akshare_client import get_stock_data, AKShareClient

    console.print(f"\n[bold cyan]实时行情模式[/bold cyan]")
    console.print(f"正在获取 [{stock_code}] 的实时数据...\n")

    # 尝试获取完整数据（包含技术指标）
    stock_data = None
    has_indicators = False
    try:
        stock_data = get_stock_data(stock_code)
        if stock_data:
            has_indicators = any([
                stock_data.ma5, stock_data.macd_dif, stock_data.rsi_6,
                stock_data.boll_upper, stock_data.kdj_k
            ])
    except Exception as e:
        logger.warning(f"完整数据获取失败: {e}")

    # 降级：只获取实时行情（如果没有获取到完整数据）
    if not stock_data:
        try:
            quote = AKShareClient.get_realtime_quote(stock_code)
            if not quote:
                console.print(f"[red]获取实时行情失败，请检查股票代码是否正确或稍后重试[/red]")
                sys.exit(1)
            stock_data = StockData(
                stock_code=quote["stock_code"],
                stock_name=quote["stock_name"],
                price=quote["price"],
                open=quote.get("open"),
                high=quote.get("high"),
                low=quote.get("low"),
                change_pct=quote.get("change_pct"),
                volume=quote.get("volume"),
            )
            console.print(f"[yellow]⚠[/yellow] 实时数据获取成功，但历史K线获取失败（技术指标不可用）")
        except Exception as e:
            console.print(f"[red]获取数据失败: {e}[/red]")
            console.print(f"[yellow]提示: AKShare数据源不稳定，可尝试：[/yellow]")
            console.print(f"  1. 稍后重试")
            console.print(f"  2. 使用交互模式手工输入数据")
            sys.exit(1)
    else:
        console.print(f"[green]✓[/green] 数据获取成功!")

    console.print(f"  股票: {stock_data.stock_name} ({stock_data.stock_code})")
    console.print(f"  当前价: {stock_data.price}")
    console.print(f"  涨跌幅: {stock_data.change_pct}%")
    if getattr(stock_data, "technical_history_source", None) == "tencent":
        freshness = "已覆盖应有交易日" if stock_data.technical_history_freshness == "TRADING_DAY_COVERED" else "未核实"
        console.print(f"  技术K线: 腾讯，截至 {stock_data.technical_history_as_of or '未知'}；日历新鲜性：{freshness}")
        index_date = getattr(stock_data, "index_history_as_of", None)
        if index_date:
            index_freshness = "已覆盖应有交易日" if stock_data.index_history_freshness == "TRADING_DAY_COVERED" else "未核实"
            console.print(f"  指数K线: 腾讯，截至 {index_date}；日历新鲜性：{index_freshness}")
    # M1/N2（W2 用户收益）：降级行情如实说明来源时点——不把降级收盘冒充实时价
    _psrc = getattr(stock_data, "price_source", None)
    if _psrc in ("baostock", "kline_only"):
        eff = str(getattr(stock_data, "quote_as_of", "") or "")[:10]
        src_txt = ("Baostock 日线收盘" if _psrc == "baostock" else "K 线收盘（实时行情未取得）")
        console.print(f"  [yellow]⚠ 行情降级：{src_txt}"
                      f"{f'（{eff}）' if eff else ''}（非实时）——当前权重待重估[/yellow]")

    # 产业链定位（ISS-061 v5：图谱命中即展示一行，只读不进评分；不在链内不显示）
    try:
        from src.data.industry_data import load_chains, graph_source, _company_codes
        _code = stock_data.stock_code.split(".")[0]
        for _name, _cfg in load_chains().items():
            _map = _company_codes(_cfg)
            if _code in _map:
                _src = graph_source(_name)
                _src_tag = "手写" if _src == "manual" else "AI自举"
                console.print(f"  产业链定位: [cyan]{_name} · {_map[_code][0]}[/cyan] [dim](图谱:{_src_tag})[/dim]")
                break
    except Exception:
        pass  # 定位失败不影响分析主流程

    # 有技术指标时执行完整分析
    if has_indicators:
        indicators = []
        if stock_data.ma5:
            indicators.append(f"MA5={stock_data.ma5}")
        if stock_data.macd_dif:
            indicators.append(f"MACD_DIF={stock_data.macd_dif}")
        if stock_data.rsi_6:
            indicators.append(f"RSI-6={stock_data.rsi_6}")
        if stock_data.boll_upper:
            indicators.append(f"BOLL={stock_data.boll_lower:.1f}~{stock_data.boll_upper:.1f}")
        if stock_data.kdj_k:
            indicators.append(f"KDJ={stock_data.kdj_k:.1f}/{stock_data.kdj_d:.1f}/{stock_data.kdj_j:.1f}")

        if indicators:
            console.print(f"  技术指标: {', '.join(indicators)}")

        # ===== 读取持仓记录 =====
        pm = PortfolioManager()
        # M0：请求级账户事实一次装配（同源上下文——HELD/NONE/UNKNOWN+合格权重+版本）
        # 估值门共享同一份 NAV/版本（策略状态与最终包/影子不再各自读账本）
        # N0（X1）：批量入口（la/l all/多代码）经 account_facts 共享同一请求版本；
        # 单股调用缺省自建（下一命令重新读——无全局缓存）
        acct_facts = account_facts if account_facts is not None else pm.request_account_facts(estimate_nav=True)
        acct_ctx = acct_facts.context_for(
            stock_code, price=getattr(stock_data, "price", None),
            price_as_of=(str(getattr(stock_data, "quote_as_of", "") or "") or None))
        # L1（V3）：装配边界接估值输入（行情时点+账户 NAV）——权重资格统一判定
        # M0/B2：直调 to_strategy_state 共享请求级 NAV/版本（不再逐股回读账本）
        # N0（X1）：ctx 是策略状态的事实源（投影旧比例不再二次判读；
        # 账本有仓无投影不生成 FLAT/0）
        strategy_state = pm.to_strategy_state(
            stock_code, price=getattr(stock_data, "price", None),
            price_as_of=getattr(stock_data, "quote_as_of", None),
            nav=acct_facts.nav, nav_as_of=acct_facts.nav_day,
            account_context=acct_ctx)
        pos = acct_facts.projection_for(stock_code)
        if pos:
            console.print(f"\n[bold green]📂 持仓记录[/bold green]")
            console.print(f"  生命周期: {strategy_state.lifecycle.value}（按本次账户事实）")
            if acct_ctx.confirmed_weight is None:
                # L1：数量账户权重待重估——如实显示数量事实，不冒充已知比例
                quantity = f"{acct_ctx.quantity}股" if acct_ctx.quantity is not None else "数量未确认"
                console.print(f"  当前仓位: [yellow]权重待核[/yellow]（{quantity}；{acct_ctx.weight_reason}）")
            else:
                console.print(f"  当前仓位: {acct_ctx.confirmed_weight:.0%}")
            if pos.last_action_semantic:
                console.print(f"  上次动作语义: {pos.last_action_semantic}")
            if pos.last_sell_path:
                console.print(f"  上次卖出路径: {pos.last_sell_path}")
            if pos.entry_price:
                pnl_pct = (stock_data.price - pos.entry_price) / pos.entry_price * 100
                pnl_color = "green" if pnl_pct >= 0 else "red"
                console.print(f"  开仓价: {pos.entry_price}  浮盈: [{pnl_color}]{pnl_pct:+.2f}%[/{pnl_color}]")
            if pos.strategy_state and pos.strategy_state.get("cooldown_remaining", 0) > 0:
                console.print(f"  冷却期: 剩余{pos.strategy_state['cooldown_remaining']}天")
            if acct_ctx.position_state == "UNKNOWN" and acct_ctx.weight_reason:
                # P1/Z3：ctx 未对账时投影明细不能冒充核对通过——追加缺口原因
                console.print(f"  [yellow]⚠ {acct_ctx.weight_reason}[/yellow]")
        elif acct_ctx.position_state == "HELD":
            # P1/Z3：启动提示按 ctx 三态——pos 仅提供元数据，不再决定有无仓
            # （账本独有持仓同屏不得先说 FLAT 再说账本有仓；间距与 N0 摘要面板一致）
            console.print(f"\n[bold green]📂 账本持仓[/bold green]")
            console.print(f"  账本有仓 {acct_ctx.quantity} 股（事件账本事实——投影记录缺失，"
                          f"成本/比例未知待对账）")
        elif acct_ctx.position_state == "UNKNOWN":
            console.print(f"\n[yellow]📂 持仓状态未对账[/yellow]")
            console.print(f"  {acct_ctx.weight_reason or '账户账本读取异常——不当作空仓'}")
        else:
            console.print(f"\n[dim]📂 无持仓记录（将从FLAT状态开始分析）[/dim]")

        config = load_config() if config is None else _live_stock_config_copy(config)
        config = apply_ai_overrides(config, ai_overrides or {})
        enabled_skills = config.get("skills", {}).get("enabled", None)
        skills_dir = config.get("skills", {}).get("dir", "./src/skills")
        weights = config.get("decision", {}).get("signal_weights", None)
        skill_types = config.get("skills", {}).get("types", None)
        ai_config = config.get("ai", None)
        # debug模式：覆盖配置中的debug开关
        if ai_debug and ai_config:
            ai_config["debug"] = True
        event_config = config.get("event", None)
        entry_exit_config = config.get("entry_exit", None)
        orchestrator = build_live_orchestrator(config, rag_service=_cli_rag())
        # M0：HELD/UNKNOWN 都按有仓保守处理（未知不按空仓吞退出方向）
        has_position = acct_ctx.position_state in ("HELD", "UNKNOWN")
        result, strategy_decision, execution_eval, ai_result = orchestrator.analyze(
            stock_data,
            current_position_ratio=strategy_state.current_position_ratio,
            strategy_state=strategy_state,
            ai_enabled=True,
            has_position=has_position,
            entry_price=pos.entry_price if pos else None,
                    high_since_entry=pos.high_since_entry if pos else None,
            trade_plan=acct_ctx.trade_plan,  # 独立核定计划不随坏成本/状态字段丢失
        )
        # v0.8.12: 观察池——WATCH 语义无持仓自动入池（失败不影响分析）
        try:
            _watch_info = _watch_pool_touch(result, strategy_decision, stock_data, pos)
        except Exception as e:
            logger.debug(f"观察池钩子异常(不影响主流程): {e}")
        # C1：分析证据落盘（JSONL + 证据卡），失败不影响主流程
        # F2：构造 DecisionPacket（唯一终态）→ 证据卡携带终态字段
        _packet = None
        try:
            from src.core.analysis_service import build_decision_packet
            _packet = build_decision_packet(
                result, strategy_decision, execution_eval,
                confirmed_ratio=acct_ctx.confirmed_weight,
                position_state=acct_ctx.position_state,
                account_version=acct_ctx.account_version,
                source="l")
        except Exception as e:
            logger.info(f"DecisionPacket 构造失败（证据卡将缺终态字段，不影响分析）: {e}")
        try:
            _evidence.record_evidence(result, strategy_decision, source=(evidence_source or f"l {stock_code}"),
                                      packet=_packet,
                                      position_state=acct_ctx.position_state,
                                      account_version=acct_ctx.account_version)
        except Exception as e:
            logger.debug(f"分析证据钩子异常(不影响主流程): {e}")
            _watch_info = None
        # 影子差异捕获（plan/fusion 影子阶段前置）：legacy 终态 vs fusion_mid/long
        # 决策表对照——纯读零 AI 不改主结论；开关 fusion.shadow_capture（默认开）
        try:
            from src.core.shadow_diff import capture_shadow
            capture_shadow(result, strategy_decision, execution_eval,
                           pos, packet=_packet, source="l",
                           # T05-M fix2：批冻结配置时传本股副本（开关与指纹同源，不逐股读盘）；
                           # 单只 config=None 时保持旧的 capture_shadow 二次读盘路径
                           config=(config if _has_batch_config else None),
                           quote_as_of=str(getattr(stock_data, "quote_as_of", "") or ""),
                           quote_fetched_at=str(getattr(stock_data, "quote_fetched_at", "") or ""),
                           account_context=acct_ctx)
        except Exception as e:
            logger.warning(f"影子差异捕获失败(不影响分析主流程): {e}")
        # F1（plan/fusion ADR-F03）：持仓股分析后记录观察量+建议——不再把建议当
        # 持仓回写；建议入 pending 账本，`pos confirm` 确认实际成交才改持仓事实
        if has_position and pos is not None:
            try:
                if not pm.record_analysis_observation(
                        getattr(pos, "raw_storage_key", None) or stock_code,
                        stock_data.stock_name or pos.stock_code,
                        strategy_decision, stock_data):
                    logger.warning(f"观察量未落盘({stock_code}): 持仓文件被外部修改或写入失败")
                if _packet is not None:
                    pm.record_proposal(getattr(pos, "raw_storage_key", None) or stock_code,
                                       stock_data.stock_name or pos.stock_code,
                                       strategy_decision, source="l", packet=_packet)
            except Exception as e:
                logger.warning(f"观察量/建议记录失败(不影响分析主流程，持仓文件未改动): {e}")
        # v0.8.7.1: 人话摘要面板（白话结论在最前；渲染失败不影响主流程）
        # F2：传 execution_eval——摘要第一节以终态+执行可行性判定（PROBES A/B 修复）
        try:
            if _packet is None:
                from src.cli.action_view import packet_lines
                console.print("\n".join(packet_lines(None)))
            else:
                _print_plain_summary(result, strategy_decision, stock_data, pos,
                                     watch_info=_watch_info, execution_eval=execution_eval,
                                     account_context=acct_ctx, packet=_packet)
        except Exception as e:
            logger.debug(f"人话摘要渲染失败(不影响主流程): {e}")

        _print_daily_research_view(stock_code)
        if not compact:
            display_result(result, strategy_decision, execution_eval, ai_result, packet=_packet)
            # v0.8.6.2: l 命令末尾追加笨总评分摘要（缓存优先，避免每次 l 都 6 次 AI 调用）
            _print_benzong_summary(stock_code, stock_data.stock_name)
        return LiveOutcome.COMPLETE
    else:
        # 无技术指标时，只显示基本信息
        console.print(f"\n[bold yellow]仅实时数据可用，无法进行技术分析[/bold yellow]")
        console.print("原因: 历史K线数据获取失败（网络不稳定或API限制）")
        console.print("建议: 使用交互模式手工输入数据进行分析")
        _print_daily_research_view(stock_code)
        return LiveOutcome.QUOTE_ONLY


def _print_daily_research_view(stock_code, *, app=None, as_of=None):
    """l/la共用的本地只读查询；失败不阻断技术分析或独立退出。"""
    from datetime import datetime
    from rich.text import Text

    try:
        if app is None:
            from src.core.research_application import ResearchApplicationService
            from src.data.horizon_plans import HorizonPlanStore
            from src.data.research_store import AssessmentStore
            app = ResearchApplicationService(
                store=None, plans_store=HorizonPlanStore(), assessment_store=AssessmentStore())
        view = app.get_daily_view(stock_code, as_of=as_of or datetime.now().astimezone())
        _render_daily_research_view(view)
        return view
    except Exception as exc:
        logger.info(f"只读研究视图不可用（不影响分析与保护）: {exc}")
        console.print(Text("研究状态：读取失败，待复核；未重跑研究，技术建议与独立保护保留。", style="yellow"))
        return None


def _render_daily_research_view(view):
    """展示主槽与候选的真实版本，不用候选冒充接受态。"""
    from rich.text import Text

    state_labels = {"NORMAL": "可读取", "EMPTY": "尚无记录", "CORRUPT": "记录损坏，待复核",
                    "UNREADABLE": "读取失败，待复核"}
    thesis_labels = {"VALID": "已核验有效", "INVALID": "已确认失效", "REVIEW_REQUIRED": "待复核",
                     "UNESTABLISHED": "尚未建立"}
    state = str(view.get("store_status", "UNREADABLE"))
    console.print(Text(f"\n研究状态（本地只读）：{state_labels.get(state, '状态未知，待复核')}", style="bold cyan"))
    for horizon, label in (("MID", "中期"), ("LONG", "长期")):
        entry = view.get("horizons", {}).get(horizon, {})
        if entry.get("has_plan") and entry.get("plan_id"):
            accepted = "已接受" if entry.get("accepted") else "草稿，尚未接受"
            status = thesis_labels.get(entry.get("assessment_status"), "状态未知，待复核")
            console.print(Text(f"  {label}：{accepted} r{entry.get('revision', '?')}；逻辑{status}"))
            console.print(Text(f"    主版本：{entry.get('plan_id', '未记录')}；内容校验 {entry.get('content_hash') or '未记录'}", style="dim"))
        elif state in ("NORMAL", "EMPTY") and not entry.get("gaps"):
            console.print(Text(f"  {label}：尚未建立研究"))
        else:
            console.print(Text(f"  {label}：记录待核，不能证明无计划", style="yellow"))
        for gap in dict.fromkeys(entry.get("assessment_gaps", []) + entry.get("gaps", [])):
            console.print(Text(f"    待核：{gap}", style="yellow"))
        if entry.get("candidate_available"):
            candidate = entry.get("candidate") or {}
            console.print(Text(f"    候选草稿 r{candidate.get('revision', '?')}：尚未接受，不替换主版本", style="yellow"))
            for gap in dict.fromkeys(candidate.get("assessment_gaps", []) + candidate.get("gaps", [])):
                console.print(Text(f"      候选待核：{gap}", style="yellow"))
    for step in view.get("next_steps", []):
        console.print(Text(f"  下一步：{step}"))
    console.print(Text("  本段只展示研究记录，不新增交易授权；查看不补采、不调用AI、不修改研究或计划。", style="dim"))


def run_backtest(
    stock_code: str,
    start_date: str,
    end_date: str,
    capital: float = 100000.0,
    backtest_mode: str = "framework_strict",
    export_analysis_json_path: str | None = None,
    export_analysis_txt_path: str | None = None,
    export_layer_comparison_json_path: str | None = None,
    export_layer_comparison_txt_path: str | None = None,
    export_validation_json_path: str | None = None,
    export_validation_txt_path: str | None = None,
    layer_mode: str = "decision_strategy_execution",
):
    """回测模式"""
    from src.core.backtest_engine import BacktestEngine
    from src.core.backtest_reporter import (
        export_analysis_json,
        export_analysis_txt,
        export_layer_comparison_json,
        export_layer_comparison_txt,
    )
    from src.core.backtest_validator import (
        build_replay_consistency_check,
        build_validation_payload,
        build_validation_windows,
        export_validation_json,
        export_validation_txt,
        load_trading_dates,
    )

    console.print(f"\n[bold cyan]回测模式[/bold cyan]")
    console.print(f"  分层模式: {layer_mode}")
    console.print(f"  股票: {stock_code}")
    console.print(f"  区间: {start_date} ~ {end_date}")
    console.print(f"  初始资金: ¥{capital:,.0f}")
    mode_cn = "严格框架" if backtest_mode == "framework_strict" else "兼容模式"
    console.print(f"  回测模式: {mode_cn} ({backtest_mode})")
    console.print(f"\n[bold yellow]正在加载数据并回测...[/bold yellow]")

    config = load_config()
    enabled_skills = config.get("skills", {}).get("enabled", None)
    skills_dir = config.get("skills", {}).get("dir", "./src/skills")
    weights = config.get("decision", {}).get("signal_weights", None)
    skill_types = config.get("skills", {}).get("types", None)
    entry_exit_config = config.get("entry_exit", None)
    def build_engine(target_layer_mode: str, target_start_date: str | None = None, target_end_date: str | None = None) -> BacktestEngine:
        return BacktestEngine(
            stock_code=stock_code,
            start_date=target_start_date or start_date,
            end_date=target_end_date or end_date,
            initial_capital=capital,
            execution_mode=backtest_mode,
            layer_mode=target_layer_mode,
            skills_dir=skills_dir,
            signal_weights=weights,
            skill_types=skill_types,
            entry_exit_config=entry_exit_config,
        )

    engine = build_engine(layer_mode)

    result = engine.run()

    display_backtest_result(result, backtest_mode, layer_mode)

    if export_analysis_json_path:
        output = export_analysis_json(result, backtest_mode, export_analysis_json_path, layer_mode)
        console.print(f"[green]✓[/green] 已导出分析 JSON: {output}")

    if export_analysis_txt_path:
        output = export_analysis_txt(result, backtest_mode, export_analysis_txt_path, layer_mode)
        console.print(f"[green]✓[/green] 已导出分析文本: {output}")

    if export_layer_comparison_json_path or export_layer_comparison_txt_path:
        comparison_results = {layer_mode: result}
        for compare_layer in ("decision_only", "decision_strategy", "decision_strategy_execution"):
            if compare_layer in comparison_results:
                continue
            console.print(f"[bold yellow]正在生成三层对照: {compare_layer}[/bold yellow]")
            comparison_results[compare_layer] = build_engine(compare_layer).run()
        if export_layer_comparison_json_path:
            output = export_layer_comparison_json(comparison_results, backtest_mode, export_layer_comparison_json_path)
            console.print(f"[green]✓[/green] 已导出三层对照 JSON: {output}")
        if export_layer_comparison_txt_path:
            output = export_layer_comparison_txt(comparison_results, backtest_mode, export_layer_comparison_txt_path)
            console.print(f"[green]✓[/green] 已导出三层对照文本: {output}")

    if export_validation_json_path or export_validation_txt_path:
        console.print("[bold yellow]正在执行回测验证基线...[/bold yellow]")
        trading_dates = load_trading_dates(stock_code, start_date, end_date)
        windows = build_validation_windows(trading_dates)
        consistency_check = build_replay_consistency_check(
            result,
            stock_code=stock_code,
            skills_dir=skills_dir,
            signal_weights=weights,
            skill_types=skill_types,
            entry_exit_config=entry_exit_config,  # v0.8.9.5 A-1：与基础回测同口径
        )
        in_sample = windows["in_sample"]
        out_of_sample = windows["out_of_sample"]
        in_sample_result = build_engine(layer_mode, in_sample["start_date"], in_sample["end_date"]).run()
        out_of_sample_result = build_engine(layer_mode, out_of_sample["start_date"], out_of_sample["end_date"]).run()
        walk_forward_results = []
        for window in windows["walk_forward_windows"]:
            wf_result = build_engine(layer_mode, window["test_start"], window["test_end"]).run()
            walk_forward_results.append({"window": window, "result": wf_result})
        validation_payload = build_validation_payload(
            full_result=result,
            backtest_mode=backtest_mode,
            windows=windows,
            in_sample_result=in_sample_result,
            out_of_sample_result=out_of_sample_result,
            walk_forward_results=walk_forward_results,
            consistency_check=consistency_check,
        )
        if export_validation_json_path:
            output = export_validation_json(validation_payload, export_validation_json_path)
            console.print(f"[green]✓[/green] 已导出验证 JSON: {output}")
        if export_validation_txt_path:
            output = export_validation_txt(validation_payload, export_validation_txt_path)
            console.print(f"[green]✓[/green] 已导出验证文本: {output}")
    return result


def run_batch_validation(
    stock_codes: list[str],
    start_date: str,
    end_date: str,
    capital: float = 100000.0,
    backtest_mode: str = "framework_strict",
    export_batch_validation_json_path: str | None = None,
    export_batch_validation_txt_path: str | None = None,
    layer_mode: str = "decision_strategy_execution",
    *,
    budget_seconds=None,
):
    """多标的批量回测验证。

    T05-Q（REPL bb 可选启动预算，budget_seconds=None 即不启用、不取时钟、行为不变）：
    - 只接受有限正数秒（bool/非数/nan/inf/<=0 在回测模块 import/配置/回测前固定文案拒绝，返回 None）。
    - 入口时点由 StartBudget.begin 先于回测模块 import 读取，之后绝不重起钟；回测模块导入/
      配置读取都计入。到期只阻止开始下一只股票，一只一旦开始 run，其全区间/样本内外/
      walk-forward 窗口整只完成，截止不传入回测引擎。
    - 未开始集合只取 stock_codes[k:] 切片（已规范化代码），不进 payloads/failures；
      有预算时总以列表（可为空）传给 build_batch_validation_payload，无预算传 None。
    - 结束时总在屏幕打印批量汇总（markup=False：失败原因含异常原文/方括号，不经 rich 标签）。
    """
    from src.cli.start_budget import StartBudget

    budget, _budget_err = StartBudget.begin(budget_seconds)
    if budget_seconds is not None and budget is None:
        console.print("  [red][!] 预算参数无效（需有限正数秒）；本次未开始批量回测"
                      "（不读配置、不取数、不回测）[/red]")
        return None

    def _expired() -> bool:
        return budget is not None and budget.expired()

    stock_codes = [normalize_stock_code(code) for code in stock_codes]
    # 未开始集合：有预算时恒为列表（可为空），无预算为 None
    not_started = None if budget is None else []

    stop_stage = "入口校验后" if _expired() else None
    if stop_stage is None:
        from src.core.backtest_engine import BacktestEngine
    from src.core.backtest_validator import (
        build_batch_validation_payload,
        build_replay_consistency_check,
        build_validation_payload,
        build_validation_windows,
        export_batch_validation_json,
        export_batch_validation_txt,
        load_trading_dates,
        render_batch_validation_report,
    )
    if stop_stage is None and _expired():
        stop_stage = "回测模块导入后"

    console.print(f"\n[bold cyan]批量回测验证模式[/bold cyan]")
    console.print(f"  股票数: {len(stock_codes)}")
    console.print(f"  区间: {start_date} ~ {end_date}")
    console.print(f"  初始资金: ¥{capital:,.0f}")
    console.print(f"  分层模式: {layer_mode}")
    console.print(f"  回测模式: {backtest_mode}")
    if budget is not None:
        console.print(
            f"[dim]  启动预算：{budget.seconds:g} 秒（bb 批量回测验证；从批量回测入口计时，"
            "回测模块导入/配置读取都计入；到期不再开始下一只股票，已开始的一只"
            "（含全区间、样本内外与 walk-forward 窗口）会跑完；非强制中断、非费用上限）[/dim]")
    else:
        console.print("[dim]  可选时限：REPL 中可用 bb <代码,...> --budget 600"
                      "（默认不启用；到期不再开始下一只，当前一只跑完）[/dim]")

    if stop_stage is None:
        config = load_config()
        skills_dir = config.get("skills", {}).get("dir", "./src/skills")
        weights = config.get("decision", {}).get("signal_weights", None)
        skill_types = config.get("skills", {}).get("types", None)
        entry_exit_config = config.get("entry_exit", None)
        if _expired():
            stop_stage = "配置读取后"

    if stop_stage is not None:
        not_started = list(stock_codes)
        console.print(f"  ⏱ 启动预算已到期：{stop_stage}，不开始任何股票（未开始 {len(not_started)} 只，非失败）")

    payloads: list[dict] = []
    failures: list[dict[str, str]] = []

    for index, stock_code in enumerate(stock_codes if stop_stage is None else [], start=1):
        if _expired():
            not_started = list(stock_codes[index - 1:])
            console.print(f"  ⏱ 启动预算已到期：第 {index}/{len(stock_codes)} 只开始前，"
                          f"不再开始后续股票（未开始 {len(not_started)} 只，非失败）")
            break
        console.print(f"[bold yellow]({index}/{len(stock_codes)}) 正在验证 {stock_code}...[/bold yellow]")
        if _expired():
            not_started = list(stock_codes[index - 1:])
            console.print(f"  ⏱ 启动预算已到期：第 {index}/{len(stock_codes)} 只标题后、回测前，"
                          f"不再开始后续股票（未开始 {len(not_started)} 只，非失败）")
            break

        def build_engine(target_layer_mode: str, target_start_date: str | None = None, target_end_date: str | None = None) -> BacktestEngine:
            return BacktestEngine(
                stock_code=stock_code,
                start_date=target_start_date or start_date,
                end_date=target_end_date or end_date,
                initial_capital=capital,
                execution_mode=backtest_mode,
                layer_mode=target_layer_mode,
                skills_dir=skills_dir,
                signal_weights=weights,
                skill_types=skill_types,
                entry_exit_config=entry_exit_config,
            )

        try:
            result = build_engine(layer_mode).run()
            trading_dates = load_trading_dates(stock_code, start_date, end_date)
            windows = build_validation_windows(trading_dates)
            consistency_check = build_replay_consistency_check(
                result,
                stock_code=stock_code,
                skills_dir=skills_dir,
                signal_weights=weights,
                skill_types=skill_types,
                entry_exit_config=entry_exit_config,  # v0.8.9.5 A-1：与基础回测同口径
            )
            in_sample = windows["in_sample"]
            out_of_sample = windows["out_of_sample"]
            in_sample_result = build_engine(layer_mode, in_sample["start_date"], in_sample["end_date"]).run()
            out_of_sample_result = build_engine(layer_mode, out_of_sample["start_date"], out_of_sample["end_date"]).run()
            walk_forward_results = []
            for window in windows["walk_forward_windows"]:
                wf_result = build_engine(layer_mode, window["test_start"], window["test_end"]).run()
                walk_forward_results.append({"window": window, "result": wf_result})
            validation_payload = build_validation_payload(
                full_result=result,
                backtest_mode=backtest_mode,
                windows=windows,
                in_sample_result=in_sample_result,
                out_of_sample_result=out_of_sample_result,
                walk_forward_results=walk_forward_results,
                consistency_check=consistency_check,
            )
            payloads.append(validation_payload)
            console.print(
                f"[green]✓[/green] {stock_code} | 收益 {validation_payload['slices']['full_period']['total_return_pct']:+.2f}% | "
                f"一致性 {'通过' if validation_payload['checks']['replay_consistency'].get('passed') else '未通过'}"
            )
        except Exception as exc:
            failures.append({"stock_code": stock_code, "error": str(exc)})
            console.print(f"[red]✗[/red] {stock_code} 验证失败: {exc}")

    batch_payload = build_batch_validation_payload(
        validation_payloads=payloads,
        requested_codes=stock_codes,
        start_date=start_date,
        end_date=end_date,
        backtest_mode=backtest_mode,
        layer_mode=layer_mode,
        failures=failures,
        not_started=not_started,
    )

    # T05-Q：汇总总上屏（含无预算）；markup=False——失败记录里的异常原文可能含方括号
    console.print(render_batch_validation_report(batch_payload),
                  markup=False, highlight=False, emoji=False)

    if export_batch_validation_json_path:
        output = export_batch_validation_json(batch_payload, export_batch_validation_json_path)
        console.print(f"[green]✓[/green] 已导出批量验证 JSON: {output}")
    if export_batch_validation_txt_path:
        output = export_batch_validation_txt(batch_payload, export_batch_validation_txt_path)
        console.print(f"[green]✓[/green] 已导出批量验证文本: {output}")
    return batch_payload


def display_backtest_result(result, backtest_mode: str = "framework_strict", layer_mode: str = "decision_strategy_execution"):
    """展示回测结果"""
    from src.data.models import BacktestResult

    if not isinstance(result, BacktestResult):
        console.print("[red]回测结果异常[/red]")
        return

    # ===== 核心指标面板 =====
    # 收益率颜色
    return_color = "green" if result.total_return_pct > 0 else "red"
    benchmark_color = "green" if result.benchmark_return_pct > 0 else "red"
    beat_benchmark = result.total_return_pct > result.benchmark_return_pct
    beat_icon = "✓" if beat_benchmark else "✗"
    beat_color = "green" if beat_benchmark else "red"

    content = (
        f"[bold]股票:[/bold] {result.stock_code}\n"
        f"[bold]区间:[/bold] {result.start_date} ~ {result.end_date}\n"
        f"[bold]回测模式:[/bold] {backtest_mode}\n"
        f"[bold]分层模式:[/bold] {layer_mode}\n"
        f"[bold]初始资金:[/bold] ¥{result.initial_capital:,.0f}\n"
        f"[bold]最终资产:[/bold] ¥{result.final_value:,.2f}\n"
        f"\n[bold {return_color}]总资金收益率: {result.total_return_pct:+.2f}%[/]\n"
        f"[bold]投入资金收益率: {result.invested_return_pct:+.2f}%[/bold]  [dim](盈利/实际投入成本，反映选股能力)[/dim]\n"
        f"[bold]年化收益率:[/bold] {result.annualized_return_pct:+.2f}%\n"
        f"[bold]最大回撤:[/bold] [red]-{result.max_drawdown_pct:.2f}%[/red]\n"
        f"[bold]夏普比率:[/bold] {result.sharpe_ratio:.2f}\n"
        f"\n[bold]基准收益(买入持有):[/bold] [{benchmark_color}]{result.benchmark_return_pct:+.2f}%[/{benchmark_color}]"
        f"  [{beat_color}]{beat_icon} {'跑赢' if beat_benchmark else '跑输'}基准[/{beat_color}]"
    )

    border = "green" if result.total_return_pct > 0 else "red"
    console.print(Panel.fit(content, title="[bold]回测结果[/bold]", border_style=border))

    # ===== 交易统计 =====
    # 计算投入成本和盈利
    total_buy_amount = sum(t.amount for t in result.trades if t.action == "BUY")
    total_sell_amount = sum(t.amount for t in result.trades if t.action == "SELL")
    net_profit = total_sell_amount - total_buy_amount
    profit_color = "green" if net_profit >= 0 else "red"

    stats_table = Table(title="交易统计")
    stats_table.add_column("指标", style="cyan")
    stats_table.add_column("值", justify="right")

    stats_table.add_row("总交易次数", str(result.total_trades))
    stats_table.add_row("回测模式", backtest_mode)
    stats_table.add_row("分层模式", layer_mode)
    stats_table.add_row("买入次数", str(result.buy_count))
    stats_table.add_row("卖出次数", str(result.sell_count))
    stats_table.add_row("总投入成本", f"¥{total_buy_amount:,.0f}")
    stats_table.add_row("总卖出回款", f"¥{total_sell_amount:,.0f}")
    stats_table.add_row("买卖盈利", f"[{profit_color}]¥{net_profit:,.0f}[/{profit_color}]")
    stats_table.add_row("胜率", f"{result.win_rate:.1f}%")
    stats_table.add_row("盈亏比", f"{result.profit_loss_ratio:.2f}")

    # v0.7.2: 稳定性指标
    if result.decision_stability > 0 or result.drawdown_stability > 0:
        stats_table.add_row("─── v0.7.2 稳定性 ───", "")
        stats_table.add_row("决策稳定性", f"{result.decision_stability:.0%}")
        stats_table.add_row("回撤稳定性", f"{result.drawdown_stability:.2f}")
        if result.mc_simulations > 0:
            stats_table.add_row("最差收益", f"{result.worst_case_return_pct:+.2f}%")
            stats_table.add_row("结果方差", f"{result.result_variance:.2f}")
            stats_table.add_row("MC模拟次数", str(result.mc_simulations))
        if result.blocked_by_limit_up > 0 or result.blocked_by_limit_down > 0 or result.blocked_by_liquidity > 0:
            stats_table.add_row("─── 执行约束 ───", "")
            if result.blocked_by_limit_up > 0:
                stats_table.add_row("涨停阻止买入", str(result.blocked_by_limit_up))
            if result.blocked_by_limit_down > 0:
                stats_table.add_row("跌停阻止卖出", str(result.blocked_by_limit_down))
            if result.blocked_by_liquidity > 0:
                stats_table.add_row("流动性不足阻止", str(result.blocked_by_liquidity))

    console.print(stats_table)

    # ===== 交易记录 =====
    if result.trades:
        trade_table = Table(title="交易记录")
        trade_table.add_column("日期", style="cyan")
        trade_table.add_column("操作", style="bold")
        trade_table.add_column("仓位动作", style="dim")
        trade_table.add_column("价格", justify="right")
        trade_table.add_column("股数", justify="right")
        trade_table.add_column("金额", justify="right")
        trade_table.add_column("仓位%", justify="right")
        trade_table.add_column("原因", style="dim", max_width=28)

        for t in result.trades:
            action_color = "green" if t.action == "BUY" else "red"
            pos_action_display = t.position_action if t.position_action else ""
            # 仓位动作中文映射
            pos_action_map = {
                "OPEN": "建仓", "ADD": "加仓", "REDUCE": "减仓",
                "CLOSE_ALL": "清仓", "HOLD_POSITION": "持仓", "STAY_OUT": "观望"
            }
            pos_action_cn = pos_action_map.get(pos_action_display, pos_action_display)
            ratio_str = f"{t.position_ratio_after:.0%}" if t.position_ratio_after > 0 else ""

            trade_table.add_row(
                t.date,
                f"[{action_color}]{t.action}[/{action_color}]",
                pos_action_cn,
                f"{t.price:.2f}",
                str(t.shares),
                f"¥{t.amount:,.0f}",
                ratio_str,
                t.reason[:28] if t.reason else "",
            )

        console.print(trade_table)

    # ===== 收益曲线摘要 =====
    if result.daily_snapshots and len(result.daily_snapshots) > 1:
        console.print("\n[bold]收益曲线摘要：[/bold]")

        # 每隔N天取一个点展示
        snap_count = len(result.daily_snapshots)
        step = max(1, snap_count // 10)
        summary_table = Table()
        summary_table.add_column("日期", style="cyan")
        summary_table.add_column("收盘价", justify="right")
        summary_table.add_column("总资产", justify="right")
        summary_table.add_column("收益率", justify="right")
        summary_table.add_column("持仓", justify="right")

        for i in range(0, snap_count, step):
            snap = result.daily_snapshots[i]
            ret_color = "green" if snap.return_pct >= 0 else "red"
            summary_table.add_row(
                snap.date,
                f"{snap.price:.2f}",
                f"¥{snap.total_value:,.0f}",
                f"[{ret_color}]{snap.return_pct:+.2f}%[/{ret_color}]",
                f"{snap.position}股" if snap.position > 0 else "-",
            )

        # 最后一天
        if snap_count > 1 and (snap_count - 1) % step != 0:
            snap = result.daily_snapshots[-1]
            ret_color = "green" if snap.return_pct >= 0 else "red"
            summary_table.add_row(
                snap.date,
                f"{snap.price:.2f}",
                f"¥{snap.total_value:,.0f}",
                f"[{ret_color}]{snap.return_pct:+.2f}%[/{ret_color}]",
                f"{snap.position}股" if snap.position > 0 else "-",
            )

        console.print(summary_table)

    # ===== 交易成本说明 =====
    console.print("\n[bold dim]交易成本模型（v0.7.2）：[/bold dim]")
    console.print("  佣金 0.025%(最低5元) + 印花税 0.05%(卖出) + 过户费 0.001%")
    console.print("  滑点: 与波动率挂钩（高波动=大滑点）| 冲击成本: 与量比相关")
    console.print("  涨停不买/跌停不卖 | 流动性不足(量比<0.3)禁止交易")
    console.print("  执行方式: 前日信号+次日开盘价（消除前视偏差）| T+1硬限制")
    console.print("  策略层: 交易生命周期+决策惯性+信号确认+冷却期+反转成本")

    # ===== 风险提示 =====
    console.print("\n[bold yellow]⚠ 风险提示[/bold yellow]")
    console.print("  回测结果不代表未来收益。历史数据回测存在过拟合风险。")
    if result.total_trades < 5:
        console.print("  [yellow]交易次数较少，统计指标可能不具参考性。[/yellow]")
    if result.total_trades == 0 and result.daily_snapshots:
        min_price = min(s.price for s in result.daily_snapshots if s.price and s.price > 0)
        min_lot_cost = min_price * 100  # A股最小交易单位：1手=100股
        if result.initial_capital < min_lot_cost:
            console.print(
                f"  [yellow]零交易诊断：初始资金不足以买入1手（最低约¥{min_lot_cost:,.0f}），"
                "策略信号即使触发也无法成交。[/yellow]"
            )
        else:
            # ISS-034：用 reject 计数器精确定位拒单原因
            rej_funds = result.rejected_insufficient_funds
            rej_below = result.rejected_below_target
            rej_zero = result.rejected_zero_shares
            total_rej = rej_funds + rej_below + rej_zero
            if total_rej > 0:
                # 高价股典型场景：try 买入但目标增量 < 1 手成本
                console.print(
                    f"  [yellow]零交易诊断：BUY 信号触发后被拒单 {total_rej} 次"
                    f"（资金不足{rej_funds} / 已达目标{rej_below} / 手数为0 {rej_zero}）。[/yellow]"
                )
                if rej_funds > 0:
                    suggested_capital = int(min_lot_cost / 0.20 / 10000) * 10000  # 按 20% 试探仓反推建议资金
                    console.print(
                        f"  [yellow]提示：本股最小手数 ¥{min_lot_cost:,.0f}，按 20% 试探仓需 ≥¥{suggested_capital:,.0f} 才能建仓。"
                        f"建议 --capital ¥{suggested_capital:,.0f} 或更高。[/yellow]"
                    )
            else:
                console.print(
                    "  [yellow]零交易诊断：资金可买入1手且无拒单记录，可能由策略信号、"
                    "执行约束或样本区间共同导致。建议拉长区间或更换标的复核。[/yellow]"
                )
    if result.max_drawdown_pct > 30:
        console.print(f"  [red]最大回撤 {result.max_drawdown_pct:.1f}% 较大，策略风险较高。[/red]")


def _try_attach_trade_plan(pm, stock_code: str, stock_name: str, entry_price: float, ratio: float):
    """v0.8.5 阶段 1.2：建仓后生成 TradePlan 草稿 + Y/n 交互。

    T04-C：草稿编排下沉 `prepare_trade_plan_draft`；本函数只负责 rich 展示与确认落盘。
    设计保持：
    - 优先拉实时 StockData；失败则跳过（兜底值不作真实交易依据）
    - 用户 n 跳过 → 不附加 plan
    """
    from src.core.trade_plan.draft_prep import (
        prepare_trade_plan_draft, TP_DATA_UNAVAILABLE, TP_GENERATE_FAILED, TP_READY,
    )

    console.print(f"\n[bold cyan]🤖 正在为 {stock_code} {stock_name} 生成交易计划草稿...[/bold cyan]")
    oc = prepare_trade_plan_draft(stock_code, stock_name, entry_price, ratio)

    if oc.status == TP_DATA_UNAVAILABLE:
        console.print(f"\n[bold red]⚠ 无法获取技术面数据[/bold red]")
        if oc.data_error:
            console.print(f"   错误: [red]{oc.data_error}[/red]")
        console.print(f"\n[bold yellow]TradePlan 自动生成已跳过[/bold yellow]")
        console.print(f"   原因：没有 ATR / MA / 趋势数据时生成的 plan 全是硬编码兜底值（8% 止损 / 10%-20% 止盈），")
        console.print(f"   [bold]不能作为真实交易决策依据[/bold]，建议：")
        console.print(f"   [cyan]1.[/cyan] 检查网络/代理（系统代理 127.0.0.1:7890 会干扰金融 API，可临时关闭）")
        console.print(f"   [cyan]2.[/cyan] 等数据源恢复后跑 [bold]pos plan {stock_code}[/bold] 查看是否需要重建 plan")
        console.print(f"   [cyan]3.[/cyan] 或手动编辑 portfolio.yaml 的 trade_plan 字段（参考 portfolio.yaml.template）")
        console.print(f"\n[dim]持仓本身已添加成功，仅 trade_plan 子系统未启用此股 PlanGuard 守卫[/dim]")
        return

    console.print(f"   [green]✓[/green] 读取技术面（ATR={oc.atr_str}, MA20={oc.ma20_str}, MA60={oc.ma60_str}）")
    # 文案顺序与旧实现一致：先提示「评分中」，再展示结果或失败（编排已在服务内完成）
    console.print(f"   [cyan]🧮 笨总评分中（定气宗/剑宗模式）...[/cyan]")
    if oc.score_failed:
        console.print(f"   [yellow]⚠ 笨总评分未获取，本计划不设气宗/剑宗纪律（mode=None）[/yellow]")
    elif oc.score_normalized is not None:
        ip = oc.industry_prosperity if oc.industry_prosperity is not None else 0
        conf = oc.overall_confidence if oc.overall_confidence is not None else 0
        console.print(
            f"   [green]✓[/green] 笨总评分 {oc.score_normalized:.0f}/100 级别 {oc.benzong_grade}"
            f"（行业景气={ip:.0f}, conf={conf:.2f}）")
        src_line = _industry_sources_rich_line(oc.industry_sources)
        if src_line:
            console.print(src_line)

    if oc.status == TP_GENERATE_FAILED:
        console.print(f"   [red]✗ 生成失败: {oc.generate_error}[/red]")
        console.print(f"   [dim]可后续手动编辑 portfolio.yaml 的 trade_plan 字段[/dim]")
        return

    plan = oc.plan
    meta = oc.meta or {}
    benzong_grade = oc.benzong_grade

    outlook_color = {"bullish": "green", "neutral": "yellow", "bearish": "red"}.get(plan.fundamental_outlook, "white")
    console.print(f"\n[bold]📋 计划草稿[/bold]")
    console.print(f"  why_buy: {plan.why_buy}")
    console.print(f"  when_buy: {plan.when_buy}")
    console.print(f"  how_much: {plan.how_much:.0%} 仓位")
    console.print(f"  止盈分档: {' / '.join(f'¥{t:.2f}' for t in plan.when_sell_targets)}")
    console.print(f"  失效条件:")
    for c in plan.when_sell_invalidate:
        console.print(f"    - {c}")
    console.print(f"  [red]locked_initial_stop: ¥{plan.locked_initial_stop:.2f}[/red]")
    console.print(f"  max_hold_days: {plan.max_hold_days} 天")
    console.print(f"  fundamental_outlook: [{outlook_color}]{plan.fundamental_outlook}[/{outlook_color}]")
    mode_label = {"qizong": "气宗(长期格局,持有期长,压制技术卖出)", "jianzong": "剑宗(一波流,破线即走)"}.get(plan.mode, "未设定(仅压 weak_sell)")
    mode_color = {"qizong": "green", "jianzong": "yellow"}.get(plan.mode, "dim")
    console.print(f"  笨总模式 mode: [{mode_color}]{mode_label}[/{mode_color}]" + (f"  [dim](笨总 {benzong_grade} 级)[/dim]" if benzong_grade else ""))
    console.print(f"  [dim]thesis_sources: {len(plan.thesis_sources)} 条锚点[/dim]")

    if meta.get("fallback_reasons"):
        console.print(f"  [dim]⚠ 降级提示: {' / '.join(meta['fallback_reasons'])}[/dim]")

    try:
        answer = input("\n是否采用此计划草稿？[Y/n]（n=跳过，可后续编辑 portfolio.yaml 补） ").strip().lower()
    except (EOFError, KeyboardInterrupt):
        answer = "n"

    if answer in ("", "y", "yes"):
        if pm.attach_plan(stock_code, plan):
            console.print(f"[green]✓ 交易计划已保存到 portfolio.yaml[/green]")
            console.print(f"  [dim]后续跑 `scan` 时 PlanGuard 会按此计划压制 weak_sell（计划未失效时不卖）[/dim]")
        else:
            console.print(f"[red]✗ 附加失败（持仓不存在，或保存失败——文件可能被其他会话修改，详见上方告警）[/red]")
    else:
        console.print(f"[dim]已跳过 TradePlan 生成。可后续编辑 portfolio.yaml 的 trade_plan 字段补[/dim]")


# ── 人话摘要（v0.8.7.1）：把决策/买卖点/阶段翻译成非专业用户能懂的话 ──

_STAGE_PLAIN = {
    "S2↑": "上升趋势中（走势健康）",
    "S2-": "上升途中回调（趋势未坏）",
    "S1+": "底部盘整（方向未明）",
    "S1": "底部盘整（跌深企稳，方向未明）",
    "S3": "趋势转弱（均线已转空：顶部回落或下跌中反弹，多看少动）",
    "S4↓": "下跌趋势中（别急着抄底）",
}

_BZ_DIM_CN = {
    "industry_prosperity": "行业景气", "business_purity": "主业纯度",
    "valuation_position": "估值位置", "industry_leader": "龙头地位",
    "market_recognition": "市场认可", "risk_deduction": "风险控制",
}
# ADR-07：中文名已集中到 src/core/benzong/registry.py（DIM_CN），此处保持原名兼容；
# 新代码请引用 registry（上面字面量与 DIM_CN 一致性由 test_bz_registry 锁定）
from src.core.benzong.registry import DIM_ORDER as _BZ_DIM_ORDER  # noqa: E402,F401


def _cached_benzong_brief(stock_code: str):
    """读当日笨总缓存（与 _print_benzong_summary 同源），返回 (归一化分, 有效级别, 原始级别) 或 None。"""
    from datetime import datetime
    from src.core.benzong import cache

    today = datetime.now().strftime("%Y-%m-%d")
    dims = ["industry_prosperity", "business_purity", "valuation_position",
            "industry_leader", "market_recognition", "risk_deduction"]
    cached = {}
    for d in dims:
        r = cache.get(stock_code, today, d)
        if r is not None:
            cached[d] = r
    if not cached:
        return None
    if len(cached) < 6:
        return ("partial", str(len(cached)) + "/6")
    try:
        from src.core.benzong import score_one
        mt = cached["industry_prosperity"].get("market_turnover") or 1.0
        bs = score_one(
            industry_prosperity=cached["industry_prosperity"]["score"],
            business_purity=cached["business_purity"]["score"],
            valuation_position=cached["valuation_position"]["score"],
            industry_leader=cached["industry_leader"]["score"],
            market_recognition=cached["market_recognition"]["score"],
            risk_deduction=cached["risk_deduction"]["score"],
            market_turnover_trillion=mt,
            stock_code=stock_code,
        )
        return ("full", bs.normalized_score(), bs.effective_grade(), bs.grade())
    except Exception:
        return None


def _plain_stage(sd) -> str:
    """Weinstein 阶段标记 → 白话。"""
    raw = _weinstein_stage(sd)
    key = re.sub(r"\[/?[a-z]+\]", "", raw).strip()
    return _STAGE_PLAIN.get(key, "数据不足，无法判断阶段")


def _watch_pool_touch(result, strategy_decision, sd, pos=None):
    """WATCH 语义且无持仓时把股票放入观察池（v0.8.12，兑现摘要「放进观察池」的承诺）。

    条件与人话摘要的观望分支一致：无持仓、决策非 BUY/SELL、无 entry/exit 触发。
    在池则不重复入库（返回 in_pool 供摘要改口「已在观察池」）。
    入池价取当前分析价；任何异常只 debug，绝不影响分析主流程。
    """
    try:
        from src.cli import session_state
        # L1：有仓判定数量感知——重建仓（旧比例0、数量>0）是持仓，不入观察池
        if pos is not None and ((getattr(pos, "current_ratio", 0) or 0) > 0
                                or getattr(pos, "quantity_held", 0) > 0):
            return None   # 持仓股走「继续持有」分支，不入观察池
        if result is None or sd is None or not sd.price:
            return None
        ee = (strategy_decision.entry_exit or {}) if strategy_decision else {}
        if ee.get("exit_triggered") or ee.get("entry_triggered"):
            return None
        decision = result.decision.value
        if decision in ("BUY", "SELL"):
            return None
        code = normalize_stock_code(sd.stock_code.split(".")[0]) if sd.stock_code else ""
        if not code:
            return None
        entry = session_state.watch_entry_of(code)
        if entry is not None:
            return {"status": "in_pool", "entry": entry}
        item = {"code": code, "name": str(sd.stock_name or "")[:10], "price": sd.price,
                "reason": "分析决策观望"}
        if not session_state.append_watch_event("add", [item], "自动：分析决策观望"):
            return None
        return {"status": "added", "item": item}
    except Exception as e:
        logger.debug(f"观察池入池失败(不影响分析): {e}")
        return None


def _print_plain_summary(result, strategy_decision, sd, pos=None, watch_info=None,
                         execution_eval=None, account_context=None, packet=None) -> None:
    """l 输出顶部的白话结论面板：该做什么/为什么/什么阶段/笨总怎么看。

    纯展示层翻译，不改任何决策逻辑；渲染失败静默降级（调用方包 try）。
    F2（plan/fusion ADR-F02）：有末端 StrategyDecision 时，第一节以
    **position_action（PlanGuard/force_exit 已应用）+ execution_eval** 为唯一
    判定来源（action_view.terminal_verdict）——原始信号与买卖点只作原因注解。
    病根（PROBES A/B 实证）：旧版读原始 DecisionResult/entry_exit，PlanGuard
    压制后的 HOLD 被播报成"卖出信号"、后置强制退出被播报成"什么都不用做"。
    strategy_decision=None（旧调用方/降级）才回退原始信号口径（含观察池文案）。
    N0（R13 X1）：提供 account_context 时账户事实以 ctx 为判据——账本有仓无
    投影/待对账/合格估值来源都如实显示（不再以 pos 存在或 weight_unknown 单判）。
    """
    ee = (strategy_decision.entry_exit or {}) if strategy_decision else {}
    # L1（V3）/N0：有仓判定数量感知——ctx 优先（无投影有仓也是"有仓"）
    if account_context is not None:
        has_pos = account_context.position_state in ("HELD", "UNKNOWN")
    else:
        has_pos = pos is not None and ((getattr(pos, "current_ratio", 0) or 0) > 0
                                       or getattr(pos, "quantity_held", 0) > 0)

    def _account_fact_note() -> str:
        """N0：退出/减仓方向保留的账户事实注解（ctx 为判据，兼容旧 pos 判据）。"""
        if account_context is not None:
            st = account_context.position_state
            if st == "HELD" and pos is None:
                return (f"账本有仓 {account_context.quantity or '?'} 股，但持仓投影缺失——待对账；"
                        "退出方向保留。")
            if st == "UNKNOWN":
                return (f"账户事实待对账：{account_context.weight_reason or '账实不一致'}"
                        "——退出方向保留。")
            if st == "HELD" and account_context.confirmed_weight is None:
                q = account_context.quantity if account_context.quantity else (
                    getattr(pos, "quantity_held", 0) if pos is not None else 0)
                return (f"账户事实：持有 {q or '?'} 股（权重待重估）——退出/减仓方向保留。")
            return ""
        if pos is not None and getattr(pos, "weight_unknown", False):
            return (f"账户事实：持有 {getattr(pos, 'quantity_held', 0) or 0} 股"
                    "（权重待重估）——退出方向保留。")
        return ""

    decision = result.decision.value if result is not None else "?"
    lines: list[tuple] = []  # (color|None, text)

    # 1) 今天该做什么——终态判定优先（F2）
    if strategy_decision is not None or packet is not None:
        from src.cli.action_view import action_headline, terminal_verdict
        v = terminal_verdict(strategy_decision, execution_eval, has_position=has_pos, packet=packet)
        if v["bucket"] in ("EXIT", "REDUCE", "ADD", "OPEN"):
            color = "red" if v["bucket"] in ("EXIT", "REDUCE") else "yellow"
            lines.append((color, action_headline(v)))
            if v["bucket"] == "EXIT" and v["blocked"]:
                lines.append((None, "持仓记录不变，退出待办保留，下个交易时段再检查可成交性。"))
            _note = _account_fact_note()
            if _note:
                lines.append((None, _note))
        elif v["bucket"] == "HOLD":
            mode_note = ""
            tp = getattr(pos, "trade_plan", None)
            if tp is not None and getattr(tp, "mode", None) == "qizong":
                mode_note = "（气宗模式：持有期内的日常波动不用管，有止损和见顶信号兜底）"
            hold_text = action_headline(v)
            lines.append(("cyan", f"{hold_text}{mode_note}"))
            if ee.get("exit_triggered") and has_pos:
                # PROBES A：原始卖点被压制/未采纳——只作诊断注解，不播报为卖出信号
                lines.append(("dim", f"注：买卖点出现过卖出形态（{ee.get('exit_reason') or '技术信号'}），"
                                     "终局未采纳——细节看下方报告。"))
        else:  # WAIT / REVIEW
            if v["bucket"] == "REVIEW":
                # F2 审查 P1 修复：真实 l 路径走这里（STAY_OUT+WATCH）——观察池文案
                # 必须在终态分支消费（v0.8.12 承诺），与降级分支同款
                if watch_info and watch_info.get("status") == "added":
                    it = watch_info.get("item") or {}
                    lines.append(("dim", f"已放进观察池（入池价 {it.get('price')}，watch 可查看）。等信号出现再动手。"))
                elif watch_info and watch_info.get("status") == "in_pool":
                    entry = watch_info.get("entry") or {}
                    e_ts = (entry.get("timestamp") or "")[:10]
                    e_item = entry.get("item") or {}
                    e_price = e_item.get("price")
                    if e_price and sd is not None and sd.price:
                        chg_txt = f"，现 {(sd.price - e_price) / e_price * 100:+.1f}%"
                        price_txt = f"当时 {e_price}"
                    else:
                        chg_txt = ""
                        price_txt = "当时未取到价"
                    lines.append(("dim", f"已在观察池（{e_ts} 加入，{price_txt}{chg_txt}，watch 查看）。等信号出现再动手。"))
                else:
                    lines.append(("dim", "今天不是买点：适合观望，等信号出现再动手。"))
            elif ee.get("entry_triggered") and strategy_decision.decision.value == "SELL":
                lines.append(("yellow", "虽然形态够到了买点，但综合判断当前是卖出环境——别接，观望。"))
            elif ee.get("entry_triggered"):
                lines.append(("yellow", "形态上够到了买点，但综合评分还没到买入线——再等等，不着急。"))
                if ee.get("entry_reason"):
                    lines.append((None, f"原因：{ee['entry_reason']}"))
            elif strategy_decision.decision.value == "BUY":
                lines.append(("yellow", "综合倾向买入但买点条件未齐：再等等，别追高。"))
            elif strategy_decision.decision.value == "SELL" and not has_pos:
                lines.append(("yellow", "综合判断偏空：今天不碰，继续观察。"))
            else:
                lines.append(("dim", "今天不是买点：适合观望，等信号出现再动手。"))
    else:
        # 降级：无末端结果，维持旧原始信号口径（观察池文案不变）
        if ee.get("exit_triggered") and has_pos:
            action_cn = _exit_action_cn(ee.get("exit_action", ""), ee.get("exit_ratio", 0), ee.get("exit_type", ""))
            lines.append(("red", f"降级技能线索：{action_cn}；终态结果缺失，成交资格待确认。"))
            if ee.get("exit_reason"):
                lines.append((None, f"原因：{ee['exit_reason']}"))
        elif ee.get("entry_triggered"):
            pct = int(ee.get("entry_ratio", 0) * 100)
            if decision == "BUY":
                lines.append(("yellow", "降级技能线索：买入形态；终态结果缺失，成交资格待确认，不给精确建仓指令。"))
            elif decision == "SELL":
                lines.append(("red", "虽然形态够到了买点，但综合判断当前是卖出环境——别接，观望。"))
            else:
                lines.append(("yellow", "形态上够到了买点，但综合评分还没到买入线——再等等，不着急。"))
            if ee.get("entry_reason"):
                lines.append((None, f"原因：{ee['entry_reason']}"))
        elif has_pos and decision == "SELL":
            lines.append(("yellow", "综合判断偏卖出，但买卖点没触发硬信号——持仓纪律优先，细节看下方报告。"))
        elif has_pos:
            mode_note = ""
            tp = getattr(pos, "trade_plan", None)
            if tp is not None and getattr(tp, "mode", None) == "qizong":
                mode_note = "（气宗模式：持有期内的日常波动不用管，有止损和见顶信号兜底）"
            lines.append(("cyan", f"没有买卖信号：继续持有，今天什么都不用做。{mode_note}"))
        elif decision == "BUY":
            lines.append(("yellow", "综合倾向买入但买点条件未齐：再等等，别追高。"))
        elif decision == "SELL":
            lines.append(("yellow", "综合判断偏空：今天不碰，继续观察。"))
        else:
            # 观察池（v0.8.12）：watch_info 由 _watch_pool_touch 在分析后生成，措辞与事实一致
            if watch_info and watch_info.get("status") == "added":
                it = watch_info.get("item") or {}
                lines.append(("dim", f"已放进观察池（入池价 {it.get('price')}，watch 可查看）。等信号出现再动手。"))
            elif watch_info and watch_info.get("status") == "in_pool":
                entry = watch_info.get("entry") or {}
                e_ts = (entry.get("timestamp") or "")[:10]
                e_item = entry.get("item") or {}
                e_price = e_item.get("price")
                if e_price and sd is not None and sd.price:
                    chg_txt = f"，现 {(sd.price - e_price) / e_price * 100:+.1f}%"
                    price_txt = f"当时 {e_price}"
                else:
                    chg_txt = ""
                    price_txt = "当时未取到价"
                lines.append(("dim", f"已在观察池（{e_ts} 加入，{price_txt}{chg_txt}，watch 查看）。等信号出现再动手。"))
            else:
                lines.append(("dim", "今天不是买点：适合观望，等信号出现再动手。"))

    # 2) 股票现在处于什么阶段
    lines.append((None, f"当前阶段：{_plain_stage(sd)}"))

    # 3) 持仓盈亏（N0：合格估值显示派生权重及来源；无投影有仓给待对账诊断）
    if has_pos and pos is not None and pos.entry_price and sd is not None and sd.price:
        pnl = (sd.price - pos.entry_price) / pos.entry_price * 100
        # M0：权重待重估如实显示数量事实（不打印过期比例 0%）
        if (account_context is not None and account_context.confirmed_weight is not None
                and "合格估值" in (account_context.weight_reason or "")):
            lines.append((None, f"你的持仓：成本 {pos.entry_price}，浮盈 {pnl:+.1f}%，"
                                f"仓位 {account_context.confirmed_weight:.0%}"
                                "（合格估值：数量×价格/NAV）"))
        elif account_context is not None and account_context.confirmed_weight is None:
            quantity = str(account_context.quantity) if account_context.quantity is not None else "未确认"
            lines.append((None, f"你的持仓：成本 {pos.entry_price}，浮盈 {pnl:+.1f}%，"
                                f"数量 {quantity}（权重待核，{account_context.weight_reason}）"))
        elif getattr(pos, "weight_unknown", False):
            lines.append((None, f"你的持仓：成本 {pos.entry_price}，浮盈 {pnl:+.1f}%，"
                                f"持有 {getattr(pos, 'quantity_held', 0) or 0} 股（权重待重估）"))
        else:
            lines.append((None, f"你的持仓：成本 {pos.entry_price}，浮盈 {pnl:+.1f}%，仓位 {pos.current_ratio:.0%}"))
    elif account_context is not None and account_context.position_state == "HELD" and pos is None:
        lines.append((None, f"账本有仓 {account_context.quantity or '?'} 股，"
                            "但持仓投影缺失——待对账（退出方向保留）。"))

    # 4) 笨总怎么看（当日缓存，不跑 AI）
    brief = _cached_benzong_brief(sd.stock_code.split(".")[0] if sd else "") if sd else None
    if brief and brief[0] == "partial":
        lines.append(("dim", "笨总评分：今日已完成 " + brief[1] + " 维（跑 bz <代码> 补全后这里显示总分）"))
    elif brief:
        _, score, eff, orig = brief
        dg = f"（原始{orig}级，被景气度闸门压级）" if eff != orig else ""
        hint = {"A": "A=好公司，可考虑长拿", "B": "B=尚可，适合短线快做",
                "C": "C=一般，谨慎", "D": "D=差，回避", "F": "F=放弃"}.get(eff, "")
        lines.append((None, f"笨总评分：{score:.0f}/100，{eff} 级{dg}。{hint}"))
    else:
        lines.append(("dim", "笨总评分：今日未评（跑 bz <代码> 可评，约30-60秒）"))

    if packet is None:
        if strategy_decision is not None or packet is not None:
            source = packet if packet is not None else strategy_decision
            decisive = getattr(source, "decision_basis", None)
            if decisive:
                lines.append((None, "采用依据：" + "；".join(decisive)))
            elif decisive is None:
                lines.append(("dim", "采用依据：当时未记录结构化依据；策略过程见详细报告。"))
            for environment in getattr(source, "strategy_environment", None) or []:
                lines.append((None, "策略环境：" + environment))
            evaluation = getattr(source, "condition_evaluation", None)
            if evaluation and evaluation["value"] == "UNKNOWN":
                lines.append(("yellow", "失效条件待复核：" + "；".join(evaluation["gaps"])))
            if packet is None:
                lines.append(("dim", "旧调用未提供统一决策包；按末端意图展示。"))
        risk_reminders = (packet.risk_reminders if packet is not None else getattr(result, "warnings", [])) or []
        gaps = (packet.data_gaps if packet is not None else getattr(result, "data_gaps", [])) or []
        for reminder in risk_reminders:
            lines.append(("yellow", "风险提醒：" + reminder))
        for gap in gaps:
            lines.append(("yellow", "待核事项：" + gap))
    if packet is not None:
        from src.cli.action_view import packet_lines
        lines.extend((None, item) for item in packet_lines(packet, include_headline=False))
        lines.append(("dim", f"技术聚合（诊断）: {result.decision.value}"))
    if strategy_decision is not None and v["bucket"] in ("OPEN", "ADD"):
        mas = [getattr(sd, name, None) for name in ("ma5", "ma20", "ma60")]
        if all(x is not None for x in mas) and 0 < mas[0] < mas[1] < mas[2]:
            lines.append(("yellow", "建议性质：逆势技术候选，均线趋势未提供同向支持；不代表公司研究已核验。"))

    # ISS-117 S2a：信号口径一行（动作强度/覆盖率）——如实措辞，不称胜率/真实性
    try:
        _A = getattr(result, "action_strength", None)
        if _A:
            _d = result.decision.value
            _cov = getattr(result, "coverage_ratio", None)
            _cov_txt = f"{_cov:.0%}" if isinstance(_cov, (int, float)) else "—"
            lines.append(("dim", f"信号口径：本次方向的动作强度 {_A.get(_d, 0):.2f}"
                                 f"（0~1，越高越强）；给出意见的信号覆盖率 {_cov_txt}"
                                 "——覆盖率低说明多数信号没给意见，别当成全票通过。"))
    except Exception:
        pass  # 纯展示行，任何异常不影响摘要
    from rich.text import Text
    body = Text()
    for color, text in lines:
        body.append(text + "\n", style=color or "")
    body.append("小词典：突破=价格创阶段新高｜放量=成交比平时旺50%以上｜多头排列=短中期均线依次向上（上升趋势）", style="dim")
    console.print(Panel(body, title="📖 人话摘要", border_style="cyan"))


def _ba_conf_usable(conf) -> bool:
    """展示层置信度可用性：缺失/0/非数值/NaN/越界都按未评出处理（与 batch_scorer 降级口径一致）。"""
    if isinstance(conf, bool) or not isinstance(conf, (int, float)):
        return False
    return conf == conf and 0 < conf <= 1


def _ba_dim_cell(row: dict, key: str) -> str:
    """v0.8.8.6（ISS-082）：ba 表格单维格子——降级/未评出显示"未评出"。

    T05-H：直接消费 batch_scorer 已判定的 degraded_dims（覆盖 confidence 为
    None/NaN/负值等非法值），不再只过滤 ==0；其余非法置信度同样按未评出展示。
    """
    if key in (row.get("degraded_dims") or []):
        return "未评出"
    conf = (row.get("dim_confidences") or {}).get(key, 0)
    if not _ba_conf_usable(conf):
        return "未评出"
    return f"{(row.get('dim_scores') or {}).get(key, 0):.0f}"


def benzong_batch_analyze(items: list[dict], force_refresh: bool = False, src_label: str = "?",
                          budget: float | None = None) -> None:
    """ba 命令：对最近一次扫描找到的股票批量笨总评分（缓存优先，排序输出白话点评）。

    T05-H（运行隔离/可靠逐项记录）：
    - 每次启动新建独立 run_id，逐项 mark 必须携带该令牌；不按 kind/key 合并继承旧结果
    - ba 只依据 auto_score_batch 的结构化逐项结果记账；progress 文案仅用于展示
    - 部分维度未评出记「降级」而非已完成；结束时不按 kind/key 盲目补记
    - 任务记录只描述运行可见性，不改变笨总原缓存规则，也不授予投资信号权限

    T05-I（执行参数快照）：
    - 登记 run 之前先解析并深拷贝一次生效配置，再从同一份冻结配置派生白名单
      执行参数描述；任务记录创建时即带上它，随后评分/取数用同一份冻结配置
    - 描述只是有限覆盖的元数据（端点/环境/输入数据/prompt 未核定），不证明完整
      有效配置身份，也不授予缓存命中/复用/信号资格；不可安全派生时不写伪身份

    T05-J（可选启动预算）：
    - 传入 budget（有限正数秒）时，在本函数入口——用户费用确认之后、配置冻结/
      账本登记/客户端与取数之前——起**一次**单调钟；同一绝对截止点原样交给
      批次，绝不每层重算。到期只阻止「开始下一只股票」，已开始股票允许跑完，
      准备阶段与单只评分本身可能超出（非硬取消/无费用上限）；确认前缓存预览不计入
    - 只有调度器显式回报的 not_started 才计数/记账；缺失/异常/外来/重复结果仍按
      未记录处理，绝不从 roster 剩余或超时异常倒推“未开始”
    - 默认 None：不启用预算，旧调用/旧 mock 行为与账本形状不变

    Args:
        items: session_state.get_last_scan() 的 items（至少含 code/name）
        force_refresh: True 时忽略缓存重算
        budget: 可选启动预算秒数（有限正数）；None 表示不启用
    """
    import time

    from src.core.benzong.batch_scorer import (
        BUDGET_STOP_REASON, FROZEN_CONFIG_UNAVAILABLE, auto_score_batch,
        budget_descriptor, dedupe_batch_codes, derive_exec_snapshot,
        freeze_batch_config,
    )
    from src.cli import session_state as _ss_ba

    codes = dedupe_batch_codes(
        [it.get("code") for it in items if isinstance(it, dict) and it.get("code")])
    if not codes:
        console.print("[yellow]扫描结果里没有股票代码[/yellow]")
        return

    # T05-J：预算的唯一起点是 ba 入口（用户确认之后）；配置冻结/账本/客户端/取数
    # 都在它之后，准备阶段到期则一只都不开始。坏预算在冻结/登记/取数之前拒绝。
    budget_desc = None
    deadline = None
    budget_seconds = None
    if budget is not None:
        budget_desc = budget_descriptor(budget)
        if budget_desc is None:
            console.print("  [red][!] 预算参数无效（需有限正数秒）；本次未开始评分、"
                          "未登记任务、未读取缓存/网络[/red]")
            return
        budget_seconds = budget_desc["budget_seconds"]
        deadline = time.monotonic() + budget_seconds
        console.print(
            f"  启动预算：{budget_seconds:g} 秒（确认后开始计时，确认前缓存预览不计入；"
            "到期不再开始新股票，已开始的股票会跑完，配置/取数等准备阶段可能超出预算——"
            "非强制中断、非费用上限）")

    # T05-I：模型/取数之前一次性冻结配置；描述与执行配置同源（不可派生→未冻结）。
    # fix2：冻结失败返回显式不可用状态，原样传给批量，避免二次 load/构造 client。
    # T05-J fix2：提示输出/极小合法预算（如 1e-300）可能在首次准备前就已耗尽同一
    # deadline——先核再冻结；过期则用 T05-I 显式不可用态/无快照，不再 load 配置或
    # 构造 client，也不重起计时，仍登记合法预算 run 由调度器回报全部未开始。
    if deadline is not None and time.monotonic() >= deadline:
        frozen_config = FROZEN_CONFIG_UNAVAILABLE
        exec_snapshot = None
    else:
        frozen_config = freeze_batch_config()
        exec_snapshot = derive_exec_snapshot(frozen_config, force_refresh)

    # C2/T05-H：每次运行独立令牌；写入失败明确 None，下面给用户可见提示
    # T05-J：只有显式预算才附带预算描述（旧调用方/旧 mock 兼容，旧账本形状不变）
    if budget_desc is not None:
        run_id = _ss_ba.batch_task_start("ba", src_label, codes,
                                         snapshot=exec_snapshot, budget=budget_desc)
    else:
        run_id = _ss_ba.batch_task_start("ba", src_label, codes, snapshot=exec_snapshot)
    if run_id:
        if exec_snapshot is not None:
            console.print(
                f"  任务记录：run {run_id}（ba 执行参数快照已冻结；仅白名单执行参数，"
                "端点/环境/输入数据/提示词未核定；参数与指纹见 tasks）")
        else:
            console.print(
                f"  任务记录：run {run_id}（ba 执行参数快照未冻结；"
                "本次独立 run，不继承旧成功）")
    else:
        console.print("  [yellow]⚠ 任务记录保存失败：本次进度不会被记录（不影响评分）[/yellow]")

    roster = {str(c) for c in codes}
    counts = {"complete": 0, "degraded": 0, "failed": 0, "not_started": 0}
    record_state = {"write_failed": False, "unreliable": False}
    counted = set()

    def _mark_unreliable():
        record_state["unreliable"] = True

    def _on_result(record):
        """结构化逐项结果记账——仅本 roster 且契约合法的事件才计数。

        未收到合法结果 ≠ 未运行：未知/非法/外来/重复事件一律标“记录不可靠”，
        既不算完成也不算失败，最终落入“未记录结果/待确认”。
        """
        if not isinstance(record, dict):
            _mark_unreliable()
            return
        code = record.get("code")
        ok = record.get("ok")
        status = record.get("status")
        if not isinstance(code, str) or code not in roster:
            _mark_unreliable()   # 外来/缺代码事件：不计数
            return
        if code in counted:
            _mark_unreliable()   # 重复事件：不重复计数
            return
        # T05-J：调度器显式回报「确认从未开始」——只在预算运行里合法，原因须白名单。
        # 缺失/异常/外来/重复事件走上面的未知分支，绝不倒推成未开始。
        if ok is False and status == "not_started":
            if budget_desc is None or record.get("reason") != BUDGET_STOP_REASON:
                _mark_unreliable()
                return
            counts["not_started"] += 1
            counted.add(code)
            if not _ss_ba.batch_task_not_started(
                    "ba", src_label, code, run_id=run_id,
                    reason=BUDGET_STOP_REASON) and run_id:
                record_state["write_failed"] = True
            return
        if ok is True:
            dims = record.get("degraded_dims")
            if dims is None and status == "complete":
                dims = []   # complete 事件不强制携带空 degraded_dims
            if not isinstance(dims, list) or any(not isinstance(d, str) or not d for d in dims):
                _mark_unreliable()
                return
            if status == "complete" and not dims:
                counts["complete"] += 1
                note, degraded = "", False
            elif status == "degraded" and dims:
                counts["degraded"] += 1
                note = "降级：" + "、".join(_BZ_DIM_CN.get(d, d) for d in dims) + " 未评出"
                degraded = True
            else:
                _mark_unreliable()   # 状态与降级维自相矛盾：不计数
                return
        elif ok is False:
            if status != "failed":
                _mark_unreliable()
                return
            counts["failed"] += 1
            note = str(record.get("error") or "失败")[:120]
            degraded = False
        else:
            _mark_unreliable()       # ok 未知/坏值：不伪造成功/失败
            return
        counted.add(code)
        if not _ss_ba.batch_task_mark("ba", src_label, code, ok,
                                      note, run_id=run_id, degraded=degraded) and run_id:
            record_state["write_failed"] = True

    def _progress(i, total, code, status):
        console.print(f"  [{i}/{total}] {code} {status}")

    console.print(f"\n[bold cyan]🧮 笨总批量评分（{len(codes)} 只）[/bold cyan]\n")
    # T05-J：同一个绝对截止点传给调度器，绝不在此重算（无预算时不传该参数，
    # 保持旧 mock/调用方签名兼容）
    if deadline is not None:
        res = auto_score_batch(codes, top_n=len(codes), force_refresh=force_refresh,
                               config=frozen_config,
                               progress_cb=_progress, result_cb=_on_result,
                               deadline=deadline)
    else:
        res = auto_score_batch(codes, top_n=len(codes), force_refresh=force_refresh,
                               config=frozen_config,
                               progress_cb=_progress, result_cb=_on_result)

    ranked = res.get("ranked", [])
    failures = res.get("failures", [])
    batch_stop_reason = res.get("stop_reason")
    res_not_started = [c for c in (res.get("not_started") or []) if isinstance(c, str)]
    if run_id and record_state["write_failed"]:
        console.print("  [yellow]⚠ 任务记录写入失败：本次进度可能不完整（评分结果不受影响）[/yellow]")
    if record_state["unreliable"]:
        console.print("  [yellow]⚠ 结果记录不可靠：存在未知/非法/外来/重复逐项结果，未计入已完成"
                      "（以屏幕输出与实际结果为准）[/yellow]")
    if res.get("result_cb_errors"):
        console.print("  [yellow]⚠ 任务记录回调异常：本次进度可能不完整（评分结果不受影响）[/yellow]")
    if budget_desc is not None:
        if batch_stop_reason == BUDGET_STOP_REASON:
            console.print("  [yellow]预算到期：不再开始后续股票（已开始的股票已完整跑完；"
                          "准备阶段可能超出预算，非强制中断）[/yellow]")
        elif batch_stop_reason is not None:
            console.print("  [yellow]⚠ 预算终止原因校验未通过（按未记录处理）[/yellow]")
        if (batch_stop_reason == BUDGET_STOP_REASON
                and len(res_not_started) != counts["not_started"]):
            console.print("  [yellow]⚠ 预算未开始计数与调度器回报不一致：账本记录可能不完整"
                          "（评分结果不受影响，以屏幕计数为准）[/yellow]")

    # T05-H：真实计数来自结构化逐项结果；未收到合法结果只表示“未记录结果”，不能当未运行
    # T05-J：not_started 是调度器确认「从未开始」的独立状态，与失败/未记录结果分开计
    n_done = counts["complete"]
    n_deg = counts["degraded"]
    n_fail = counts["failed"]
    n_ns = counts["not_started"]
    pending = max(0, len(codes) - n_done - n_deg - n_fail - n_ns)
    if run_id:
        if budget_desc is None:
            console.print(f"  任务记录：run {run_id}（已完成 {n_done} / 降级 {n_deg} / 失败 {n_fail} / 未记录结果 {pending}）")
        else:
            console.print(f"  任务记录：run {run_id}（已完成 {n_done} / 降级 {n_deg} / 失败 {n_fail} / "
                          f"预算未开始 {n_ns} / 未记录结果 {pending}）")
    else:
        if budget_desc is None:
            console.print(f"  本次结果：已完成 {n_done} / 降级 {n_deg} / 失败 {n_fail} / 未记录结果 {pending}（任务记录不可用）")
        else:
            console.print(f"  本次结果：已完成 {n_done} / 降级 {n_deg} / 失败 {n_fail} / "
                          f"预算未开始 {n_ns} / 未记录结果 {pending}（任务记录不可用）")
    if budget_desc is not None:
        console.print("[dim]预算说明：到期只阻止开始下一只股票；已开始的股票与准备阶段"
                      "（配置/客户端/取数）继续完成，实际耗时可能超出预算（非强制中断、"
                      "无费用上限）；确认前的缓存预览不计入预算。[/dim]")

    if not ranked and not failures:
        # final_gate D：未产出可展示评分时只报告证据范围——不得声称“没有任何股票
        # 开始评分/未产生评分费用”（ns 之外的 unknown 无法证明未开始）。
        if budget_desc is not None and n_ns:
            unknown = max(0, len(codes) - n_ns)
            if unknown == 0:
                console.print(f"[yellow]未产出可展示评分：本批 {n_ns} 只均有确认未开始记录；"
                              "重跑是新的独立 run（费用以实际调用为准）[/yellow]")
            else:
                console.print(f"[yellow]未产出可展示评分：已确认未开始 {n_ns} 只，"
                              f"其他 {unknown} 只结果待确认（不声称全批未开始；"
                              "重跑是新的独立 run）[/yellow]")
        else:
            console.print("[yellow]没有产出评分结果[/yellow]")
        return

    title = f"笨总批量评分排名（已完成 {n_done} 只 / 降级 {n_deg} 只 / 失败 {n_fail} 只"
    if budget_desc is not None:
        title += f" / 预算未开始 {n_ns} 只"
    table = Table(title=title + "）")
    table.add_column("#", width=3, justify="right")
    table.add_column("代码", width=8)
    table.add_column("名称", overflow="fold")
    table.add_column("分数", justify="right", width=5)
    table.add_column("级别", justify="center", width=4)
    table.add_column("行业景气", justify="right", width=6)
    table.add_column("白话点评", overflow="fold")
    for i, row in enumerate(ranked, 1):
        eff = row.get("effective_grade", "?")
        conf = row.get("confidence", 0)
        if row.get("invalidate"):
            note = "[red]风险红线触发（造假/违禁类），一票否决，放弃[/red]"
        else:
            ds = row.get("dim_scores", {})
            dc = row.get("dim_confidences") or {}
            # v0.8.8.6（ISS-082）+ T05-H：直接排除 batch_scorer 判定的降级维
            # （覆盖 None/NaN/负值等非法 confidence），不拿兜底数值冒充真实打分
            degraded_dims = set(row.get("degraded_dims") or [])
            rated = {}
            for k, v in ds.items():
                if k in degraded_dims:
                    continue
                if k in dc and not _ba_conf_usable(dc.get(k)):
                    continue
                try:
                    rated[k] = float(v)
                except (TypeError, ValueError):
                    continue
            if rated:
                best = max(rated, key=lambda k: rated[k])
                worst = min(rated, key=lambda k: rated[k])
                note = f"{_BZ_DIM_CN.get(best, best)}最强({rated[best]:.0f})，{_BZ_DIM_CN.get(worst, worst)}最弱({rated[worst]:.0f})"
            elif ds:
                note = "各维未评出（AI 全降级，仅技术面参考）"
            else:
                note = "-"
            if conf < 0.5:
                note += " [yellow]⚠置信度低，建议复核[/yellow]"
            if row.get("scoring_status") == "degraded":
                _deg = row.get("degraded_dims") or []
                _deg_names = "、".join(_BZ_DIM_CN.get(d, d) for d in _deg)
                note += f" [yellow]⚠{len(_deg)}维未评出（{_deg_names}），非完整评分[/yellow]"
        gc = {"A": "green", "B": "green", "C": "yellow", "D": "red", "F": "red"}.get(eff, "white")
        table.add_row(
            str(i), row["code"], row.get("name") or "-",
            f"{row.get('normalized_score', 0):.0f}",
            f"[{gc}]{eff}[/{gc}]",
            _ba_dim_cell(row, "industry_prosperity"),
            note,
        )
    console.print(table)
    for f in failures:
        console.print(f"  [red]✗ {f['code']}: {f.get('error', '失败')}[/red]")
    console.print("[dim]说明：维度命中当日缓存时不再花 AI 费用（是否命中由笨总原缓存规则决定）；任务记录只记运行进度，不等于缓存资格。bz <代码> --refresh 可强刷单只[/dim]")



def _print_benzong_summary(stock_code: str, stock_name: str = ""):
    """v0.8.6.2: l 命令末尾打印笨总评分摘要（缓存优先，不强制 AI 调用）。

    设计：
    - 优先读当日缓存（同股同日已跑过 bz 则直接显示）
    - 缓存缺失 → 只显示提示"跑 bz <code> 获取完整评分"，不自动跑 6 次 AI
      （避免每次 l 都 30-60s + 6 次 API 调用）
    """
    from datetime import datetime
    from src.core.benzong import cache

    today = datetime.now().strftime("%Y-%m-%d")
    console.print(f"\n[bold cyan]📊 笨总评分摘要[/bold cyan]")

    # 检查缓存是否有当日评分
    dims_to_check = ["industry_prosperity", "business_purity", "valuation_position",
                     "industry_leader", "market_recognition", "risk_deduction"]
    cached = {}
    for dim in dims_to_check:
        r = cache.get(stock_code, today, dim)
        if r is not None:
            cached[dim] = r

    if len(cached) == 6:
        # 全缓存命中 → 算总分显示
        from src.core.benzong import score_one
        # 流动性用缓存里的（或默认 1.0）。审查修复 L-B：market_turnover 不在维度结果 dict 里
        # （维度结果只有 score/confidence/sources/...），.get(key,1.0) 在 key 缺失时返 1.0，
        # 但若将来 key 存在且为 None 会传 None 给 liquidity_coefficient 崩溃。用 `or 1.0` 兜底 None/0。
        mt = cached.get("industry_prosperity", {}).get("market_turnover") or 1.0
        bs = score_one(
            industry_prosperity=cached["industry_prosperity"]["score"],
            business_purity=cached["business_purity"]["score"],
            valuation_position=cached["valuation_position"]["score"],
            industry_leader=cached["industry_leader"]["score"],
            market_recognition=cached["market_recognition"]["score"],
            risk_deduction=cached["risk_deduction"]["score"],
            market_turnover_trillion=mt,
            stock_code=stock_code, stock_name=stock_name,
        )
        grade_colors = {"A": "green", "B": "green", "C": "yellow", "D": "red", "F": "red"}
        eff = bs.effective_grade()
        gc = grade_colors.get(eff, "white")
        # 报告1.1 笨总实操流动性状态（教学二/五）+ 报告3.3 市场宽度
        # 用实时成交额（assess_liquidity_state(None) 自动拉取），非缓存 mt（缓存可能为默认1.0）
        try:
            from src.core.exit_signals.macro import assess_liquidity_state, assess_market_breadth
            _liq = assess_liquidity_state(None)  # 实时拉取，避免缓存默认值失真
            if _liq:
                _lc = {"枯竭": "red", "偏紧": "yellow", "正常": "green", "充沛": "green"}.get(_liq[0], "white")
                console.print(f"  流动性[{_lc}]{_liq[0]}[/{_lc}]：{_liq[1]}")
            _br = assess_market_breadth()
            if _br:
                _bc = {"通杀": "red", "分化": "yellow", "普涨": "green"}.get(_br[0], "white")
                console.print(f"  市场宽度[{_bc}]{_br[0]}[/{_bc}]：{_br[1]}")
        except Exception:
            pass
        dg = f" [dim](原{bs.grade()})[/dim]" if eff != bs.grade() else ""
        console.print(f"  评分 [bold]{bs.normalized_score():.0f}[/bold]/100 → [{gc}]{eff} 级[/{gc}]{dg}")
        console.print(f"  [dim]（今日已评分，缓存命中。跑 bz {stock_code} --refresh 可重算）[/dim]")
    elif len(cached) > 0:
        console.print(f"  [yellow]部分维度已评分（{len(cached)}/6），跑 bz {stock_code} 完成剩余维度[/yellow]")
    else:
        console.print(f"  [dim]今日未评分。跑 [bold]bz {stock_code}[/bold] 获取 6 维 AI 自动评分（约 30-60s）[/dim]")


def _display_trade_plan(pos):
    """展示某持仓的完整 TradePlan（从 plan 分支抽出复用）。"""
    tp = pos.trade_plan
    if tp is None:
        console.print(f"[yellow]⚠ {pos.stock_code} 暂无 TradePlan[/yellow]")
        return
    outlook_color = {"bullish": "green", "neutral": "yellow", "bearish": "red"}.get(tp.fundamental_outlook, "white")
    console.print(f"\n[bold cyan]📋 {pos.stock_code} {pos.stock_name} — 交易计划[/bold cyan]")
    console.print(f"  plan_id: {tp.plan_id}")
    console.print(f"  opened_at: {tp.opened_at}")
    if tp.mode:
        mode_cn = {"qizong": "⛰️气宗(长期格局)", "jianzong": "🗡️剑宗(一波流)"}.get(tp.mode, tp.mode)
        console.print(f"  mode: {mode_cn}")
    console.print(f"  why_buy: {tp.why_buy}")
    console.print(f"  when_buy: {tp.when_buy}")
    console.print(f"  how_much: {tp.how_much:.0%} 仓位")
    console.print(f"  止盈分档: {' / '.join(f'¥{t:.2f}' for t in tp.when_sell_targets) or '-'}")
    console.print(f"  失效条件:")
    for c in tp.when_sell_invalidate:
        console.print(f"    - {c}")
    console.print(f"  [red]locked_initial_stop: ¥{tp.locked_initial_stop:.2f}[/red]")
    console.print(f"  [red]current_stop: ¥{tp.current_stop:.2f}[/red] (单向上移)")
    console.print(f"  max_hold_days: {tp.max_hold_days} 天")
    console.print(f"  fundamental_outlook: [{outlook_color}]{tp.fundamental_outlook}[/{outlook_color}]")
    if tp.thesis_sources:
        console.print(f"  [dim]thesis_sources: {len(tp.thesis_sources)} 条锚点[/dim]")
    if tp.adjustments:
        console.print(f"  [dim]adjustments: {len(tp.adjustments)} 条调整记录[/dim]")


class PlanOutcome(Enum):
    """pos plan 单只生成/更新的三态结果（T05-Q）：用户答 N 是 DECLINED，不是 FAILED。"""
    SUCCESS = "success"
    DECLINED = "declined"
    FAILED = "failed"


def _generate_or_update_plan(pm, stock_code: str, update: bool = False) -> bool:
    """为单只持仓生成或更新 TradePlan。返回是否成功。

    T05-Q：本体移入 _plan_outcome（三态）；此处保留 bool 薄包装（单只路径/既有测试锁定）。
    """
    return _plan_outcome(pm, stock_code, update=update) is PlanOutcome.SUCCESS


def _plan_outcome(pm, stock_code: str, update: bool = False) -> PlanOutcome:
    """为单只持仓生成或更新 TradePlan。返回 PlanOutcome 三态（调用方用 is 比较）。

    T04-D：编排下沉 prepare_generate_or_update_plan；本函数只负责 rich 展示、
    更新路径 Y/n 与 attach_plan。文案与旧实现对齐。
    """
    from src.core.trade_plan.plan_update_prep import (
        prepare_generate_or_update_plan, accept_plan_update,
        PU_NO_POSITION, PU_DATA_UNAVAILABLE, PU_GENERATE_FAILED,
        PU_READY_NEW, PU_READY_UPDATE,
    )

    oc = prepare_generate_or_update_plan(pm, stock_code, update=update)

    if oc.status == PU_NO_POSITION:
        console.print(f"[red]✗ {stock_code} 无持仓记录[/red]")
        return PlanOutcome.FAILED

    action_label = oc.action_label or ("更新" if update else "生成")

    if oc.status == PU_DATA_UNAVAILABLE:
        if oc.data_error:
            console.print(f"   [red]✗ 技术面数据拉取失败: {oc.data_error[:80] if len(oc.data_error) > 80 else oc.data_error}[/red]")
            console.print(f"   [dim]检查网络/代理，或跑 bz --check 体检数据源[/dim]")
        else:
            console.print(f"   [red]✗ 无法获取技术面数据，{action_label}已跳过[/red]")
        return PlanOutcome.FAILED

    price = oc.price if oc.price is not None else 0.0
    console.print(f"   [green]✓[/green] 读取当前技术面（ATR={oc.atr_str}, 价格=¥{price:.2f}）")

    if oc.is_update_path:
        mode_disp = oc.reused_mode
        if oc.prosperity_note == "cache" and oc.industry_prosperity is not None:
            console.print(
                f"   [dim]沿用旧计划 mode={mode_disp}（更新不重跑评分，景气度取缓存={oc.industry_prosperity:.0f}）[/dim]")
        elif oc.prosperity_note == "bare":
            console.print(f"   [dim]沿用旧计划 mode={mode_disp}（更新不重跑笨总评分）[/dim]")
        else:
            console.print(f"   [dim]沿用旧计划 mode={mode_disp}（更新不重跑笨总评分，景气度未知）[/dim]")
    else:
        console.print(f"   [cyan]🧮 笨总评分中（定气宗/剑宗模式）...[/cyan]")
        if oc.score_failed:
            console.print(f"   [yellow]⚠ 笨总评分未获取，mode 不设定[/yellow]")
        elif oc.score_normalized is not None:
            ip = oc.industry_prosperity if oc.industry_prosperity is not None else 0
            console.print(
                f"   [green]✓[/green] 笨总评分 {oc.score_normalized:.0f}/100 级别 {oc.benzong_grade}"
                f"（行业景气={ip:.0f}）")
            src_line = _industry_sources_rich_line(oc.industry_sources)
            if src_line:
                console.print(src_line)

    if oc.status == PU_GENERATE_FAILED:
        console.print(f"   [red]✗ {action_label}失败: {oc.generate_error}[/red]")
        return PlanOutcome.FAILED

    plan = oc.plan
    meta = oc.meta or {}

    if oc.status == PU_READY_UPDATE:
        old_mode = oc.old_plan.mode if oc.old_plan else None
        old_days = oc.old_plan.max_hold_days if oc.old_plan else None
        old_stop = oc.old_stop
        proposed_stop = oc.proposed_stop
        console.print(
            f"   [cyan]更新预览：mode={old_mode or '未设定'}、期限={old_days}天保持；"
            f"止损 ¥{old_stop:.2f} → ¥{proposed_stop:.2f}[/cyan]")
        try:
            accepted = input("接受这次计划更新？（仅更新计划，不记成交）[y/N]: ").strip().lower() in ("y", "yes")
        except (EOFError, KeyboardInterrupt):
            accepted = False
        if not accepted:
            console.print("   [dim]未接受，原计划继续有效[/dim]")
            return PlanOutcome.DECLINED
        plan = accept_plan_update(plan, old_stop, proposed_stop)
    elif oc.status != PU_READY_NEW:
        console.print(f"   [red]✗ {action_label}失败: 未知状态 {oc.status}[/red]")
        return PlanOutcome.FAILED

    if pm.attach_plan(stock_code, plan):
        console.print(f"   [green]✓ {action_label}成功[/green]")
        if meta.get("fallback_reasons"):
            console.print(f"   [dim]⚠ 降级提示: {' / '.join(meta['fallback_reasons'])}[/dim]")
        return PlanOutcome.SUCCESS
    console.print(f"   [red]✗ 写回失败[/red]")
    return PlanOutcome.FAILED



def manage_positions(action: str, stock_code: str = "", name: str = "", price: float = 0.0,
                     ratio: float | None = None, update: bool = False,
                     qty: int | None = None, fee: float = 0.0,
                     trade_date: str = "", note: str = "",
                     cash: float | None = None,
                     security_id: str = "", cost_price: float = 0.0,
                     acquired_at: str = "", *, budget_seconds=None):
    """持仓管理子命令

    ratio 语义（F1）：add=建仓仓位（None→0.20 兜底）；confirm=实际成交的仓位变化
    （None=按建议全额）。所有 add 调用方均显式传参，签名默认值改动不影响它们。
    J2：confirm 带 qty+price → 账户事件账本事务（唯一事实源，confirm_fill 协议）→
    成功后才更新比例投影；缺 qty → 旧比例确认（不产数量级事实，如实提示）。
    opening/openinglot：期初导入（现金锚定/持仓批次——用户确认的数量级事实）。

    T05-Q（pos plan all 可选启动预算，budget_seconds=None 即不启用、不取时钟、行为不变）：
    - 仅 action=plan 且 stock_code 为 all/*/全部 的批量分支使用；其余收到非 None 一律拒绝
      （防程序化绕过 start.py 层的拒绝）。坏值（bool/非数/nan/inf/<=0）在构造
      PortfolioManager/读持仓前固定文案拒绝。
    - 入口时点由 StartBudget.begin 在构造 PortfolioManager 之前读取，之后绝不重起钟；
      逐只取数、生成路径笨总评分（含 AI）与更新路径 y/N 确认等待都计入。到期只阻止开始
      下一只，当前一只（含 y/N 等待）整只完成；未开始 = 调度器确证未开始的剩余持仓切片。
    """
    _plan_budget = None
    if budget_seconds is not None:
        if action != "plan":
            console.print("[red]✗ 该命令不支持 --budget（仅 pos plan all 支持）；本次未执行[/red]")
            return
        if str(stock_code).lower() not in ("all", "*", "全部"):
            console.print("[red]✗ 单只 pos plan 不支持 --budget（仅 pos plan all 支持）；本次未执行[/red]")
            return
        from src.cli.start_budget import StartBudget
        _plan_budget, _plan_budget_err = StartBudget.begin(budget_seconds)
        if _plan_budget is None:
            console.print("  [red][!] 预算参数无效（需有限正数秒）；本次未开始批量计划"
                          "（不读持仓、不取数、不调用 AI）[/red]")
            return
        if _plan_budget.expired():
            # 复核P1：续跑指引按 update 分支——更新模式不跳过任何持仓，重跑会从第 1 只开始
            _again = ("可再次 pos plan all --update（会从第 1 只重新开始）" if update
                      else "可再次 pos plan all 继续")
            console.print("  ⏱ 启动预算已到期：入口校验后；本次未读取持仓清单，"
                          f"未开始任何计划生成/更新（非强制中断，{_again}）")
            return

    pm = PortfolioManager()

    if action == "opening":
        from src.data.account_service import DEFAULT_LEDGER_PATH, AccountService
        try:
            receipts = AccountService(DEFAULT_LEDGER_PATH).opening_import(opening_cash=cash)
        except (ValueError, OSError) as e:
            console.print(f"[red]✗ 期初导入被拒: {e}[/red]")
            return
        r = receipts[0] if receipts else None
        if r is not None and r.ok:
            console.print(f"[green]✓ 期初现金已锚定: {cash:,.2f} 元（版本 {r.account_version}）[/green]")
            console.print("  [dim]持仓批次用 pos openinglot <代码> <数量> <成本价> [日期] 逐笔导入[/dim]")
        else:
            console.print(f"[red]✗ 期初导入失败: {r.reason if r else '未知'}[/red]")
        return

    if action == "openinglot":
        from src.data.account_service import DEFAULT_LEDGER_PATH, AccountService
        try:
            receipts = AccountService(DEFAULT_LEDGER_PATH).opening_import(lots=[{
                "security_id": security_id, "quantity": qty, "cost_price": cost_price,
                "acquired_at": acquired_at or None}])
        except (ValueError, OSError) as e:
            console.print(f"[red]✗ 期初批次导入被拒: {e}[/red]")
            return
        r = receipts[0] if receipts else None
        if r is not None and r.ok:
            console.print(f"[green]✓ 期初批次已导入: {security_id} {qty} 股 @ ¥{cost_price}"
                          f"（版本 {r.account_version}）[/green]")
        else:
            console.print(f"[red]✗ 期初批次导入失败: {r.reason if r else '未知'}[/red]")
        return

    if action == "list":
        positions = pm.list_positions()
        if not positions:
            console.print("\n[dim]当前无持仓记录[/dim]")
            return

        console.print(f"\n[bold cyan]📂 持仓列表[/bold cyan]")
        table = Table()
        table.add_column("代码", style="cyan")
        table.add_column("名称", style="white")
        table.add_column("仓位", justify="right")
        table.add_column("开仓价", justify="right")
        table.add_column("生命周期", style="yellow")
        table.add_column("动作语义", style="magenta")
        table.add_column("卖出路径", style="dim")
        table.add_column("开仓日期")
        table.add_column("上次操作")

        for pos in positions:
            ratio_str = f"{pos.current_ratio:.0%}"
            price_str = f"{pos.entry_price:.2f}" if pos.entry_price else "-"
            table.add_row(
                pos.stock_code,
                pos.stock_name or "-",
                ratio_str,
                price_str,
                pos.lifecycle,
                pos.last_action_semantic or "-",
                pos.last_sell_path or "-",
                pos.entry_date or "-",
                f"{pos.last_action} ({pos.last_action_date or '-'})",
            )

        console.print(table)

        # F1（plan/fusion ADR-F03）：旧记录来源标记核对提示——数值未改动，仅提示核对
        legacy = [p for p in positions if p.holding_verification == "LEGACY_UNVERIFIED"]
        if legacy:
            console.print(f"  [yellow]⚠ {len(legacy)} 条旧持仓无成交来源标记（升级前录入）——"
                          f"数值未改动，建议核对一遍实际持仓[/yellow]")

        # v0.8.5 TradePlan：列出所有有计划的持仓，让用户跑 pos 时看见计划核心字段
        with_plan = [p for p in positions if p.trade_plan is not None]
        if with_plan:
            console.print(f"\n[bold cyan]📋 交易计划摘要（{len(with_plan)} 只有计划）[/bold cyan]")
            for pos in with_plan:
                tp = pos.trade_plan
                outlook_color = {"bullish": "green", "neutral": "yellow", "bearish": "red"}.get(tp.fundamental_outlook, "white")
                targets = " / ".join(f"¥{t:.2f}" for t in tp.when_sell_targets) if tp.when_sell_targets else "-"
                console.print(
                    f"  [cyan]{pos.stock_code}[/cyan] {pos.stock_name}: "
                    f"止损 [red]¥{tp.current_stop:.2f}[/red] (初始 ¥{tp.locked_initial_stop:.2f}) | "
                    f"止盈 {targets} | "
                    f"持有上限 {tp.max_hold_days} 天 | "
                    f"前景 [{outlook_color}]{tp.fundamental_outlook}[/{outlook_color}]"
                )
                console.print(f"    [dim]thesis: {tp.why_buy[:60]}{'...' if len(tp.why_buy) > 60 else ''}[/dim]")
                # 报告④ 弱势期提醒：建仓<30天大概率跑输大盘（笨总"调仓后首月跑输"）
                try:
                    from datetime import datetime as _dt
                    _days = (_dt.now() - _dt.strptime(tp.opened_at, "%Y-%m-%d")).days
                    if 0 <= _days < 30:
                        console.print(f"    [yellow]弱势期(建仓{_days}天<30)：笨总提示调仓后首月大概率跑输大盘，预期管理勿恐慌[/yellow]")
                except Exception:
                    pass
                if tp.overweight_executed:
                    console.print(f"    [magenta]超配已激活(教学十, 到期{tp.overweight_expiry}): {(tp.overweight_basis or '')[:40]}[/magenta]")
        else:
            console.print(f"\n[dim]💡 提示：持仓尚无 TradePlan。下次跑 `pos add` 时系统会自动 AI 辅助生成交易计划（v0.8.5 新增）[/dim]")

        # F1（plan/fusion ADR-F03）：待确认建议区——分析建议不是成交事实，等用户确认
        pend = pm.pending_proposals()
        if pend:
            if any(p.recovery_only for p in pend):
                console.print(f"\n[bold yellow]📌 待处理建议/成交恢复（{len(pend)} 条）[/bold yellow]")
            else:
                console.print(f"\n[bold yellow]📌 待确认建议（{len(pend)} 条）——这是建议，尚未记为成交[/bold yellow]")
            for p in pend:
                if p.recovery_only:
                    console.print(f"  {p.stock_code} {p.note}")
                    continue
                tgt = f" → 目标仓位 {p.target_ratio:.0%}" if p.target_ratio is not None else ""
                stale = f" ｜ {p.created_at[:16]} 来自 {p.source or '?'}" if p.created_at else ""
                console.print(
                    f"  [cyan]{p.stock_code}[/cyan] {p.stock_name}: "
                    f"[yellow]{p.position_action}[/yellow]{tgt} ｜ {p.reason[:40]}{stale}")
                console.print(f"    [dim]实际成交后确认: pos confirm {p.stock_code} [实际仓位变化] [成交价][/dim]")

    elif action == "verify":
        # 用户走查缺口（ISS-111）：旧记录肉眼核对后的确认动作——数值不变，消除提醒
        if not stock_code:
            console.print("[red]请指定股票代码（pos verify <代码>）[/red]")
            return
        pos_now = pm.get_position(stock_code)
        if pos_now is None:
            console.print(f"[yellow]⚠ {stock_code} 无持仓记录[/yellow]")
            return
        if pm.verify_holding(stock_code):
            console.print(f"[green]✓ {stock_code} 已标记为「用户核对确认」——"
                          f"数量/成本/日期未改动，旧记录提醒消除[/green]")
        else:
            console.print("[red]核对标记保存失败（文件冲突或 IO 错误）——重试一次[/red]")

    elif action == "confirm":
        # F1：确认实际成交——唯一把建议变成持仓事实的入口
        # J2：qty+price → 账户事件账本事务（唯一事实源）→ 成功后才更新比例投影；
        #     仅比例 → 旧投影确认（不产数量级事实，如实提示补 qty）
        if not stock_code:
            console.print("[red]请指定股票代码[/red]")
            return
        pend = pm.pending_proposals(stock_code)
        target = pend[-1] if pend else None
        if target is None:
            console.print(f"[yellow]⚠ {stock_code} 无待确认建议（分析建议在 l/la/chat 分析持仓股后生成）。"
                          f"手动建仓/删仓请用 pos add / pos rm[/yellow]")
            return
        pos_now = pm.get_position(stock_code)
        # 数量路径可能已经完成事实清仓，仅剩建议/成交簿记没写完。
        fill_action = "SELL" if target.position_action in ("REDUCE", "CLOSE_ALL") else "BUY"
        qty_mode = qty is not None and int(qty) > 0
        if target.recovery_only and not qty_mode:
            console.print("[yellow]⚠ 已入账成交尚待恢复，输入与原数量命令不一致——请重跑原命令，不会新入账[/yellow]")
            return
        if pos_now is None and not qty_mode:
            from src.data.account_service import has_unfinished_projected_sell
            if has_unfinished_projected_sell(pm, target, stock_code):
                console.print("[yellow]⚠ 已入账成交的簿记未完成，本次输入与原数量命令不一致——请重跑原命令，不会新入账[/yellow]")
                return
            # F1 审查 P1-5：建议账本独立于持仓文件，pos rm/外部删除后建议仍在
            console.print(f"[yellow]⚠ {stock_code} 持仓记录已删除（pos rm 或外部编辑），"
                          f"待确认建议已随之作废（REJECTED）——如重新建仓请重跑分析[/yellow]")
            pm.reject_pending_proposal(stock_code, note="持仓记录已删除，建议作废")
            return
        if qty_mode:
            # K0a/D4：数量路径不用建议目标反推仓位变化——实际股数事实来自账户事件账本
            change = None
        elif ratio and ratio > 0:
            change = ratio  # 用户显式给的部分成交比例
        elif fill_action == "SELL" and target.target_ratio is None:
            # L1（P2-3）：权重待重估的减仓建议不带目标数字——缺省推导会变成
            # 「全比例卖出」（伪造规模）。要求显式给规模。
            console.print(f"[yellow]⚠ {stock_code} 该建议权重待重估（数量账户比例视图过期，"
                          "无目标数字）——请用 --qty 给实际成交股数，或 --ratio 给本笔比例[/yellow]")
            return
        else:
            # 缺省 = 建议全额：目标 - 当前（仅比例路径使用）
            change = (pos_now.current_ratio or 0.0) - (target.target_ratio or 0.0) \
                if fill_action == "SELL" else (target.target_ratio or 0.0) - (pos_now.current_ratio or 0.0)
            change = round(abs(change), 6) or None
        if not qty_mode and (not change or change <= 0):
            console.print(f"[yellow]⚠ {stock_code} 建议目标与当前仓位一致，无需确认成交[/yellow]")
            return
        console.print(f"\n[bold cyan]📌 确认成交[/bold cyan]")
        if qty_mode:
            console.print(f"  {stock_code} {target.stock_name}: {fill_action} {int(qty)} 股"
                          f"{f' @ ¥{price}' if price else ''}（依据建议 {target.position_action}）")
        else:
            console.print(f"  {stock_code} {target.stock_name}: {fill_action} 仓位变化 {change:.0%}"
                          f"{f' @ ¥{price}' if price else ''}（依据建议 {target.position_action}）")

        if qty_mode:
            # ── J2 数量级路径（K0a/D4：股数是事实，建议是意图）──
            # T04-A：编排（事件账本入账 → 快照派生 → apply_quantity_fill 投影同步）
            # 已下沉 account_service.confirm_quantity_from_proposal；此处只按结果渲染
            from src.data.account_service import confirm_quantity_from_proposal
            oc = confirm_quantity_from_proposal(
                pm, target, stock_code, fill_action, qty, price,
                fee=fee, trade_date=trade_date, note=note, recovery_only=pos_now is None)
            if oc.status == "ORPHAN_PROPOSAL":
                console.print(f"[yellow]⚠ {stock_code} 持仓记录已删除（pos rm 或外部编辑），"
                              f"待确认建议已随之作废（REJECTED）——如重新建仓请重跑分析[/yellow]")
                pm.reject_pending_proposal(stock_code, note="持仓记录已删除，建议作废")
                return
            if oc.status == "RECOVERY_MISMATCH":
                console.print("[yellow]⚠ 存在已入账但簿记未完成的成交，输入与原成交不一致——请重跑原命令，不会新入账[/yellow]")
                return
            if oc.status == "MISSING_PRICE":
                console.print("[red]✗ 数量级确认需成交价（--qty 与成交价成对给）——未入账[/red]")
                return
            if oc.has_active_ref:
                console.print(f"  [dim]主意图引用: {oc.plan_ref[:16]}…"
                              f"（{oc.active_horizon} 计划）[/dim]")
            fill_id = oc.fill_id
            receipt = oc.receipt
            if oc.recovered:
                console.print(f"[yellow]↩ 检测到未完成的确认（fill {fill_id} 已入账、"
                              f"{'簿记' if oc.bookkeeping_recovery else '投影'}未同步）——按崩溃恢复补做，不重复入账[/yellow]")
            if oc.status == "ERROR_BEFORE_LEDGER":
                raise oc.error  # 账本入账前出错：已发生的行已渲染，异常原样上抛
            if oc.status == "LEDGER_FAILED":
                if receipt.status == "PERSIST_UNKNOWN":
                    # K0a：fsync 失败≠未入账——写入状态待核对（可能已在盘上）
                    console.print(f"[red]⚠ 写入状态待核对（{receipt.status}）: {receipt.reason}[/red]")
                else:
                    console.print(f"[red]✗ 数量级确认未入账（{receipt.status}）: {receipt.reason}[/red]")
                    console.print("  [dim]账户/投影均未改动——核对后重试（版本过期请重读 pos list）[/dim]")
                return
            if receipt.status == "DUPLICATE":
                console.print(f"[yellow]↩ fill {fill_id} 已入账过（幂等跳过账本）——"
                              "继续核对比例投影一致性[/yellow]")
            else:
                console.print(f"[green]✓ 事件账本入账: {fill_action} {qty} 股 @ ¥{price}"
                              f" ｜ 现金变动 {receipt.cash_delta:+.2f} 元 ｜ 版本 {receipt.account_version}[/green]")
            if oc.status == "PROJECTION_ERROR":
                raise oc.error  # 账本已入账、投影未完成：入账行已渲染，异常原样上抛
            held_after = oc.held_after
            result = oc.projection
            if fill_action == "SELL" and held_after <= 0:
                console.print(f"[green]✓ 清仓完成（实际卖出 {int(qty)} 股）[/green]")
            elif fill_action == "SELL":
                console.print(f"[green]✓ 已记录本笔成交：已成交 {int(qty)} 股 / 剩余 {held_after} 股[/green]")
                if target.position_action == "CLOSE_ALL":
                    console.print("  [yellow]⚠ 建议（清仓）未完全达成——建议保持待确认，"
                                  "如继续卖出请再次执行确认[/yellow]")
            else:
                cost_str = (f"，批次均价成本 ¥{oc.avg_cost_after:.2f}"
                            if oc.avg_cost_after else "")
                console.print(f"[green]✓ 已记录本笔成交：已成交 {int(qty)} 股 / "
                              f"现持有 {held_after} 股{cost_str}[/green]")
            if result.ok:
                if held_after > 0:
                    console.print("[green]✓ 比例视图已同步[/green]"
                                  " ｜ [dim]数量事实以账户账本为准（比例视图已标待重估）[/dim]")
                else:
                    after = pm.get_position(stock_code)
                    console.print("[green]✓ 比例视图已同步[/green]"
                                  + (" ｜ 持仓现状: 记录已删除（清仓完成）" if after is None
                                     else f" ｜ 持仓现状 {after.current_ratio:.0%} ｜ 生命周期 {after.lifecycle}"))
                if result.bookkeeping_pending:
                    console.print("[yellow]⚠ 建议/成交簿记未同步——重跑同一命令可幂等补记（账本不会重复入账）[/yellow]")
            else:
                console.print(f"[yellow]⚠ 数量级事实已入账（fill_id={fill_id}），"
                              f"但比例投影同步失败: {result.message}[/yellow]")
                console.print("  [dim]重跑同一命令可幂等恢复投影（账本不会重复入账）[/dim]")
            return

        result = pm.confirm_fill(
            stock_code, fill_action, change,
            price=price if price and price > 0 else None,
            proposal_id=target.proposal_id,
        )
        if result.ok:
            console.print(f"[green]✓ {result.message}[/green]")
            after = pm.get_position(stock_code)
            if after is not None:
                console.print(f"  持仓现状: 仓位 {after.current_ratio:.0%} ｜ 生命周期 {after.lifecycle}"
                              + (f" ｜ 开仓价 {after.entry_price}" if after.entry_price else ""))
            else:
                console.print("  持仓现状: 记录已删除（清仓完成）")
            console.print("  [dim]提示：仅比例记录——带 --qty <股数> --price 确认可入数量级事件账本"
                          "（现金/持仓事实源）[/dim]")
        else:
            console.print(f"[red]✗ 确认失败: {result.message}[/red]")

    elif action == "add":
        # T04-B：校验与写入下沉到 add_position_checked；此处只按状态渲染
        oc = add_position_checked(pm, stock_code, name=name, price=price, ratio=ratio)
        ratio = oc.ratio
        if oc.status == POS_MISSING_CODE:
            console.print("[red]请指定股票代码[/red]")
            return
        if oc.status == POS_ALREADY_HELD:
            console.print(f"[yellow]⚠ {stock_code} 已有持仓记录，请先 --pos-remove 删除[/yellow]")
            return
        if oc.status == POS_INVALID_PRICE:
            console.print("[red]开仓价不能为负数（不设置请留空）[/red]")
            return
        if oc.status == POS_INVALID_RATIO:
            console.print("[red]仓位比例需在 0-1 之间（0%-100%）[/red]")
            return
        if oc.status == POS_SAVE_FAILED:
            # M5：保存失败（文件被其他会话修改/磁盘异常，详见上方告警）——不报假成功
            console.print(f"[red]✗ 持仓保存失败：{name or stock_code} ({stock_code}) 未写入"
                          f"——请看上方告警，处理后重试[/red]")
            return
        console.print(f"[green]✓ 已添加持仓: {name or stock_code} ({stock_code})[/green]")
        console.print(f"  仓位: {ratio:.0%}" + (f"  开仓价: {price:.2f}" if price > 0 else ""))

        # 报告2.3 笨总教学十"永不满仓留底牌"：总仓位>80% 警告留底牌
        # L1：None=存在权重待重估持仓——总仓位未知，不冒充判断
        if not oc.total_ratio_error:
            if oc.total_ratio is None:
                console.print(f"  [yellow]⚠ 存在权重待重估持仓（数量账户比例视图过期）——"
                              f"总仓位未知，暂无法判断80%底牌线；重估后再看[/yellow]")
            elif oc.total_ratio > 0.80:
                console.print(f"  [yellow]⚠ 总仓位 {oc.total_ratio:.0%}>80%，笨总教学十：任何时候给自己留一张底牌（建议≤80%，预留20%应对突发/抄底）[/yellow]")

        # v0.8.5 阶段 1.2：AI 辅助建仓引导器
        # 入场价存在时自动生成 TradePlan 草稿，缺失则跳过（用户可后续手动补）
        if price > 0:
            _try_attach_trade_plan(pm, stock_code, name or stock_code, price, ratio)
        else:
            # v0.8.7.5 审计修复 A34：不带价格时静默跳过草稿生成，用户不知道为什么没出计划
            console.print("[yellow]⚠ 未带价格参数，本次跳过 TradePlan 草稿生成[/yellow]")
            console.print("  [dim]草稿需要入场价算止损位；可补价格重跑 pos add，或事后 pos plan <代码> 生成[/dim]")

    elif action == "remove":
        # T04-B：校验与写入下沉到 remove_position_checked；此处只按状态渲染
        oc = remove_position_checked(pm, stock_code)
        if oc.status == POS_MISSING_CODE:
            console.print("[red]请指定股票代码[/red]")
            return
        if oc.status == POS_NOT_HELD:
            console.print(f"[yellow]⚠ {stock_code} 无持仓记录[/yellow]")
            return
        if oc.status == POS_SAVE_FAILED:
            # M5：保存失败不报假成功
            console.print(f"[red]✗ 持仓删除失败：{stock_code} 仍在持仓中"
                          f"（文件可能被其他会话修改，详见上方告警）[/red]")
            return
        console.print(f"[green]✓ 已删除持仓: {oc.removed_name} ({stock_code})[/green]")

    elif action == "overweight":
        # T04-C：铁律与写盘下沉 activate_overweight_checked；此处只按状态渲染
        oc = activate_overweight_checked(pm, stock_code, basis=name)
        if oc.status == OW_MISSING_CODE:
            console.print("[red]用法: pos overweight <代码> [超配依据][/red]")
            return
        if oc.status == OW_NOT_HELD:
            console.print(f"[yellow]⚠ {stock_code} 无持仓记录（超配需先有底仓）[/yellow]")
            return
        if oc.status == OW_NO_PLAN:
            console.print(f"[yellow]⚠ {stock_code} 无 TradePlan，先 pos plan {stock_code} 生成[/yellow]")
            return
        if oc.status == OW_ALREADY_EXECUTED:
            console.print(f"[yellow]⚠ {stock_code} 已执行过超配(到期{oc.expiry or '?'})，笨总铁律：只出手一次，非添油战术[/yellow]")
            console.print(f"  [dim]如需新超配，等新质变事件并先 pos plan {stock_code} --update 重置[/dim]")
            return
        if oc.rise_check_failed:
            console.print(f"  [yellow]⚠ 涨幅检查数据获取失败，继续但建议人工核实未超3倍[/yellow]")
        if oc.status == OW_RISE_REJECTED:
            console.print(f"[red]✗ 拒绝超配：{stock_code} 近60日已涨 {oc.multiple:.1f} 倍[/red]")
            console.print(f"  [red]笨总铁律(教学十)：涨幅3-10倍的标的自动 pass（高位加仓=添油战术，成本越高经不起波动）[/red]")
            return
        if oc.multiple is not None:
            console.print(f"  [green]✓[/green] 涨幅检查通过（近60日 {oc.multiple:.1f} 倍 < 3x）")
        if oc.status == OW_SAVE_FAILED:
            console.print(f"[red]✗ 超配标志保存失败：{stock_code} 的 overweight_executed 未落盘"
                          f"（文件可能被其他会话修改，详见上方告警）——请核对后重试[/red]")
            return
        console.print(f"[green]✓ {stock_code} 超配已激活（笨总教学十）[/green]")
        console.print(f"  依据: {oc.basis}")
        console.print(f"  到期: {oc.expiry}（1-2月重新定价窗口，到期评估退出超配部分）")
        console.print(f"  [cyan]操作建议[/cyan]: 底仓基础上临时加倍(用 pos add 加仓)，逻辑兑现后卖超配部分摊薄底仓成本")
        console.print(f"  [dim]铁律: 只出手一次 / 永不满仓留底牌 / 涨幅3-10倍禁入[/dim]")

    elif action == "plan":
        # v0.8.5 查看/生成单只；v0.8.6.3 --update 更新 + all 批量
        # stock_code 可能是 "all"（批量）
        if stock_code.lower() in ("all", "*", "全部"):
            positions = pm.list_positions()
            if not positions:
                console.print("[yellow]⚠ 当前无持仓记录[/yellow]")
                return
            console.print(f"\n[bold cyan]📋 批量{'更新' if update else '生成'}交易计划（{len(positions)} 只持仓）[/bold cyan]")
            if _plan_budget is not None:
                console.print(
                    f"[dim]  启动预算：{_plan_budget.seconds:g} 秒（pos plan all；从批量计划入口计时，"
                    "计时包含逐只取数、生成路径的笨总评分（含 AI）与更新路径的 y/N 确认等待；"
                    "到期不再开始下一只，当前一只会跑完——非强制中断、非费用上限）[/dim]")
            else:
                console.print("[dim]  可选时限：pos plan all [--update] --budget 600"
                              "（默认不启用；到期不再开始下一只，当前一只跑完）[/dim]")
            ok, skip, declined, fail = 0, 0, 0, 0
            # 调度器确证未开始的持仓（预算到期）：只取 positions[k:] 切片，与成败计数分开
            not_started = []
            if _plan_budget is not None and _plan_budget.expired():
                not_started = list(positions)
                console.print("  ⏱ 启动预算已到期：持仓清单读取后，不开始任何计划生成/更新")
            for idx, pos in enumerate(positions if not not_started else []):
                if not update and pos.trade_plan is not None:
                    skip += 1
                    console.print(f"  [dim]⏭ {pos.stock_code} {pos.stock_name} 已有计划，跳过（用 pos plan all --update 更新）[/dim]")
                    continue
                if _plan_budget is not None and _plan_budget.expired():
                    not_started = list(positions[idx:])
                    console.print(f"  ⏱ 启动预算已到期：第 {idx + 1}/{len(positions)} 只开始前，不再开始后续持仓")
                    break
                console.print(f"\n[bold]▶ {pos.stock_code} {pos.stock_name}[/bold]")
                outcome = _plan_outcome(pm, pos.stock_code, update=update)
                if outcome is PlanOutcome.SUCCESS:
                    ok += 1
                elif outcome is PlanOutcome.DECLINED:
                    declined += 1
                else:
                    fail += 1
            declined_part = f" / ↩ {declined} 未接受" if declined else ""
            if not_started and ok + skip + declined + fail == 0:
                console.print("\n[bold]本次没有开始任何计划生成/更新（全部为预算未开始，不是失败）[/bold]")
            else:
                console.print(f"\n[bold]批量完成：✓ {ok} 成功 / ⏭ {skip} 跳过{declined_part} / ✗ {fail} 失败[/bold]")
            if not_started:
                # 未开始只来自调度器切片；不计失败、不自动续跑。复核P1：续跑指引按 update 分支——
                # 生成模式重跑会自动跳过已生成的；更新模式不跳过任何持仓，重跑会从第 1 只重新开始
                _codes = "、".join(p.stock_code for p in not_started)
                if update:
                    _hint = ("未更新，不计失败；继续可逐只 pos plan <代码> --update，"
                             "或 pos plan all --update（会从第 1 只重新开始、已更新的会再次询问），不自动续跑")
                else:
                    _hint = ("未生成，不计失败；可再次 pos plan all 继续（已生成的会自动跳过），"
                             "不自动续跑；名单可能含已有计划、本会被跳过的")
                console.print(f"  ⏱ 启动预算未开始 {len(not_started)} 只：{_codes}（{_hint}）")
            return

        # 单只
        if not pm.has_position(stock_code):
            console.print(f"[yellow]⚠ {stock_code} 无持仓记录（先 pos add {stock_code}）[/yellow]")
            return
        pos = pm.get_position(stock_code)
        has_plan = pos.trade_plan is not None

        if not update and has_plan:
            # 仅查看（原行为）
            _display_trade_plan(pos)
            console.print(f"\n[dim]💡 行情变动后可 `pos plan {stock_code} --update` 按当前行情更新计划[/dim]")
            return

        # 生成（无计划）或更新（有计划 + --update）
        if _generate_or_update_plan(pm, stock_code, update=update):
            pos = pm.get_position(stock_code)  # 重新读
            _display_trade_plan(pos)


def _scan_market_theme_fallback(engine, theme_query, resolved_rule, exclude_codes, config):
    """法C AI 报股兜底：主题词非行业/概念名时，用 locate_theme_stocks 定位 A 股公司。

    quick_scan 的 resolve_market_theme 只本地匹配行业/概念名，遇到 "AI漫剧"/"PBO树脂"
    这类细分主题词会 fallback_unfiltered 回退全市场，规则过滤后常 0 只。此函数复用 bz scan
    法C（AI 报股 + Baostock 验证）兜底，把法C 报的股拉行情 + 规则过滤后返回候选。

    Args:
        engine: ScannerEngine（复用其 market_cache 缓存 / rules / _df_to_candidates）
        theme_query: 主题词（可能含逗号分隔多个）
        resolved_rule: 已解析的规则 key（取 filters 用）
        exclude_codes: 排除的股票代码集合
        config: settings dict（传给 locate_theme_stocks 构造 AI client）

    Returns:
        (candidates, meta)
        candidates: ScanCandidate 列表（规则过滤后 >0 则过滤后；0 则法C 全部有行情股）
        meta: {error, located_count, invalid_count, has_quote, filtered_count, fallback_all, stocks}
              error 非空表示法C 失败（AI 不可用/调用异常）
              stocks: 法C 验证通过的股 [{code,name,term,why}]（供展示 why）
    """
    from src.core.benzong.theme_locator import locate_theme_stocks
    from src.scanner.scanner_filter import ScannerFilter

    terms = [t.strip() for t in (theme_query or "").split(",") if t.strip()]
    located = locate_theme_stocks(theme_terms=terms, config=config)

    meta = {
        "error": located.get("error"),
        "located_count": len(located.get("stocks", [])),
        "coverage_gap": located.get("coverage_gap", ""),
        "invalid_count": len(located.get("invalid", [])),
        "has_quote": 0,
        "filtered_count": 0,
        "fallback_all": False,
        "stocks": located.get("stocks", []),
    }
    if meta["error"]:
        return [], meta

    located_stocks = located.get("stocks", [])
    if not located_stocks:
        return [], meta

    located_codes = {s["code"] for s in located_stocks}

    # 从全市场快照筛法C 股行情（复用 engine 缓存，秒级，避免逐只 get_realtime_quote）
    df = engine.market_cache.get_all_stocks()
    if df.empty:
        meta["error"] = "全市场行情数据获取失败"
        return [], meta

    df = df[df["代码"].astype(str).isin(located_codes)].copy()

    # 全局排除 ST/停牌/北交所（与 quick_scan 一致）
    global_excludes = engine.rules.get("global_exclude", [])
    df = ScannerFilter.apply_global_exclude(df, global_excludes)

    # 排除已持仓
    if exclude_codes and "代码" in df.columns:
        df = df[~df["代码"].astype(str).isin(exclude_codes)]

    meta["has_quote"] = len(df)
    if df.empty:
        return [], meta

    df_all = df

    # 规则过滤（健康回调等）
    rule = engine.rules.get("rules", {}).get(resolved_rule, {})
    filters = rule.get("filters", [])
    df_filtered = ScannerFilter.apply(df, filters) if filters else df
    meta["filtered_count"] = len(df_filtered)

    # 过滤后 >0 用过滤后的；0 只用全部法C 股（调用方提示）
    if not df_filtered.empty:
        df_final = df_filtered
    else:
        df_final = df_all
        meta["fallback_all"] = True

    candidates = engine._df_to_candidates(df_final, resolved_rule)
    candidates = engine._enrich_trend_data(candidates)

    return candidates, meta


def scan_market(
    rule_name: str = "healthy_pullback",
    market_query: str = None,
    ai_debug: bool = False,
    deep: bool = False,
    ai_enabled: bool = True,
    budget_seconds: float | None = None,
):
    """全市场扫描 — 初筛候选股 + 可选深度分析

    两步走模式：
    1. quick_scan() → 展示候选池
    2. 用户选择后 → deep_analyze() 逐只深度分析

    T05-O（自动 deep 阶段预算，仅 `scan market deep` / `--scan --scan-deep`）：
    - budget_seconds 只接受有限正数（bool/非数/nan/inf/<=0 在业务前拒绝），且必须
      deep=True；None 表示不启用预算、不取 clock、旧 kwargs/调用形状不变。
    - 有预算时在入口（预算验证 import 之前）取一次 monotonic 入口时点，换算成同一
      绝对截止；模块导入/配置/账户/引擎/规则/大盘查询/缓存预览/初筛/必要主题兜底
      都计入，绝不重起钟。到期只阻止开始下一阶段/下一只股票，已开始的阶段/当前
      股票允许完成（非强制中断、非费用上限，准备阶段可能超出）。
    - 候选阶段只表示本次必需初筛/兜底调用均已返回，不证明供应商完整覆盖。最后必需
      调用正常返回（即使跨截止）时完整非空候选沿原语义保存；仍需兜底却到期时不启动
      兜底、不落盘部分名单。空/异常/结构未知不覆盖上次有效扫描。
    - 快照/历史/报告三项独立消费真实返回值；只有快照成功才给本批 #N/l all/ba 指引。
    - 候选保存与 deep 终态分别显示；deep 未开始不称失败/零分，不承诺自动续跑/零费用。

    Args:
        rule_name: 扫描规则名称
        market_query: 统一主题词，自动匹配相关行业/概念
        ai_debug: 是否开启AI调试模式
        deep: 是否自动执行深度分析（跳过用户选择）
        ai_enabled: 深度分析时是否启用AI
        budget_seconds: 可选启动预算秒数（有限正数；仅 deep=True）
    """
    import time

    # T05-O：入口 monotonic 时点必须早于预算验证 import（import 耗时计入同一预算），
    # 验证成功后只用该入口时点换算截止一次，绝不从验证/配置/扫描之后重起钟。
    _entry_at = time.monotonic() if budget_seconds is not None else None
    _budget_seconds = None
    if budget_seconds is not None:
        from src.core.benzong.batch_scorer import budget_descriptor
        _budget_desc = budget_descriptor(budget_seconds)
        if _budget_desc is None:
            # 与 REPL/CLI 同门：坏预算在配置/账户/引擎/扫描前显式拒绝，零业务。
            console.print("  [red][!] 预算参数无效（需有限正数秒）；本次未开始扫描"
                          "（不加载配置/账户、不扫描、不落盘）[/red]")
            return
        _budget_seconds = _budget_desc["budget_seconds"]
        if deep is not True:
            console.print("  [!] 该命令不支持 --budget（预算仅用于 scan market deep "
                          "自动深度分析）；本次未执行")
            return
    deadline = (None if _budget_seconds is None
                else _entry_at + _budget_seconds)

    def _expired() -> bool:
        return deadline is not None and time.monotonic() >= deadline

    def _stop(stage: str) -> None:
        console.print(f"  ⏱ 启动预算已到期：{stage}；本次不再开始后续阶段")
        console.print("  未开始的阶段不会启动（已完成的调用保留；非强制中断、非费用上限）")

    if deadline is not None:
        console.print(
            f"  启动预算：{_budget_seconds:g} 秒（scan market deep；从本次扫描入口计时，"
            "模块导入/配置/账户/引擎/规则/大盘查询/缓存预览/初筛及必要的主题兜底都计入；"
            "到期不再开始新阶段或新股票，已开始的阶段/当前股票会跑完（逐只深度分析按只启动）；"
            "准备阶段可能超出预算——非强制中断、非费用上限）")
    elif deep:
        console.print(
            "  可选时限：命令末尾可加 --budget 600（默认不启用；"
            "仅 scan market deep 自动深度分析支持；到期不再开始新股票，当前股票会跑完；"
            "准备阶段可能超出——非强制中断、非费用上限）")

    if _expired():
        _stop("入口校验后（尚未导入业务模块/读取配置）")
        return

    from src.scanner.scanner_engine import ScannerEngine
    from src.data.portfolio import PortfolioManager

    if _expired():
        _stop("业务模块导入后（尚未读取配置）")
        return

    config = load_config()
    if _expired():
        _stop("配置加载后（尚未读取账户/构造扫描引擎）")
        return

    scanner_cfg = config.get("scanner", {})
    ai_config = config.get("ai", None)
    skills_dir = config.get("skills", {}).get("dir", "./src/skills")
    enabled_skills = config.get("skills", {}).get("enabled", None)
    signal_weights = config.get("decision", {}).get("signal_weights", {})
    skill_types = config.get("skills", {}).get("types", {})

    if ai_debug and ai_config:
        ai_config["debug"] = True

    # 排除已持仓股票
    exclude_codes = set()
    if scanner_cfg.get("auto_exclude_holdings", True):
        try:
            pm = PortfolioManager()
            if _expired():
                _stop("账户管理器构造后（尚未读取持仓请求）")
                return
            # O0/Y2 同类接线：排除集经同一请求快照形成（账本确定有仓 ∪ 投影代码）
            # ——账本独有持仓同样不进扫描推荐
            _entries, _ = pm.request_account_facts().holding_entries()
            exclude_codes = {e.stock_code for e in _entries}
        except Exception as e:
            # ISS-078：排除持仓失败必须留痕（此前静默 fail-open，已持仓股混入候选无感知）
            logger.warning(f"持仓读取失败，本次扫描无法排除已持仓股: {e}")

    if _expired():
        _stop("账户准备后（尚未构造扫描引擎）")
        return

    # 创建Scanner引擎
    entry_exit_config = config.get("entry_exit", None)
    engine = ScannerEngine(
        rules_path=scanner_cfg.get("rules_path", "./src/scanner/scan_rules.yaml"),
        skills_dir=skills_dir,
        enabled_skills=enabled_skills,
        signal_weights=signal_weights,
        skill_types=skill_types,
        ai_config=ai_config,
        cache_ttl=scanner_cfg.get("cache_ttl", 300),
        entry_exit_config=entry_exit_config,
    )
    if _expired():
        _stop("扫描引擎构造后（尚未解析规则）")
        return

    theme_query = market_query
    effective_rule = rule_name or "healthy_pullback"
    if not theme_query:
        resolved_rule = engine.resolve_rule_name(effective_rule)
        if resolved_rule:
            effective_rule = resolved_rule
        else:
            theme_query = effective_rule
            effective_rule = "healthy_pullback"
        if _expired():
            _stop("主题/规则解析后（尚未校验规则/查询大盘）")
            return

    # ===== Step 1: 快速初筛 =====
    # 规则名模糊匹配
    resolved_name = engine.resolve_rule_name(effective_rule)
    if _expired():
        _stop("规则校验后（尚未展示规则/查询大盘）")
        return
    if not resolved_name:
        console.print(f"[red]未找到规则 '{effective_rule}'[/red]")
        console.print("\n可用规则:")
        for r in engine.get_available_rules():
            console.print(f"  [cyan]{r['name']:20s}[/cyan] ({r['display_name']}) - {r['description']}")
        console.print("\n[dim]提示: 支持模糊匹配，如 '缩量' → 缩量回调, '动量' → 强势动量[/dim]")
        return

    rule_info = None
    for r in engine.get_available_rules():
        if r["name"] == resolved_name:
            rule_info = r
            break

    rule_display = rule_info["display_name"] if rule_info else resolved_name
    console.print(f"\n[bold cyan]全市场扫描[/bold cyan] — {rule_display}")
    if _expired():
        _stop("规则展示后（尚未查询大盘/初筛）")
        return

    # v0.8.4: 大盘环境前置检查
    AKShareClient = None
    try:
        from src.data.akshare_client import AKShareClient
    except Exception as e:
        logger.debug(f"大盘环境模块导入失败: {e}")

    if AKShareClient is not None:
        if _expired():
            _stop("大盘模块导入后（尚未查询大盘）")
            return
        try:
            idx = AKShareClient._get_index_trend()
            if idx:
                trend = idx.get("trend", "NEUTRAL")
                trend_cn = {"BULLISH": "多头(🟢 适合积极选股)", "BEARISH": "空头(🔴 控制仓位)", "NEUTRAL": "中性(🟡 谨慎操作)"}.get(trend, trend)
                trend_color = {"BULLISH": "green", "BEARISH": "red", "NEUTRAL": "yellow"}.get(trend, "white")
                idx_info = f"沪深300: MA20={idx.get('ma20', 0):.0f} MA60={idx.get('ma60', 0):.0f} 趋势={trend_cn}"
                if idx.get("change_pct") is not None:
                    idx_info += f" 涨跌={idx['change_pct']:+.2f}%"
                console.print(f"  [{trend_color}]大盘: {idx_info}[/{trend_color}]")
                if trend == "BEARISH":
                    console.print(f"  [red]⚠ 大盘空头环境，选股需严格风控，建议轻仓或空仓[/red]")
                elif trend == "NEUTRAL":
                    console.print(f"  [yellow]⚠ 大盘方向不明，建议只选最强趋势的股票[/yellow]")
        except Exception as e:
            logger.debug(f"大盘环境检查失败: {e}")

    if _expired():
        _stop("大盘环境查询后（尚未开始初筛）")
        return

    # 显示缓存状态
    cache_status = engine.market_cache.get_cache_status()
    if cache_status["stocks"]["cached"] and not cache_status["stocks"]["expired"]:
        console.print(f"  行情缓存: [green]命中[/green] ({cache_status['stocks']['count']}只, {cache_status['stocks']['age_seconds']}秒前)")
    else:
        console.print("  行情缓存: [yellow]未命中，正在获取全市场数据（约4分钟）...[/yellow]")

    # v0.8.4: 初筛仅有当日快照，深度分析的 Weinstein 阶段(S2/S4)做趋势确认
    console.print("  [dim]提示: 初筛基于当日数据，深度分析可补充趋势判断(Weinstein S1-S4)[/dim]")

    if theme_query:
        console.print(f"  主题词: {theme_query}")

    if _expired():
        _stop("准备提示输出后（尚未开始初筛）")
        return

    try:
        with console.status("扫描中..."):
            if _expired():
                _stop("扫描状态启动后（尚未开始初筛）")
                return
            _quick_result = engine.quick_scan(
                rule_name=effective_rule,
                market_query=theme_query,
                exclude_codes=exclude_codes,
            )
    except Exception as e:
        if deadline is None:
            raise
        console.print(f"[red]扫描失败: {e}[/red]")
        console.print("  本次未确认候选完整：不覆盖上次有效扫描、不落盘、不进入深度分析")
        return

    if deadline is not None and not (
            isinstance(_quick_result, tuple) and len(_quick_result) == 2
            and isinstance(_quick_result[0], list)
            and isinstance(_quick_result[1], dict)):
        console.print("[red]扫描返回结构未知：本次不覆盖上次有效扫描、不落盘、不进入深度分析[/red]")
        return
    candidates, scan_info = _quick_result

    if "error" in scan_info:
        console.print(f"[red]扫描失败: {scan_info['error']}[/red]")
        if "available_keys" in scan_info:
            console.print("\n可用规则:")
            for k, n in zip(scan_info["available_keys"], scan_info["available_names"]):
                console.print(f"  [cyan]{k:20s}[/cyan] ({n})")
        return

    # ===== 主题词法C兜底 =====
    # quick_scan 的 resolve_market_theme 只本地匹配行业/概念名，遇到 "AI漫剧"/"PBO树脂"
    # 这类细分主题词会 fallback_unfiltered 回退全市场 -> 规则过滤后常 0 只。
    # 复用 bz scan 法C（AI 报股 + Baostock 验证）兜底。
    theme_fallback_meta = None
    need_fallback = bool(theme_query) and (
        scan_info.get("fallback_unfiltered") or not candidates
    )
    if need_fallback and _expired():
        console.print("  ⏱ 启动预算已到期：初筛已返回，但必要的主题兜底尚未开始——当前候选不完整")
        console.print("  本批不开始兜底、不落盘（不写 last_scan/正式扫描报告）、不进入深度分析"
                      "（已完成的初筛调用保留）")
        return
    if need_fallback:
        console.print(f"  [dim]主题词未匹配行业/概念，尝试 AI 报股兜底（法C）...[/dim]")
        if _expired():
            console.print("  ⏱ 启动预算已到期：主题兜底提示输出后，必要兜底尚未开始——当前候选不完整")
            console.print("  本批不开始兜底、不落盘（不写 last_scan/正式扫描报告）、不进入深度分析"
                          "（已完成的初筛调用保留）")
            return
        fb_candidates = []
        _fallback_error = None
        try:
            _fb_result = _scan_market_theme_fallback(
                engine, theme_query, resolved_name, exclude_codes, config
            )
        except Exception as e:
            logger.warning(f"scan_market 法C兜底异常: {e}")
            _fallback_error = f"法C兜底异常: {e}"
            theme_fallback_meta = {"error": _fallback_error, "located_count": 0,
                                   "invalid_count": 0, "has_quote": 0,
                                   "filtered_count": 0, "fallback_all": False, "stocks": []}
        else:
            if (isinstance(_fb_result, tuple) and len(_fb_result) == 2
                    and isinstance(_fb_result[0], list)
                    and isinstance(_fb_result[1], dict)):
                fb_candidates, theme_fallback_meta = _fb_result
                _meta_error = theme_fallback_meta.get("error")
                if _meta_error:
                    _fallback_error = str(_meta_error)
                elif not fb_candidates:
                    _fallback_error = "主题兜底未返回有效候选"
            else:
                _fallback_error = "主题兜底返回结构未知"
                theme_fallback_meta = {"error": _fallback_error, "located_count": 0,
                                       "invalid_count": 0, "has_quote": 0,
                                       "filtered_count": 0, "fallback_all": False, "stocks": []}

        if theme_fallback_meta.get("coverage_gap"):
            console.print(f"  [yellow]⚠ 法C：{theme_fallback_meta['coverage_gap']}[/yellow]")

        if deadline is not None and not _fallback_error and fb_candidates:
            candidates = fb_candidates
            # 法C 兜底成功：不再显示"回退全市场规则扫描"，total_stocks 改为法C 报股数
            scan_info["fallback_unfiltered"] = False
            scan_info["_theme_fallback"] = True
            scan_info["total_stocks"] = theme_fallback_meta.get(
                "located_count", len(fb_candidates))
        elif deadline is not None and _fallback_error:
            # F2：有预算的必需兜底未确认——不得拿未过滤原池冒充本主题完整候选。
            console.print(f"  [yellow]本批主题候选未确认：{_fallback_error}[/yellow]")
            console.print("  本次不保存候选快照/历史/报告、不进入深度分析；上次有效扫描保留"
                          "（仅本卡有预算路径收紧，无预算旧语义不变）")
            return
        elif fb_candidates:
            # 无预算旧 fallback 语义保持：成功返回非空名单时沿旧路径替换原池。
            candidates = fb_candidates
            scan_info["fallback_unfiltered"] = False
            scan_info["_theme_fallback"] = True
            scan_info["total_stocks"] = theme_fallback_meta.get(
                "located_count", len(fb_candidates))

    # 候选阶段完成只表示本次必需的初筛/兜底调用均已返回（不证明供应商完整覆盖）；
    # 最后必需调用即使跨过截止，完整非空候选仍可沿原语义保存，deep 则不再开始。
    if not candidates:
        # 给出详细信息帮助用户理解为什么没有结果
        total = scan_info.get("total_stocks", "?")
        after_exclude = scan_info.get("after_exclude", "?")
        console.print(f"\n[yellow]未找到符合条件的股票[/yellow]")
        console.print(f"  过滤过程: 全市场 {total} 只 → 排除ST/停牌/北交所后 {after_exclude} 只", highlight=False)
        if theme_query:
            console.print(f"  主题匹配后: {scan_info.get('after_theme', '?')} 只", highlight=False)
        console.print(f"  规则「{rule_display}」过滤后: 0 只", highlight=False)
        # 法C 兜底也失败的提示
        if theme_fallback_meta is not None:
            if theme_fallback_meta.get("error"):
                console.print(f"  [dim]AI 报股兜底失败: {theme_fallback_meta['error']}[/dim]")
            elif theme_fallback_meta.get("located_count"):
                console.print(f"  [dim]AI 报股 {theme_fallback_meta['located_count']} 只，但无可用行情（停牌/退市/被排除）[/dim]")
            else:
                console.print(f"  [dim]AI 报股兜底：未定位到相关 A 股公司（AI 可能不熟悉该细分领域）[/dim]")
        console.print(f"\n  [dim]可能原因:[/dim]")
        console.print(f"  [dim]1. 当前非交易时段，量比/换手率等实时指标可能为0或无效[/dim]")
        console.print(f"  [dim]2. 筛选条件较严格，可尝试其他规则（如 scan market 低估 或 scan market 超跌）[/dim]")
        console.print(f"  [dim]3. 盘中/盘后数据完整度不同，建议交易时段或收盘后使用[/dim]")
        console.print(f"\n  [dim]可用规则:[/dim]")
        for r in engine.get_available_rules():
            console.print(f"  [dim]  scan market {r['name']:20s} ({r['display_name']}) - {r['description']}[/dim]")
        return

    if scan_info.get("market_query"):
        matched_industries = scan_info.get("matched_industries") or []
        matched_concepts = scan_info.get("matched_concepts") or []
        source_label = {
            "ai": "AI",
            "direct": "直连",
        }.get(scan_info.get("match_source"), "本地")
        if matched_industries:
            console.print(f"  行业匹配({source_label}): {', '.join(matched_industries)}")
        if matched_concepts:
            console.print(f"  概念匹配({source_label}): {', '.join(matched_concepts)}")
        if scan_info.get("fallback_unfiltered"):
            console.print("  [yellow]主题匹配失败，已回退为全市场规则扫描[/yellow]")

    # 法C AI 报股兜底结果提示
    if theme_fallback_meta is not None:
        if theme_fallback_meta.get("error"):
            console.print(f"  [dim]AI 报股兜底失败: {theme_fallback_meta['error']}，保留全市场规则扫描结果[/dim]")
        elif scan_info.get("_theme_fallback"):
            if theme_fallback_meta.get("invalid_count"):
                console.print(f"  [dim]AI 报股丢弃 {theme_fallback_meta['invalid_count']} 只（代码不存在或名称不符）[/dim]")
            if theme_fallback_meta.get("fallback_all"):
                console.print(f"  [yellow]规则过滤 0 只，显示 AI 报股全部 {len(candidates)} 只（主题相关，法C）[/yellow]")
            else:
                console.print(f"  [green]AI 报股 {theme_fallback_meta['located_count']} 只 -> 规则过滤后 {len(candidates)} 只（法C）[/green]")
            for s in theme_fallback_meta.get("stocks", [])[:5]:
                console.print(f"  [dim]  {s['code']} {s['name'][:10]} [{s.get('term','')}] {s.get('why','')[:40]}[/dim]")

    # 展示候选池
    elapsed = scan_info.get("elapsed_seconds", 0)
    console.print(
        f"  初筛: {scan_info.get('total_stocks', '?')}只 → "
        f"[green]{len(candidates)}只[/green] 匹配 "
        f"({elapsed}秒)"
    )

    # 候选股表格
    table = Table(title=f"候选股票池 — {rule_display}", show_lines=False)
    table.add_column("代码", style="cyan", width=8)
    table.add_column("名称", style="white", width=10)
    table.add_column("最新价", justify="right", width=8)
    table.add_column("涨跌幅%", justify="right", width=8)
    table.add_column("换手率%", justify="right", width=8)
    table.add_column("量比", justify="right", width=6)
    table.add_column("振幅%", justify="right", width=6)
    table.add_column("成交额(亿)", justify="right", width=10)

    for c in candidates:
        # 中国股市惯例：涨红跌绿
        change_style = "red" if (c.change_pct or 0) > 0 else "green" if (c.change_pct or 0) < 0 else "white"
        amount_yi = f"{c.amount / 1e8:.1f}" if c.amount else "-"
        table.add_row(
            c.stock_code,
            c.stock_name,
            f"{c.price:.2f}" if c.price else "-",
            f"[{change_style}]{c.change_pct:+.2f}[/{change_style}]" if c.change_pct is not None else "-",
            f"{c.turnover_rate:.2f}" if c.turnover_rate else "-",
            f"{c.volume_ratio:.2f}" if c.volume_ratio else "-",
            f"{c.amplitude:.2f}" if c.amplitude else "-",
            amount_yi,
        )

    console.print(table)

    # v0.8.7 体验重构 Step1：候选池落盘 + 存状态供 #N 快捷接住
    # T05-O：真实消费 ScanSaveResult(snapshot, history, timestamp) 与报告空串，
    # 三项独立报告；只有快照成功才给本批 #N/l all/ba 指引，部分成功不抹成失败。
    _snapshot_ok = False
    try:
        from src.cli.session_state import save_last_scan, persist_scan_report
        _items = []
        for c in candidates:
            _items.append({
                "code": c.stock_code, "name": c.stock_name,
                "price": c.price, "change_pct": c.change_pct,
                "turnover_rate": c.turnover_rate, "volume_ratio": c.volume_ratio,
                "amplitude": c.amplitude,
                "amount_yi": round(c.amount / 1e8, 1) if c.amount else None,
            })
        _cols = [("price", "价"), ("change_pct", "涨跌%"), ("turnover_rate", "换手%"),
                 ("volume_ratio", "量比"), ("amplitude", "振幅%"), ("amount_yi", "额(亿)")]
        _src = f"scan market {rule_display}"
        if theme_fallback_meta and theme_fallback_meta.get("coverage_gap"):
            _src += "（法C覆盖待核）"
        _saved = save_last_scan(_items, _src)
        _snapshot_ok = getattr(_saved, "snapshot", False) is True
        _history_ok = getattr(_saved, "history", False) is True
        _saved_ts = getattr(_saved, "timestamp", "") or ""
        if _snapshot_ok:
            console.print("  [dim]📝 候选快照已保存：本批 #N / l all / ba 指向本次候选初筛名单[/dim]")
        else:
            console.print("  [yellow]候选快照未保存：不要按 #N 或旧名单推断本批；上次有效扫描未被覆盖[/yellow]")
        if _history_ok:
            console.print("  [dim]🧾 候选历史已记录（scan review 可复盘本批）[/dim]")
        else:
            console.print("  [yellow]候选历史未记录：scan review 不含本批（上次历史保留）[/yellow]")
        try:
            _rp = persist_scan_report(_items, _src, columns=_cols, timestamp=_saved_ts)
        except Exception as _re:
            logger.debug(f"scan market 候选报告生成失败（不影响快照/历史事实）: {_re}")
            _rp = ""
        _rp = _rp if isinstance(_rp, str) else ""
        if _rp:
            console.print(f"  [dim]📄 候选报告已生成：{_rp}[/dim]")
        else:
            console.print("  [yellow]候选报告未生成（不影响以上快照/历史事实）[/yellow]")
    except Exception as _e:
        logger.debug(f"scan market 落盘失败（不影响主流程）: {_e}")
        console.print("  [yellow]候选保存异常：快照/历史未确认，不覆盖上次有效扫描；"
                      "不要按旧名单 #N 指引本批[/yellow]")

    # ===== Step 2: 深度分析 =====
    # 已分析的代码集合，支持多轮选择
    analyzed_results = []
    remaining_candidates = list(candidates)  # 可分析的候选股

    # T05-O：候选初筛保存与 deep 终态独立。候选已合法保存后即使截止已到也不撤销；
    # 到期只阻止“开始深度分析/下一只股票”，不把未开始称失败或零分。
    if deep and _expired():
        _n = len(candidates)
        console.print(f"\n  ⏱ 启动预算已到期：候选初筛阶段已返回（{_n} 只），"
                      f"深度分析未开始（0/{_n} 只）")
        if _snapshot_ok:
            console.print("  候选初筛快照已保存（本批 #N / l all / ba 指向初筛名单）；"
                          "深度分析未完成")
        else:
            console.print("  候选快照未保存，不要按旧名单推断本批；深度分析未完成")
        console.print("  未开始深度分析不等于分析失败或零分；可手工重新发起请求"
                      "（不会自动续跑、不是零费用）")
        return

    while remaining_candidates:
        if deep:
            # 自动全量深度分析
            selected_codes = [c.stock_code for c in remaining_candidates]
            console.print(f"\n[bold]自动深度分析 {len(selected_codes)} 只候选股...[/bold]")
            remaining_candidates = []
            if _expired():
                console.print("  ⏱ 启动预算已到期：深度分析标题输出后，本次未开始逐只分析")
                console.print("  候选初筛保存结果不受影响；未开始不等于分析失败或零分；"
                              "可手工重新发起请求（不会自动续跑、不是零费用）")
                return
        else:
            # 两步走：让用户选择
            remaining_display = ", ".join(c.stock_code for c in remaining_candidates[:10])
            if len(remaining_candidates) > 10:
                remaining_display += f" ... 等{len(remaining_candidates)}只"
            console.print(
                f"\n  [dim]待分析: {remaining_display}[/dim]"
            )
            console.print(
                "  [dim]输入代码深度分析(如: 600546 002192) 或 all(全选) 或 q(跳过)[/dim]"
            )
            try:
                choice = input("  > ").strip()
            except (EOFError, KeyboardInterrupt):
                break

            if choice.lower() in ("q", "quit", ""):
                console.print("  跳过剩余深度分析")
                break

            if choice.lower() == "all":
                selected_codes = [c.stock_code for c in remaining_candidates]
                console.print(f"\n  [bold]深度分析 {len(selected_codes)} 只候选股...[/bold]")
                remaining_candidates = []
            else:
                selected_codes = [c.strip() for c in choice.split() if c.strip()]
                # 从剩余候选中移除已选择的
                remaining_candidates = [c for c in remaining_candidates if c.stock_code not in selected_codes]

        if not selected_codes:
            break

        # 执行深度分析
        ranking_config = config.get("ranking", {})
        _deep_kwargs = {
            "stock_codes": selected_codes,
            "candidates": candidates,
            "ai_enabled": ai_enabled,
            "ai_debug": ai_debug,
            "progress_callback": _scan_progress_callback,
            "ranking_config": ranking_config,
        }
        if deep:
            _deep_kwargs["portfolio_risk_profile"] = (config.get("fusion") or {}).get("risk_profile") or {}
        if deadline is not None:
            _deep_kwargs["deadline"] = deadline
        batch_results = engine.deep_analyze(**_deep_kwargs)
        analyzed_results.extend(batch_results)

        # 非自动模式且还有候选，展示本轮结果后继续循环
        if not deep and remaining_candidates:
            _display_scan_deep_results(batch_results)
            console.print(f"\n  [dim]还剩 {len(remaining_candidates)} 只候选股待分析[/dim]")

    # 展示汇总结果
    if analyzed_results:
        _display_scan_deep_results(analyzed_results)


# ── 扫描复盘（v0.8.11，scan review）──────────────────────────────────

# 沪深300 基准日线缓存（当日有效；复盘请求预算 = 指数 1 次/天）
_REVIEW_INDEX_CACHE = Path.home() / ".muyun" / "scan_review_index.json"
# 复盘报告目录（与 scan 报告同目录；模块级常量便于测试重定向）
_REVIEW_REPORT_DIR = Path(__file__).resolve().parents[2] / "分析报告" / "scan"


def _review_index_bars(start_date: str) -> list[dict]:
    """沪深300 日线 [{date: 'YYYY-MM-DD', close: float}]（升序），覆盖 start_date-10 天至今。

    复权口径：baostock adjustflag=3 不复权，与个股快照价/K线兜底同口径。
    当日缓存 ~/.muyun/scan_review_index.json（同日且窗口覆盖时零请求——反爬预算：
    指数 1 请求/天）。失败返回 []（基准列显示 -，不阻断复盘）。
    """
    from datetime import datetime as _dt
    from datetime import timedelta as _td

    fetch_start = (_dt.strptime(start_date, "%Y-%m-%d") - _td(days=10)).strftime("%Y-%m-%d")
    today = _dt.now().strftime("%Y-%m-%d")
    try:
        if _REVIEW_INDEX_CACHE.exists():
            payload = json.loads(_REVIEW_INDEX_CACHE.read_text(encoding="utf-8"))
            rows = payload.get("rows") or []
            if (payload.get("fetched_date") == today
                    and payload.get("start_date", "") <= fetch_start and rows):
                return [r for r in rows if r.get("date", "") >= fetch_start]
    except (OSError, json.JSONDecodeError, ValueError):
        pass
    try:
        from src.core.fear_index.history import _bs_index_kline
        raw = _bs_index_kline("sh.000300", "date,close", fetch_start, today)
        rows = [{"date": r[0], "close": float(r[1])}
                for r in raw if r and len(r) >= 2 and r[0] >= fetch_start]
        if rows:
            try:
                tmp = _REVIEW_INDEX_CACHE.with_suffix(".json.tmp")
                tmp.write_text(json.dumps(
                    {"fetched_date": today, "start_date": fetch_start, "rows": rows},
                    ensure_ascii=False), encoding="utf-8")
                tmp.replace(_REVIEW_INDEX_CACHE)
            except OSError:
                pass
        return rows
    except Exception as e:
        logger.debug(f"沪深300 基准获取失败: {e}")
        return []


def _review_base_from_kline(code: str, scan_date: str, df_cache: dict):
    """K线兜底：取 ≤ scan_date 的最后一根日线收盘（不复权，与扫描快照价同口径）。

    供缺落盘价的 items（bz scan 系）用；周末/节假日扫描自动落到上一交易日。
    df_cache 缓存 {code: DataFrame|None}——None 表示已试过且无数据（停牌/退市/
    新股），同日重复复盘直接命中磁盘缓存零请求。窗口内分红除权影响极小，注释备查。
    """
    from datetime import datetime as _dt
    from datetime import timedelta as _td

    if code not in df_cache:
        try:
            from src.data.akshare_client import AKShareClient
            start = (_dt.strptime(scan_date, "%Y-%m-%d") - _td(days=10)).strftime("%Y%m%d")
            end = _dt.now().strftime("%Y%m%d")
            df = AKShareClient.get_historical_kline(
                code, period="daily", adjust=None,
                start_date=start, end_date=end, retry=1)
            df_cache[code] = df if df is not None and not df.empty else None
        except Exception as e:
            logger.debug(f"复盘K线兜底失败 {code}: {e}")
            df_cache[code] = None
    df = df_cache.get(code)
    if df is None:
        return None
    date_col = "日期" if "日期" in df.columns else "date"
    close_col = "收盘" if "收盘" in df.columns else "close"
    if date_col not in df.columns or close_col not in df.columns:
        return None
    try:
        bars = df[df[date_col].astype(str).str[:10] <= scan_date]
        if bars.empty:
            return None
        v = bars.iloc[-1][close_col]
        return float(v) if v else None
    except (ValueError, TypeError, KeyError):
        return None


# ── review 纯计算（M4，plan/ADR-03 第一批）─────────────────────
# 实现已提取到 src/core/review.py（无 IO，CLI/chat 可共享）；此处保留旧下划线名
# 兼容导出——tests 直接引用 cli_main._sparkline 等，既有调用点/patch 点不迁移。
# 注意：_curve_spark 内部的 sparkline 调用走 src.core.review 命名空间，
# 拦截它需 patch core 模块（patch cli_main._sparkline 只影响这里的直接调用点）。
from src.core.review import (   # noqa: E402
    bench_path as _bench_path,
    bench_point as _bench_point_core,
    compute_chg_excess as _compute_chg_excess_core,
    curve_spark as _curve_spark,
    offset_curve as _offset_curve,
    review_path as _review_path,
    sparkline as _sparkline,
)


def scan_review(days: int = 7):
    """扫描复盘（v0.8.11）：核对近 N 天扫描历史每只票「扫描价→现价」的累计涨跌与
    逐日走势（迷你曲线 + 报告存全量数值），验证 bz scan / scan market 选股的准确性。

    反爬预算：批量实时行情 1 轮（≤60只/请求，全部票合并去重）+ 逐票日线各 1 次
    （覆盖全窗口；A股历史无批量接口，逐票一次拉齐即下限；kline_cache 当日磁盘缓存，
    同日重复复盘零请求）+ 沪深300 日线 1 次（当日缓存）。当天扫描不进统计。
    """
    from datetime import datetime as _dt
    from statistics import median
    from src.cli import session_state
    from src.data.akshare_client import AKShareClient

    days = max(1, min(90, int(days or 7)))
    today_str = _dt.now().strftime("%Y-%m-%d")
    records = session_state.get_scan_history(days=days)
    pending = [r for r in records if (r.get("timestamp") or "")[:10] >= today_str]
    records = [r for r in records if (r.get("timestamp") or "")[:10] < today_str]

    # 近 N 天没有可评估记录但历史里有更早的 → 自动扩大到全部历史（导入的旧记录往往
    # 超出默认窗口，不该让用户对着空输出猜；代价只是复盘更多票，成本行会如实汇报）
    auto_widened = False
    if not records:
        _all = [r for r in session_state.get_scan_history()
                if (r.get("timestamp") or "")[:10] < today_str]
        if _all:
            records = _all
            auto_widened = True

    scope_label = f"近 {days} 天"
    if auto_widened:
        earliest_all = min((r.get("timestamp") or "")[:10]
                           for r in records if r.get("timestamp"))
        scope_label = f"全部历史，最早 {earliest_all}"
        console.print(f"\n[bold cyan]📋 扫描复盘（{scope_label}）[/bold cyan]")
        console.print(f"  [dim]近 {days} 天没有可复盘的扫描，已自动扩大到全部 {len(records)} 条历史"
                      f"（想收紧窗口用天数参数，如 scan review 30）[/dim]")
    else:
        console.print(f"\n[bold cyan]📋 扫描复盘（{scope_label}）[/bold cyan]")
    if pending:
        console.print(f"  [dim]另有 {len(pending)} 条今日扫描，待满 1 个交易日后可复盘[/dim]")
    if not records:
        console.print("  [yellow]还没有可复盘的扫描历史[/yellow]"
                      "（扫描历史从 v0.8.11 开始累积，旧报告可先 scan review import 导入；"
                      "跑 bz scan <主题> 或 scan market [规则]，隔天再来 scan review）")
        return

    # 收集可评估记录的去重 codes（保持首现顺序）与每票最早扫描日（日线窗口锚点）
    codes: list = []
    code_first_scan: dict = {}
    for rec in records:
        scan_date = (rec.get("timestamp") or "")[:10]
        for it in rec.get("items") or []:
            code = (it or {}).get("code")
            if not code:
                continue
            if code not in codes:
                codes.append(code)
            prev = code_first_scan.get(code)
            if scan_date and (prev is None or scan_date < prev):
                code_first_scan[code] = scan_date

    # 1) 批量实时行情（收盘后即为今日收盘价）
    quotes: dict = {}
    if codes:
        try:
            quotes = AKShareClient.get_realtime_quotes(codes)
        except Exception as e:
            logger.debug(f"复盘批量行情失败: {e}")
    if not quotes:
        console.print("  [yellow]行情获取失败（数据源慢或不可用），本次无法复盘涨跌，稍后重试[/yellow]")
        return

    # 2) 基准：沪深300 同窗日线（当日缓存；窗口含 10 天缓冲，兼容周末扫描日）
    earliest = min(((r.get("timestamp") or "")[:10] for r in records if r.get("timestamp")),
                   default=today_str)
    bench_rows = _review_index_bars(earliest)
    bench_last = bench_rows[-1]["close"] if bench_rows else None

    # 3) 全部票的日线序列预热（走势列 + 缺价兜底共用；kline_cache 当日缓存
    #    → 同日重复复盘零请求；旧→新遍历保证窗口从最早扫描日起一次拉齐）
    df_cache: dict = {}   # {code: DataFrame|None}
    for code in codes:
        _review_base_from_kline(code, code_first_scan.get(code) or earliest, df_cache)

    def _bench_point(scan_date: str):
        """(基准锚点收盘, 同窗涨跌%)；基准缺失返回 (None, None)。（M4 第二批收敛至 core）"""
        return _bench_point_core(bench_rows, bench_last, scan_date)

    # 4) 逐条记录评估（旧→新，收在最近的扫描上）；路径收集后循环外统一算整体走势曲线
    # 观察池交叉标注：在池股在「池」列打标（观察池与复盘互相看见）
    try:
        pool_codes = {it.get("code") for rec in session_state.get_watch_active()
                      for it in (rec.get("items") or []) if it.get("code")}
    except Exception as e:
        logger.debug(f"观察池读取失败(不影响复盘): {e}")
        pool_codes = set()
    all_chgs: list = []
    all_excess: list = []
    all_bench: list = []
    all_paths: list = []
    bench_paths: list = []
    total_missing = 0
    source_stats: dict = {}   # C5：按扫描方法分组（key=source）
    md = [f"# 扫描复盘 - {scope_label}", "",
          f"> 生成时间：{_dt.now().strftime('%Y-%m-%d %H:%M:%S')}"
          + (f"｜基准沪深300 截至 {bench_rows[-1]['date']}" if bench_rows else "｜基准缺失"), ""]

    for rec in reversed(records):
        ts = (rec.get("timestamp") or "")[:16].replace("T", " ")
        src = rec.get("source") or "?"
        scan_date = (rec.get("timestamp") or "")[:10]
        # 落盘时间 + 距今天数：看走势时先知道"被选中多久了"
        try:
            _n_days = (_dt.now() - _dt.strptime(scan_date, "%Y-%m-%d")).days
            days_tag = f"，距今 {_n_days} 天" if _n_days > 0 else ""
        except ValueError:
            days_tag = ""
        items = [it for it in (rec.get("items") or [])
                 if isinstance(it, dict) and it.get("code")]
        rec_title = f"{src}（{ts} 落盘{days_tag}，{len(items)} 只）"
        bench_base, bench_chg = _bench_point(scan_date)
        if bench_chg is not None:
            all_bench.append(bench_chg)

        rows = []
        for it in items:
            code = it["code"]
            price = it.get("price")
            if isinstance(price, (int, float)) and price > 0:
                base = float(price)
            else:
                base = _review_base_from_kline(code, scan_date, df_cache)
            q = quotes.get(code) or {}
            try:
                latest = float(q.get("price")) if q.get("price") else None
            except (TypeError, ValueError):
                latest = None
            chg, excess = _compute_chg_excess_core(base, latest, bench_chg)
            path = _review_path(code, scan_date, base, latest, df_cache, today_str)
            rows.append({"code": code, "name": str(it.get("name") or "")[:10],
                         "base": base, "latest": latest, "chg": chg, "excess": excess,
                         "path": path})
        # 路径收集（曲线在循环后用 _offset_curve 统一聚合）；基准同窗路径同构
        all_paths.extend(r["path"] for r in rows)
        bp = _bench_path(bench_base, bench_rows, scan_date)
        if bp:
            bench_paths.append(bp)

        chgs = [r["chg"] for r in rows if r["chg"] is not None]
        excesses = [r["excess"] for r in rows if r["excess"] is not None]
        missing = len(rows) - len(chgs)
        total_missing += missing
        all_chgs.extend(chgs)
        all_excess.extend(excesses)
        # C5：按扫描方法（source）分组累计——哪种筛选方式在随后几日有真实优势
        try:
            _src_key = (src or "?").split("（")[0].strip() or "?"
            _g = source_stats.setdefault(_src_key, {"n": 0, "chgs": [], "excesses": [], "missing": 0})
            _g["n"] += 1
            _g["chgs"].extend(chgs)
            _g["excesses"].extend(excesses)
            _g["missing"] += missing
        except Exception as e:
            logger.debug(f"C5 分组统计失败(不影响复盘): {e}")

        # 表格（涨红跌绿；按涨跌降序，无行情垫底）
        table = Table(title=rec_title, show_lines=False)
        table.add_column("代码", style="cyan", width=8)
        table.add_column("名称", width=10, overflow="fold")
        table.add_column("扫描价", justify="right", width=8)
        table.add_column("现价", justify="right", width=8)
        table.add_column("涨跌%", justify="right", width=8)
        table.add_column("超额%", justify="right", width=8)
        table.add_column("池", justify="center", width=4)
        table.add_column("走势", justify="center", width=10)
        for r in sorted(rows, key=lambda x: (x["chg"] is None, -(x["chg"] or 0))):
            if r["chg"] is None:
                chg_s = "[dim]-[/dim]"
            else:
                st = "red" if r["chg"] > 0 else "green" if r["chg"] < 0 else "white"
                chg_s = f"[{st}]{r['chg']:+.2f}[/{st}]"
            if r["excess"] is None:
                ex_s = "-"
            else:
                st = "red" if r["excess"] > 0 else "green" if r["excess"] < 0 else "white"
                ex_s = f"[{st}]{r['excess']:+.2f}[/{st}]"
            # 走势迷你曲线：涨红跌绿，无行情但有点位则淡显
            sp = _sparkline([v for _, v in r["path"]])
            if r["chg"] is not None:
                st = "red" if r["chg"] > 0 else "green" if r["chg"] < 0 else "white"
                sp = f"[{st}]{sp}[/{st}]"
            elif r["path"]:
                sp = f"[dim]{sp}[/dim]"
            table.add_row(
                r["code"], r["name"] or "-",
                f"{r['base']:.2f}" if r["base"] else "-",
                f"{r['latest']:.2f}" if r["latest"] else "无行情",
                chg_s, ex_s,
                "[cyan]✓[/cyan]" if r["code"] in pool_codes else "",
                sp)
        console.print(table)

        if chgs:
            ups = sum(1 for c in chgs if c > 0)
            beat = (f"{sum(1 for e in excesses if e > 0)}/{len(excesses)}"
                    if excesses else "-")
            bench_s = f"{bench_chg:+.2f}%" if bench_chg is not None else "-"
            sub = (f"  小计: {ups}涨{len(chgs) - ups}跌"
                   f" 平均 {sum(chgs) / len(chgs):+.2f}% 中位 {median(chgs):+.2f}%"
                   f" ｜ 同期沪深300 {bench_s} ｜ 跑赢基准 {beat}")
            if missing:
                sub += f" ｜ [dim]{missing} 只无行情未计入[/dim]"
            console.print(sub)
            md.append(f"## {src}（{ts} 落盘{days_tag}，{len(items)} 只）")
            md.append("")
            md.append("| 代码 | 名称 | 扫描价 | 现价 | 涨跌% | 超额% |")
            md.append("|---|---|---|---|---|---|")
            for r in rows:
                base_v = f"{r['base']:.2f}" if r["base"] else "-"
                latest_v = f"{r['latest']:.2f}" if r["latest"] else "无行情"
                chg_v = f"{r['chg']:+.2f}" if r["chg"] is not None else "-"
                ex_v = f"{r['excess']:+.2f}" if r["excess"] is not None else "-"
                md.append(f"| {r['code']} | {r['name'] or '-'} | "
                          f"{base_v} | {latest_v} | {chg_v} | {ex_v} |")
            # 逐日走势全量数值（控制台只放迷你曲线，数字落报告）
            path_rows = [r for r in rows if len(r["path"]) >= 2]
            if path_rows:
                md.append("")
                md.append("### 逐日走势")
                md.append("")
                for r in path_rows:
                    seq = " → ".join(f"{lbl} {v:.2f}" for lbl, v in r["path"])
                    cum = f"{r['chg']:+.2f}%" if r["chg"] is not None else "累计-"
                    md.append(f"- {r['code']} {r['name'] or '-'}：{seq}（累计 {cum}）")
            if missing:
                md.append(f"")
                md.append(f"（{missing} 只无行情，未计入小计）")
            md.append("")

    # 汇总
    cohort_curve = _offset_curve(all_paths)     # 整体走势：观察池命令复用同一实现
    bench_curve = _offset_curve(bench_paths)
    console.print(f"\n[bold]汇总（{len(records)} 条扫描，{len(all_chgs)} 只次有行情"
                  + (f"，{total_missing} 只次无行情未计入" if total_missing else "") + "）[/bold]")
    if all_chgs:
        ups = sum(1 for c in all_chgs if c > 0)
        ratio = ups / len(all_chgs) * 100
        avg = sum(all_chgs) / len(all_chgs)
        verdict = "整体跑赢基准" if all_excess and sum(all_excess) > 0 else (
            "整体略输基准" if all_excess else "")
        ex_s = (f"，平均超额 {sum(all_excess) / len(all_excess):+.2f}pp（{verdict}）"
                if all_excess else "")
        console.print(f"  {ups} 涨 {len(all_chgs) - ups} 跌（上涨占比 {ratio:.0f}%），"
                      f"平均 {avg:+.2f}%{ex_s}")

        # 整体走势曲线（各票按扫描日后第 k 个交易日对齐的累计涨幅均值 vs 基准同窗）
        if len(cohort_curve) > 1:
            c_st = "red" if avg > 0 else "green" if avg < 0 else "white"
            bench_all = sum(all_bench) / len(all_bench) if all_bench else None
            bench_part = (f" ｜ 沪深300 [dim]{_curve_spark(bench_curve)}[/dim]"
                          f"[dim] {bench_all:+.2f}%[/dim]" if bench_all is not None else "")
            console.print(f"  整体走势（{earliest}→{today_str}，按交易日对齐）：扫描组 [{c_st}]"
                          f"{_curve_spark(cohort_curve)}[/][{c_st}] {avg:+.2f}%[/]"
                          + bench_part)
        console.print(f"  [dim]上涨占比与平均超额是扫描质量的直接标尺：多次复盘持续为正，"
                      f"说明该规则的选股在随后几日有真实优势[/dim]")

        # C5：按扫描方法分组统计——哪种筛选方式在随后几日有真实优势（口径全透明）
        if len(source_stats) > 1 or (len(source_stats) == 1 and len(records) > 1):
            console.print(f"\n  [bold]按扫描方法分组[/bold]（同股多次扫描按只次独立计，"
                          f"基准=各自扫描日同窗沪深300；缺口已剔除）")
            _st = Table(show_lines=False)
            _st.add_column("扫描方法", overflow="fold")
            _st.add_column("只次", justify="right", width=6)
            _st.add_column("胜率", justify="right", width=8)
            _st.add_column("平均涨跌", justify="right", width=9)
            _st.add_column("平均超额", justify="right", width=9)
            _st.add_column("无行情", justify="right", width=6)
            for _src_key in sorted(source_stats):
                _g = source_stats[_src_key]
                _cs = _g["chgs"]
                if not _cs:
                    _st.add_row(_src_key, str(len(_cs) + _g["missing"]), "-", "-", "-", str(_g["missing"]))
                    continue
                _ups = sum(1 for c in _cs if c > 0)
                _wr = f"{_ups / len(_cs) * 100:.0f}%"
                _avg = f"{sum(_cs) / len(_cs):+.2f}%"
                _ex = f"{sum(_g['excesses']) / len(_g['excesses']):+.2f}pp" if _g["excesses"] else "-"
                _st.add_row(_src_key, str(len(_cs)), _wr, _avg, _ex, str(_g["missing"]))
            console.print(_st)
            console.print(f"  [dim]分组口径：只次=每条扫描里的每只票各计一次；样本少（<10 只次）的分组只看方向不下结论[/dim]")

        md.append(f"## 汇总")
        md.append("")
        md.append(f"- {len(records)} 条扫描，{len(all_chgs)} 只次有行情，"
                  f"{ups} 涨 {len(all_chgs) - ups} 跌（上涨占比 {ratio:.0f}%），平均 {avg:+.2f}%{ex_s}")
        if len(cohort_curve) > 1:
            curve_s = " → ".join(f"k{k}:{cohort_curve[k]:+.2f}%" for k in sorted(cohort_curve))
            md.append(f"- 整体走势（{earliest}→{today_str}，按交易日对齐的累计涨幅均值）：{curve_s}")
        if len(source_stats) > 1 or (len(source_stats) == 1 and len(records) > 1):
            md.append("")
            md.append("## 按扫描方法分组")
            md.append("")
            md.append("| 扫描方法 | 只次 | 胜率 | 平均涨跌 | 平均超额 | 无行情 |")
            md.append("|---|---|---|---|---|---|")
            for _src_key in sorted(source_stats):
                _g = source_stats[_src_key]
                _cs = _g["chgs"]
                if not _cs:
                    md.append(f"| {_src_key} | {len(_cs) + _g['missing']} | - | - | - | {_g['missing']} |")
                    continue
                _ups = sum(1 for c in _cs if c > 0)
                _wr = f"{_ups / len(_cs) * 100:.0f}%"
                _avg = f"{sum(_cs) / len(_cs):+.2f}%"
                _ex = f"{sum(_g['excesses']) / len(_g['excesses']):+.2f}pp" if _g["excesses"] else "-"
                md.append(f"| {_src_key} | {len(_cs)} | {_wr} | {_avg} | {_ex} | {_g['missing']} |")
            md.append("")
            md.append("> 口径：同股多次扫描按只次独立计；基准=各自扫描日同窗沪深300；样本 <10 只次的分组只看方向不下结论")
        md.append("")
    else:
        console.print("  [yellow]所有标的均无行情数据，无法统计[/yellow]")
        md.append("## 汇总")
        md.append("")
        md.append("- 所有标的均无行情数据，无法统计")

    # 落盘 markdown（复用 scan 报告目录，方便回看）
    try:
        _REVIEW_REPORT_DIR.mkdir(parents=True, exist_ok=True)
        path = _REVIEW_REPORT_DIR / f"review_{_dt.now().strftime('%Y-%m-%d_%H-%M')}.md"
        path.write_text("\n".join(md), encoding="utf-8")
        console.print(f"  [dim]📝 复盘报告已存：{path}[/dim]")
    except OSError as e:
        logger.debug(f"复盘报告落盘失败: {e}")

    # 请求开销透明行（反爬设计：批量按 60只/请求向上取整 + 逐票日线当日缓存 + 指数 1 次/天）
    kline_cnt = sum(1 for v in df_cache.values() if v is not None)
    batch_rounds = -(-len(codes) // 60) if codes else 0   # ceil，>60 只时如实报多轮
    cost = f"  [dim]本次请求：行情批量 {batch_rounds} 轮（60只/请求）"
    if kline_cnt:
        cost += f" + 逐票日线 {kline_cnt} 只（已入磁盘缓存，同日重复复盘零请求）"
    if bench_rows:
        cost += f" + 沪深300 日线 1 次（当日缓存）"
    console.print(cost + "[/dim]")


def scan_review_import():
    """把落盘扫描报告（分析报告/scan/*.md）导入 scan_history.jsonl。

    旧格式（v0.8.7~v0.8.13，文件名分钟精度）：文件名前缀 YYYY-MM-DD_HH-MM 即扫描
    时间（秒补 :00），保留原分钟语义，并按「分钟+来源」粒度查重（live 秒级历史
    中的同一扫描必须命中，不得重复导入）；新格式（v0.8.14+，文件名秒级）：正文
    「> 时间：」为精确扫描时间，按精确 (时间, 来源) 查重。同批内成功追加才把键
    加入已知集合——同批重复文件不重入、追加失败可重试。review_*.md 复盘报告
    不是扫描记录，跳过。
    """
    import re as _re
    from src.cli import session_state

    if not _REVIEW_REPORT_DIR.exists():
        console.print("  [yellow]没有历史扫描报告目录（分析报告/scan/），无从导入[/yellow]")
        return
    files = sorted(p for p in _REVIEW_REPORT_DIR.glob("*.md")
                   if not p.name.startswith("review_"))
    if not files:
        console.print("  [yellow]没有可导入的旧扫描报告[/yellow]（review_*.md 是复盘报告，自动跳过）")
        return

    # 复合键集合（M3，v0.8.14）：原 {分钟: 来源} dict 同分钟多来源互相覆盖，
    # 会导致重复执行时把第一个来源再导入一遍。
    # 查重分粒度（监督审查 P1 修复）：旧格式文件只有分钟精度，必须按分钟粒度查重
    # ——v0.8.11~13 的 live 扫描历史是秒级 timestamp，精确键匹配会让分钟文件
    # 永不命中而重复导入；新格式有精确时间，按精确键查重。同分钟多来源由
    # 键里的 source 区分，不会互相覆盖。
    _hist = session_state.get_scan_history()
    known_precise = {(r.get("timestamp") or "", (r.get("source") or "")) for r in _hist}
    known_minute = {(t[:16], s) for t, s in known_precise}
    head_re = _re.compile(r"^### (\d+)\. (\S+) (.*)$")
    kv_re = _re.compile(r"^- ([A-Za-z_][A-Za-z_0-9]*): (.*)$")
    title_re = _re.compile(r"^# 扫描结果 - (.+)$")
    time_re = _re.compile(r"^> 时间：(\d{4}-\d{2}-\d{2}) (\d{2}:\d{2}:\d{2})\s*$")
    new_name_re = _re.compile(r"^\d{4}-\d{2}-\d{2}_\d{2}-\d{2}-\d{2}_")

    imported = skipped_files = skipped_recs = bad_files = 0
    for p in files:
        try:
            lines = p.read_text(encoding="utf-8").splitlines()
        except (OSError, UnicodeDecodeError):
            bad_files += 1
            continue
        src_line = next((title_re.match(l) for l in lines if title_re.match(l)), None)
        if src_line is None:
            bad_files += 1
            continue
        source = src_line.group(1).strip()
        if new_name_re.match(p.name):
            # 新格式（v0.8.14+）：正文「> 时间：」是精确扫描时间，精确键查重
            tl = next((time_re.match(l) for l in lines if time_re.match(l)), None)
            if tl is None:
                bad_files += 1
                continue
            timestamp = f"{tl.group(1)}T{tl.group(2)}"
            key, is_new_format = (timestamp, source), True
        else:
            # 旧格式：文件名时间戳 YYYY-MM-DD_HH-MM_<安全化来源>.md（分钟语义）
            m = _re.match(r"^(\d{4}-\d{2}-\d{2})_(\d{2}-\d{2})_", p.name)
            if m is None:
                bad_files += 1
                continue
            timestamp = f"{m.group(1)}T{m.group(2).replace('-', ':')}:00"
            key, is_new_format = (timestamp[:16], source), False
        if key in (known_precise if is_new_format else known_minute):
            skipped_recs += 1
            continue

        # 解析「## 明细」段：### 序号. 代码 名称 + 若干「- 字段: 值」
        items, cur = [], None
        in_detail = False
        for line in lines:
            if line.strip() == "## 明细":
                in_detail = True
                continue
            if not in_detail:
                continue
            hm = head_re.match(line.strip())
            if hm:
                cur = {"code": hm.group(2), "name": hm.group(3).strip()}
                items.append(cur)
                continue
            if cur is None:
                continue
            kv = kv_re.match(line.strip())
            if kv:
                key_, raw = kv.group(1), kv.group(2).strip()
                if key_ in ("code", "name"):
                    continue
                try:
                    cur[key_] = float(raw) if raw not in ("None", "") else None
                except ValueError:
                    cur[key_] = raw
            elif not line.strip():
                cur = None
        if not items:
            bad_files += 1
            continue
        if session_state.append_scan_history(items, source, timestamp=timestamp):
            imported += 1
            # 成功追加才入集合：同批重复文件不重入、失败可重试（两个粒度同步维护）
            known_precise.add((timestamp, source))
            known_minute.add((timestamp[:16], source))
        else:
            skipped_files += 1

    console.print(f"\n[bold cyan]📥 旧扫描报告导入[/bold cyan]")
    console.print(f"  导入 {imported} 条，已存在跳过 {skipped_recs} 条"
                  + (f"，无法解析 {bad_files} 个" if bad_files else "")
                  + (f"，写入失败 {skipped_files} 条" if skipped_files else ""))
    if imported:
        console.print(f"  [green]✓ 完成。跑 scan review 即可复盘这些历史扫描[/green]")
    else:
        console.print("  [dim]没有新增记录（全部已导入或无法解析）[/dim]")


# ── 运行诊断（v0.8.16，plan/ M6）───────────────────────────────
_DOCTOR_SETTINGS_LOCAL = Path(__file__).resolve().parents[2] / "configs" / "settings.local.yaml"

# (import名, 显示名)：诊断逐项 find_spec，缺失如实标注（import 名与包名不同的在此映射）
_DOCTOR_DEPS = [
    ("yaml", "pyyaml"), ("pydantic", "pydantic"), ("rich", "rich"),
    ("pandas", "pandas"), ("numpy", "numpy"), ("matplotlib", "matplotlib"),
    ("akshare", "akshare"), ("baostock", "baostock"), ("efinance", "efinance"),
    ("curl_cffi", "curl_cffi"), ("openai", "openai"),
    ("faiss", "faiss-cpu"), ("sentence_transformers", "sentence-transformers"),
    ("jieba", "jieba"), ("sklearn", "scikit-learn"),
    ("textual", "textual"), ("flask", "flask"),
]


def doctor():
    """运行诊断（v0.8.16，plan/ M6）：只读零 AI 的环境体检。

    解释器 / 核心依赖 / 配置存在性 / ~/.muyun 状态与缓存 / RAG 知识库 / 报告目录，
    缺失项如实标注「未生成/缺失」不崩溃。
    安全红线：settings.local.yaml 只报存在性，内容（API key）绝不回显。
    """
    from importlib.util import find_spec
    from datetime import datetime as _dt
    import time as _time
    _t0 = _time.perf_counter()

    console.print(f"\n[bold cyan]🩺 运行诊断[/bold cyan]（只读，零 AI 零网络）")

    # ── 解释器 ──
    in_venv = sys.prefix != getattr(sys, "base_prefix", sys.prefix)
    console.print(f"\n[bold]① 解释器[/bold]")
    console.print(f"  Python: [cyan]{sys.version.split()[0]}[/cyan]  "
                  f"{'(项目 .venv)' if in_venv else '(系统环境，建议用项目 .venv)'}")
    console.print(f"  路径: {sys.executable}")

    # ── 核心依赖 ──
    console.print(f"\n[bold]② 核心依赖[/bold]")
    from importlib.metadata import version as _pkg_version
    missing = []
    for mod_name, disp in _DOCTOR_DEPS:
        spec = find_spec(mod_name)
        if spec is None:
            missing.append(disp)
            console.print(f"  [red]✗ {disp}: 缺失[/red]")
        else:
            # 版本走包元数据（不 import 模块——重依赖导入慢且可能带告警副作用）
            try:
                ver = f" {_pkg_version(disp)}"
            except Exception:
                ver = ""
            console.print(f"  ✓ {disp}{ver}")
    if missing:
        console.print(f"  [yellow]缺失 {len(missing)} 项——按 README「依赖安装」补装"
                      f"（pip install -r requirements.txt）[/yellow]")

    # ── 配置 ──
    repo = Path(__file__).resolve().parents[2]
    console.print(f"\n[bold]③ 配置[/bold]")
    settings_yml = repo / "configs" / "settings.yaml"
    console.print(f"  configs/settings.yaml: "
                  + ("✓ 存在" if settings_yml.exists() else "[red]✗ 缺失（无法启动）[/red]"))
    # 安全红线：本地覆盖文件只报存在性，内容（API key）绝不回显
    if _DOCTOR_SETTINGS_LOCAL.exists():
        console.print(f"  configs/settings.local.yaml: ✓ 已配置（内容不回显）")
    else:
        console.print(f"  configs/settings.local.yaml: 未创建"
                      f"（API key 须配在 settings.yaml / 环境变量 / 此文件三者之一，"
                      f"否则 AI 调节/评分不可用；参照 settings.local.yaml.example）")
    scan_rules = repo / "src" / "scanner" / "scan_rules.yaml"
    console.print(f"  src/scanner/scan_rules.yaml: "
                  + ("✓ 存在" if scan_rules.exists() else "[red]✗ 缺失（扫描不可用）[/red]"))
    # C3：AI 配置透明（provider/model 非密钥，可显示；api_key 绝不回显）
    try:
        from src.config import load_config as _lc
        _ai_cfg = (_lc().get("ai") or {})
        _prov = _ai_cfg.get("provider", "deepseek")
        _model = _ai_cfg.get("model", "")
        _has_key = bool(_ai_cfg.get("api_key"))
        console.print(f"  AI 配置: provider={_prov}"
                      + (f" model={_model}" if _model else "")
                      + (f"，api_key {'已配置' if _has_key else '未在此文件配置（可能走 local/环境变量）'}"))
    except Exception as e:
        console.print(f"  [yellow]AI 配置读取失败: {type(e).__name__}[/yellow]")

    # ── 状态目录 ~/.muyun ──
    state = Path.home() / ".muyun"
    console.print(f"\n[bold]④ 状态目录[/bold] {state}")
    if not state.exists():
        console.print(f"  [yellow]目录不存在（全新环境）——首次扫描/分析后自动生成[/yellow]")
    else:
        def _count(p, pattern="*"):
            try:
                return sum(1 for _ in p.glob(pattern))
            except OSError:
                return -1
        rows = [
            ("last_scan.json（#N 接续）", state / "last_scan.json", None),
            ("scan_history.jsonl（复盘历史）", state / "scan_history.jsonl", None),
            ("watchlist.jsonl（观察池）", state / "watchlist.jsonl", None),
            ("deep_analyzed.json（l all 去重）", state / "deep_analyzed.json", None),
            ("analysis_evidence.jsonl（分析证据）", state / "analysis_evidence.jsonl", None),
            ("batch_tasks.json（批量任务账本）", state / "batch_tasks.json", None),
            ("benzong_cache/（评分缓存）", state / "benzong_cache", "*"),
            ("kline_cache/（日线当日缓存）", state / "kline_cache", "*"),
            ("news_cache/（个股新闻当日缓存）", state / "news_cache", "*"),
            ("fear_index/（恐慌指数快照）", state / "fear_index", "**"),
        ]
        for label, p, pat in rows:
            if not p.exists():
                console.print(f"  {label}: 未生成")
                continue
            if pat is None:
                try:
                    n = sum(1 for _ in p.open(encoding="utf-8")) if p.suffix in (".jsonl",) else "✓"
                except OSError:
                    n = "✓"
                extra = ""
                if label.startswith("analysis_evidence"):
                    # C3：证据静默失败的可诊断化——末条距今提示（监督员批 2 建议）
                    try:
                        last_line = [l for l in p.open(encoding="utf-8") if l.strip()][-1]
                        last_ts = json.loads(last_line).get("ts", "")
                        age_h = (_dt.now() - _dt.fromisoformat(last_ts)).total_seconds() / 3600
                        extra = f"，末条距今 {age_h:.0f} 小时"
                    except Exception:
                        pass
                console.print(f"  {label}: ✓" + (f"（{n} 行{extra}）" if isinstance(n, int) else extra))
            else:
                pat2 = "**/*" if pat == "**" else pat
                n = _count(p, pat2)
                size_mb = 0.0
                try:
                    size_mb = sum(f.stat().st_size for f in p.rglob("*") if f.is_file()) / 1e6
                except OSError:
                    pass
                size_s = f"，{size_mb:.1f} MB" if size_mb >= 0.1 else ""
                console.print(f"  {label}: ✓（{n} 个文件{size_s}）" if n >= 0 else f"  {label}: 读取失败")

    # ── RAG 知识库 ──
    console.print(f"\n[bold]⑤ RAG 知识库[/bold]")
    kb = repo / "投资策略（持续更新）"
    if kb.exists():
        try:
            n_docs = sum(1 for p in kb.rglob("*") if p.suffix.lower() in (".txt", ".md"))
            console.print(f"  知识库文档: ✓（{n_docs} 个 txt/md）")
        except OSError as e:
            console.print(f"  [yellow]知识库目录读取失败（不影响分析主流程）: {e}[/yellow]")
    else:
        console.print(f"  [yellow]知识库目录缺失（RAG 检索降级，bz 不受影响）[/yellow]")
    idx = repo / "knowledge"
    if idx.exists():
        console.print(f"  knowledge/: ✓（索引目录存在）")
    else:
        console.print(f"  [yellow]knowledge/ 索引缺失——启动时自动重建（首次较慢）[/yellow]")

    # ── 报告目录 ──
    rpt = repo / "分析报告" / "scan"
    if rpt.exists():
        try:
            n_md = sum(1 for p in rpt.glob("*.md"))
            console.print(f"\n[bold]⑥ 报告目录[/bold] ✓（分析报告/scan：{n_md} 份 md）")
        except OSError as e:
            console.print(f"\n[bold]⑥ 报告目录[/bold] [yellow]读取失败: {e}[/yellow]")
    else:
        console.print(f"\n[bold]⑥ 报告目录[/bold] 未生成（首次扫描/复盘后出现）")

    console.print(f"\n  [dim]诊断时间: {_dt.now().strftime('%Y-%m-%d %H:%M:%S')}"
                  f"｜体检耗时 {(_time.perf_counter() - _t0) * 1000:.0f} ms"
                  f"｜只读体检，不改任何状态[/dim]\n")


def _bz_industry_sources_line(bz_score) -> str:
    """C6：行业景气来源摘要行（rich）。来源列表抽取下沉 draft_prep，文案不变。"""
    from src.core.trade_plan.draft_prep import industry_sources_from_score
    srcs = industry_sources_from_score(bz_score)
    if not srcs:
        return ""
    return "   [dim]行业景气来源: " + "；".join(srcs) + "[/dim]"


def _industry_sources_rich_line(sources) -> str:
    if not sources:
        return ""
    return "   [dim]行业景气来源: " + "；".join(sources) + "[/dim]"


def _diff_change_text(d: dict) -> str:
    """diff 结果 → 紧凑变化清单文本（AI 解读的输入；只给事实不给解读）。"""
    lines = []
    for field, label, fmt in (("price", "价格", "{:.2f}"), ("score", "评分", "{:.3f}"),
                              ("target_weight", "目标仓位", "{:.0%}")):
        ch = d["changes"].get(field)
        if ch:
            if len(ch) == 4:
                proto = ch[3] or {}
                lines.append(f"{label}: 口径不同，数值不可比"
                             f"（{proto.get('old_protocol')} → {proto.get('new_protocol')}）")
                continue
            a, b, delta = ch
            lines.append(f"{label}: {fmt.format(a)} → {fmt.format(b)}")
    for field, label in (("decision", "决策"), ("position_action", "仓位动作"), ("sell_path", "卖出路径"),
                         ("desired_action", "建议动作"), ("execution_status", "执行状态")):
        ch = d["changes"].get(field)
        if ch:
            lines.append(f"{label}: {ch[0] or '-'} → {ch[1] or '-'}")
    for sc in d["signal_changes"]:
        if sc["kind"] == "转向":
            lines.append(f"信号转向: {sc['skill']} {sc['old'].get('signal')}→{sc['new'].get('signal')}")
        elif sc["kind"] == "新增":
            lines.append(f"信号新增: {sc['skill']} {sc['new'].get('signal')}")
        else:
            lines.append(f"信号消失: {sc['skill']}")
    for w in d["new_warnings"]:
        lines.append(f"新增提示: {w}")
    return "\n".join(lines)


def _ai_diff_interpretation(d: dict) -> str:
    """diff 变化清单 → 一次性 AI 人话解读（可选层；失败/未配 key 返回空串不影响事实对比）。

    只喂机械对比出的事实清单，要求 ≤3 句、只基于给定变化、不确定就说不确定——
    不给 AI 重算空间（diff 的事实层仍是写死规则，AI 只做综合表达）。"""
    text = _diff_change_text(d)
    if not text.strip():
        return ""
    try:
        cfg = load_config()
        ai_cfg = cfg.get("ai", {})
        provider = ai_cfg.get("provider", "deepseek")
        provider_cfg = ai_cfg.get(provider, {})
        api_key = provider_cfg.get("api_key") or os.environ.get(f"{provider.upper()}_API_KEY", "")
        if not api_key:
            return ""
        from openai import OpenAI
        from src.core.ai_model import thinking_disabled_body
        client_kwargs = {"api_key": api_key,
                         "timeout": float(ai_cfg.get("request_timeout", 60)),
                         "max_retries": 1}
        if provider_cfg.get("base_url"):
            client_kwargs["base_url"] = provider_cfg["base_url"]
        client = OpenAI(**client_kwargs)
        model = provider_cfg.get("model", "deepseek-flash")
        prompt = (
            "下面是同一只股票相邻两次分析的关键变化清单（机械对比产出，全部是事实）。"
            "请用不超过3句中文大白话向个人投资者综合解读：这些变化合在一起意味着什么、"
            "下一步值得注意什么。只基于给定变化，不要臆测清单之外的信息；"
            "信息不足以给方向就明说。\n\n变化清单：\n" + text)
        resp = client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=400,
            temperature=0.3,
            extra_body=thinking_disabled_body(model),
        )
        content = (resp.choices[0].message.content or "").strip() if resp.choices else ""
        return content[:600]
    except Exception as e:
        logger.debug(f"diff AI 解读失败（不影响事实对比）: {e}")
        return ""


def diff_evidence_cmd(stock_code: str, use_ai: bool = False):
    """分析对比（C1，v0.8.17）：同股最近两次深分析的关键证据比较——较上次为何变化。

    数据源 ~/.muyun/analysis_evidence.jsonl（record_evidence 在每次 l/la/l all/chat
    分析后自动追加）。只列变化项；证据字段语义跨版本稳定（口径变化由评分域
    CACHE_VERSION 标注），旧记录缺字段视为"当时未记录"不误报。
    """
    code = normalize_stock_code(str(stock_code or ""))
    if not code or not code.isdigit():
        console.print("  [yellow]用法: diff <代码>（比较该股最近两次深分析）[/yellow]")
        return
    d = _evidence.diff_evidence(code)
    if d is None:
        n = len(_evidence.load_evidence(code, limit=99))
        console.print(f"  [yellow]{code} 的分析证据不足两次（现有 {n} 条）"
                      f"——先跑 l {code} 积累，隔次再跑即可对比[/yellow]")
        return
    old, new = d["old"], d["new"]
    console.print(f"\n[bold cyan]🔍 分析对比 - {code} {new.get('name') or ''}[/bold cyan]")
    console.print(f"  上次: {old['ts']}（{old.get('source')}）  ｜  本次: {new['ts']}（{new.get('source')}）")
    from src.core.decision_contract import DecisionPacket
    from src.cli.action_view import packet_lines
    from rich.text import Text
    for label, row in (("上次终态", old), ("本次终态", new)):
        if row.get("decision_packet") is not None:
            try:
                packet = DecisionPacket.model_validate(row["decision_packet"])
                console.print(Text(label + "\n" + "\n".join(packet_lines(packet))))
            except ValueError:
                console.print(label + "：保存的决策包不能核验；保留旧记录，不能重建终态。")
        else:
            console.print(label + "：当时未记录完整统一决策包（原始证据保留）。")
    for field, label, fmt in (("price", "价格", "{:.2f}"), ("score", "评分", "{:.3f}"),
                              ("target_weight", "目标仓位", "{:.0%}")):
        ch = d["changes"].get(field)
        if ch:
            if len(ch) == 4:
                # ISS-117 S2a 补修 D 组：跨协议分数（旧归一化占比 vs 新动作强度）
                # 数值不可比——如实标注口径，不渲染误导性 Δ
                proto = ch[3] or {}
                console.print(f"  {label}: {fmt.format(ch[0])} → {fmt.format(ch[1])}"
                              f"（[yellow]口径不同，数值不可比：{proto.get('old_protocol')} →"
                              f" {proto.get('new_protocol')}[/yellow]）")
                continue
            a, b, delta = ch
            st = "red" if delta > 0 else "green" if delta < 0 else "white"
            console.print(f"  {label}: {fmt.format(a)} → [{st}]{fmt.format(b)}（Δ{delta:+.2f}）[/{st}]")
    for field, label in (("decision", "决策"), ("position_action", "仓位动作"), ("sell_path", "卖出路径"),
                         ("desired_action", "建议动作"), ("execution_status", "执行状态")):
        ch = d["changes"].get(field)
        if ch:
            console.print(f"  {label}: [yellow]{ch[0] or '-'} → {ch[1] or '-'}[/yellow]")
    for sc in d["signal_changes"]:
        if sc["kind"] == "转向":
            console.print(f"  信号转向: {sc['skill']} {sc['old'].get('signal')} → "
                          f"[yellow]{sc['new'].get('signal')}[/yellow]"
                          f"（置信度 {sc['old'].get('conf'):.2f} → {sc['new'].get('conf'):.2f}）")
        elif sc["kind"] == "新增":
            console.print(f"  信号新增: {sc['skill']} {sc['new'].get('signal')}"
                          f"（置信度 {sc['new'].get('conf'):.2f}）")
        else:
            console.print(f"  信号消失: {sc['skill']}（原 {sc['old'].get('signal')}）")
    for w in d["new_warnings"]:
        console.print(f"  [dim]新增提示: {w}[/dim]")
    if not d["changes"] and not d["signal_changes"] and not d["new_warnings"]:
        console.print("  [dim]两次分析的关键证据无变化[/dim]")
    if use_ai:
        interp = _ai_diff_interpretation(d)
        if interp:
            console.print("  [bold magenta]🤖 AI 解读（可选层，仅基于上述事实）:[/bold magenta]")
            console.print(f"  {interp}")
        else:
            console.print("  [dim]AI 解读未生成（未配置 key / 调用失败）——上方事实对比不受影响[/dim]")
    console.print(f"  [dim]证据卡: 分析报告/analysis/ ｜ 口径说明：评分口径变化由 benzong CACHE_VERSION 标注[/dim]")


def _fusion_risk_profile() -> dict:
    """用户风险档（settings.yaml fusion.risk_profile，ISS-108）——today 单股额度显示用。"""
    try:
        cfg = load_config()
        rp = (cfg.get("fusion") or {}).get("risk_profile") or {}
        return rp if isinstance(rp, dict) else {}
    except Exception as e:
        logger.debug(f"风险档读取失败（today 按未配置处理）: {e}")
        return {}


def diff_list_cmd():
    """diff（无参数）→ 列出可对比的股票（证据 ≥2 条；用户走查 2026-09-26 需求）。"""
    from src.cli.evidence import list_diffable
    rows = list_diffable()
    console.print("\n[bold cyan]🔍 可对比的股票（至少有两次深分析记录）[/bold cyan]")
    if not rows:
        console.print("  [yellow]还没有可对比的股票[/yellow]——同一只股跑两次 l（不同时间），"
                      "之后就能 diff 它了")
        return
    for r in rows:
        console.print(f"  {r['code']} {r['name']:<8s} {r['count']:>3d} 次  最近: {r['latest_ts'][:16]}")
    console.print("  [dim]用法: diff <代码>（对比该股最近两次深分析的变化点）[/dim]")


def plan2_command(rest: list):
    """plan2 计划V2（plan/fusion F5/F7）：中期/长期投资计划——先讲清楚投资逻辑，
    影子对照与周期决策表才有真判断依据（否则只产出「需人工复核」）。

    用法:
      plan2                                  列出全部计划
      plan2 <代码> mid|long <意图描述>        新建/更新草稿（--facts 事实1,事实2 已发生
                                             事实；--until YYYY-MM-DD 期限；--checkpoint 说明）
      plan2 accept <代码>                    确认激活（激活前只产出复核建议不出行动）
      plan2 rm <代码>                        删除计划
    """
    from src.data.horizon_plans import HorizonPlanStore
    store = HorizonPlanStore()
    rest = [p for p in (rest or []) if p.strip()]
    if not rest:
        from rich.text import Text
        from src.core.research_application import describe_plan_slot
        status, data, gaps = store.read_snapshot()
        console.print("\n[bold cyan]📋 计划V2（中期/长期投资计划）[/bold cyan]")
        if status in ("CORRUPT", "UNREADABLE"):
            for gap in gaps:
                console.print(Text(gap, style="yellow"))
            return
        if status == "EMPTY":
            console.print("  （还没有计划——plan2 <代码> mid|long <意图描述> 新建）")
            return
        plans, refs, candidates = (data.get(n, {}) for n in ("plans", "accepted_refs", "candidates"))
        has_candidate = False
        for key in sorted(set(plans) | set(refs) | set(candidates)):
            sid, sep, horizon = key.partition(":")
            if not sep or not sid or horizon not in ("MID", "LONG"):
                console.print(Text(f"  槽位 {key} 无法辨识，待核对修复", style="yellow"))
                continue
            tag = f"  {sid} [{horizon}]"
            entry, plan = describe_plan_slot(plans.get(key), sid, horizon, refs.get(key),
                present=key in plans, ref_present=key in refs)
            active = plan is not None and plan.activated and entry["accepted"]
            if plan is not None:
                if active:
                    phase = "已激活（已接受当前精确版本）"
                elif plan.activated or entry["accepted"]:
                    phase = "接受或激活状态待核"
                else:
                    phase = "草稿（未激活——只产出复核建议）"
                console.print(Text(f"{tag} {phase} r{plan.revision} ｜ {plan.intent[:50]}"))
            for gap in entry["gaps"]:
                console.print(Text(f"{tag} 主计划：{gap}", style="yellow"))
            if key in candidates:
                cand_entry, cand = describe_plan_slot(candidates[key], sid, horizon, present=True)
                if cand is not None:
                    note = ("当前接受版本保持 active" if active else "主版本接受状态未核实")
                    console.print(Text(f"{tag} 候选草稿（未接受；{note}） r{cand.revision} ｜ {cand.intent[:50]}", style="yellow"))
                    if plan is not None and not entry["gaps"]:
                        has_candidate = True
                for gap in cand_entry["gaps"]:
                    console.print(Text(f"{tag} 候选草稿：{gap}", style="yellow"))
        if has_candidate:
            console.print("  [yellow]plan2 accept <代码> [mid|long] 切换到候选版本（原子替换+接受引用刷新）[/yellow]")
        console.print("  [dim]plan2 accept <代码> 确认激活[/dim]")
        return

    if store.corrupted:
        console.print("[red]⚠ horizon_plans.json 读取失败（损坏保护生效）——"
                      "本次按空处理且不会覆盖原文件，请手工检查该文件[/red]")
    # 双序兼容（审查 P0）：plan2 accept <代码> [mid|long] 与 plan2 <代码> accept 等价
    if rest[0].lower() in ("accept", "rm") and len(rest) > 1:
        rest = [rest[1], rest[0]] + rest[2:]  # 动作统一换到第二位
    code = normalize_stock_code(rest[0])
    sub = rest[1].lower() if len(rest) > 1 else ""
    horizon_arg = rest[2].lower() if len(rest) > 2 and rest[2].lower() in ("mid", "long") else None
    if sub == "accept":
        primary = "--primary" in rest
        rest_wo = [p for p in rest if p != "--primary"]
        horizon_arg = rest_wo[2].lower() if len(rest_wo) > 2 and rest_wo[2].lower() in ("mid", "long") else None
        ok, msg = store.accept(code, horizon_arg)
        if ok:
            console.print(f"  ✅ {code} 计划已激活（{msg}）——影子对照/周期决策表开始出真判断")
            if primary:
                # K2a 闭环：接受精确版本 → 主意图引用（account×security 唯一；
                # 数量确认随事件保留引用）。只接受当前已接受版本（三元组核对内置）。
                plan_now = store.get(code, horizon_arg) if horizon_arg else None
                if plan_now is None:
                    allp = store.get(code) or {}
                    plan_now = allp.get("MID") or allp.get("LONG")
                ok2, msg2 = store.set_active_ref(code, plan_now) if plan_now \
                    else (False, "no_plan")
                if ok2:
                    console.print(f"  ✅ 主意图引用已设置（{code}）——pos confirm --qty "
                                  "将随事件保留该引用")
                else:
                    console.print(f"  [yellow]⚠ 主意图引用设置失败: {msg2}"
                                  "（数量确认将不带计划引用）[/yellow]")
        elif msg == "no_plan":
            console.print(f"  [yellow]{code} 没有计划——先 plan2 {code} mid|long <意图>[/yellow]")
        elif msg.startswith("ambiguous"):
            console.print(f"  [yellow]{code} 同时有 mid 和 long 计划——指定周期: "
                          f"plan2 accept {code} {msg.split(':')[1]}[/yellow]")
        elif msg == "candidate_corrupt":
            console.print(f"  [red]候选草稿损坏（{code}）——重跑 research 覆盖候选，"
                          "或手工检查 horizon_plans.json[/red]")
        else:  # write_rejected
            reason = ("计划文件此前损坏（损坏保护拒绝写）——请手工检查 ~/.muyun/horizon_plans.json"
                      if store.corrupted else "计划文件被外部修改——重跑一次即可（会合并最新内容）")
            console.print(f"  [red]激活失败：{reason}[/red]")
        return
    if sub == "rm":
        console.print(f"  ✅ {code} 计划已删除" if store.remove(code, horizon_arg)
                      else f"  [yellow]{code} 没有匹配的计划[/yellow]")
        return
    if sub not in ("mid", "long"):
        console.print("  [yellow]用法: plan2 <代码> mid|long <意图描述> ／ plan2 accept <代码> [mid|long][/yellow]")
        return
    # 替换提醒（审查 P1：已激活计划被新草稿替换前必须明示）
    existing = store.get(code, {"mid": "MID", "long": "LONG"}[sub])
    if existing is not None and existing.activated:
        console.print(f"  [yellow]⚠ {code} 已有一份激活的 {sub.upper()} 计划——本次将替换为"
                      f"新草稿（激活态取消，需重新 accept）[/yellow]")

    # 意图 = 代码/周期之后、第一个 --旗标 之前的自由文本；旗标段单独解析
    flag_i = next((i for i, t in enumerate(rest) if t.startswith("--")), len(rest))
    intent = " ".join(rest[2:flag_i]).strip()
    flag_tokens = rest[flag_i:]
    if not intent:
        console.print("  [yellow]意图描述不能空——讲清楚这家公司靠什么赚钱、你为什么觉得会兑现[/yellow]")
        return
    facts, until, checkpoint = [], None, ""
    i = 0
    while i < len(flag_tokens):
        tok = flag_tokens[i]
        if tok == "--facts" and i + 1 < len(flag_tokens):
            facts = [f.strip() for f in flag_tokens[i + 1].split(",") if f.strip()]
            i += 2
        elif tok == "--until" and i + 1 < len(flag_tokens):
            until = flag_tokens[i + 1]
            i += 2
        elif tok == "--checkpoint" and i + 1 < len(flag_tokens):
            checkpoint = flag_tokens[i + 1]
            i += 2
        else:
            i += 1
    from src.core.decision_policy import POLICY_ID_LONG, POLICY_ID_MID, HorizonPlan
    from src.core.decision_contract import Horizon
    from datetime import datetime as _dt
    plan = HorizonPlan(
        plan_id=f"p2_{code}_{_dt.now().strftime('%Y%m%d%H%M%S')}",
        security_id=code, accepted_at=None,
        horizon=Horizon.MID if sub == "mid" else Horizon.LONG,
        policy_id=POLICY_ID_MID if sub == "mid" else POLICY_ID_LONG,
        intent=intent[:200],
        max_hold_until=until or None,
        review_triggers=([checkpoint] if checkpoint else []),
        facts_observed=facts,  # extra=allow 保留——影子评估据此推 thesis 状态
    )
    if store.save(plan):
        console.print(f"  ✅ {code} [{plan.horizon.value}] 计划草稿已保存（未激活）")
        console.print(f"     意图: {plan.intent}")
        if facts:
            console.print(f"     已发生事实: {'；'.join(facts)}")
            # R0 资格门（A03）：无证据引用的文本事实不作为逻辑成立依据——如实告知
            console.print("  [dim]ℹ 事实未挂证据引用——影子对照按「逻辑未立」处理；"
                          "资格门要求事实可定位到原文证据（自动研究接线前的保守口径）[/dim]")
        console.print("  [dim]plan2 accept " + code + " 确认激活——激活后影子对照出真判断[/dim]")
    else:
        reason = ("计划文件此前损坏（损坏保护拒绝写）——请手工检查 ~/.muyun/horizon_plans.json"
                  if store.corrupted else "计划文件被外部修改——重跑一次即可（会合并最新内容）")
        console.print(f"  [red]保存被拒：{reason}[/red]")


def today_command():
    """today 统一行动工作台（F7，plan/fusion ADR-F08）：先持仓风险，再等条件。

    分"需要处理（待确认建议）""继续持有""等待条件"三组；无操作是合法结果。
    纯读取（持仓事实+建议账本+观察池计数+账户事件账本重放），零写入零 AI。
    """
    from src.cli.today_service import build_today_view, render_today
    watch_entries = []
    watch_failed = False
    try:
        from src.cli import session_state as _ss
        for rec in _ss.get_watch_active():
            for it in rec.get("items") or []:
                if isinstance(it, dict) and it.get("code"):
                    watch_entries.append({
                        "code": str(it["code"]), "name": it.get("name") or "",
                        "price": it.get("price"), "ts": rec.get("timestamp", ""),
                        "source": rec.get("source", "")})
    except Exception:
        watch_failed = True  # F7 审查 P2-7：读取失败显式告知，不静默消失
    pm = PortfolioManager()
    account_facts = pm.request_account_facts()
    view = build_today_view(pm, watch_entries=watch_entries,
                            risk_profile=(_fusion_risk_profile() or None),
                            account_facts=account_facts)
    if watch_failed:
        view.notices.append("观察池状态暂不可用（读取失败）——不影响持仓与建议显示")
    console.print(render_today(view))


def shadow_command():
    """shadow 影子对照报告（plan/fusion 影子阶段前置，ROLLOUT §1/§4）。

    legacy 终态 vs fusion_mid/long 决策表的差异观察——l/la/chat 分析持仓时自动
    捕获（开关 fusion.shadow_capture）；分原因聚合，不比较总收益（DESIGN 硬要求）。
    纯读取零网络零 AI。
    """
    from src.core.shadow_diff import build_shadow_report, render_shadow_report
    report = build_shadow_report()
    console.print(render_shadow_report(report))


def _safe_batch_roster(raw):
    """账本 codes 的安全只读视图：类型非法不猜、不抛；返回 (roster, issues)。"""
    if not isinstance(raw, list):
        return [], ["codes 字段类型非法（应为代码列表），无法核对清单"]
    roster, bad = [], 0
    for c in raw:
        if isinstance(c, str) and c:
            roster.append(c)
        else:
            bad += 1
    issues = [f"codes 含 {bad} 个非法条目（已忽略）"] if bad else []
    return roster, issues


def _safe_batch_status_map(raw, label):
    """done/degraded/failed 的安全只读视图：坏类型/坏键/坏值只标异常，绝不 .items 崩溃。

    坏键与非字符串/空字符串记录值一律只读隔离：值坏只记「待确认」且不参与状态计数
    （None/[]/{} /空串不能冒充已完成）；只判类型与非空，不解析日期格式。
    返回 (状态映射, 异常说明, 待确认项[(code, 值类型说明)])。
    """
    if raw is None:
        return {}, [], []
    if not isinstance(raw, dict):
        return {}, [f"{label} 字段类型非法（应为 code→记录映射）"], []
    out, pending, bad = {}, [], 0
    for c, note in raw.items():
        if not (isinstance(c, str) and c):
            bad += 1
        elif isinstance(note, str) and note.strip():
            out[c] = note
        else:
            pending.append((c, "空字符串" if isinstance(note, str) else type(note).__name__))
    issues = [f"{label} 含 {bad} 个非法键（已忽略）"] if bad else []
    if pending:
        issues.append(f"{label} 含 {len(pending)} 个无效记录值（已隔离，待确认，不计数）")
    return out, issues, pending


def _safe_batch_not_started_map(raw, kind="ba"):
    """T05-J：not_started 的安全只读视图：只认白名单原因，坏键/坏值只标异常。

    返回 (确认未开始映射, 异常说明, 待确认项)。非字符串/不在白名单的原因一律
    隔离为「待确认」且不参与计数，绝不渲染存库原始字符串。
    T05-L：白名单原因按 kind 取（ba 与 l/la/l all 各自合同）；不支持预算的 kind 全部待确认。
    """
    from src.cli.session_state import batch_budget_stop_reason
    stop_reason = batch_budget_stop_reason(kind)
    if raw is None:
        return {}, [], []
    if not isinstance(raw, dict):
        return {}, ["not_started 字段类型非法（应为 code→原因映射）"], []
    out, pending, bad = {}, [], 0
    for c, reason in raw.items():
        if not (isinstance(c, str) and c):
            bad += 1
        elif stop_reason is not None and reason == stop_reason:
            out[c] = reason
        else:
            pending.append((c, "原因不在白名单" if isinstance(reason, str)
                            else type(reason).__name__))
    issues = [f"not_started 含 {bad} 个非法键（已忽略）"] if bad else []
    if pending:
        issues.append(f"not_started 含 {len(pending)} 个无效记录值（已隔离，待确认，不计数）")
    return out, issues, pending


def _ba_budget_lines(kind, raw_budget, raw_stop_reason,
                     confirmed_ns: int = 0, ns_qualified: bool = False) -> list:
    """T05-J：ba 启动预算描述的只读展示行（纯文本；只渲染白名单校验通过的值）。

    预算只记有限秒数（不记进程内单调截止点）；到期策略是“不再开始下一只股票”，
    已开始股票与准备阶段仍可能超出——不是硬墙/强制取消/费用上限。旧/缺/坏/额外键/
    布尔/nan/inf 描述一律显示未记录，且绝不渲染存库原始字符串（可能含秘密）。
    final_gate A：确认性文案只消费 tasks 已算出的合格未开始数量/资格
    （confirmed_ns/ns_qualified），不按 stop_reason 单独重判；联合门未通过时只写
    “已记录预算到期原因，未开始状态待确认”，不输出确认未开始类承诺。
    T05-L：l/la/l all 按各自 live 合同校验（跨 kind schema 不通过），文案用“分析”；
    ba 文案保持“评分”。
    """
    from src.cli.session_state import (
        LIVE_BATCH_KINDS, batch_budget_stop_reason, validate_batch_budget)
    if kind != "ba" and kind not in LIVE_BATCH_KINDS:
        return []
    is_ba = kind == "ba"
    verified = validate_batch_budget(kind, raw_budget)
    if verified is None:
        if raw_budget is None:
            return ["预算: 未记录（无预算运行或旧记录）",
                    "    说明: 可选启动预算只阻止到期后开始新股票；未记录不影响只读进度"]
        return ["预算: 未记录（描述校验未通过，已忽略）",
                "    说明: schema/策略/秒数不符；不渲染原始字符串"]
    seconds = verified["budget_seconds"]
    lines = [
        f"预算: {seconds:g} 秒（策略：到期不再开始新股票）",
        ("    范围: 已开始的股票会跑完；准备阶段/单只评分可能超出预算（非强制中断/无费用上限）"
         if is_ba else
         "    范围: 已开始的股票会分析完；准备阶段/单只分析可能超出预算（非强制中断/无费用上限）"),
    ]
    if raw_stop_reason == batch_budget_stop_reason(kind):
        if ns_qualified and confirmed_ns > 0:
            lines.append(f"    终止: 预算到期（已确认 {confirmed_ns} 只未开始，非失败）")
        elif ns_qualified:
            lines.append("    终止: 预算到期（无确认未开始项；其余状态以进度为准）")
        else:
            lines.append("    终止: 已记录预算到期原因，未开始状态待确认")
    elif raw_stop_reason is None:
        lines.append("    终止: 未记录（预算未到期或旧记录）")
    else:
        lines.append("    终止: 原因校验未通过（已忽略）")
    return lines


def _batch_config_lines(kind, raw) -> list:
    """批量 run 的「配置」身份只读展示行（T05-I ba 执行参数快照；T05-M live 指纹）。

    按 kind 选同一道读写门（session_state.validate_batch_snapshot）：live 三类只认
    ``muyun.live.config_fingerprint/v1``，ba 仍只认 batch_scorer 原执行参数快照合同
    （同门内部的实现未改）；跨 kind/旧/缺/坏/被篡改描述一律显示「未冻结」，绝不渲染
    存库原始字符串。live 的有限覆盖写在展示里：不证明技能 YAML 内容/数据/提示词/端点
    身份，也不作缓存资格或信号授权依据。
    """
    from src.cli.session_state import LIVE_BATCH_KINDS, validate_batch_snapshot
    if kind in LIVE_BATCH_KINDS:
        verified = validate_batch_snapshot(kind, raw)
        if verified is None:
            if raw is None:
                why = "未记录有效配置指纹"
                detail = "只读展示，不作配置/数据时点依据"
            else:
                why = "校验未通过，已忽略"
                detail = ("schema/固定范围/64位小写摘要不符；只读展示，"
                          "不作配置/数据时点依据")
            return [f"配置: live 批配置未冻结（{why}）", f"    说明: {detail}"]
        return [
            f"配置: live 批配置已冻结；指纹={verified['sha256']}",
            "    范围: 仅白名单非秘密分析参数（decision/skills/event/entry_exit/"
            "fusion 与 ai 执行项）",
            "    说明: 技能YAML内容/数据/提示词未核定；不证明完整有效配置身份，"
            "不作缓存资格/信号授权依据",
        ]
    if kind != "ba":
        return ["配置: 未冻结（只有 ba 与 live 批量记录配置身份）",
                "    说明: 其它批量命令未记录配置身份"]
    # ba：与写侧共用 session_state 的同一道 kind 门（其内部仍是 batch_scorer 原合同，
    # 展示字段/顺序/措辞完全不变）
    verified = validate_batch_snapshot(kind, raw)
    if verified is None:
        if raw is None:
            why = "未记录有效执行参数快照"
            detail = "只读展示，不作配置/数据时点依据"
        else:
            why = "校验未通过，已忽略"
            detail = "schema/类型/范围/hash 不符；只读展示，不作配置/数据时点依据"
        return [f"配置: ba 执行参数快照未冻结（{why}）",
                f"    说明: {detail}"]
    params = verified["params"]
    timeout = params["request_timeout"]
    timeout_txt = f"{timeout:.0f}" if float(timeout).is_integer() else f"{timeout:g}"
    return [
        f"配置: ba 执行参数快照已冻结；指纹={verified['sha256'][:12]}…",
        f"    参数: provider={params['provider']}；model={params['model']}；"
        f"超时={timeout_txt}秒；重试={params['max_retries']}",
        f"    参数: 强制刷新={'是' if params['force_refresh'] else '否'}；"
        f"缓存版本={params['cache_version']}",
        "    范围: 仅白名单执行参数；端点/环境/输入数据/提示词未核定",
        "    说明: 不证明完整有效配置身份，不作缓存资格/信号授权依据",
    ]


def batch_tasks_cmd():
    """批量任务账本（C2，v0.8.17；T05-H 运行身份；T05-I ba 执行参数快照；T05-J 启动预算）。

    只读展示：旧无 run_id 记录标注为旧记录且不补造身份；嵌套坏账本（类型非法/
    坏键/坏值（非字符串或空串）/状态冲突/清单外条目）只标“记录异常/待确认”，不假成功、
    不崩溃、不改写旧文件。ba 的「配置」行只在描述通过白名单 schema/类型/范围/hash
    校验后展示有限执行参数；live 三类（T05-M）只展示通过 live schema/固定 scope/
    64 位小写摘要校验的配置指纹，并注明技能 YAML 内容/数据/提示词未核定；
    旧/缺/坏/跨 kind 描述仍显示未冻结。
    T05-J：ba 的「预算」行只展示白名单校验通过的有限秒数与到期策略；「未开始」
    与完成/降级/失败互斥计数，和「未记录结果」分开显示；坏描述/坏原因/冲突条目
    只读隔离，不渲染存库原始字符串。任务记录只描述运行可见性，不改变各命令原
    缓存规则，也不代表缓存消费资格。
    """
    from src.cli import session_state as _ss
    from rich.text import Text
    tasks = _ss.get_recent_batch_tasks(3)
    console.print(f"\n[bold cyan]📋 最近批量任务[/bold cyan]")
    if not tasks:
        console.print("  [yellow]还没有批量任务记录[/yellow]（l all / la / ba / l 多代码 会自动记账）")
        return
    # T05-J fix2：读门联核共用同一道预算描述校验（写侧同口径，只认严格类型）
    # T05-L：按 kind 取同一道门——ba 认 ba 合同，l/la/l all 认 live 合同
    from src.cli.session_state import batch_budget_stop_reason, validate_batch_budget
    for t in tasks:
        _kind = t.get("kind")
        roster, issues = _safe_batch_roster(t.get("codes"))
        done, i_done, p_done = _safe_batch_status_map(t.get("done"), "done")
        degraded, i_deg, p_deg = _safe_batch_status_map(t.get("degraded"), "degraded")
        failed, i_fail, p_fail = _safe_batch_status_map(t.get("failed"), "failed")
        not_started, i_ns, p_ns = _safe_batch_not_started_map(t.get("not_started"), _kind)
        # T05-J fix2：读门联核——只有支持预算的 kind + 可核对 run 身份 + 该 kind 合法
        # typed 预算 + 合法 run stop_reason + 三态原始映射可读 + 逐项白名单原因/roster
        # 都齐，才允许计入“预算未开始”。任一不满足：not_started 整体隔离为待确认（不计
        # 确认状态、不显示“确认未调用”、不渲染原始字符串）。
        # final_gate C：三态映射可读但同代码旧值待确认（如 done={'A':''}）时，仅该
        # code 的未开始隔离；其它资料完整的 code 仍独立可确认（不整批一刀切）。
        _ns_run_id = t.get("run_id")
        _maps_readable = all(
            isinstance(t.get(name), dict)
            for name in ("done", "degraded", "failed"))
        _pending_old_codes = {c for name, pending in
                              (("done", p_done), ("degraded", p_deg),
                               ("failed", p_fail))
                              for c, _ in pending}
        _kind_stop_reason = batch_budget_stop_reason(_kind)
        _ns_gate = (
            _kind_stop_reason is not None
            and isinstance(_ns_run_id, str) and bool(_ns_run_id)
            and validate_batch_budget(_kind, t.get("budget")) is not None
            and t.get("stop_reason") == _kind_stop_reason
            and _maps_readable
        )
        if not_started:
            if not _ns_gate:
                _why = ("旧状态映射不可读" if not _maps_readable
                        else "预算/终止/身份未联核通过")
                p_ns = list(p_ns) + [(c, _why) for c in not_started]
                i_ns = i_ns + [
                    f"not_started 有 {len(not_started)} 项缺少可核对的运行身份/"
                    "预算/终止原因/旧状态映射（已隔离，待确认，不计数）"]
                not_started = {}
            else:
                _isolated = [c for c in not_started if c in _pending_old_codes]
                if _isolated:
                    p_ns = list(p_ns) + [(c, "同代码旧状态待确认") for c in _isolated]
                    i_ns = i_ns + [
                        f"not_started 有 {len(_isolated)} 项与待确认旧状态同代码"
                        "（已隔离，待确认，不计数）"]
                    for c in _isolated:
                        not_started.pop(c, None)
        issues = issues + i_done + i_deg + i_fail + i_ns
        unverified = [(c, name, kind) for name, pending in
                      (("done", p_done), ("degraded", p_deg), ("failed", p_fail),
                       ("not_started", p_ns))
                      for c, kind in pending]
        roster_set = set(roster)
        maps = (("done", done), ("degraded", degraded), ("failed", failed),
                ("not_started", not_started))
        for name, mp in maps:
            extra = sorted(set(mp) - roster_set)
            if extra:
                issues.append(f"{name} 含清单外代码 {len(extra)} 个（不计数）")
        state_of = {}
        for c in roster:
            states = [name for name, mp in maps if c in mp]
            if len(states) > 1:
                state_of[c] = states
        conflicts = list(state_of.items())
        ok_n = sum(1 for c in roster if c not in state_of and c in done)
        deg_n = sum(1 for c in roster if c not in state_of and c in degraded)
        fail_n = sum(1 for c in roster if c not in state_of and c in failed)
        ns_n = sum(1 for c in roster if c not in state_of and c in not_started)
        pending_n = max(0, len(roster) - ok_n - deg_n - fail_n - ns_n - len(conflicts))
        has_budget_view = any(k in t for k in ("budget", "not_started", "stop_reason"))
        console.print(f"\n  [cyan]{t.get('kind')}[/cyan] {t.get('key')}（启动 {t.get('ts_started', '?')}；更新 {t.get('ts_updated', '?')}）")
        run_id = t.get("run_id")
        if isinstance(run_id, str) and run_id:
            console.print(f"  运行: run {run_id}")
            # T05-I/T05-M：纯文本输出，存库描述里的任意字符串不作为 markup 解析
            for _line in _batch_config_lines(
                    t.get("kind"), t.get("exec_snapshot")):
                console.print(Text("  " + _line))
        else:
            console.print("  运行: 旧记录（无 run 令牌；只读展示，不补造身份/配置版本）")
            console.print("  配置: 未记录（旧记录不补造）")
        # T05-J：预算/到期原因只渲染白名单校验通过的值（坏描述不显示原始字符串）
        # final_gate A：确认性文案复用上面算出的合格未开始数量/资格，不独立重判
        for _line in _ba_budget_lines(t.get("kind"), t.get("budget"),
                                      t.get("stop_reason"),
                                      confirmed_ns=ns_n,
                                      ns_qualified=_ns_gate):
            console.print(Text("  " + _line))
        raw_codes = t.get("codes")
        if not isinstance(raw_codes, list) or (raw_codes and not roster):
            console.print("  进度: 未知（清单不可读，无法核对）")
        else:
            console.print(f"  进度: 已完成 {ok_n}/{len(roster)}，降级 {deg_n}，失败 {fail_n}，"
                          + (f"预算未开始 {ns_n}，" if has_budget_view else "")
                          + f"未记录结果 {pending_n}"
                          + (f"，状态冲突 {len(conflicts)}" if conflicts else ""))
        if issues:
            console.print("  记录异常: " + "；".join(issues) + "（只读展示，不改旧文件）")
        for c, states in conflicts[:5]:
            _state_cn = "、".join({"done": "已完成", "degraded": "降级",
                                   "failed": "失败", "not_started": "预算未开始"}[s]
                                  for s in states)
            console.print(f"    [yellow]⚠ {c}[/yellow]: 状态冲突（{_state_cn}），待确认，不计入任何状态")
        if len(conflicts) > 5:
            console.print(f"    [dim]…等 {len(conflicts)} 项状态冲突[/dim]")
        for c, name, kind in unverified[:5]:
            console.print(f"    [yellow]⚠ {c}[/yellow]: {name} 记录值无效（{kind}），"
                          "待确认，不参与计数")
        if len(unverified) > 5:
            console.print(f"    [dim]…等 {len(unverified)} 项待确认记录值[/dim]")
        shown_deg = [(c, n) for c, n in degraded.items()
                     if c in roster_set and c not in state_of]
        for c, note in shown_deg[:5]:
            console.print(f"    [yellow]⚠ {c}[/yellow]: {note}")
        if len(shown_deg) > 5:
            console.print(f"    [dim]…等 {len(shown_deg)} 项降级[/dim]")
        shown_fail = [(c, n) for c, n in failed.items()
                      if c in roster_set and c not in state_of]
        for c, note in shown_fail[:5]:
            console.print(f"    [red]✗ {c}[/red]: {note}")
        if len(shown_fail) > 5:
            console.print(f"    [dim]…等 {len(shown_fail)} 项失败[/dim]")
        shown_ns = [c for c in not_started if c in roster_set and c not in state_of]
        _ns_unit = "评分" if _kind == "ba" else "分析"   # T05-L：live 批文案用“分析”
        for c in shown_ns[:5]:
            console.print(f"    [yellow]⏸ {c}[/yellow]: 预算到期未开始（确认未调用{_ns_unit}，非失败）")
        if len(shown_ns) > 5:
            console.print(f"    [dim]…等 {len(shown_ns)} 项预算未开始[/dim]")
        if pending_n or conflicts or ns_n:
            console.print("  [dim]重跑同类命令会开新的独立 run（不继承本记录）；成功项是否复用当日缓存"
                          "由各命令原规则决定——任务记录不等于缓存资格。[/dim]")
    console.print(f"  [dim]账本: ~/.muyun/batch_tasks.json（保留最近 5 条运行记录；启动时间只标本次开始）[/dim]\n")


def watch_pool(args: dict):
    """观察池（v0.8.12）：WATCH 语义自动入池 + watch add/rm 手动管理。

    watch（默认 list）：复用 scan review 引擎看每只在池股「入池价→现价」的涨跌与
    逐日走势（入池价缺失走 K 线兜底，同窗沪深300 基准对比+汇总）——观察池即复盘。
    """
    from datetime import datetime as _dt
    from statistics import median
    from src.cli import session_state
    from src.data.akshare_client import AKShareClient

    action = (args.get("action") or "list").lower()

    if action == "add":
        code = normalize_stock_code(str(args.get("code") or ""))
        if not code or not code.isdigit():
            console.print("  [yellow]用法: watch add <代码|#N> [名称] [价格][/yellow]")
            return
        if session_state.watch_entry_of(code):
            console.print(f"  [yellow]{code} 已在观察池（不重复入池；watch 查看）[/yellow]")
            return
        name = str(args.get("name") or "")
        price = args.get("price")
        if price is None:
            try:
                q = AKShareClient.get_realtime_quote(code) or {}
                price = q.get("price") or None
            except Exception as e:
                logger.debug(f"观察池入池价获取失败 {code}: {e}")
                price = None
        item = {"code": code, "name": name[:10], "price": price, "reason": "手动加入"}
        if session_state.append_watch_event("add", [item], f"watch add {code}"):
            price_s = f"{price:.2f}" if price else "未取到（展示时走K线兜底）"
            console.print(f"  [green]✓ {code} {name} 已入观察池（入池价 {price_s}）[/green]")
        else:
            console.print("  [yellow]观察池写入失败（磁盘问题），未入池[/yellow]")
        return

    if action == "rm":
        code = normalize_stock_code(str(args.get("code") or ""))
        entry = session_state.watch_entry_of(code) if code else None
        if not entry:
            console.print(f"  [yellow]{code or '？'} 不在观察池[/yellow]")
            return
        if session_state.append_watch_event("remove", [{"code": code}], f"watch rm {code}"):
            console.print(f"  [green]✓ {code} 已移出观察池[/green]")
        else:
            console.print("  [yellow]观察池写入失败（磁盘问题），未移出[/yellow]")
        return

    # ── list：复盘引擎看在池股「入池以来」的表现 ──
    records = session_state.get_watch_active()
    pool_n = sum(len(rec.get("items") or []) for rec in records)
    console.print(f"\n[bold cyan]👁 观察池（{pool_n} 只在池）[/bold cyan]")
    if not records:
        console.print("  [yellow]观察池是空的[/yellow]"
                      "（分析出 WATCH 的票会自动入池；也可 watch add <代码|#N> 手动加入）")
        return

    # 收集 codes 与每票入池日（日线窗口锚点）；入池价缺失走 K 线兜底
    codes: list = []
    code_first: dict = {}
    for rec in records:
        entry_date = (rec.get("timestamp") or "")[:10]
        for it in rec.get("items") or []:
            code = (it or {}).get("code")
            if not code:
                continue
            if code not in codes:
                codes.append(code)
            prev = code_first.get(code)
            if entry_date and (prev is None or entry_date < prev):
                code_first[code] = entry_date

    quotes: dict = {}
    if codes:
        try:
            quotes = AKShareClient.get_realtime_quotes(codes)
        except Exception as e:
            logger.debug(f"观察池批量行情失败: {e}")
    if not quotes:
        console.print("  [yellow]行情获取失败（数据源慢或不可用），稍后重试[/yellow]")
        return

    earliest = min(((r.get("timestamp") or "")[:10] for r in records if r.get("timestamp")),
                   default=_dt.now().strftime("%Y-%m-%d"))
    bench_rows = _review_index_bars(earliest)
    bench_last = bench_rows[-1]["close"] if bench_rows else None

    def _bench_point(entry_date: str):
        return _bench_point_core(bench_rows, bench_last, entry_date)

    # 逐票日线预热（走势 + 缺价兜底共用；kline_cache 当日缓存 → 重复查看零请求）
    df_cache: dict = {}
    for code in codes:
        _review_base_from_kline(code, code_first.get(code) or earliest, df_cache)

    rows = []
    all_paths: list = []
    bench_paths: list = []
    today_str = _dt.now().strftime("%Y-%m-%d")
    for rec in records:
        entry_ts = (rec.get("timestamp") or "")[:16].replace("T", " ")
        entry_date = (rec.get("timestamp") or "")[:10]
        # 紧凑入池标注：09-23·3天（完整日期在报告里）
        try:
            _n_days = (_dt.now() - _dt.strptime(entry_date, "%Y-%m-%d")).days
            entry_short = f"{entry_date[5:10]}·{'今天' if _n_days <= 0 else f'{_n_days}天'}"
        except ValueError:
            entry_short = entry_date[5:10]
        bench_base, bench_chg = _bench_point(entry_date)
        for it in rec.get("items") or []:
            code = it.get("code")
            if not code:
                continue
            price = it.get("price")
            base = float(price) if isinstance(price, (int, float)) and price > 0 \
                else _review_base_from_kline(code, entry_date, df_cache)
            q = quotes.get(code) or {}
            try:
                latest = float(q.get("price")) if q.get("price") else None
            except (TypeError, ValueError):
                latest = None
            chg, excess = _compute_chg_excess_core(base, latest, bench_chg)
            path = _review_path(code, entry_date, base, latest, df_cache, today_str)
            all_paths.append(path)
            bp = _bench_path(bench_base, bench_rows, entry_date)
            if bp:
                bench_paths.append(bp)
            rows.append({"code": code, "name": str(it.get("name") or "")[:10],
                         "entry": entry_ts, "entry_short": entry_short, "source": rec.get("source") or "?",
                         "base": base, "latest": latest, "chg": chg, "excess": excess,
                         "path": path})

    table = Table(title=f"观察池（{earliest}→{today_str}）", show_lines=False)
    table.add_column("代码", style="cyan", width=8)
    table.add_column("名称", width=10, overflow="fold")
    table.add_column("入池", width=10)
    table.add_column("入池价", justify="right", width=8)
    table.add_column("现价", justify="right", width=8)
    table.add_column("涨跌%", justify="right", width=8)
    table.add_column("超额%", justify="right", width=8)
    table.add_column("走势", justify="center", width=10)
    for r in sorted(rows, key=lambda x: (x["chg"] is None, -(x["chg"] or 0))):
        if r["chg"] is None:
            chg_s = "[dim]-[/dim]"
        else:
            st = "red" if r["chg"] > 0 else "green" if r["chg"] < 0 else "white"
            chg_s = f"[{st}]{r['chg']:+.2f}[/{st}]"
        if r["excess"] is None:
            ex_s = "-"
        else:
            st = "red" if r["excess"] > 0 else "green" if r["excess"] < 0 else "white"
            ex_s = f"[{st}]{r['excess']:+.2f}[/{st}]"
        table.add_row(
            r["code"], r["name"] or "-",
            r["entry_short"],
            f"{r['base']:.2f}" if r["base"] else "-",
            f"{r['latest']:.2f}" if r["latest"] else "无行情",
            chg_s, ex_s,
            _sparkline([v for _, v in r["path"]]))
    console.print(table)

    chgs = [r["chg"] for r in rows if r["chg"] is not None]
    excesses = [r["excess"] for r in rows if r["excess"] is not None]
    missing = len(rows) - len(chgs)
    if chgs:
        ups = sum(1 for c in chgs if c > 0)
        beat = (f"{sum(1 for e in excesses if e > 0)}/{len(excesses)}"
                if excesses else "-")
        avg = sum(chgs) / len(chgs)
        sub = (f"  小计: {ups}涨{len(chgs) - ups}跌"
               f" 平均 {avg:+.2f}% 中位 {median(chgs):+.2f}% ｜ 跑赢基准 {beat}")
        if missing:
            sub += f" ｜ [dim]{missing} 只无行情未计入[/dim]"
        console.print(sub)
        cohort_curve = _offset_curve(all_paths)
        bench_curve = _offset_curve(bench_paths)
        if len(cohort_curve) > 1:
            c_st = "red" if avg > 0 else "green" if avg < 0 else "white"
            console.print(f"  整体走势（{earliest}→{today_str}，按交易日对齐）：扫描组 [{c_st}]"
                          f"{_curve_spark(cohort_curve)}[/][{c_st}] {avg:+.2f}%[/]"
                          + (f" ｜ 沪深300 [dim]{_curve_spark(bench_curve)}[/dim]" if bench_curve else ""))
        console.print(f"  [dim]观察池即复盘：入池价是锚点，涨跌为负的票想想当初为什么看它；"
                      f"watch rm <代码> 移出不再跟踪[/dim]")
        # 落盘报告（与复盘报告同目录，watch_ 前缀）
        try:
            _REVIEW_REPORT_DIR.mkdir(parents=True, exist_ok=True)
            path = _REVIEW_REPORT_DIR / f"watch_{_dt.now().strftime('%Y-%m-%d_%H-%M')}.md"
            md = [f"# 观察池 - {pool_n} 只在池", "",
                  f"> 生成时间：{_dt.now().strftime('%Y-%m-%d %H:%M:%S')}", "",
                  "| 代码 | 名称 | 入池日 | 入池价 | 现价 | 涨跌% | 超额% |",
                  "|---|---|---|---|---|---|---|"]
            for r in rows:
                base_v = f"{r['base']:.2f}" if r["base"] else "-"
                latest_v = f"{r['latest']:.2f}" if r["latest"] else "无行情"
                chg_v = f"{r['chg']:+.2f}" if r["chg"] is not None else "-"
                ex_v = f"{r['excess']:+.2f}" if r["excess"] is not None else "-"
                md.append(f"| {r['code']} | {r['name'] or '-'} | {r['entry'][:10]} | "
                          f"{base_v} | {latest_v} | {chg_v} | {ex_v} |")
            path.write_text("\n".join(md), encoding="utf-8")
            console.print(f"  [dim]📝 观察池报告已存：{path}[/dim]")
        except OSError as e:
            logger.debug(f"观察池报告落盘失败: {e}")

    kline_cnt = sum(1 for v in df_cache.values() if v is not None)
    batch_rounds = -(-len(codes) // 60) if codes else 0
    cost = f"  [dim]本次请求：行情批量 {batch_rounds} 轮（60只/请求）"
    if kline_cnt:
        cost += f" + 逐票日线 {kline_cnt} 只（当日缓存，重复查看零请求）"
    if bench_rows:
        cost += f" + 沪深300 日线 1 次（当日缓存）"
    console.print(cost + "[/dim]")


def _scan_progress_callback(step: str, current: int, total: int, message: str):
    """扫描进度回调"""
    if step == "deep_analyze":
        console.print(f"  [dim][{current}/{total}] {message}[/dim]")


def _display_joint_scan_budget(bundle):
    console.print('\n[bold cyan]本轮统一组合研究额度[/bold cyan]')
    console.print(f"  同一账户版本: {bundle['account_version'] or '未知'}")
    if bundle['status'] != 'INDICATIVE':
        console.print(f"  [yellow]{bundle['reason']}[/yellow]（不生成可买股数）")
        return
    solution = bundle['solution']
    console.print(f"  净现金/NAV {bundle['cash_nav']:.1%}；已分配新增研究额度合计 {sum(a.add_weight for a in solution.adds):.1%}")
    if bundle['group']:
        from datetime import datetime
        from zoneinfo import ZoneInfo
        at = datetime.fromtimestamp(bundle['group_ts'],ZoneInfo('Asia/Shanghai')).isoformat(timespec='seconds')
        console.print(f"  THS行业 {bundle['group']}（本轮相关成员均正向观察到；缓存 {at}；不宣称完整行业名单）")
    for a in solution.adds:
        console.print(f"  {a.stock_code} 新增 {a.add_weight:.1%} → 目标 {a.target_weight:.1%}（{a.trimmed_to}）")
    for r in solution.rejected:
        console.print(f"  {r.stock_code} {r.reason}")
    if bundle.get("unknown_execution"):
        console.print("  成交资格待核: " + "、".join(bundle["unknown_execution"]))
    console.print('  仅研究额度，未核定其它主题、交易申报规则及成交状态，不是可买股数或下单指令。')


def _display_scan_deep_results(results: list[dict]):
    """展示深度分析结果排名表（v0.8.0 Phase 4 按综合评分排序）

    T05-O：把“分析返回成功 / 未取得完整分析结果 / 预算未开始”分开展示。
    - 只有调度器 typed `not_started=True` 且固定 `stop_reason=budget_exhausted`
      才计入“预算未开始”；缺失/未知/坏返回既不算成功也不算未开始。
    - 未开始项不是失败/零分；全部未开始不称“全部失败”，部分未开始不影响已处理
      项的成功/排名展示（排名层此前已只收已处理结果）。
    """
    if not results:
        return

    valid_rows = []
    unknown_count = 0
    for r in results:
        # F5：只校验可选状态字段的类型/互斥，不做完整 result schema。
        # success=True 与任何非 False 的 not_started，或与任何非 None 的
        # stop_reason 同时出现属冲突行（预算未开始原因只属于 typed 未开始后缀），
        # 不能计成功或预算未开始，显式归入未知/坏返回。
        conflict = (isinstance(r, dict) and r.get("success") is True
                    and (("not_started" in r
                          and r.get("not_started") is not False)
                         or r.get("stop_reason") is not None))
        if (isinstance(r, dict) and isinstance(r.get("stock_code"), str)
                and r.get("stock_code") and not conflict):
            valid_rows.append(r)
        else:
            unknown_count += 1

    not_started_ids = {
        id(r) for r in valid_rows
        if r.get("not_started") is True
        and r.get("stop_reason") == "budget_exhausted"
    }
    not_started = [r for r in valid_rows if id(r) in not_started_ids]
    processed = [r for r in valid_rows if id(r) not in not_started_ids]
    success_ids = {id(r) for r in processed if r.get("success") is True}
    success_results = [r for r in processed if id(r) in success_ids]
    incomplete = [r for r in processed if id(r) not in success_ids]

    if success_results:
        has_ranking = any(r.get("ranking") for r in success_results)
        if has_ranking:
            _display_ranked_results(success_results)
        else:
            _display_unranked_results(success_results)
        bundle = next((r.get("portfolio_budget") for r in success_results
                       if r.get("portfolio_budget") is not None), None)
        if bundle is not None:
            _display_joint_scan_budget(bundle)

    console.print(
        f"  深度分析状态：分析返回成功 {len(success_results)} 只 / "
        f"未取得完整分析结果 {len(incomplete)} 只 / "
        f"预算未开始 {len(not_started)} 只")

    if incomplete:
        codes = "、".join(str(r.get("stock_code")) for r in incomplete)
        console.print(f"  未取得完整分析结果 {len(incomplete)} 只：{codes}"
                      "（不细分行情降级/异常）")
        for r in incomplete:
            if r.get("error"):
                console.print(f"    {r.get('stock_code')}: {r['error']}")
    if not_started:
        codes = "、".join(str(r.get("stock_code")) for r in not_started)
        console.print(f"  预算未开始 {len(not_started)} 只：{codes}")
        console.print("  未开始不是分析失败或零分；候选初筛保存结果见前文；"
                      "可手工重新发起请求（不会自动续跑、非零费用）")
    if unknown_count:
        console.print(f"  未知/坏返回 {unknown_count} 条（不计成功或预算未开始）")


def _display_ranked_results(success_results: list[dict]):
    """展示带排名的深度分析结果"""
    # 排名表格
    table = Table(title="深度分析排名（按综合评分排序）", show_lines=False)
    table.add_column("排名", justify="center", width=4)
    table.add_column("代码", style="cyan", width=8)
    table.add_column("名称", style="white", width=10)
    table.add_column("综合分", justify="right", width=6)
    table.add_column("技术", justify="right", width=5)
    table.add_column("情绪", justify="right", width=5)
    table.add_column("流动", justify="right", width=5)
    table.add_column("波动", justify="right", width=5)
    table.add_column("决策", style="bold", width=6)
    table.add_column("仓位", width=8)
    table.add_column("语义", width=6)
    table.add_column("阶段", width=6)
    table.add_column("买卖点", width=18)
    table.add_column("AI情绪", width=10)

    buy_count = 0
    sell_count = 0
    watch_count = 0
    hold_count = 0
    top3_stocks = []

    for r in success_results:
        dr = r.get("decision_result")
        sd = r.get("strategy_decision")
        ai_r = r.get("ai_result")
        ranking = r.get("ranking")

        decision = dr.decision.value if dr else "?"
        pos_action = sd.position_action.value if sd else "?"
        action_semantic = sd.action_semantic if sd and sd.action_semantic else "-"

        # AI情绪（排名表格）
        ai_str = "无数据"
        if ai_r and ai_r.adjusted:
            sentiment_map = {"bullish": "看多", "bearish": "看空", "neutral": "中性"}
            ai_str = f"{sentiment_map.get(ai_r.sentiment, '?')}({ai_r.confidence:.0%})"
        elif ai_r and not ai_r.adjusted:
            ai_str = f"未生效({ai_r.summary or '未知'})"

        # 决策颜色
        decision_style = {
            "BUY": "green", "HOLD": "cyan", "SELL": "red", "WATCH": "yellow"
        }.get(decision, "white")

        # 统计
        if decision == "BUY":
            buy_count += 1
        elif decision == "SELL":
            sell_count += 1
        elif decision == "WATCH":
            watch_count += 1
        else:
            hold_count += 1

        # 排名数据
        if ranking:
            rank_str = str(ranking.rank)
            total_score = ranking.total_score

            # 综合分颜色
            if total_score >= 70:
                score_style = "green"
            elif total_score >= 50:
                score_style="yellow"
            else:
                score_style = "dim"

            # 各维度分
            dim_map = {d.name: d for d in ranking.dimensions}
            tech_str = f"{dim_map['technical'].score:.0f}" if 'technical' in dim_map else "-"
            sent_str = f"{dim_map['sentiment'].score:.0f}" if 'sentiment' in dim_map else "-"
            liq_str = f"{dim_map['liquidity'].score:.0f}" if 'liquidity' in dim_map else "-"
            vol_str = f"{dim_map['volatility'].score:.0f}" if 'volatility' in dim_map else "-"

            # TOP3 加粗
            if ranking.rank <= 3:
                rank_str = f"[bold]{rank_str}[/bold]"
                top3_stocks.append(f"{r['stock_code']} {r.get('stock_name', '')}({total_score}分)")

            # 买卖点摘要
            ee_str = _format_entry_exit_brief(sd)
            # Weinstein 阶段
            stock_d3 = dr.stock if dr and hasattr(dr, 'stock') else None
            stage_str = _weinstein_stage(stock_d3) if stock_d3 else "[dim]?[/dim]"

            table.add_row(
                rank_str,
                r["stock_code"],
                r.get("stock_name", ""),
                f"[{score_style}]{total_score:.0f}[/{score_style}]",
                tech_str,
                sent_str,
                liq_str,
                vol_str,
                f"[{decision_style}]{decision}[/{decision_style}]",
                pos_action,
                action_semantic,
                stage_str,
                ee_str,
                ai_str,
            )
        else:
            # 无排名数据时用旧格式
            score = dr.score if dr else 0
            ee_str = _format_entry_exit_brief(sd)
            stock_d4 = dr.stock if dr and hasattr(dr, 'stock') else None
            stage_str = _weinstein_stage(stock_d4) if stock_d4 else "[dim]?[/dim]"
            table.add_row(
                "-",
                r["stock_code"],
                r.get("stock_name", ""),
                f"{score:.2f}",
                "-",
                "-",
                "-",
                "-",
                f"[{decision_style}]{decision}[/{decision_style}]",
                pos_action,
                action_semantic,
                stage_str,
                ee_str,
                ai_str,
            )

    console.print(table)

    # 操作建议
    action_parts = []
    action_style = {"BUY": "green", "HOLD": "cyan", "SELL": "red", "WATCH": "yellow"}
    for action, count in [("BUY", buy_count), ("SELL", sell_count), ("WATCH", watch_count), ("HOLD", hold_count)]:
        if count > 0:
            style = action_style.get(action, "white")
            action_parts.append(f"[{style}]{action}×{count}[/{style}]")

    if action_parts:
        console.print(f"\n  操作建议: {'  '.join(action_parts)}")

    # TOP3推荐
    if top3_stocks:
        console.print(f"  [bold green]TOP3推荐[/bold green]: {' | '.join(top3_stocks)}")

    # ISS-031: 触发了买卖点的股票，补完整理由（短摘要在表格里截断会丢关键数值/MA偏离/盈利%）
    triggered = []
    for r in success_results:
        sd = r.get("strategy_decision")
        if not sd or not getattr(sd, "entry_exit", None):
            continue
        ee = sd.entry_exit
        if ee.get("entry_triggered") or ee.get("exit_triggered"):
            triggered.append((r, ee))
    if triggered:
        console.print(f"\n  [bold]买卖点触发详情：[/bold]")
        for r, ee in triggered:
            code = r["stock_code"]
            name = r.get("stock_name", "")
            if ee.get("entry_triggered"):
                ratio_pct = int(ee.get("entry_ratio", 0) * 100)
                reason = ee.get("entry_reason", "")
                console.print(f"  [green]▶[/green] {code} {name} 建仓{ratio_pct}%: {reason}")
            elif ee.get("exit_triggered"):
                action_cn = _exit_action_cn(ee.get('exit_action', ''), ee.get('exit_ratio', 0), ee.get('exit_type', ''))
                reason = ee.get("exit_reason", "")
                stop = ee.get("chandelier_stop_price")
                metric_str = f"止损价 ¥{stop:.2f} | " if stop else ""
                console.print(f"  [red]◀[/red] {code} {name} {action_cn}: {metric_str}{reason}")

    # 评分解读
    console.print(
        "\n  [dim]评分解读: "
        "综合分=加权总分(技术40%+情绪20%+流动20%+波动20%) | "
        "技术=核心信号(看这个最重要) | "
        "情绪=AI判断(50=中性,>50看多,<50看空) | "
        "流动=成交活跃度 | 波动=振幅适度性[/dim]"
    )


def _exit_action_cn(exit_action: str, exit_ratio: float, exit_type: str = "") -> str:
    """把内部动作枚举翻译成中文执行语义+子类型标签。"""
    # exit_type 子语义映射
    type_labels = {
        "chandelier_stop": "Chandelier止损",
        "trend_break": "趋势破坏",
        "take_profit": "止盈",
        "capital_outflow": "资金流出",
    }
    type_tag = type_labels.get(exit_type, exit_type.replace("_", " ").title()) if exit_type else ""

    if exit_action == "EXIT" or exit_ratio >= 1.0:
        base = "清仓"
    else:
        pct = int(exit_ratio * 100)
        base = f"减仓{pct}%"
    
    if type_tag and type_tag not in base:
        return f"{base}({type_tag})"
    return base


def _weinstein_stage(sd) -> str:
    """Weinstein四阶段分类（基于StockData技术指标）
    
    阶段1(筑底): MA20与MA60缠绕，价格在两者附近
    阶段2(上升): MA20>MA60，价格>MA20
    阶段3(顶部): 价格高位，MA走平或即将死叉
    阶段4(下跌): MA20<MA60，价格<MA20
    """
    if not sd:
        return "[dim]?[/dim]"
    try:
        ma20 = getattr(sd, 'ma20', None)
        ma60 = getattr(sd, 'ma60', None)
        price = getattr(sd, 'price', None)
        if ma20 is None or ma60 is None or price is None:
            return "[dim]?[/dim]"
        
        if ma20 > ma60:
            if price > ma20:
                return "[green]S2↑[/green]"
            elif price > ma60:
                return "[yellow]S2-[/yellow]"
            else:
                return "[yellow]S1[/yellow]"
        elif ma20 < ma60:
            if price < ma20:
                return "[red]S4↓[/red]"
            elif price < ma60:
                return "[red]S3[/red]"
            else:
                return "[yellow]S3[/yellow]"
        else:
            if price > ma20:
                return "[yellow]S1+[/yellow]"
            else:
                return "[yellow]S1[/yellow]"
    except Exception:
        return "[dim]?[/dim]"


def _format_entry_exit_brief(sd) -> str:
    """买卖点简要摘要，用于扫描表格列。

    这里不是要把所有细节都塞进一列，而是给 scan 结果提供一个高密度、低噪音的摘要：
    - 买点：建仓比例 + 关键理由截断
    - 卖点：动作+子语义 + 关键指标（Chandelier 用结构化止损价，其他用 reason 截断）
    - 无触发：统一显示为空，避免让用户误以为漏了信号

    ISS-031 收尾：尽量从结构化字段（chandelier_stop_price 等）取关键指标，
    避免对 reason 文本做正则提取（脆弱，随模板改写易 break）。
    """
    if not sd or not getattr(sd, "entry_exit", None):
        return "[dim]-[/dim]"
    ee = sd.entry_exit
    if ee.get("entry_triggered"):
        ratio_pct = int(ee.get("entry_ratio", 0) * 100)
        reason = ee.get("entry_reason", "")[:14]
        prefix = f"建{ratio_pct}%" if ratio_pct else "建仓"
        return f"[green]▶{prefix}: {reason}[/green]"
    if ee.get("exit_triggered"):
        # exit_action 是内部枚举（EXIT/TRIM），翻成中文加子语义（清仓/减仓+原因类型）
        action_cn = _exit_action_cn(ee.get('exit_action', ''), ee.get('exit_ratio', 0), ee.get('exit_type', ''))
        exit_type = ee.get("exit_type", "")
        # Chandelier 止损：从结构化字段拼"止损¥X"，比正则切 reason 稳
        if exit_type == "chandelier_stop":
            stop = ee.get("chandelier_stop_price")
            if stop:
                return f"[red]◀{action_cn}: 止损¥{stop:.2f}[/red]"
        # 其他类型回退到 reason 截断
        reason = ee.get("exit_reason", "")[:16]
        return f"[red]◀{action_cn}: {reason}[/red]"
    return "[dim]未触发[/dim]"


def _display_unranked_results(success_results: list[dict]):
    """展示无排名的深度分析结果（兜底，排名层未启用时使用）"""
    table = Table(title="深度分析结果", show_lines=False)
    table.add_column("代码", style="cyan", width=8)
    table.add_column("名称", style="white", width=10)
    table.add_column("决策", style="bold", width=6)
    table.add_column("评分", justify="right", width=6)
    table.add_column("仓位", width=8)
    table.add_column("语义", width=6)
    table.add_column("状态", width=10)
    table.add_column("阶段", width=6)
    table.add_column("买卖点", width=18)
    table.add_column("AI情绪", width=10)

    buy_count = 0
    sell_count = 0
    watch_count = 0
    hold_count = 0

    for r in success_results:
        dr = r.get("decision_result")
        sd = r.get("strategy_decision")
        ai_r = r.get("ai_result")

        decision = dr.decision.value if dr else "?"
        score = dr.score if dr else 0
        pos_action = sd.position_action.value if sd else "?"
        action_semantic = sd.action_semantic if sd and sd.action_semantic else "-"
        lifecycle = sd.lifecycle_after.value if sd else "?"

        # AI情绪（unranked表格）
        ai_str = "无数据"
        if ai_r and ai_r.adjusted:
            sentiment_map = {"bullish": "看多", "bearish": "看空", "neutral": "中性"}
            ai_str = f"{sentiment_map.get(ai_r.sentiment, '?')}({ai_r.confidence:.0%})"
        elif ai_r and not ai_r.adjusted:
            ai_str = f"未生效({ai_r.summary or '未知'})"

        # 决策颜色
        decision_style = {
            "BUY": "green", "HOLD": "cyan", "SELL": "red", "WATCH": "yellow"
        }.get(decision, "white")

        # 统计
        if decision == "BUY":
            buy_count += 1
        elif decision == "SELL":
            sell_count += 1
        elif decision == "WATCH":
            watch_count += 1
        else:
            hold_count += 1

        # Weinstein 阶段判断
        stock_d2 = dr.stock if dr and hasattr(dr, 'stock') else None
        stage_str = _weinstein_stage(stock_d2) if stock_d2 else "[dim]?[/dim]"
        
        table.add_row(
            r["stock_code"],
            r.get("stock_name", ""),
            f"[{decision_style}]{decision}[/{decision_style}]",
            f"{score:.2f}",
            pos_action,
            action_semantic,
            lifecycle,
            stage_str,
            _format_entry_exit_brief(sd),
            ai_str,
        )

    console.print(table)

    # 操作建议
    action_parts = []
    action_style = {"BUY": "green", "HOLD": "cyan", "SELL": "red", "WATCH": "yellow"}
    for action, count in [("BUY", buy_count), ("SELL", sell_count), ("WATCH", watch_count), ("HOLD", hold_count)]:
        if count > 0:
            style = action_style.get(action, "white")
            action_parts.append(f"[{style}]{action}×{count}[/{style}]")

    if action_parts:
        console.print(f"\n  操作建议: {'  '.join(action_parts)}")


def show_expect(days: int = 30):
    """预期事件日历 + 预期透支度（v0.8.7 预期管理 Phase 1，纯展示不进决策链）

    事前前瞻：事件落地前提示预期透支，与 events（事后反应）互补。
    自动加载持仓股 codes 拉对应财报披露日；不进决策链。
    """
    from src.core.expectation import show_expect as _render_expect
    codes = None
    try:
        from src.data.portfolio import PortfolioManager
        pm = PortfolioManager()
        positions = pm.list_positions()
        if positions:
            codes = [p.stock_code for p in positions]
            console.print(f"  [dim]持仓 {len(codes)} 只，拉取对应财报披露日[/dim]")
    except Exception as e:
        logger.debug("持仓加载失败: %s", e)
    _render_expect(days=days, codes=codes)


def show_fear(args: dict):
    """市场恐慌指数（v0.8.10）：总览 / 多周期回顾 / 涨停池历史回填。

    纯客观计算（AI 调用次数=0），成分级溯源 + 缺失显式降级，详见
    docs/2026-09-13_市场恐慌指数_评估与实现方案.md。
    """
    from src.core.fear_index import display as fear_display
    from src.core.fear_index import (
        get_fear_history_summary, get_fear_report, run_backfill,
    )
    action = args.get("action", "overview")
    refresh = args.get("refresh", False)

    if action == "history":
        summary = get_fear_history_summary(
            make_chart=args.get("chart", True), refresh=refresh)
        if "error" in summary:
            console.print(f"  [yellow]⚠ {summary['error']}[/]")
            return
        fear_display.show_history(summary)
        return

    if action == "backfill":
        days = args.get("days", 250)
        console.print(f"  [dim]涨停池历史回填: 近 {days} 个交易日 × 3 池，"
                      f"节流下约 {days * 3 * 0.5 / 60:.0f} 分钟，已落盘日期自动跳过（断点续传）[/]")
        stats = run_backfill(days=days, progress=fear_display.print_backfill_progress)
        if "error" in stats:
            console.print(f"  [yellow]⚠ {stats['error']}[/]")
            return
        console.print(
            f"  回填完成: 共{stats['total']}个交易日，"
            f"新填 {stats['filled']}、已有 {stats['skipped']}、失败 {stats['failed']}"
            f"（失败日期重跑本命令自动补）")
        light = stats.get("light_history", {})
        bad = [k for k, v in light.items() if v == "failed"]
        if bad:
            console.print(f"  [yellow]⚠ 轻量序列更新失败: {','.join(bad)}"
                          f"（沿用旧序列，稍后重跑自动补）[/]")
        return

    report = get_fear_report(scope_text=args.get("scope", ""), refresh=refresh)
    if "error" in report:
        console.print(f"  [yellow]⚠ {report['error']}[/]")
        return
    fear_display.show_overview(report)


def scan_events(ai_debug: bool = False):
    """事件驱动扫描 - 检测重大市场事件并预警"""
    from src.core.event_layer import EventLayer
    from src.data.portfolio import PortfolioManager

    config = load_config()
    event_config = config.get("event", {})
    ai_config = config.get("ai", None)
    if ai_debug and ai_config:
        ai_config["debug"] = True

    if not event_config.get("enabled", False):
        console.print("[yellow]事件驱动层未启用[/yellow]（在 configs/settings.yaml 的 event.enabled 中开启）")
        return

    # 创建EventLayer
    event_layer = EventLayer(event_config, ai_config=ai_config)

    console.print(f"\n[bold cyan]⚡ 事件驱动扫描[/bold cyan]")
    console.print(f"  关键词扫描: {'✓' if event_layer.keyword_scan_enabled else '✗'}")
    console.print(f"  AI分类: {'✓' if event_layer._ai_available else '✗ (API不可用)'}")
    console.print(f"  持仓扫描: {'✓' if event_layer.portfolio_scan_enabled else '✗'}")
    console.print()

    # 获取持仓列表
    positions = []
    if event_layer.portfolio_scan_enabled:
        try:
            pm = PortfolioManager()
            positions = pm.list_positions()
            if positions:
                console.print(f"  持仓: {len(positions)}只")
        except Exception as e:
            # ISS-078：持仓事件扫描的 fail-open 必须留痕（此前静默跳过持仓事件）
            logger.warning(f"持仓读取失败，本次事件扫描跳过持仓事件: {e}")

    # 执行完整扫描
    with console.status("扫描事件中..."):
        events = event_layer.detect_all(positions=positions if positions else None)

    # 展示结果
    if not events:
        console.print(f"\n[green]✓ 未检测到重大市场事件[/green]")
        return

    # 事件预警展示
    console.print(f"\n[bold]⚡ 事件预警 ({len(events)}条)[/bold]")

    # 事件表格
    table = Table(show_lines=False, expand=True)
    table.add_column("等级", width=4, justify="center")
    table.add_column("类型", width=8)
    table.add_column("情绪", width=6)
    table.add_column("范围", width=6)
    table.add_column("摘要", style="white", overflow="fold")
    table.add_column("四要素", style="dim", overflow="fold")
    table.add_column("来源", style="dim", overflow="fold")
    table.add_column("检测方式", style="dim", overflow="fold")

    impact_icons = {1: "·", 2: "🟡", 3: "🟠", 4: "🔴", 5: "🔴"}
    event_type_cn = {
        "policy": "政策", "war": "地缘", "earnings": "财报",
        "macro": "宏观", "black_swan": "黑天鹅", "market_crash": "暴跌", "none": ""
    }
    sentiment_cn = {"bullish": "利好", "bearish": "利空", "neutral": "中性"}
    sentiment_colors = {"bullish": "green", "bearish": "red", "neutral": "yellow"}
    scope_cn = {"market": "全市场", "sector": "行业", "stock": "个股", "unknown": "范围不明"}
    method_cn = {"keyword": "关键词", "ai": "AI", "rule": "规则"}

    for event in events:
        icon = impact_icons.get(event.impact_level, "·")
        evt_cn = event_type_cn.get(event.event_type, event.event_type)
        sent_cn = sentiment_cn.get(event.sentiment, event.sentiment)
        sent_color = sentiment_colors.get(event.sentiment, "white")
        scp_cn = scope_cn.get(event.scope, event.scope)
        mth_cn = method_cn.get(event.detection_method, event.detection_method)

        # 受影响标的
        affected = ""
        if event.affected_codes:
            affected = f" [{','.join(event.affected_codes[:3])}]"

        # 四要素（仅 AI 检测的事件有）
        fe = event.four_elements
        if fe:
            auth = fe.get("authenticity", 0)
            auth_color = "red" if auth < 30 else ("yellow" if auth < 60 else "green")
            fe_str = (f"真[{auth_color}]{auth:.0f}[/{auth_color}] "
                      f"传{fe.get('virality', 0):.0f} "
                      f"规{fe.get('scale', 0):.0f} "
                      f"时{fe.get('timeliness', 0):.0f}")
        else:
            fe_str = "-"

        table.add_row(
            f"{icon}{event.impact_level}",
            evt_cn,
            f"[{sent_color}]{sent_cn}[/{sent_color}]",
            scp_cn,
            f"{event.summary}{affected}",
            fe_str,
            (event.source or "")[:30],
            mth_cn,
        )

    console.print(table)

    # 真实性存疑事件提示（笨总四要素，真实性<30 已降级，提示用户核实）
    suspect = [e for e in events
               if e.four_elements and e.four_elements.get("authenticity") < 30]
    if suspect:
        console.print(f"\n[bold red]⚠ 真实性存疑事件 ({len(suspect)}条，已降级，请人工核实):[/bold red]")
        for event in suspect:
            console.print(f"  ❓ {event.summary} — 真实性仅 {event.four_elements['authenticity']:.0f}/100（单一来源/疑似伪信号）")

    # 高影响事件预警
    high_impact = [e for e in events if e.impact_level >= 4]
    if high_impact:
        console.print(f"\n[bold red]⚠ 高影响事件 ({len(high_impact)}条):[/bold red]")
        for event in high_impact:
            evt_cn = event_type_cn.get(event.event_type, event.event_type)
            console.print(f"  🔴 [{evt_cn}] {event.summary} — {event.source}")

    # 事件对策略的影响
    if events:
        top_event = max(events, key=lambda e: e.impact_level)
        if top_event.impact_level >= 3:
            ai_result = event_layer.to_ai_modifier_result(top_event)
            console.print(f"\n[bold]策略影响预判：[/bold]")
            if ai_result.score_adjustment != 0:
                direction = "压制" if ai_result.score_adjustment < 0 else "增强"
                console.print(f"  信号{direction}: {abs(ai_result.score_adjustment):.1%}")
            if ai_result.position_cap < 1.0:
                console.print(f"  仓位上限: {ai_result.position_cap:.0%}")
            if ai_result.force_state:
                console.print(f"  [bold red]状态干预: {ai_result.force_state}[/bold red]")


def _validate_scan_budget_cli(parser, args):
    """独立 CLI 的 `--budget` 接线门（T05-O）。

    合法入口只有 `--scan [规则/主题] --scan-deep --budget 秒`；缺值/重复/非有限/
    非正数/粘连未知形状由 argparse/本门在业务前拒绝；与其它动作/参数混用同样拒绝，
    不能静默忽略。返回已校验的有限正数秒（无 --budget 返回 None）。
    """
    raw_list = getattr(args, "budget", None)
    if raw_list is None:
        return None
    import math

    if not isinstance(raw_list, list) or len(raw_list) != 1:
        parser.error("--budget 只能给一次（重复无效）")
    text = str(raw_list[0]).strip()
    try:
        value = float(text)
    except (TypeError, ValueError):
        parser.error("--budget 值无效（需有限正数秒）")
    if not math.isfinite(value) or value <= 0:
        parser.error("--budget 值无效（需有限正数秒）")
    if getattr(args, "scan", None) is None or not getattr(args, "scan_deep", False):
        parser.error("--budget 仅用于 --scan [规则/主题] --scan-deep 自动深度分析")

    other = []
    for name in ("file", "live", "backtest", "batch_backtest_codes", "pos_add",
                 "pos_remove", "name", "price", "scan_list_rules",
                 "scan_list_industries", "scan_list_concepts", "events", "chat"):
        if getattr(args, name, None):
            other.append(name)
    for name in ("pos_list", "portfolio"):
        if getattr(args, name, False):
            other.append(name)
    if getattr(args, "ratio", 0.20) != 0.20:
        other.append("ratio")
    if getattr(args, "start", None):
        other.append("start")
    if getattr(args, "end", None):
        other.append("end")
    if getattr(args, "capital", 100000.0) != 100000.0:
        other.append("capital")
    if getattr(args, "backtest_mode", "framework_strict") != "framework_strict":
        other.append("backtest_mode")
    if getattr(args, "layer_mode",
               "decision_strategy_execution") != "decision_strategy_execution":
        other.append("layer_mode")
    for name in ("export_analysis_json", "export_analysis_txt",
                 "export_layer_comparison_json", "export_layer_comparison_txt",
                 "export_validation_json", "export_validation_txt",
                 "export_batch_validation_json", "export_batch_validation_txt"):
        if getattr(args, name, None):
            other.append(name)
    if other:
        parser.error("--budget 不与其它动作/参数混用（" + "、".join(other)
                     + "）；本次未开始扫描")
    return value


def main():
    """主入口"""
    import argparse
    from src.data.source_check import fix_curl_ssl_paths

    fix_curl_ssl_paths()

    parser = argparse.ArgumentParser(
        description="暮云思辨投资助手 - AI驱动的A股交易行为约束系统",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
使用示例:
  python -m src.cli.main                              # 交互模式
  python -m src.cli.main sample_data.json             # JSON文件模式
  python -m src.cli.main --live 600519               # 实时行情模式(通过AKShare)
  python -m src.cli.main -l 000001                   # 实时行情模式
  python -m src.cli.main -l 000001 --no-ai           # 实时行情但禁用AI调节
  python -m src.cli.main -l 000001 --ai-provider kimi # 临时切换为Kimi API
  python -m src.cli.main --backtest 600519           # 回测模式(默认近1年)
  python -m src.cli.main --backtest 600519 -s 2024-01-01 -e 2025-01-01  # 自定义区间
  python -m src.cli.main --backtest 600519 --capital 200000  # 自定义初始资金
    python -m src.cli.main --backtest 600519 --backtest-mode legacy_compatible  # 旧版兼容门控

持仓管理:
  python -m src.cli.main --pos-list                                     # 查看所有持仓
  python -m src.cli.main --pos-add 002192 --name 融捷股份 --price 35.20  # 添加持仓
  python -m src.cli.main --pos-add 002192 --name 融捷股份 --ratio 0.40   # 添加持仓(指定仓位)
  python -m src.cli.main --pos-remove 002192                           # 删除持仓

一键扫描:
  python -m src.cli.main --portfolio                                   # 分析所有持仓股
    python -m src.cli.main --scan                                        # 全市场默认扫描
    python -m src.cli.main --scan 缩量                                   # 按规则扫描（规则模糊匹配）
    python -m src.cli.main --scan AI                                     # 单个主题词扫描
    python -m src.cli.main --scan AI,半导体,机器人                        # 多个主题词扫描（英文逗号分隔）
    python -m src.cli.main --scan AI --scan-deep --budget 600           # 自动深度分析可选启动预算

AI配置:
  在 configs/settings.yaml 的 ai 节填写 API Key
  DeepSeek: ai.deepseek.api_key 或环境变量 DEEPSEEK_API_KEY
  Kimi: ai.kimi.api_key 或环境变量 KIMI_API_KEY
        """
    )
    parser.add_argument(
        "file",
        nargs="?",
        help="JSON数据文件路径"
    )
    parser.add_argument(
        "-l", "--live",
        metavar="STOCK_CODE",
        help="实时行情模式，通过AKShare获取股票数据"
    )
    parser.add_argument(
        "-b", "--backtest",
        metavar="STOCK_CODE",
        help="回测模式，用历史数据验证策略"
    )
    parser.add_argument(
        "--batch-backtest-codes",
        metavar="CODES",
        help="批量回测验证股票代码，使用逗号分隔，例如 002192,600519,000001"
    )
    parser.add_argument(
        "-s", "--start",
        metavar="DATE",
        help="回测起始日期 (YYYY-MM-DD)，默认为1年前"
    )
    parser.add_argument(
        "-e", "--end",
        metavar="DATE",
        help="回测结束日期 (YYYY-MM-DD)，默认为今天"
    )
    parser.add_argument(
        "--capital",
        type=float,
        default=100000.0,
        help="回测初始资金 (默认: 100000)"
    )
    parser.add_argument(
        "--backtest-mode",
        choices=["framework_strict", "legacy_compatible"],
        default="framework_strict",
        help="回测执行模式：framework_strict(默认，按最新框架) / legacy_compatible(保留旧门控)"
    )
    parser.add_argument(
        "--layer-mode",
        choices=["decision_only", "decision_strategy", "decision_strategy_execution"],
        default="decision_strategy_execution",
        help="回测分层模式：decision_only / decision_strategy / decision_strategy_execution(默认)"
    )
    parser.add_argument(
        "--export-analysis-json",
        metavar="PATH",
        help="导出 AI 分析用 JSON 载荷（含汇总指标、交易记录、每日快照）"
    )
    parser.add_argument(
        "--export-analysis-txt",
        metavar="PATH",
        help="导出 AI 分析用文本摘要"
    )
    parser.add_argument(
        "--export-layer-comparison-json",
        metavar="PATH",
        help="导出 decision_only / decision_strategy / decision_strategy_execution 三层对照 JSON"
    )
    parser.add_argument(
        "--export-layer-comparison-txt",
        metavar="PATH",
        help="导出三层对照文本分析报告（含逐日层间分歧明细）"
    )
    parser.add_argument(
        "--export-validation-json",
        metavar="PATH",
        help="导出 lookahead / 样本内外 / walk-forward 验证 JSON"
    )
    parser.add_argument(
        "--export-validation-txt",
        metavar="PATH",
        help="导出 lookahead / 样本内外 / walk-forward 验证文本"
    )
    parser.add_argument(
        "--export-batch-validation-json",
        metavar="PATH",
        help="导出多标的批量验证 JSON 汇总"
    )
    parser.add_argument(
        "--export-batch-validation-txt",
        metavar="PATH",
        help="导出多标的批量验证文本汇总"
    )
    parser.add_argument(
        "-v", "--version",
        action="version",
        # v0.8.17：分析证据层+分析对比；版本号与 start.py/AGENTS.md 统一
        version="%(prog)s v0.8.42 (笨总评分+跳法A气宗/剑宗+PlanGuard+买卖点精确触发+预期事件日历+chat全命令桥+上下文护栏+市场恐慌指数+扫描复盘+观察池+持仓事实分离+统一终态+共享账户today工作台+影子对照+本地只读研究视图+证据数值与单位核验+行业账户待核提示+TUI/Web账户事实统一+显式快照同源+共享配置入口+缓存异常时间隔离+缓存原子写入+研究归档现金资料+财务返回主体与期间核对+本地财报材料归档+本地现金数字核对+当次官方财报字段核对+现金跨期条件化观察)"
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="显示详细日志（INFO级别），默认只显示警告"
    )
    parser.add_argument(
        "--debug",
        action="store_true",
        help="显示调试日志（DEBUG级别），包含所有内部信息"
    )

    # ===== AI调节层参数（v0.8.0）=====
    ai_group = parser.add_argument_group("AI调节层")
    ai_group.add_argument(
        "--no-ai",
        action="store_true",
        help="禁用AI调节层（仅使用技术面分析）"
    )
    ai_group.add_argument(
        "--ai-provider",
        metavar="PROVIDER",
        choices=["deepseek", "kimi"],
        help="临时切换AI提供商（deepseek/kimi）"
    )

    # ===== 持仓管理子命令 =====
    pos_group = parser.add_argument_group("持仓管理")
    pos_group.add_argument(
        "--pos-add",
        metavar="STOCK_CODE",
        help="手动添加持仓记录（如：--pos-add 002192 --name 融捷股份 --price 35.20 --ratio 0.20）"
    )
    pos_group.add_argument(
        "--pos-list",
        action="store_true",
        help="列出所有持仓记录"
    )
    pos_group.add_argument(
        "--pos-remove",
        metavar="STOCK_CODE",
        help="删除持仓记录"
    )
    pos_group.add_argument(
        "--name",
        metavar="STOCK_NAME",
        help="持仓添加时的股票名称"
    )
    pos_group.add_argument(
        "--price",
        type=float,
        metavar="PRICE",
        help="持仓添加时的开仓价格"
    )
    pos_group.add_argument(
        "--ratio",
        type=float,
        default=0.20,
        metavar="RATIO",
        help="持仓添加时的仓位比例（默认0.20即20%%）"
    )
    pos_group.add_argument(
        "-p", "--portfolio",
        action="store_true",
        help="一键扫描所有持仓股，逐个分析并汇总"
    )

    # ===== 全市场扫描参数（v0.8.0 Phase 2）=====
    scan_group = parser.add_argument_group("全市场扫描")
    scan_group.add_argument(
        "--scan",
        nargs="?",
        # v0.8.7.5 审计修复 A30：const 原为 "default"，--scan 裸用会把它当规则名去模糊匹配，
        # 必打一条"主题词 'default' 未匹配"告警。直接落默认规则名。
        const="healthy_pullback",
        metavar="RULE_OR_QUERY",
        help="全市场扫描。可传规则名/规则关键词，也可直接传单个或多个主题词；多个主题请用英文逗号分隔，如 AI,半导体,机器人"
    )
    scan_group.add_argument(
        "--scan-deep",
        action="store_true",
        help="扫描时自动执行深度分析（跳过用户选择）"
    )
    scan_group.add_argument(
        "--budget",
        action="append",
        metavar="SECONDS",
        default=None,
        help="可选启动预算秒数（有限正数；仅与 --scan ... --scan-deep 自动深度分析同用；"
             "到期不再开始新股票，当前股票会跑完；非强制中断、非费用上限）"
    )
    scan_group.add_argument(
        "--scan-list-rules",
        action="store_true",
        help="列出所有可用的扫描规则"
    )
    scan_group.add_argument(
        "--scan-list-industries",
        action="store_true",
        help="列出所有行业板块（含涨跌幅）"
    )
    scan_group.add_argument(
        "--scan-list-concepts",
        action="store_true",
        help="列出所有概念板块（含涨跌幅）"
    )

    # ===== 事件驱动参数（v0.8.0 Phase 3）=====
    event_group = parser.add_argument_group("事件驱动")
    event_group.add_argument(
        "--events",
        action="store_true",
        help="扫描重大市场事件并预警（宏观+持仓+规则）"
    )

    # Chat Agent参数
    chat_group = parser.add_argument_group("Chat Agent")
    chat_group.add_argument(
        "--chat",
        action="store_true",
        help="进入Chat Agent对话模式（自然语言交互）"
    )

    args = parser.parse_args()

    # T05-O：--budget 只属于 --scan --scan-deep 自动深度分析；坏值/混用在业务前拒绝
    _cli_scan_budget = _validate_scan_budget_cli(parser, args)

    # 根据参数调整日志级别
    if args.debug:
        logging.getLogger().setLevel(logging.DEBUG)
    elif args.verbose:
        logging.getLogger().setLevel(logging.INFO)

    # ===== AI参数处理（v0.8.0）=====
    # --no-ai 全局禁用AI；--ai-provider 临时切换提供商
    # 这通过修改 load_config 返回的 dict 中的 ai 配置来实现
    _ai_override = {}
    if hasattr(args, 'no_ai') and args.no_ai:
        _ai_override['disable_ai'] = True
    if hasattr(args, 'ai_provider') and args.ai_provider:
        _ai_override['provider'] = args.ai_provider

    # ===== 持仓管理子命令 =====
    if args.pos_list:
        manage_positions("list")
    elif args.pos_add:
        manage_positions("add", args.pos_add, args.name, args.price, args.ratio)
    elif args.pos_remove:
        manage_positions("remove", args.pos_remove)
    elif args.portfolio:
        analyze_portfolio(ai_overrides=_ai_override)
    elif hasattr(args, 'scan_list_rules') and args.scan_list_rules:
        # 列出可用扫描规则
        from src.scanner.scanner_engine import ScannerEngine
        config = load_config()
        scanner_cfg = config.get("scanner", {})
        engine = ScannerEngine(rules_path=scanner_cfg.get("rules_path", "./src/scanner/scan_rules.yaml"))
        rules = engine.get_available_rules()
        table = Table(title="可用扫描规则")
        table.add_column("规则名", style="cyan")
        table.add_column("中文名", style="white")
        table.add_column("描述")
        for r in rules:
            table.add_row(r["name"], r["display_name"], r["description"])
        console.print(table)
    elif hasattr(args, 'scan_list_industries') and args.scan_list_industries:
        # 列出行业板块
        from src.scanner.scanner_engine import ScannerEngine
        engine = ScannerEngine()
        industries = engine.get_industry_list()
        if not industries:
            console.print("[yellow]行业板块数据获取失败[/yellow]")
        else:
            table = Table(title=f"行业板块 ({len(industries)}个)")
            table.add_column("行业", style="cyan")
            table.add_column("涨跌幅%", justify="right")
            for ind in industries[:50]:  # 只显示前50个
                change = ind.get("change_pct", 0)
                style = "red" if change > 0 else "green" if change < 0 else "white"
                table.add_row(ind["name"], f"[{style}]{change:+.2f}[/{style}]")
            console.print(table)
            if len(industries) > 50:
                console.print(f"  [dim]... 共{len(industries)}个行业，仅显示前50个[/dim]")
    elif hasattr(args, 'scan_list_concepts') and args.scan_list_concepts:
        from src.scanner.scanner_engine import ScannerEngine
        engine = ScannerEngine()
        concepts = engine.get_concept_list()
        if not concepts:
            console.print("[yellow]概念板块数据获取失败[/yellow]")
        else:
            table = Table(title=f"概念板块 ({len(concepts)}个)")
            table.add_column("概念", style="cyan")
            table.add_column("涨跌幅%", justify="right")
            for item in concepts[:50]:
                change = item.get("change_pct", 0)
                style = "red" if change > 0 else "green" if change < 0 else "white"
                table.add_row(item["name"], f"[{style}]{change:+.2f}[/{style}]")
            console.print(table)
            if len(concepts) > 50:
                console.print(f"  [dim]... 共{len(concepts)}个概念，仅显示前50个[/dim]")
    elif hasattr(args, 'scan') and args.scan:
        # 全市场扫描（无预算保持旧调用形状；显式预算只附加 budget_seconds）
        _scan_market_kwargs = {
            "rule_name": args.scan or "healthy_pullback",
            "market_query": None,
            "deep": getattr(args, 'scan_deep', False),
            "ai_enabled": not _ai_override.get('disable_ai', False),
        }
        if _cli_scan_budget is not None:
            _scan_market_kwargs["budget_seconds"] = _cli_scan_budget
        scan_market(**_scan_market_kwargs)
    elif hasattr(args, 'events') and args.events:
        # 事件驱动扫描
        scan_events(ai_debug=getattr(args, 'debug', False))
    elif getattr(args, 'batch_backtest_codes', None):
        # 批量回测验证模式
        from datetime import datetime, timedelta
        stock_codes = [normalize_stock_code(item) for item in args.batch_backtest_codes.split(",") if item.strip()]
        if not stock_codes:
            console.print("[red]批量回测验证至少需要一个股票代码[/red]")
            sys.exit(1)
        start_date = args.start or (datetime.now() - timedelta(days=365)).strftime("%Y-%m-%d")
        end_date = args.end or datetime.now().strftime("%Y-%m-%d")
        batch_payload = run_batch_validation(
            stock_codes=stock_codes,
            start_date=start_date,
            end_date=end_date,
            capital=args.capital,
            backtest_mode=args.backtest_mode,
            export_batch_validation_json_path=args.export_batch_validation_json,
            export_batch_validation_txt_path=args.export_batch_validation_txt,
            layer_mode=args.layer_mode,
        )
        if batch_payload["summary"]["failure_count"]:
            sys.exit(1)
    elif args.backtest:
        # 回测模式
        from datetime import datetime, timedelta
        from src.core.backtest_engine import BacktestDataError

        start_date = args.start or (datetime.now() - timedelta(days=365)).strftime("%Y-%m-%d")
        end_date = args.end or datetime.now().strftime("%Y-%m-%d")
        try:
            run_backtest(
                args.backtest,
                start_date,
                end_date,
                args.capital,
                args.backtest_mode,
                args.export_analysis_json,
                args.export_analysis_txt,
                args.export_layer_comparison_json,
                args.export_layer_comparison_txt,
                args.export_validation_json,
                args.export_validation_txt,
                args.layer_mode,
            )
        except BacktestDataError as exc:
            console.print(str(exc), style="red", markup=False)
            sys.exit(1)
    elif args.live:
        # 实时行情模式
        analyze_live(args.live, ai_overrides=_ai_override)
    elif args.file:
        # 文件模式
        json_path = args.file
        if not Path(json_path).exists():
            console.print(f"[red]文件不存在: {json_path}[/red]")
            sys.exit(1)
        analyze_json(json_path)
    elif args.chat:
        # Chat Agent对话模式
        from src.chat.agent import run_chat_repl
        config = load_config()
        run_chat_repl(config)
    else:
        # 交互模式
        try:
            analyze_interactive()
        except KeyboardInterrupt:
            console.print("\n[yellow]已取消操作[/yellow]")


if __name__ == "__main__":
    main()


def _research_corrections(rest: list[str]) -> None:
    """Read the existing original-version links without starting research."""
    from rich.text import Text
    from src.data.research_store import ResearchStore

    as_json = "--json" in rest
    flags = [p for p in rest if p.startswith("--")]
    codes = [p for p in rest if not p.startswith("--")]
    code = normalize_stock_code(codes[0]) if len(codes) == 1 else ""
    if (not re.fullmatch(r"[0-9]{6}", code) or flags.count("--corrections") != 1
            or flags.count("--json") > 1 or set(flags) - {"--corrections", "--json"}):
        reason = "请单独运行 research <代码> --corrections [--json]，不要混用采集或其他研究参数。"
        if as_json:
            print(json.dumps({"result": "FAILED", "reason": reason}, ensure_ascii=False))
        else:
            console.print(Text(reason))
        return

    def version(row):
        return {
            "verification_id": row["verification_id"],
            "evidence_id": row.get("raw_evidence_ref"),
            "disclosure_date": row.get("publication_date") or row.get("disclosure_date"),
            "source_url": row.get("source_url"),
            "file_hash": row.get("file_hash"),
            "value": row.get("raw_value", row.get("issuer_value")),
            "unit": row.get("unit"),
            "verification_level": row.get("verification_level"),
            "correction_search_status": row.get("correction_search_status"),
        }

    rows = ResearchStore().list_original_verifications(security_id=code)
    by_id = {(row["verification_id"], row.get("period_end")): row for row in rows}
    corrections = []
    for row in rows:
        old_id = row.get("supersedes_ref")
        if not old_id:
            continue
        period = row.get("period_end")
        previous = by_id.get((old_id, period))
        corrections.append({
            "period_end": period, "metric": row.get("metric") or row.get("field"),
            "previous_id": old_id, "previous": version(previous) if previous else None,
            "current": version(row),
        })
    scope = "只查本机已登记的版本，未联网；没有记录不代表没有公开更正。"
    if as_json:
        print(json.dumps({"security_id": code, "scope": scope,
                          "corrections": corrections}, ensure_ascii=False))
        return

    console.print(Text(f"{code} 更正与修订记录：{len(corrections)} 条。{scope}"))
    for row in corrections:
        console.print(Text(f"报告期 {row['period_end']} ｜ 指标 {row['metric'] or '未记录'}"))
        for label, item in (("原版", row["previous"]), ("更正版", row["current"])):
            if item is None:
                console.print(Text(f"原版 {row['previous_id']}：本机未找到该期记录"))
                continue
            value = item["value"] if item["value"] is not None else "未记录"
            console.print(Text(
                f"{label} {item['disclosure_date'] or '日期未记录'} ｜ {value} {item['unit'] or ''} ｜ "
                f"登记 {item['verification_id']} ｜ 证据 {item['evidence_id'] or '未记录'}"))
            level = item["verification_level"]
            search = item["correction_search_status"]
            level_text = {
                "pending": "待人工核定",
                "cross_checked_pending_original": "供应商已交叉对照，原件待核定",
                "verified_against_original": "已按发行人原件核定",
                "unregistered": "未登记",
            }.get(level, level or "未记录")
            search_text = {
                "not_performed": "未执行更正检索",
                "verified_notice_found": "已找到更正公告",
            }.get(search, search or "未记录")
            console.print(Text(f"核定：{level_text} ｜ 更正检索：{search_text}"))
            console.print(Text(f"来源 {item['source_url'] or '未记录'}"))


def research_command(rest: list):
    """research 单股研究工作台（plan/fusion iteration2 R8 + iteration3 J3 接线）。

    一次单股研究即有中长期比较、系统草稿、待验证节点——不用用户编事实解锁。
    J3：归档读取/按需补采 → 合格因子 → 评估持久化 → 草稿入计划库（可 plan2 找回）。
    用法:
      research <代码>            研究链（归档证据优先；无归档给具体缺口）
      research <代码> --capture  缺失季度联网补采（baostock，真实网络；已归档零重复抓取）
      research <代码> --json     输出机器可读结果（跨入口一致的数据源）
      research <代码> --corrections [--json] 只读查询本机已登记的更正与修订版本
      research <代码> --cash-materials 位置清单.json [--json]
                                 本地原件与供应商留样独立归档待核，不生成研究草稿
      research <代码> --cash-verify 材料ID [--source-check [--industry-check]] [--json]
                                 默认离线比较；source-check当次核对官方PDF及字段，再加industry-check，
                                 合计PDF一次、SSE一次查询本次行业适用性；历史资格仍待核，不生成草稿
      research <代码> --claims 主张.json --checkpoint 描述 --confirm-risk [--ref 证据ID]
        --review-at 2026-10-30T16:00:00+08:00 --refute-if 推翻事实 --on-expiry REVIEW_REQUIRED
                                 检查点从公开入口绑定已核验证据（L2/V4：--ref 可重复；
                                 未给引用列可选证据与缺口；伪引用/错主体拒绝）
    输出：MID/LONG 各一句资格结论与理由 + 系统草稿（已存计划库，未激活） +
    待验证节点 + 严格快照拒收摘要。chat/Web/TUI 未适配研究入口（显式未支持）。
    """
    from rich.console import Console as _C
    from datetime import datetime
    rest = [p for p in (rest or []) if p.strip()]
    if "--corrections" in rest:
        _research_corrections(rest)
        return
    if "--cash-verify" in rest or "--source-check" in rest or "--industry-check" in rest:
        from rich.text import Text
        from src.core.research_application import ResearchApplicationService
        from src.data.research_store import ResearchStore
        import json as _json
        def verify_error(code, reason):
            if "--json" in rest:
                print(_json.dumps({"result": "FAILED", "error": code, "reason": reason}, ensure_ascii=False))
            else:
                console.print(Text("现金数值核对失败：" + reason))
        flags = [p for p in rest if p.startswith("--")]
        if any(p not in ("--cash-verify", "--source-check", "--industry-check", "--json") for p in flags):
            verify_error("mixed_research_flags", "不能混用材料导入、采集、主张、检查点或风险参数；请单独核对")
            return
        if ("--cash-verify" not in rest or flags.count("--source-check") > 1
                or flags.count("--industry-check") > 1
                or ("--industry-check" in rest and "--source-check" not in rest)):
            verify_error("invalid_source_check", "--source-check 仅可随单次 --cash-verify material_id 使用")
            return
        index = rest.index("--cash-verify")
        if (flags.count("--cash-verify") != 1 or flags.count("--json") > 1
                or index + 1 >= len(rest) or not re.fullmatch(r"[0-9a-f]{64}", rest[index + 1])):
            verify_error("invalid_material_id", "--cash-verify 需要归档回执中的 material_id")
            return
        codes = [p for i, p in enumerate(rest) if i not in (index, index + 1) and p not in ("--json", "--source-check", "--industry-check")]
        if len(codes) != 1 or not re.fullmatch(r"[0-9]{6}", normalize_stock_code(codes[0])):
            verify_error("invalid_security", "需要一个证券代码与对应材料回执")
            return
        app = ResearchApplicationService(store=ResearchStore(), plans_store=None, assessment_store=None)
        try:
            if "--source-check" in rest:
                options = {"industry_check": True} if "--industry-check" in rest else {}
                result = app.check_cash_source(normalize_stock_code(codes[0]), rest[index + 1], **options)
            else:
                result = app.verify_cash_material(normalize_stock_code(codes[0]), rest[index + 1],
                                                  as_of=datetime.now().astimezone())
        except Exception:
            verify_error("verification_unavailable", "材料或依赖缺失、损坏或存储不可用；核对归档回执后重试，未承诺核对成功")
            return
        if "--json" in rest:
            print(_json.dumps(result, ensure_ascii=False))
        else:
            identity = result.get("source_check_id", result.get("proof_id", ""))
            console.print(Text("现金数值核对：" + result["result"] + "；记录 " + identity))
            console.print(Text(result["summary"]))
            field_labels = {"netProfit": "合并净利润", "operatingCashFlow": "经营现金净额", "CFOToNP": "现金÷净利润"}
            for field in result.get("qualified_field_observations", []):
                console.print(Text(f"{field_labels.get(field['metric'], field['metric'])} ({field['metric']}) {field['display_value']} {field['unit']} ｜ {field['period_start']}至{field['period_end']} ｜ {field['role']} ｜ evidence {field['evidence_id']}"))
            if "--source-check" in rest:
                console.print(Text(f"来源 {result.get('source_uri')} ｜ SHA256 {result.get('pdf_sha256')} ｜ 实际观察 {result.get('observed_as_of')}"))
                console.print(Text("独立离线数值比较：" + result.get("offline_numeric_result", "PENDING_REVIEW") + "；仅为本地算术核对，不授予来源或历史资格"))
                for gap in result.get("supplier_gaps", []):
                    console.print(Text("供应商交叉待核：" + gap))
            if "--industry-check" in rest:
                premise = result.get("industry_premise") or {}
                observed = result.get("current_cash_observations") or {}
                console.print(Text("当次SSE转述行业：" + premise.get("status", "UNKNOWN") + " ｜ "
                    + str(premise.get("CSRC_CODE", "")) + "/" + str(premise.get("CSRC_GREAT_CODE", ""))
                    + " " + str(premise.get("CSRC_GREAT_CODE_DESC", ""))))
                console.print(Text(observed.get("summary", "本次行业与可比观察待核")))
                console.print(Text("行业来源 " + str(premise.get("source_uri", "")) + " ｜ SHA256 "
                    + str(premise.get("response_sha256", "")) + " ｜ 实际观察 " + str(premise.get("observed_as_of", ""))))
                console.print(Text("仅当前SSE转述CAPCO分类；比较栏来自后年文档，不证明历史行业或该期首发；ROE未核，持续性UNKNOWN"))
                for gap in premise.get("gaps", []) + observed.get("gaps", []):
                    console.print(Text("行业/观察待核：" + gap))
            for gap in result["gaps"]:
                console.print(Text("待核：" + gap))
        return
    if "--cash-materials" in rest:
        # Local intake has a separate lifecycle from research/assessment/drafts.
        from rich.text import Text
        from src.core.research_application import ResearchApplicationService
        from src.data.research_store import ResearchStore
        def cash_error(code, reason):
            if "--json" in rest:
                import json as _json
                print(_json.dumps({"intake_status": "FAILED", "error": code, "reason": reason}, ensure_ascii=False))
            else:
                console.print(Text("现金材料导入失败：" + reason))
        flags = [p for p in rest if p.startswith("--")]
        if any(p not in ("--cash-materials", "--json") for p in flags):
            cash_error("mixed_research_flags", "不能混用 --capture/--claims/--checkpoint 及引用或风险参数；请单独导入")
            return
        index = rest.index("--cash-materials")
        if (flags.count("--cash-materials") != 1 or flags.count("--json") > 1
                or index + 1 >= len(rest) or rest[index + 1].startswith("--")):
            cash_error("missing_manifest", "--cash-materials 需要一个位置清单.json；核对参数后重试")
            return
        codes = [p for i, p in enumerate(rest) if i not in (index, index + 1) and p != "--json"]
        if len(codes) != 1 or not re.fullmatch(r"[0-9]{6}", normalize_stock_code(codes[0])):
            cash_error("invalid_security", "需要一个证券代码；核对参数后重试")
            return
        app = ResearchApplicationService(store=ResearchStore(), plans_store=None, assessment_store=None)
        try:
            receipt = app.intake_cash_materials(normalize_stock_code(codes[0]), rest[index + 1],
                                                as_of=datetime.now().astimezone())
        except Exception as error:
            if isinstance(error, FileNotFoundError):
                cash_error("source_file_missing", "清单或所列文件不存在；核对相对清单目录的文件位置")
            elif isinstance(error, PermissionError):
                cash_error("file_access_denied", "文件无法读取或存储目录不可写；核对本地文件权限")
            elif str(error) == "storage_failure":
                cash_error("storage_failure", "原件存储失败或已有内容损坏；保留原件，核对存储后重试，未承诺归档成功")
            elif str(error) in ("material resource limit", "supplier total resource limit"):
                cash_error("resource_limit", "材料超过大小限制；清单最多64KiB、PDF20MiB、供应商合计4MiB")
            elif isinstance(error, (ValueError, TypeError)):
                cash_error("invalid_manifest_or_material", "清单格式、日期、页码或PDF格式无效；核对cash_materials.v1位置清单")
            else:
                cash_error("intake_unavailable", "材料读取或导入暂不可用；保留原件并核对文件与存储，未承诺归档成功")
            return
        if "--json" in rest:
            import json as _json
            print(_json.dumps(receipt, ensure_ascii=False, indent=1))
        else:
            console.print(Text(receipt["summary"]))
            console.print(Text("回执：" + receipt["receipt_id"] + "；文内身份：" + receipt["document_identity_check"]))
            for supplier in receipt["supplier_items"]:
                if supplier.get("explanation"):
                    console.print(Text("供应商留样待核：" + supplier["explanation"]))
        return
    capture = "--capture" in rest
    as_json = "--json" in rest
    # K2a：公开研究闭环入参——主张文件导入（原文留样+核验）与检查点（显式风险确认）
    claims_file = None
    checkpoint_desc = ""
    checkpoint_values = {}
    confirm_risk = "--confirm-risk" in rest
    ref_ids: list[str] = []
    consumed: set[int] = set()
    for _i, _p in enumerate(rest):
        if _p in ("--claims", "--checkpoint", "--ref", "--review-at", "--refute-if", "--on-expiry"):
            # K2a 审查 P3-3：旗标在场但缺值 → 显式报错（不静默跑无主张研究）
            if _i + 1 >= len(rest) or rest[_i + 1].startswith("--"):
                console.print(f"  [red]✗ {_p} 缺值——用法: research <代码> "
                              f"--claims 主张.json ／ --checkpoint 描述 --confirm-risk "
                              f"[--ref 证据ID][/red]")
                return
            consumed.update((_i, _i + 1))
            if _p == "--claims":
                claims_file = rest[_i + 1]
            elif _p == "--checkpoint":
                checkpoint_desc = rest[_i + 1]
            elif _p == "--ref":
                ref_ids.append(rest[_i + 1])  # L2/V4：可重复（多证据引用）
            else:
                checkpoint_values[{"--review-at": "review_at", "--refute-if": "refute_if",
                                   "--on-expiry": "expiry_action"}[_p]] = rest[_i + 1]
    codes = [p for _i, p in enumerate(rest)
             if not p.startswith("--") and _i not in consumed]
    if not codes:
        console.print("  [yellow]用法: research <代码> [--capture] [--json] "
                      "[--claims 主张.json] [--checkpoint 描述 --confirm-risk "
                      "--review-at 带时区时间 --refute-if 推翻事实 --on-expiry REVIEW_REQUIRED "
                      "[--ref 证据ID]][/yellow]")
        return
    if (ref_ids or checkpoint_values or confirm_risk) and not checkpoint_desc:
        console.print("  [red]✗ 检查条件参数需与 --checkpoint 成对；"
                      "给出说明后再登记核验时间、推翻事实、到期处理与风险确认[/red]")
        return
    code = normalize_stock_code(codes[0])
    if not as_json:
        console.print(f"\n[bold cyan]🔬 单股研究工作台 {code}[/bold cyan]")

    documents = []
    if claims_file:
        try:
            documents = _load_research_claims_file(claims_file, code)
        except (ValueError, OSError) as e:
            console.print(f"  [red]✗ 主张文件不可用: {e}[/red]")
            return
        console.print(f"  [dim]已导入 {len(documents)} 条主张（原文 URI/hash 可追溯）[/dim]")

    # L2/V4：--ref 预校验——伪引用/错主体在入口拒绝（不产生带坏引用的评估）
    if ref_ids and not documents:
        # 守卫 P2-1：无主张可核验时显式拒绝（跑后诊断会误导——缺的是 --claims 不是原文）
        console.print("  [red]✗ --ref 需配合 --claims（主张文件提供可核验证据）——"
                      "当前没有可校验的主张，请先给 --claims 主张.json[/red]")
        return
    if ref_ids and documents:
        known: dict[str, str] = {}
        for item in documents:
            c = item["claim"]
            known[str(c.get("claim_id"))] = str(c.get("security_id") or "")
        available = "、".join(sorted(known)) or "（无）"
        for r in dict.fromkeys(ref_ids):
            if r not in known:
                console.print(f"  [red]✗ 引用 {r} 不在本批主张中（伪引用拒绝）——"
                              f"可用证据ID: {available}；核对 --claims 文件后重试[/red]")
                return
            if known[r] and known[r] != code:
                console.print(f"  [red]✗ 引用 {r} 主体是 {known[r]}，与本次研究 {code} "
                              f"不符（错主体拒绝——别家公告不进本股检查点）[/red]")
                return
    checkpoints = []
    if checkpoint_desc:
        from src.core.research import CheckpointCondition
        try:
            checkpoints.append(CheckpointCondition(
                security_id=code, horizon="", proposition_type="window_and_refutation",
                description=checkpoint_desc,
                evidence_refs=list(dict.fromkeys(ref_ids)),
                derived_from="user_confirmed_risk",
                user_confirmed=confirm_risk, **checkpoint_values))
        except ValueError:
            console.print("  [red]✗ 检查条件格式无效：--review-at 必须是带时区的完整日期时间；"
                          "--on-expiry 仅支持 REVIEW_REQUIRED（到期待复核）[/red]")
            return
        missing = [flag for flag, name in (("--review-at", "review_at"),
                   ("--refute-if", "refute_if"), ("--on-expiry", "expiry_action"))
                   if not checkpoint_values.get(name)]
        if missing:
            console.print(f"  [yellow]⚠ 检查条件不完整：缺 {'、'.join(missing)}；"
                          "只保留研究约定，不能判时窗与反证命题成立[/yellow]")
        if not confirm_risk:
            console.print("  [yellow]⚠ 检查点未确认风险意愿（缺 --confirm-risk）——"
                          "不进入评估支撑（接受计划不自动替代风险确认）[/yellow]")

    from src.core.research_application import ResearchApplicationService
    from src.data.research_store import ResearchStore, AssessmentStore
    from src.data.horizon_plans import HorizonPlanStore

    fetch_fn = None
    if capture:
        def fetch_fn(sec, y, q):
            from src.data.financial_data import capture_quarterly_evidence
            return capture_quarterly_evidence(sec, y, q, store=ResearchStore(),
                                              return_raw=True)
    app = ResearchApplicationService(
        store=ResearchStore(), plans_store=HorizonPlanStore(),
        assessment_store=AssessmentStore(), fetch_fn=fetch_fn)
    as_of = datetime.now().astimezone()
    try:
        result = app.run(code, as_of=as_of, capture=capture,
                         documents=documents, checkpoints=checkpoints)
    except Exception as e:
        logger.warning(f"研究链执行失败: {e}")
        console.print(f"  [red]✗ 研究链执行失败: {e}[/red]")
        return

    if as_json:
        # 机器可读输出必须走裸 print（rich console 按宽度折行会破坏 JSON 结构）
        import json as _json
        print(_json.dumps(result.model_dump(mode="json"), ensure_ascii=False,
                          indent=1, default=str))
        return

    # L2/V4：检查点证据引用引导（未给引用列可选证据与缺口；给引用核对已核验状态）
    if checkpoint_desc:
        verified_ids = set(result.verified_claim_ids)
        if not ref_ids:
            avail = "、".join(result.verified_claim_ids) or "（无已核验主张）"
            console.print(f"  [yellow]⚠ 检查点「{checkpoint_desc}」缺证据引用——"
                          f"命题按 UNKNOWN 如实降级（不自动绑定任何主张）。"
                          f"可选证据ID: {avail}；绑定用法: --ref 证据ID[/yellow]")
        else:
            missing = [r for r in dict.fromkeys(ref_ids) if r not in verified_ids]
            if missing:
                console.print(f"  [yellow]⚠ 引用 {'、'.join(missing)} 未达已核验"
                              f"（缺原件/摘录不符/主体不符）——检查点命题按 UNKNOWN "
                              f"如实降级；补原文后重跑（已核验: "
                              f"{'、'.join(sorted(verified_ids)) or '无'}）[/yellow]")
    _render_research_result(console, result)


def _load_research_claims_file(path, security_id: str) -> list[dict]:
    """K2a：主张文件 → documents 形态（公开解析器输入——本地 JSON，零模型调用）。

    文件形态：JSON 数组，每项
      {"statement": 人话主张, "event_type": order/earnings/..., "value": 数值?,
       "unit": 单位?, "quote_text": 摘录, "source_uri": 原文定位,
       "body": 原文正文（原文留样——缺则用摘录）, "published_at": ISO?, ...}
    校验：statement/quote_text/source_uri 必填；缺 → ValueError（人话，不静默跳过）。
    K2a 审查 P1-1：body 缺失**不回退为摘录**——正文=摘录会让「缺原件」的 typed 主张
    自证 FACT_CHECKED（核验器按设计返回 NEEDS_REVIEW，缺原件如实降级）。
    L2/V4：claim_id 显式给则尊重（稳定引用）；缺省按（主体|主张|来源URI）内容
    确定性生成——同输入重放不换 ID（用户可查看并经 --ref 绑定）。
    """
    from pathlib import Path as _P
    import hashlib as _h
    raw = json.loads(_P(path).read_text(encoding="utf-8"))
    if not isinstance(raw, list):
        raise ValueError("主张文件须为 JSON 数组")
    out = []
    seen_ids: dict[str, int] = {}
    for i, item in enumerate(raw):
        if not isinstance(item, dict):
            raise ValueError(f"第 {i+1} 条主张不是对象")
        missing = [k for k in ("statement", "quote_text", "source_uri")
                   if not str(item.get(k) or "").strip()]
        if missing:
            raise ValueError(f"第 {i+1} 条主张缺必填字段: {'、'.join(missing)}")
        # K2a 审查 P3-4：显式给 security_id（含空串=行业级）尊重原值——不强制改写本股
        sec = str(item["security_id"]) if "security_id" in item else security_id
        statement = str(item["statement"])
        source_uri = str(item["source_uri"])
        claim_id = str(item.get("claim_id") or "").strip() or \
            "claim_" + _h.sha256(f"{sec}|{statement}|{source_uri}".encode("utf-8")
                                 ).hexdigest()[:12]
        if claim_id in seen_ids:
            # 守卫 P3：批内 ID 重复（显式撞名或 hash 碰撞）——--ref 绑定会静默歧义，拒绝
            raise ValueError(
                f"第 {seen_ids[claim_id]+1} 条与第 {i+1} 条主张证据ID重复（{claim_id}）——"
                "请给不同的 claim_id 或修改主张/来源使内容可区分")
        seen_ids[claim_id] = i
        out.append({
            "claim": {"claim_id": claim_id,
                      "security_id": sec,
                      "subject": sec,
                      "statement": statement,
                      "event_type": str(item.get("event_type") or "other"),
                      "value": item.get("value"),
                      "unit": str(item.get("unit") or ""),
                      "quote_text": str(item["quote_text"]),
                      "published_at": item.get("published_at"),
                      "occurred_at": item.get("occurred_at"),
                      "fact_stage": str(item.get("fact_stage") or ""),
                      "negation_flag": item.get("negation_flag"),
                      "verification_scope": str(item.get("verification_scope") or "")},
            "document": {"canonical_uri": source_uri,
                         "body": str(item.get("body") or ""),
                         "security_ids": [sec],
                         "published_at": item.get("published_at"),
                         "title": str(item.get("title") or ""),
                         "is_correction": bool(item.get("is_correction", False))},
        })
    return out


def _render_research_result(console, result) -> None:
    """研究结果渲染（唯一适配器——CLI 视图；--json 与此同数据源）。"""
    from src.core.decision_contract import ThesisStatus
    label = {"VALID": "✅ 逻辑成立（当前命题达标）", "INVALID": "❌ 逻辑失效",
             "REVIEW_REQUIRED": "⚠ 需人工核对", "UNESTABLISHED": "○ 逻辑待建立"}
    docs = result.steps.get("documents", {})
    cash_view = getattr(result, "financial_observations", None)
    if cash_view is not None:
        from rich.text import Text
        console.print(Text("  " + cash_view["summary"]))
    console.print(f"  [dim]资料: 归档复用 {docs.get('quarters_archived_skipped', 0)} 季 · "
                  f"本次补采 {docs.get('quarters_fetched', 0)} 季 · 缺失 {docs.get('quarters_missing', 0)} 季"
                  f"（已归档零重复抓取）[/dim]")
    # L2/V4：稳定证据ID可见——用户据此经 --ref 绑定检查点条件
    if result.verified_claim_ids:
        console.print(f"  已核验证据ID: [cyan]{', '.join(result.verified_claim_ids)}[/cyan] "
                      f"（检查点绑定用法: research <代码> … --ref 证据ID）")
    for h, asm in result.assessments.items():
        st = asm["status"]
        gaps = asm["gaps"]
        console.print(f"\n  [bold]{h}[/bold] {label.get(st, st)}")
        for g in gaps[:3]:
            console.print(f"    · {g}")
        if len(gaps) > 3:
            console.print(f"    · …共 {len(gaps)} 项缺口")
        from rich.text import Text
        from src.core.research import CheckpointResult
        from src.core.research_service import checkpoint_display
        for receipt in asm.get("checkpoint_results") or []:
            console.print(Text("    核验约定：" + checkpoint_display(
                CheckpointResult.model_validate(receipt))))
    if result.factors:
        parts = [f"{fid}={d['status']}" for fid, d in result.factors.items()]
        console.print(f"\n  [dim]因子能力（绑定合格快照 {result.snapshot_id[:12]}…）: "
                      + "、".join(parts) + "[/dim]")
        roe_note = result.factors.get("roe_observed_v1", {}).get("note")
        if roe_note:
            console.print("  ROE 资料口径：" + roe_note, markup=False)
    console.print(f"\n  [bold]研究草稿[/bold]（已存计划库·未激活——plan2 查看/接受；"
                  f"接受即绑定评估 {next(iter(result.assessment_ids.values()), '—')[:16]}…）")
    for h, plan_id in result.draft_plan_ids.items():
        rev = result.draft_revisions.get(h, 1)
        console.print(f"    {h}: {plan_id}（rev {rev}）")
    if result.gaps:
        console.print(f"\n  [yellow]缺口 {len(result.gaps)} 项（显示前 5）：[/yellow]")
        for g in result.gaps[:5]:
            console.print(f"    · {g}")
        if len(result.gaps) > 5:
            console.print(f"    · …其余 {len(result.gaps) - 5} 项见 research --json")
    if result.snapshot_dropped:
        # 快照拒收摘要如实展示（SUSPECT 隔离/latest-only——用户须知道证据去哪了）
        drop_desc = "；".join(f"{k}×{len(v)}" for k, v in result.snapshot_dropped.items())
        console.print(f"\n  [yellow]快照拒收/隔离: {drop_desc}[/yellow]")
    console.print(f"\n  [dim]已核验主张 {result.verified_claims} 条；未达核验 {result.unverified_claims} 条；"
                  f"run {result.run_id}[/dim]")
