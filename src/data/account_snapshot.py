"""账户事实快照、事件账本与离散数量分配（plan/fusion iteration2 R5，RESEARCH_LOOP §5）。

三件事：
1. **AccountSnapshot**：账户事实（account_id/as_of/cash_available/cash_reserved/
   holdings(数量/成本/批次)/NAV 及定价时点/data_completeness/version）。
   百分比仓位旧数据只能构造**权重假设视图**（RATIO_ONLY）——不能悄悄推成确切
   数量/可用现金（缺什么如实标 data_completeness）。
2. **AccountEventLog**：账户事件追加账本（BUY/SELL/费用/分红/存取款各自独立事件，
   不冒充股票收益）——event_id 幂等键（重复确认不重复入账，验收3）；**快照可由
   事件重放重建**（先写某账本后崩溃 → 重放恢复，不丢不重）。绝不写真实用户
   账户文件（测试隔离目录）。
3. **allocate_tradeable_budget**：连续预算（solve_budget 的 indicative 额度）→ 离散
   可行数量。产出 allocation_state=FEASIBLE/CONDITIONAL/REJECTED + 每条约束来源；
   FEASIBLE 仍是「满足已知规则的提案」，不保证市场成交。现金缺失不给可买金额/
   股数（None ≠ 0，验收1）；预算不足最低申报量 → 明确拒绝并释放额度。

交易规则（最小申报单位/板块差异/涨跌停等）经**注入的 rules 接口**进入——R6 提供
日期化官方规则文件核验的实现；本模块不写一套全市场硬编码 100 股规则（任务卡红线）。

纯函数+注入存储：零网络、零 AI、不碰真实 HOME。
"""

import hashlib
import json
import logging
import math
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Callable, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field
from src.core.source_time import parse_source_time, source_time_in_future

logger = logging.getLogger(__name__)

# K0a/D7：现金口径统一为「cash_available=已扣冻结净额」——版本随口径升位（不静默换义）
ACCOUNT_SNAPSHOT_VERSION = "k0a.v1"
EVENT_SCHEMA_VERSION = 1


class AccountLedgerCorruptError(RuntimeError):
    """账本尾部损坏（截断 JSON 等）——写侧拒绝追加（K0a/D2 完整性先于写入）。

    损坏原件保留在磁盘上未改动；快照 isolated_events 带行号/偏移/sha256 供人工恢复。"""


# ──────────────── 账户快照 ────────────────

class HoldingLot(BaseModel):
    """一笔持仓批次（T+1 可卖判定的最小单位——R6 回放消费）。"""
    model_config = ConfigDict(extra="allow")

    quantity: int = Field(gt=0, description="股数（正整数）")
    cost_price: float = Field(gt=0, description="买入成本价（未复权口径）")
    acquired_at: str = Field(description="买入日期 YYYY-MM-DD（T+1 起可卖）")


class AccountHolding(BaseModel):
    """一只持仓的事实（数量/成本/批次；plan_ref 关联主计划——R3 生命周期）。"""
    model_config = ConfigDict(extra="allow")

    security_id: str
    quantity: int = Field(default=0, description="总股数；RATIO_ONLY 视图为 0（未知）")
    avg_cost: Optional[float] = None
    lots: list[HoldingLot] = Field(default_factory=list)
    weight: Optional[float] = Field(default=None, ge=0.0, le=1.0,
                                    description="占 NAV 比例（权重假设视图用）")
    plan_ref: str = Field(default="", description="关联持仓主意图（active_refs 键）")


