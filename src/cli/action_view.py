"""统一行动卡投影（plan/fusion F2，DESIGN ADR-F02/ADR-F08）：所有入口同一终态语义。

病根（PROBES A/B 实证，RESEARCH §3.1）：旧 `_print_plain_summary` 读原始
DecisionResult 与原始 entry_exit——PlanGuard 压制后的 HOLD 被播报成「卖出信号」；
后置强制退出（force_exit/硬信号覆盖降级救回）被播报成「今天什么都不用做」。

本模块以**末端 StrategyDecision.position_action**（PlanGuard/force_exit 已应用）+
ExecutionEvaluation（执行可行性）为唯一判定来源，产出：
- terminal_verdict：终态行动判定（结构化，chat/Web/TUI/REPL 共用语义）
- render_action_card：人话行动卡（行动→决定理由→阻塞→下次触发→数据时点）

原始信号与买卖点细节只在诊断字段/详版报告中出现，不再混入终态判定。
"""

import logging
from typing import Optional

logger = logging.getLogger(__name__)

# 终态 bucket：所有入口对同一 decision_id 必须给出同一 bucket（DESIGN §2.3 不变量）
VERDICT_EXIT = "EXIT"
VERDICT_REDUCE = "REDUCE"
VERDICT_ADD = "ADD"
VERDICT_OPEN = "OPEN"
VERDICT_HOLD = "HOLD"
VERDICT_WAIT = "WAIT"
VERDICT_REVIEW = "REVIEW"

_ACTION_CN = {
    VERDICT_EXIT: "卖出/清仓",
    VERDICT_REDUCE: "减仓",
    VERDICT_ADD: "加仓",
    VERDICT_OPEN: "建仓",
    VERDICT_HOLD: "继续持有",
    VERDICT_WAIT: "观望",
    VERDICT_REVIEW: "需要复核",
}


def terminal_verdict(strategy_decision, execution_eval=None, has_position: bool = False,
                     fallback_decision=None, *, packet=None) -> dict:
    """末端 StrategyDecision → 终态行动判定（PROBES A/B 的接线回归锚点）。

    Args:
        strategy_decision: StrategyDecision（**末端**；None 时退回 fallback_decision 原始信号，
            并标 degraded=True——此时没有终态可依据，展示层必须知道这是降级视图）
        execution_eval: ExecutionEvaluation（可 None）
        has_position: 是否已确认持有（组合事实，非建议）
        fallback_decision: 原始 DecisionResult（仅 strategy_decision 缺失时的降级依据）

    Returns:
        {bucket, cn, blocked, blocked_reason, reason, degraded}
        bucket ∈ EXIT/REDUCE/ADD/OPEN/HOLD/WAIT/REVIEW；blocked=True 表示意图受阻
        （退出意图保留，不是"继续看好"——DESIGN §2.3 EXIT+BLOCKED 语义）。
    """
    if packet is not None:
        bucket = packet.desired_action.value
        status = packet.execution_status.value
        return {"bucket": bucket, "cn": _ACTION_CN[bucket], "blocked": status == "BLOCKED",
                "blocked_reason": "；".join(b.detail for b in packet.blockers),
                "reason": "；".join(packet.decision_basis or []), "degraded": False,
                "packet_missing": False, "execution_status": status,
                "execution_diagnostics": packet.execution_diagnostics or [],
                "condition_evaluation": packet.condition_evaluation,
                "target_weight": packet.target_weight,
                "executable_action": getattr(packet.executable_action, "value", None)}
    if strategy_decision is None:
        # 降级：无末端结果（旧调用方/渲染容错）——按原始信号给保守判定
        raw = fallback_decision.decision.value if fallback_decision is not None else "WATCH"
        bucket = {("BUY",): VERDICT_OPEN, ("SELL",): VERDICT_EXIT}.get((raw,), VERDICT_WAIT)
        if raw == "HOLD":
            bucket = VERDICT_HOLD if has_position else VERDICT_WAIT
        if raw == "WATCH":
            bucket = VERDICT_REVIEW if not has_position else VERDICT_HOLD
        return {"bucket": bucket, "cn": _ACTION_CN[bucket], "blocked": False,
                "blocked_reason": "", "reason": "", "degraded": True,
                "packet_missing": True, "execution_status": "UNKNOWN"}

    pos_action = strategy_decision.position_action.value
    blocked = bool(execution_eval is not None and getattr(execution_eval, "blocked", False))
    blocked_reason = (getattr(execution_eval, "block_reason", "") or "") if blocked else ""
    status = getattr(execution_eval, "execution_status", None)
    status = getattr(status, "value", status) or ("BLOCKED" if blocked else "UNKNOWN")
    if status == "ELIGIBLE":
        status = "UNKNOWN"  # 没有终态包，旧评估不能冒充成交许可

    mapping = {
        "CLOSE_ALL": VERDICT_EXIT,
        "REDUCE": VERDICT_REDUCE,
        "ADD": VERDICT_ADD,
        "OPEN": VERDICT_OPEN,
        "HOLD_POSITION": VERDICT_HOLD,
        "STAY_OUT": VERDICT_REVIEW if strategy_decision.decision.value == "WATCH" else VERDICT_WAIT,
    }
    bucket = mapping.get(pos_action, VERDICT_WAIT)

    # 理由：优先策略层结构化理由，其次卖出路径，最后买卖点原始原因（仅作注解）
    reasons = getattr(strategy_decision, "strategy_reasons", None) or []
    reason = reasons[0] if reasons else (strategy_decision.sell_path or "")

    return {"bucket": bucket, "cn": _ACTION_CN.get(bucket, bucket), "blocked": blocked,
            "blocked_reason": blocked_reason, "reason": reason, "degraded": False,
            "packet_missing": True,
            "execution_status": status, "execution_diagnostics": getattr(execution_eval, "diagnostics", []),
            "condition_evaluation": getattr(strategy_decision, "condition_evaluation", None)}


