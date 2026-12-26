"""暮云思辨 textual TUI 主界面（Phase 1，接引擎版）

多面板：左 scan 结果表 + 右深度分析栏，键盘操作，@work worker 异步不卡 UI。

复用 chat/tools.py 调引擎模式（不重构 CLI/引擎）：
- scan: _scanner_engine.quick_scan -> DataTable
- analyze: _orchestrator.analyze -> 侧栏 rich 渲染（结构化字段，不走 formatter 字符串）
- add_pos: add_position_checked（portfolio 服务）

长任务（scan 4分钟 / analyze 30-60s）用 @work + asyncio.to_thread，UI 不卡。
和 start.py REPL 共存（start_tui.py 入口）。
"""

import asyncio
import logging

from textual import work
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal
from rich.text import Text
from textual.widgets import DataTable, Footer, Header, RichLog

logger = logging.getLogger(__name__)


class MuyunTUI(App):
    """暮云思辨 TUI 主界面"""

    CSS = """
    Horizontal { height: 1fr; }
    #scan-table { width: 1fr; }
    #analysis-panel { width: 1fr; border-left: solid cyan; }
    """

    BINDINGS = [
        Binding("s", "scan", "扫描"),
        Binding("enter", "analyze", "分析"),
        Binding("a", "add_pos", "手工持仓登记"),
        Binding("q", "quit", "退出"),
    ]

    def __init__(self):
        super().__init__()
        self._config = None
        self._scanner = None
        self._orchestrator = None
        self._portfolio = None
        self._engines_ready = False

    def compose(self) -> ComposeResult:
        yield Header()
        with Horizontal():
            yield DataTable(id="scan-table")
            yield RichLog(id="analysis-panel")
        yield Footer()

    def on_mount(self) -> None:
        self.title = "暮云思辨投资助手"
        table = self.query_one("#scan-table", DataTable)
        table.add_columns("#", "代码", "名称", "价", "涨跌%", "换手%", "量比")
        self.query_one("#analysis-panel", RichLog).write(
            "Phase 1 TUI。键位：s扫描 ↑↓选股 Enter分析 a加仓 q退出"
        )
        self.sub_title = "初始化引擎中..."
        self._init_engines()

    def _init_engines(self) -> None:
        """初始化底层引擎（复用 chat/tools.py）。失败不崩，降级提示。"""
        try:
            from src.chat import tools as chat_tools
            from src.data.portfolio import PortfolioManager

            from src.config import load_config

            self._config = load_config()
            chat_tools.init_engines(self._config)
            self._scanner = chat_tools._scanner_engine
            self._orchestrator = chat_tools._orchestrator
            self._portfolio = PortfolioManager()
            self._engines_ready = True
            self.sub_title = "引擎就绪（按 s 开始扫描）"
        except Exception as e:
            self.sub_title = f"引擎初始化失败: {e}"
            self.query_one("#analysis-panel", RichLog).write(
                Text(f"引擎初始化失败: {e}", style="red")
            )

    @work
    async def action_scan(self) -> None:
        """scan market，worker 异步不卡 UI"""
        if not self._engines_ready:
            self._init_engines()
            if not self._engines_ready:
                return
        table = self.query_one("#scan-table", DataTable)
        table.clear()
        self.sub_title = "扫描中（全市场行情，约4分钟）..."
        exclude = set()
        account_note = ""
        try:
            facts = self._portfolio.request_account_facts()
            entries, incomplete = facts.holding_entries()
            exclude = {entry.stock_code for entry in entries}
            account_note = f"已知账户清单排除 {len(exclude)} 只"
            if incomplete:
                account_note += "；清单可能不全，候选可能仍含已有持仓"
                if facts.account_snapshot is None:
                    account_note += "；账户快照不可用或持仓记录不完整，待对账"
            details = [self._account_text(facts.context_for(entry.stock_code))
                       for entry in entries]
            details.extend(f"{code}: {reason}" for code, reason in facts.projection_gaps.items())
            self.query_one("#analysis-panel", RichLog).write(
                "\n".join([account_note] + details))
        except Exception as e:
            account_note = (f"账户清单读取失败: {e}；已知排除 {len(exclude)} 只；"
                            "清单可能不全，候选可能仍含已有持仓")
            self.query_one("#analysis-panel", RichLog).write(account_note)
        try:
            candidates, info = await asyncio.to_thread(
                self._scanner.quick_scan,
                rule_name="healthy_pullback",
                market_query=None,
                exclude_codes=exclude,
            )
        except Exception as e:
            self.sub_title = f"扫描失败: {e}；{account_note}"
            return
        if not candidates:
            self.sub_title = f"无候选股（{info.get('error', '可能非交易时段')}）；{account_note}"
            return
        for i, c in enumerate(candidates, 1):
            table.add_row(
                str(i),
                c.stock_code,
                c.stock_name,
                f"{c.price:.2f}" if c.price else "-",
                f"{c.change_pct:+.2f}" if c.change_pct is not None else "-",
                f"{c.turnover_rate:.2f}" if c.turnover_rate else "-",
                f"{c.volume_ratio:.2f}" if c.volume_ratio else "-",
                key=c.stock_code,
            )
        self.sub_title = f"扫描完成 {len(candidates)} 只（↑↓选股 Enter分析 a加仓）；{account_note}"

    @work
    async def action_analyze(self) -> None:
        """深度分析选中股，worker 异步"""
        if not self._engines_ready:
            return
        table = self.query_one("#scan-table", DataTable)
        if table.row_count == 0:
            return
        code = self._selected_code(table)
        if not code:
            return
        panel = self.query_one("#analysis-panel", RichLog)
        panel.clear()
        panel.write(f"分析 {code} 中...（30-60s）")
        self.sub_title = f"分析 {code} 中..."
        try:
            result = await asyncio.to_thread(self._analyze_work, code)
        except Exception as e:
            panel.clear()
            panel.write(Text(f"分析失败: {e}", style="red"))
            self.sub_title = "分析失败"
            return
        if result is None:
            panel.clear()
            panel.write(Text(f"无法获取 {code} 数据", style="red"))
            self.sub_title = "分析失败（无数据）"
            return
        panel.clear()
        panel.write(self._render_analysis(*result))
        self.sub_title = f"{result[0].stock_name} 分析完成"

    def _analyze_work(self, code: str):
        """同步：取数据 + 调 _orchestrator.analyze（worker 线程跑，复用 tools.analyze_stock 模式）"""
        from src.data.akshare_client import AKShareClient
        from src.data.models import StockData

        stock_data = AKShareClient.calculate_indicators(code)
        if not stock_data:
            quote = AKShareClient.get_realtime_quote(code)
            if quote:
                # v0.8.7.8 E02 同类点：此前只映射 4 个字段，open/high/low/volume 全丢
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
            return None
        try:
            acct_facts = self._portfolio.request_account_facts(estimate_nav=True)
            acct_ctx = acct_facts.context_for(
                code, price=getattr(stock_data, "price", None),
                price_as_of=(str(getattr(stock_data, "quote_as_of", "") or "") or None))
            _, incomplete = acct_facts.holding_entries()
        except Exception as e:
            raise RuntimeError(f"账户资格不可核，本次未生成分析建议: {e}") from e
        pos = acct_ctx.projection
        account_note = self._account_text(acct_ctx, incomplete=incomplete)
        if acct_facts.projection_gaps:
            account_note += "\n" + "\n".join(
                f"{key}: {reason}" for key, reason in acct_facts.projection_gaps.items())
        try:
            strategy_state = self._portfolio.to_strategy_state(
                code, price=getattr(stock_data, "price", None),
                price_as_of=getattr(stock_data, "quote_as_of", None),
                nav=acct_facts.nav, nav_as_of=acct_facts.nav_day,
                account_context=acct_ctx)
        except Exception as e:
            # 元数据故障不撤销同请求独立核定的账户事实与计划保护。
            from src.data.models import StrategyState, TradeLifecycle
            strategy_state = StrategyState(
                lifecycle=(TradeLifecycle.OPEN if acct_ctx.position_state == "HELD"
                           else TradeLifecycle.FLAT),
                current_position_ratio=acct_ctx.confirmed_weight)
            account_note += f"\n策略元数据读取失败，保留账户事实与独立计划: {e}"
        has_position = acct_ctx.position_state in ("HELD", "UNKNOWN")
        dr, sd, ee, ai = self._orchestrator.analyze(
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
                position_state=acct_ctx.position_state, account_version=acct_ctx.account_version, source="tui")
        except Exception as e:
            logger.info("tui 统一决策包构造失败，仅展示诊断: %s", e)
        if packet is not None:
            from src.cli.evidence import record_evidence
            record_evidence(dr, sd, source="tui", packet=packet,
                            position_state=acct_ctx.position_state, account_version=acct_ctx.account_version)
        # v0.8.9.5（彻查批 A-4）：持仓股回写观察量（chat/CLI/web 同款行为平价）
        # F1（plan/fusion ADR-F03）：不再把建议当持仓回写；只写观察量+建议入账
        if has_position and pos is not None:
            try:
                # M5：保存失败如实告警（record_analysis_observation 返回 bool）
                if not self._portfolio.record_analysis_observation(
                        pos.raw_storage_key or pos.stock_code,
                        stock_data.stock_name or pos.stock_code, sd, stock_data):
                    logger.warning(f"TUI 观察量未落盘({pos.stock_code}): 持仓文件被外部修改或写入失败")
                if packet is not None:
                    self._portfolio.record_proposal(pos.raw_storage_key or pos.stock_code,
                                                    stock_data.stock_name or pos.stock_code, sd, source="tui", packet=packet)
            except Exception as e:
                logger.warning(f"TUI 回写策略状态失败({pos.stock_code}): {e}")
        return stock_data, dr, sd, ee, ai, account_note, packet

    @work
    async def action_add_pos(self) -> None:
        """加仓选中股（默认 20%）"""
        if not self._engines_ready:
            return
        table = self.query_one("#scan-table", DataTable)
        if table.row_count == 0:
            return
        code = self._selected_code(table)
        if not code:
            return
        panel = self.query_one("#analysis-panel", RichLog)
        panel.write(f"\n加仓 {code}（默认 20%）...")
        try:
            from src.data.portfolio import (
                POS_ADDED, POS_ALREADY_HELD, POS_INVALID_PRICE, POS_INVALID_RATIO,
                POS_MISSING_CODE, POS_SAVE_FAILED, PortfolioManager, add_position_checked,
            )

            # T04-B：改调非 UI 服务（不经 CLI 打印、拿得到失败状态）；仍放线程避免阻塞 UI
            oc = await asyncio.to_thread(
                lambda: add_position_checked(PortfolioManager(), code, name="", price=0.0, ratio=0.20))
            if oc.status == POS_ADDED:
                panel.write(Text(f"已加仓 {code}（仓位 {oc.ratio:.0%}）", style="green"))
                if not oc.total_ratio_error:
                    if oc.total_ratio is None:
                        panel.write(Text("⚠ 存在权重待重估持仓（数量账户比例视图过期）——"
                                         "总仓位未知，暂无法判断80%底牌线；重估后再看", style="yellow"))
                    elif oc.total_ratio > 0.80:
                        panel.write(Text(f"⚠ 总仓位 {oc.total_ratio:.0%}>80%，建议留一张底牌"
                                         "（建议≤80%，预留20%应对突发/抄底）", style="yellow"))
                panel.write(Text("未带价格，跳过 TradePlan 草稿；可用 pos plan <代码> 生成", style="yellow"))
            else:
                reasons = {
                    POS_MISSING_CODE: "未指定股票代码",
                    POS_ALREADY_HELD: f"{code} 已有持仓记录，请先删除",
                    POS_INVALID_PRICE: "开仓价不能为负数",
                    POS_INVALID_RATIO: "仓位比例需在 0-1 之间",
                    POS_SAVE_FAILED: f"持仓保存失败：{code} 未写入——持仓文件可能正被其他会话修改，关闭其他窗口后重试",
                }
                panel.write(Text(f"加仓失败: {reasons.get(oc.status, oc.status)}", style="red"))
        except Exception as e:
            panel.write(Text(f"加仓失败: {e}", style="red"))

    @staticmethod
    def _account_text(ctx, *, incomplete=False) -> str:
        weight = ("权重待核" if ctx.confirmed_weight is None
                  else f"确认权重:{ctx.confirmed_weight:.1%}")
        text = f"{ctx.security_id} 账户状态:{ctx.position_state}；{weight}；{ctx.weight_reason}"
        if incomplete:
            text += "；清单可能不全，不能证明其他股票空仓"
        return text

    def _render_analysis(self, stock_data, dr, sd, ee, ai, account_note="", packet=None) -> str:
        """渲染分析结果（结构化字段 -> 文本，不走 formatter）"""
        lines = []
        lines.append(f"=== {stock_data.stock_name} ({stock_data.stock_code}) ===")
        if account_note:
            lines.append(account_note)
        lines.append(f"价:{stock_data.price}  涨跌:{stock_data.change_pct}%")
        from src.cli.action_view import packet_lines
        lines.extend(packet_lines(packet))
        lines.append(f"市场:{dr.state.value}  技术聚合（诊断）: {dr.decision.value}  评分:{dr.score:.2f}")
        pos_map = {
            "OPEN": "试探建仓", "ADD": "加仓", "REDUCE": "减仓",
            "CLOSE_ALL": "清仓", "HOLD_POSITION": "维持", "STAY_OUT": "空仓观望",
        }
        lines.append(f"旧末端动作（诊断）:{pos_map.get(sd.position_action.value, sd.position_action.value)}")
        if stock_data.ma5:
            lines.append(
                f"MA5={stock_data.ma5:.2f} MA20={stock_data.ma20 or 0:.2f} MA60={stock_data.ma60 or 0:.2f}"
            )
        if dr.signals:
            lines.append("--- 信号 ---")
            for sig in dr.signals:
                lines.append(
                    f"  {sig.skill_alias}: {sig.signal.value} (conf {sig.confidence:.0%})"
                )
        if ai and getattr(ai, "adjusted", False):
            lines.append(
                f"AI情绪:{getattr(ai, 'sentiment', '?')} (conf {getattr(ai, 'confidence', 0):.0%})"
            )
        return "\n".join(lines)

    def _selected_code(self, table: DataTable) -> str:
        """取当前选中行的 row_key（=股票代码）"""
        if table.cursor_coordinate is None:
            return ""
        row_key, _ = table.coordinate_to_cell_key(table.cursor_coordinate)
        return str(row_key.value) if row_key and row_key.value else ""