class AccountSnapshot(BaseModel):
    """账户事实快照（不可变；由事件重放或用户录入构造）。"""
    model_config = ConfigDict(extra="allow")

    account_id: str = "default"
    as_of: datetime
    currency: str = "CNY"
    cash_available: Optional[float] = Field(
        default=None,
        description="可用现金（元）；None=未知——不给可买金额/股数。口径=已扣冻结资金后的"
                    "可动用部分（账面余额含冻结挂单时由录入方折算，reserved 另记不重复减——J2 写清防二次扣减）")
    cash_reserved: float = Field(default=0.0, ge=0.0, description="已占用现金（拟买未成交挂单等）——不重复计可用")
    nav: Optional[float] = Field(default=None, description="账户净资产（元）；None=未知（数量分配 CONDITIONAL）")
    nav_priced_at: Optional[datetime] = Field(default=None, description="NAV 定价时点（不是快照生成时刻）")
    holdings: list[AccountHolding] = Field(default_factory=list)
    data_completeness: Literal["QUANTITY_LEVEL", "RATIO_ONLY", "PARTIAL"] = Field(
        default="RATIO_ONLY", description="QUANTITY_LEVEL=数量/成本/现金齐备；RATIO_ONLY=仅权重假设视图；PARTIAL=部分齐备（含账本存在隔离事件）")
    version: str = ACCOUNT_SNAPSHOT_VERSION
    # J2/N5：整事件未生效的隔离留痕（现金与份额都没动——不再「拒份额改现金」）
    isolated_events: list[dict] = Field(
        default_factory=list,
        description="重放时未生效的事件 [{event_id, event_type, reason}]——账本不一致待人工核对；"
                    "存在时 data_completeness=PARTIAL、精确新增冻结（allocate 拒给可买数量）")
    account_version: str = Field(
        default="", description="账本内容版本（确认提交协议乐观锁用——confirm_fill 比对）")

    @property
    def cash_deployable(self) -> Optional[float]:
        """可用于新增买入的现金——K0a/D7 口径统一：cash_available 按合同已是
        扣冻结后的净可用额，reserved 仅解释展示、不再二次扣减（旧实现在此再减
        一次 reserved，与本字段声明合同矛盾）。
        拟卖未确认的钱**不在** cash_available 里（卖出确认入账后才出现）。
        非有限现金按未知处理（None）：不把 inf 当可用额，也不把 -inf/nan 吞成 0
        （BUG-FINITE-READ / ISS-126 读侧）。"""
        if self.cash_available is None:
            return None
        if not math.isfinite(self.cash_available):
            return None
        return max(0.0, self.cash_available)


# ──────────────── 账户事件账本（幂等 + 重放）────────────────

class EventType(str, Enum):
    BUY = "BUY"
    SELL = "SELL"
    FEE = "FEE"              # 佣金/税费（独立事件，不冒充股票收益）
    DIVIDEND = "DIVIDEND"    # 分红（独立事件）
    DEPOSIT = "DEPOSIT"      # 存入现金
    WITHDRAW = "WITHDRAW"    # 取出现金
    OPENING = "OPENING"      # 期初导入（J2：用户确认的数量/成本/现金时点锚定）


class AccountEvent(BaseModel):
    """一条账户事件（event_id 幂等键——重复确认/崩溃重放不重复入账）。"""
    model_config = ConfigDict(extra="allow")

    event_id: str
    event_type: EventType
    security_id: str = ""                  # 现金类事件为空
    trade_date: str = Field(description="YYYY-MM-DD")
    quantity: int = Field(default=0, description="股数（现金类=0）")
    price: Optional[float] = None
    cash_delta: float = Field(default=0.0, description="现金变动（元，带方向：买入为负含费用）")
    fee: float = Field(default=0.0, ge=0.0, description="本事件产生的费用（元）")
    lot_cost_price: Optional[float] = None  # BUY 批次成本价
    related_fill_id: str = Field(default="", description="关联确认 fill（幂等联动）")
    recorded_at: str = Field(default_factory=lambda: datetime.now().isoformat(timespec="seconds"))