def action_headline(verdict: dict) -> str:
    """Same first sentence in CLI/chat/cards; qualification never becomes a fill promise."""
    bucket = verdict.get("bucket", VERDICT_WAIT)
    names = {VERDICT_OPEN: "建仓", VERDICT_ADD: "加仓", VERDICT_REDUCE: "减仓", VERDICT_EXIT: "退出/卖出"}
    if bucket in names:
        action = names[bucket]
        status = verdict.get("execution_status", "UNKNOWN")
        if verdict.get("blocked") or status == "BLOCKED":
            extra = "，现在卖不出" if bucket == VERDICT_EXIT else ""
            return f"当前建议：{action}，当前执行受阻、无法成交{extra}（{verdict.get('blocked_reason') or '执行受阻'}）；动作意图保留。"
        if status == "ELIGIBLE":
            return f"当前建议：{action}，成交资格已确认；按计划执行，实际成交仍需确认。"
        checks = "盘口、订单数量与可成交量" if bucket in (VERDICT_OPEN, VERDICT_ADD) else "盘口、订单与可卖数量"
        return f"当前建议：{action}，成交资格待确认（需核对{checks}）；动作意图保留，持仓未变。"
    if bucket == VERDICT_HOLD:
        evaluation = verdict.get("condition_evaluation")
        return ("按已接受纪律暂持；失效条件待复核。" if evaluation and evaluation["value"] == "UNKNOWN"
                else "继续持有，当前没有增减仓建议。")
    return "需要复核：先核对条件。" if bucket == VERDICT_REVIEW else "观望：当前没有行动建议。"