class AccountEventLog:
    """账户事件追加账本（JSONL；event_id 幂等；重放重建快照——验收3 崩溃恢复）。"""

    def __init__(self, path: Path):
        self.path = Path(path)

    def _load_detailed(self) -> tuple[list[AccountEvent], list[dict], bool]:
        """结构化读取（K0a/D2）：返回 (events, corrupt_segments, tail_corrupt)。

        - corrupt_segments：无法解析的行，结构化留痕（行号/字节偏移/长度/sha256），
          与业务隔离分开——快照把它们并入 isolated_events，不再只 logger 一声丢掉
        - tail_corrupt：最后一条非空行是否损坏。True 时写侧必须拒绝追加（截断
          JSON 尾部会把下一个事件粘成一行、重放整行丢失）；尾部完好时中部坏行
          只隔离不冻结写入
        - 行分隔与 Python universal newline 对齐（\\r\\n、\\r、\\n 都是行终止符）；
          偏移按原始字节计（供人工恢复定位）
        """
        if not self.path.exists():
            return [], [], False
        raw = self.path.read_bytes()
        events: list[AccountEvent] = []
        corrupt: list[dict] = []
        tail_corrupt = False
        n = len(raw)

        def _consume(segment: bytes, line_no: int, start: int) -> None:
            nonlocal tail_corrupt
            if not segment.strip():
                return
            try:
                events.append(AccountEvent(**json.loads(segment.decode("utf-8"))))
                tail_corrupt = False
            except Exception as e:
                tail_corrupt = True
                corrupt.append({
                    "event_id": f"corrupt_line_{line_no}",
                    "event_type": "CORRUPT_SEGMENT",
                    "reason": f"账本行解析失败（{type(e).__name__}）——原字节保留待人工恢复",
                    "line_no": line_no,
                    "byte_offset": start,
                    "byte_length": len(segment),
                    "sha256": hashlib.sha256(segment).hexdigest()[:16],
                })

        i = 0
        line_start = 0
        line_no = 0
        while i < n:
            b = raw[i]
            if b == 0x0A:  # \n
                line_no += 1
                _consume(raw[line_start:i], line_no, line_start)
                i += 1
                line_start = i
            elif b == 0x0D:  # \r（或 \r\n）
                line_no += 1
                _consume(raw[line_start:i], line_no, line_start)
                i += 2 if (i + 1 < n and raw[i + 1] == 0x0A) else 1
                line_start = i
            else:
                i += 1
        if line_start < n:  # 尾段无行终止符（完整 JSON 缺尾换行或截断 JSON 都在这）
            line_no += 1
            _consume(raw[line_start:n], line_no, line_start)
        if corrupt:
            logger.warning(f"账户账本存在 {len(corrupt)} 个损坏段（已隔离留痕，"
                           f"首段行 {corrupt[0]['line_no']} 偏移 {corrupt[0]['byte_offset']}）"
                           "——请人工核对账户事件账本")
        return events, corrupt, tail_corrupt

    def _load(self) -> list[AccountEvent]:
        events, _, _ = self._load_detailed()
        return events

    def append(self, event: AccountEvent) -> bool:
        """追加事件；重复 event_id 幂等拒绝（返回 False，不重复入账）。

        K0a/D2 完整性先于写入：尾部损坏时抛 AccountLedgerCorruptError 拒绝追加
        （写了也重放不出来）——事务入口 confirm_fill 在此之前已给可操作 REJECTED
        回执，本异常是兜底。完整 JSON 缺尾换行 ≠ 损坏：追加前补一个换行。"""
        events, corrupt, tail_corrupt = self._load_detailed()
        if tail_corrupt:
            c = corrupt[-1]
            raise AccountLedgerCorruptError(
                f"账本尾部损坏（行 {c['line_no']}，偏移 {c['byte_offset']}）——拒绝追加")
        if any(e.event_id == event.event_id for e in events):
            logger.info(f"账户事件 {event.event_id} 已入账，幂等跳过")
            return False
        self.path.parent.mkdir(parents=True, exist_ok=True)
        existing = self.path.read_bytes() if self.path.exists() else b""
        needs_newline = bool(existing) and not (existing.endswith(b"\n") or existing.endswith(b"\r"))
        with self.path.open("a", encoding="utf-8") as f:
            if needs_newline:
                f.write("\n")
            f.write(json.dumps(event.model_dump(mode="json"), ensure_ascii=False) + "\n")
        return True

    def events(self) -> list[AccountEvent]:
        """账本全部事件（公共读取——确认协议按 proposal 前缀派生 fill_id 序号用）。"""
        return self._load()

    def content_version(self) -> str:
        """账本内容版本（J2 确认提交协议乐观锁）：账本文件字节 sha256[:16]；
        空账本 = "v0"。append 成功即版本变化（持久化成功后才发布新版本）。"""
        import hashlib as _hl
        if not self.path.exists():
            return "v0"
        return "v" + _hl.sha256(self.path.read_bytes()).hexdigest()[:16]

    def replay(self, *, opening_cash: Optional[float] = None) -> AccountSnapshot:
        """事件重放 → 账户快照（追加序即权威序；同事件集重放结果一致——崩溃恢复
        不丢不重：已落盘事件重放一次与多次结果相同）。

        opening_cash：期初现金。None（缺省）=期初未知——有现金事件也无法推算绝对
        余额，cash_available=None（未知≠0，与验收1 同口径）；显式传 0.0=已知从零起。
        OPENING 事件（J2 期初导入）：cash 未知时**锚定**期初现金（cash=cash_delta），
        已锚定时同 DEPOSIT 累加；带 security_id+数量+成本时同 BUY 建批次。
        fee 字段仅分类留痕：现金一律以 cash_delta 为准（写侧不得以为 fee 自动扣现金）。

        **整事件原子生效（J2/N5 修复）**：解析、业务校验（数量非正/缺有效成本价/
        现金方向与事件类型不符）、账户前置条件（无持仓卖出/超卖）全部通过后，
        现金与份额**一起**应用；任一不过 → 整事件隔离（isolated_events 留痕，
        现金份额都不动）——不再「拒了份额却改了现金」。孤立 cash_delta 不静默
        称可用资金；存在隔离事件时 data_completeness=PARTIAL。

        单写者假设：append 幂等是 check-then-act，多进程并发同 event_id 会双行——
        事务写入走 AccountService.confirm_fill（文件锁内校验+append，本方法只读重放）。"""
        cash: Optional[float] = opening_cash
        holdings: dict[str, AccountHolding] = {}
        isolated: list[dict] = []

        def _isolate(e: AccountEvent, reason: str) -> None:
            isolated.append({"event_id": e.event_id,
                             "event_type": getattr(e.event_type, "value", str(e.event_type)),
                             "reason": reason})
            logger.warning(f"账户事件 {e.event_id} 未生效（整事件隔离）: {reason}")

        # K0a/D2：解析损坏段与业务隔离同样进快照留痕（不再只 logger 丢掉）——
        # 存在即 PARTIAL + 精确新增冻结，由人工恢复
        events, corrupt_segments, _tail = self._load_detailed()
        for seg in corrupt_segments:
            isolated.append(seg)
            logger.warning(f"账户账本损坏段隔离: {seg['event_id']} "
                           f"（行 {seg['line_no']}，偏移 {seg['byte_offset']}，"
                           f"sha256:{seg['sha256']}）——{seg['reason']}")

        for e in events:
            q = e.quantity
            # ── 非有限数值整事件隔离（BUG-FINITE-READ / ISS-126 读侧）──
            # 不给 AccountEvent 加有限约束（会让旧毒账本直接解析失败）；重放时
            # 对 cash_delta/price/lot_cost_price/fee 走既有 _isolate，快照降 PARTIAL。
            # nan 成本若放行，HoldingLot(gt=0) 会让整本 ValidationError，之后无法再写。
            bad_fields: list[str] = []
            if not math.isfinite(e.cash_delta):
                bad_fields.append(f"cash_delta={e.cash_delta!r}")
            if e.price is not None and not math.isfinite(e.price):
                bad_fields.append(f"price={e.price!r}")
            if e.lot_cost_price is not None and not math.isfinite(e.lot_cost_price):
                bad_fields.append(f"lot_cost_price={e.lot_cost_price!r}")
            if not math.isfinite(e.fee):
                bad_fields.append(f"fee={e.fee!r}")
            if bad_fields:
                _isolate(e, "事件含非有限数值（"
                            + "、".join(bad_fields)
                            + "）——整事件隔离，待人工核对账本")
                continue
            # ── 业务校验（全过才应用——现金与份额不可分离，J2/N5）──
            if e.event_type in (EventType.BUY, EventType.SELL):
                if not e.security_id:
                    _isolate(e, "证券事件缺 security_id")
                    continue
                if q <= 0:
                    # 0/负数量一并隔离——HoldingLot 约束 gt=0，放行会让整本重放崩
                    #（J2 审查 P1：G14 坏行隔离不炸整本）
                    _isolate(e, f"证券事件数量非正（{q}）——账本不一致待人工核对")
                    continue
                if e.event_type is EventType.BUY:
                    cost = e.lot_cost_price or e.price
                    if not cost or cost <= 0:
                        _isolate(e, "缺有效成本价（lot_cost_price/price 均无效）——批次与现金一并隔离待人工核对")
                        continue
                    if e.cash_delta > 0:
                        _isolate(e, f"现金方向与事件类型不符（BUY cash_delta={e.cash_delta} > 0）")
                        continue
                    h = holdings.setdefault(e.security_id, AccountHolding(security_id=e.security_id))
                    if cash is not None:
                        cash = cash + e.cash_delta
                    h.quantity += q
                    h.lots.append(HoldingLot(quantity=q, cost_price=cost,
                                             acquired_at=e.trade_date))
                else:  # SELL
                    h = holdings.get(e.security_id)
                    if h is None or h.quantity <= 0:
                        _isolate(e, f"无对应持仓（{e.security_id}）——幽灵卖出整事件隔离"
                                    "（现金不动，J2/N5）")
                        continue
                    if q > h.quantity:
                        _isolate(e, f"超卖：卖出 {q} 股 > 持仓 {h.quantity} 股——整事件隔离待人工核对")
                        continue
                    if e.cash_delta < 0:
                        _isolate(e, f"现金方向与事件类型不符（SELL cash_delta={e.cash_delta} < 0）")
                        continue
                    sellable = sum(lot.quantity for lot in h.lots if lot.acquired_at < e.trade_date)
                    if q > sellable:
                        _isolate(e, f"可卖批次不足（T+1）：可卖 {sellable} 股 < 卖出 {q} 股——整事件隔离待人工核对")
                        continue
                    # 补录的历史批次按获取日期先卖；账本事件本身保持原追加顺序。
                    h.lots.sort(key=lambda lot: lot.acquired_at)
                    if cash is not None:
                        cash = cash + e.cash_delta
                    # 卖出从最早批次扣（T+1/先买先卖）
                    remain = q
                    while remain > 0 and h.lots:
                        lot = h.lots[0]
                        take = min(lot.quantity, remain)
                        lot.quantity -= take
                        remain -= take
                        if lot.quantity == 0:
                            h.lots.pop(0)
                    h.quantity -= q
            elif e.event_type is EventType.OPENING:
                # 期初导入：cash 未知时锚定期初现金；已锚定时同存入累加。
                # 带证券侧（quantity>0+成本）时同 BUY 建批次（用户确认的期初批次）。
                if e.security_id and q > 0:
                    cost = e.lot_cost_price or e.price
                    if not cost or cost <= 0:
                        _isolate(e, "期初批次缺有效成本价——整事件隔离待人工补录")
                        continue
                    h = holdings.setdefault(e.security_id, AccountHolding(security_id=e.security_id))
                    if cash is not None:
                        cash = cash + e.cash_delta
                    h.quantity += q
                    h.lots.append(HoldingLot(quantity=q, cost_price=cost,
                                             acquired_at=e.trade_date))
                elif e.security_id:
                    # 期初证券事件缺数量 → 整事件隔离——不得落回现金锚定
                    #（J2 审查 P2：防 cash 被锚定成 0.0 谎报「现金=0 是确定的」）
                    _isolate(e, "期初证券事件数量非正——整事件隔离待人工补录")
                    continue
                else:
                    if cash is None:
                        cash = e.cash_delta  # 期初锚定（不是叠加在未知上）
                    else:
                        cash = cash + e.cash_delta
            else:
                # 现金类事件（FEE/DIVIDEND/DEPOSIT/WITHDRAW 及带 security 标签的费用等）
                if cash is not None:
                    cash = cash + e.cash_delta
        # K0a-4：批次均价成本从事件快照派生（剩余批次的加权均价——消费者不用再各自推算）
        for h in holdings.values():
            if h.lots and h.quantity > 0:
                h.avg_cost = round(sum(l.quantity * l.cost_price for l in h.lots) / h.quantity, 6)
        return AccountSnapshot(as_of=datetime.now().astimezone(),
                               cash_available=cash,
                               holdings=list(holdings.values()),
                               data_completeness=("QUANTITY_LEVEL" if cash is not None and not isolated
                                                  else "PARTIAL"),
                               isolated_events=isolated,
                               account_version=self.content_version())


# ──────────────── 交易规则接口（R6 提供日期化实现；R5 只消费）────────────────

class LotRules(BaseModel):
    """某证券某日的申报数量规则（由注入的 rules 接口给出——带来源与生效日期）。"""
    model_config = ConfigDict(extra="allow")

    security_id: str
    board: str = Field(description="板块（main/chinext/star/bj——规则差异来源）")
    min_order_qty: int = Field(gt=0, description="最低申报数量（股）")
    max_order_qty: Optional[int] = Field(default=None, gt=0,
        description="所核订单方式的单笔申报数量上限（股）；未提供时不假定上限或拆单")
    lot_step: int = Field(gt=0, description="递增单位（股；卖出零股规则独立由 sell_odd_lots_allowed 表达）")
    sell_odd_lots_allowed: bool = Field(default=True, description="卖出是否允许零股（清仓场景）")
    effective_from: str = Field(description="规则生效日期 YYYY-MM-DD（来源可查）")
    source: str = Field(default="", description="规则来源（官方文件/交易所规则引用——R6 核验）")


class TradeRulesAdapter:
    """交易规则接口（协议）：R6 提供官方核验实现；测试注入固定夹具。
    本模块**不实现**全市场规则表（任务卡红线：R5 不得另写一套 100 股规则）。"""

    def lot_rules(self, security_id: str, as_of: str) -> Optional[LotRules]:
        raise NotImplementedError

    def fee_model(self, security_id: str, as_of: str) -> "FeeModel":
        return FeeModel()