def render_action_card(verdict: dict, *, reasons: Optional[list[str]] = None,
                       blockers: Optional[list[str]] = None,
                       next_check: str = "", as_of: str = "") -> str:
    """行动卡人话渲染（DESIGN ADR-F08 顺序：行动+周期→决定理由→阻塞→下次触发→时点）。

    纯文本输出，REPL 面板/chat/Web 共用；展示层不猜 sell_path、不发明新动作。
    """
    bucket = verdict.get("bucket", VERDICT_WAIT)
    lines: list[str] = []

    lines.append("**" + action_headline(verdict) + "**")
    if bucket == VERDICT_EXIT and verdict.get("blocked"):
        lines.append("持仓记录保持不变，退出待办保留，下一交易时段重新检查可成交性。")
    for diagnostic in verdict.get("execution_diagnostics", []):
        lines.append("执行说明：" + diagnostic)
    for r in (reasons or []):
        lines.append(f"原因：{r}")
    for b in (blockers or []):
        lines.append(f"阻塞：{b}")
    if next_check:
        lines.append(f"下次关注：{next_check}")
    if as_of:
        lines.append(f"[dim]数据截至 {as_of}[/dim]")
    if verdict.get("degraded"):
        lines.append("[dim]（降级视图：终态结果缺失，按原始信号口径展示）[/dim]")
    if verdict.get("packet_missing"):
        lines.append("（旧调用未提供统一决策包；只展示末端意图，不能补造未记录的资格。）")
    return "\n".join(lines)


def packet_lines(packet, *, include_headline: bool = True) -> list[str]:
    """统一终态只读投影；缺失字段不伪造，包时点不冒充行情源时点。"""
    if packet is None:
        return ["统一决策包未生成；以下仅为诊断，不提供可执行建议。"]
    verdict = terminal_verdict(None, packet=packet)
    lines = [action_headline(verdict)] if include_headline else []
    lines.extend([
        f"终态: {packet.desired_action.value} ｜ 成交资格: {packet.execution_status.value}",
        f"决策ID: {packet.decision_id} ｜ 周期/策略: {packet.horizon.value}/{packet.policy_id}",
        f"决策记录时点: {packet.as_of.isoformat()}（非行情源时点）",
        f"行情源时点: {packet.quote_as_of or '未记录/不可核对'}",
        f"账户版本: {packet.portfolio_revision or '未记录'}",
        f"研究状态: {packet.research_status.value} ｜ 逻辑: {packet.thesis_status.value} ｜ 口径: {packet.research_scope}",
    ])
    def weight(value):
        return f"{value:.2%}" if value is not None else "未记录/待核"
    lines.append(f"确认权重: {weight(packet.confirmed_weight)} ｜ 参考目标: {weight(packet.target_weight)}"
                 f" ｜ 参考变化: {weight(packet.delta_weight)}（非成交指令）")
    if packet.plan_id:
        lines.append(f"计划: {packet.plan_id} ｜ 版本: {packet.plan_revision if packet.plan_revision is not None else '未记录'}")
    if packet.snapshot_id:
        lines.append("数据快照: " + packet.snapshot_id)
    if packet.parameter_version:
        lines.append("参数版本: " + packet.parameter_version)
    if packet.decision_basis:
        lines.append("采用依据：" + "；".join(packet.decision_basis))
    elif packet.decision_basis is None:
        lines.append("采用依据：当时未记录结构化依据；策略过程见详细报告。")
    if packet.reason_codes:
        lines.append("决策依据/约束：" + "；".join(packet.reason_codes))
    lines.extend("策略环境：" + item for item in packet.strategy_environment or [])
    lines.extend("阻塞：" + item.detail for item in packet.blockers)
    lines.extend("风险提醒：" + item for item in packet.risk_reminders or [])
    lines.extend("待核事项：" + item for item in packet.data_gaps or [])
    lines.extend("执行说明：" + item for item in packet.execution_diagnostics or [])
    evaluation = packet.condition_evaluation
    if evaluation:
        lines.append("失效条件：" + str(evaluation.get("value", "未记录")))
        if evaluation.get("value") == "UNKNOWN":
            lines.append("失效条件待复核：" + "；".join(evaluation.get("gaps", [])))
    lines.extend(f"失效条件 {item.rule_id}: {item.condition}（{item.evaluation.value}）"
                 for item in packet.invalidation_rules)
    if packet.evidence_ids:
        lines.append("支持证据：" + "、".join(packet.evidence_ids))
    if packet.dissent_ids:
        lines.append("反证：" + "、".join(packet.dissent_ids))
    if packet.next_check is not None:
        lines.append(f"下次复核：{packet.next_check.due} ｜ {packet.next_check.reason}")
    return lines