class FeeModel(BaseModel):
    """费用模型（参数显式注入；佣金最低价边界是费用反例的测试点）。"""
    commission_rate: float = Field(default=0.0003, ge=0.0)
    min_commission: float = Field(default=5.0, ge=0.0, description="单笔最低佣金（元）——小额申报的费用边界")
    stamp_tax_rate: float = Field(default=0.0005, ge=0.0, description="印花税（仅卖出收取）")

    def buy_fee(self, amount: float) -> float:
        return max(self.min_commission, amount * self.commission_rate)

    def sell_fee(self, amount: float) -> float:
        return max(self.min_commission, amount * self.commission_rate) + amount * self.stamp_tax_rate


# ──────────────── 离散数量分配 ────────────────

class AllocationState(str, Enum):
    FEASIBLE = "FEASIBLE"          # 满足已知规则的可执行提案（不保证成交）
    CONDITIONAL = "CONDITIONAL"    # 缺输入（现金/NAV/规则未知）——只给唯一阻塞字段
    REJECTED = "REJECTED"          # 确定不可行（含预算不足最低申报量）


class TradeAllocation(BaseModel):
    """一条离散分配结果（数量级；连续 indicative 额度的可行化）。"""
    model_config = ConfigDict(extra="allow")

    stock_code: str
    indicative_weight: float = Field(description="来自 solve_budget 的连续额度（展示为研究假设）")
    quantity: int = Field(default=0, description="可行申报数量（股）；CONDITIONAL/REJECTED 为 0")
    price_used: Optional[float] = None
    estimated_cost: Optional[float] = None
    estimated_fee: Optional[float] = None
    allocation_state: AllocationState
    blocked_field: str = Field(default="", description="唯一阻塞字段（CONDITIONAL 时人话——今天只问这个）")
    rejected_reason: str = Field(default="", description="REJECTED 人话原因（如预算不足最低申报量）")
    rules_source: str = Field(default="", description="数量规则来源（可查）")
    released_budget_weight: float = Field(default=0.0, ge=0.0,
                                          description="不可行时释放回池的额度——**已释放待再分配**"
                                                      "（自动再分配随 R8 接线，本版只登记不加量）")


def allocate_tradeable_budget(lines: list, snapshot: AccountSnapshot,
                              rules: TradeRulesAdapter, *, as_of: str,
                              price_provider: Optional[Callable] = None) -> list[TradeAllocation]:
    """连续 indicative 额度 → 离散可行分配（RESEARCH_LOOP §5 六步；验收1/2/4/6）。

    - cash/NAV 未知或非有效正数、数量账户未核定 → CONDITIONAL（None≠0）；规则须有证券/生效日期/来源。
    - 预算含费不足最低申报量 → REJECTED + released_budget_weight（额度释放回池）
    - 数量 = 可承担金额按 lot_step 向下取整；若规则明确提供该订单方式单笔上限，
      同样按 lot_step 向下取整后限制在上限内，不自动拆单；浮点不借取整突破上限。
    - 卖出零股规则独立（buy 用 min_order_qty/lot_step；本函数只管新增买入——
      卖出数量由持仓批次与 R6 规则裁决）
    - 已持仓风险占用在 solve_budget 的压力约束内（不在此重复实现）；"未来回撤参数"
      无法输入：本函数不接收任何未来窗口回撤输入（参数表里没有它的位置——验收6）
    - price_provider(security_id) -> (price, priced_at)：报价/NAV需有限、与本次申请日匹配且不晚于快照时点；缺失、旧值或未核定日期不推算精确可买股数。
    """
    out: list[TradeAllocation] = []
    # J2/N5：账本存在未生效事件 → 现金/持仓事实可能失真——精确新增冻结
    #（CONDITIONAL 给唯一阻塞话术，不产可买数量、不冒充「可买0股」是确定额度）
    if snapshot.isolated_events:
        freeze_reason = (f"账本存在 {len(snapshot.isolated_events)} 条待核对事件（隔离留痕）"
                         "——精确新增冻结，先人工核对账户事件账本")
        for line in lines:
            indicative = float(getattr(line, "add_weight", 0.0) or 0.0)
            out.append(TradeAllocation(
                stock_code=getattr(line, "stock_code", ""),
                indicative_weight=indicative,
                allocation_state=(AllocationState.REJECTED if indicative <= 1e-9
                                  else AllocationState.CONDITIONAL),
                rejected_reason="无可新增额度（solve_budget 已拒）" if indicative <= 1e-9 else "",
                blocked_field="" if indicative <= 1e-9 else freeze_reason))
        return out
    release_pool: list[tuple[str, float]] = []  # (code, weight) 释放队列（再分配随 R8）
    deployable = snapshot.cash_deployable
    remaining_cash = deployable  # **串行扣减的现金池**（监督员 P1：多行合计不得超可用）
    nav = snapshot.nav
    request_day = parse_source_time(as_of)
    for line in lines:
        indicative = float(getattr(line, "add_weight", 0.0) or 0.0)
        if indicative <= 1e-9:
            out.append(TradeAllocation(stock_code=line.stock_code,
                                       indicative_weight=indicative,
                                       allocation_state=AllocationState.REJECTED,
                                       rejected_reason="无可新增额度（solve_budget 已拒）"))
            continue
        blocked = ""
        lr = None
        p = None
        price_time = None
        rules_source = ""
        if request_day is None or request_day[1]:
            blocked = "交易日期缺失或非法（不能核定生效规则）"
        else:
            trade_day = request_day[0].date().isoformat()
            lr = rules.lot_rules(line.stock_code, trade_day)
            effective = parse_source_time(lr.effective_from) if lr is not None else None
            if (lr is None or lr.security_id != line.stock_code or not lr.source.strip()
                    or effective is None or effective[1]
                    or effective[0].date() > request_day[0].date()):
                blocked = "交易规则未知或不适用（证券/日期/来源未核定）"
            else:
                rules_source = lr.source
                if (lr.max_order_qty is not None
                        and lr.max_order_qty // lr.lot_step * lr.lot_step < lr.min_order_qty):
                    blocked = "申报上限与最低申报数量/递增单位不相容（请核对交易规则）"
        if not blocked:
            raw_price = price_provider(line.stock_code) if price_provider else None
            if isinstance(raw_price, (tuple, list)):
                p = raw_price[0] if raw_price else None
                price_time = raw_price[1] if len(raw_price) > 1 else None
            else:
                p = raw_price
            if (not isinstance(p, (int, float)) or isinstance(p, bool)
                    or not math.isfinite(p) or p <= 0):
                p = None
                blocked = "价格缺失或形状非法（不能编造估值输入）"
        if not blocked:
            if nav is None or not math.isfinite(nav) or nav <= 0:
                blocked = "账户净值未知或非有效正数（不能把权重推成金额）"
            elif remaining_cash is None:
                blocked = "可用现金未知（现金缺失≠0，不给可买金额/股数）"
            elif snapshot.data_completeness != "QUANTITY_LEVEL":
                blocked = "数量账户事实未核定（不从比例或不完整账户推算可买数量）"
        if not blocked:
            price_at = parse_source_time(price_time)
            nav_at = parse_source_time(snapshot.nav_priced_at)
            snapshot_at = parse_source_time(snapshot.as_of)
            if price_at is None or nav_at is None or snapshot_at is None:
                blocked = "行情或NAV时点缺失/非法（无法核定同日价格）"
            elif (price_at[0].date() != nav_at[0].date()
                  or price_at[0].date() != request_day[0].date()
                  or snapshot_at[0].date() != request_day[0].date()
                  or source_time_in_future(price_time, snapshot.as_of)
                  or source_time_in_future(snapshot.nav_priced_at, snapshot.as_of)):
                blocked = "价格、NAV、账户快照与申请日期不一致或在未来（无法核定同日数量）"
        if not blocked:
            fee_m = rules.fee_model(line.stock_code, trade_day)
            if not math.isfinite(fee_m.commission_rate) or not math.isfinite(fee_m.min_commission):
                blocked = "买入佣金规则非有限（不能估算含费资金）"
        if blocked:
            out.append(TradeAllocation(stock_code=line.stock_code,
                                       indicative_weight=indicative,
                                       allocation_state=AllocationState.CONDITIONAL,
                                       blocked_field=blocked,
                                       price_used=p, rules_source=rules_source))
            continue
        budget_amount = indicative * nav
        # 可承担数量：预算与**剩余现金池**的较小者（前序行已扣减——多行合计不超可用），
        # 按 lot_step 向下取整（含费试算）
        affordable_cash = min(budget_amount, remaining_cash)
        qty = int(affordable_cash // (p * lr.lot_step) * lr.lot_step) if p > 0 else 0
        if lr.max_order_qty is not None:
            qty = min(qty, lr.max_order_qty // lr.lot_step * lr.lot_step)
        # 含费边界：数量取整后总成本+费用不得超过现金（最低佣金边界在此暴露）
        while qty >= lr.min_order_qty:
            amount = qty * p
            fee = fee_m.buy_fee(amount)
            if amount + fee <= remaining_cash + 1e-6 and amount + fee <= budget_amount + 1e-6:
                break
            qty -= lr.lot_step
        if qty < lr.min_order_qty:
            min_amount = lr.min_order_qty * p
            min_total = min_amount + fee_m.buy_fee(min_amount)
            reason = (f"一笔最低合法申报（{lr.min_order_qty} 股 ≈ {min_total:.0f} 元含费）"
                      f"所需资金仍不足——预算 {budget_amount:.0f} 元、可用现金 {remaining_cash:.0f} 元")
            out.append(TradeAllocation(stock_code=line.stock_code,
                                       indicative_weight=indicative,
                                       quantity=0, price_used=p,
                                       allocation_state=AllocationState.REJECTED,
                                       rejected_reason=reason,
                                       released_budget_weight=indicative,
                                       rules_source=lr.source))
            release_pool.append((line.stock_code, indicative))
            continue
        amount = qty * p
        fee = fee_m.buy_fee(amount)
        # 终检：离散取整不得突破上限（浮点不借取整越限——验收6 后半）；递减后
        # 复核最低申报量（防御——监督员 P2）
        final_weight = (amount + fee) / nav
        if final_weight > indicative + 1e-6:
            qty -= lr.lot_step
            amount = qty * p
            fee = fee_m.buy_fee(amount)
        if qty < lr.min_order_qty:
            out.append(TradeAllocation(stock_code=line.stock_code,
                                       indicative_weight=indicative,
                                       quantity=0, price_used=p,
                                       allocation_state=AllocationState.REJECTED,
                                       rejected_reason="终检递减后不足最低申报量",
                                       released_budget_weight=indicative,
                                       rules_source=lr.source))
            release_pool.append((line.stock_code, indicative))
            continue
        out.append(TradeAllocation(stock_code=line.stock_code,
                                   indicative_weight=indicative,
                                   quantity=qty, price_used=p,
                                   estimated_cost=round(amount, 2),
                                   estimated_fee=round(fee, 2),
                                   allocation_state=AllocationState.FEASIBLE,
                                   rules_source=lr.source))
        remaining_cash = max(0.0, remaining_cash - amount - fee)
    # 释放额度如实登记于 released_budget_weight（回池待再分配——**再分配实现随 R8**：
    # 加量会改变用户已见建议语义，先登记不自动加量——监督员 P2 如实披露）
    return out
