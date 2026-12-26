"""Scanner引擎 - 全市场技术面初筛 + 深度分析调度

工作流程：
1. 加载 scan_rules.yaml（YAML声明式规则）
2. 通过 MarketCache 获取全市场行情数据
3. 执行全局排除（ST/停牌/北交所等）
4. 执行行业板块过滤（可选）
5. 执行技术面初筛（ScannerFilter，基于行情数据）
6. 产出候选股列表（ScanCandidate[]）
7. 对用户选择的候选股逐只走 Orchestrator.analyze() 六层深度分析

两步走模式：
- Step 1: quick_scan() 快速初筛 → 展示候选池
- Step 2: deep_analyze() 用户选择后逐只深度分析
"""

import os
import json
import logging
import time
from difflib import SequenceMatcher
from typing import Optional, Callable

import yaml
import pandas as pd

from src.scanner.market_cache import MarketCache
from src.scanner.scanner_filter import ScannerFilter
from src.data.models import ScanCandidate
from src.data import baostock_session
from src.core.ai_model import thinking_disabled_body
from src.core.orchestrator import Orchestrator
from src.data.akshare_client import AKShareClient

logger = logging.getLogger(__name__)


class _KlineBudgetExceeded(RuntimeError):
    """K-line batch deadline reached inside the worker; no partial dict escapes."""


class ScannerEngine:
    """Scanner引擎 — 全市场技术面初筛 → 候选股票池 → 逐只深度分析

    设计约束：
    - 初筛只用行情数据，不逐只拉K线
    - 候选股走Orchestrator深度分析时才逐只拉K线
    - 全市场数据缓存，避免重复请求
    - 两步走模式：初筛展示→用户选择→深度分析
    """

    def __init__(
        self,
        rules_path: str = "./src/scanner/scan_rules.yaml",
        skills_dir: str = "./src/skills",
        enabled_skills: list = None,
        signal_weights: dict = None,
        skill_types: dict = None,
        ai_config: dict = None,
        cache_ttl: int = 300,
        entry_exit_config: dict = None,
    ):
        """初始化Scanner引擎

        Args:
            rules_path: 扫描规则YAML路径
            skills_dir: 技能目录
            enabled_skills: 启用的技能列表
            signal_weights: 信号权重
            skill_types: 技能类型映射
            ai_config: AI调节层配置
            cache_ttl: 行情缓存TTL(秒)
            entry_exit_config: 买卖点计算器配置
        """
        self.market_cache = MarketCache(ttl_seconds=cache_ttl)
        self.rules = self._load_rules(rules_path)
        self._rules_path = rules_path
        self._ai_config = ai_config or {}
        self._match_client = None
        self._match_model = ""
        self._match_provider = ""
        self._init_match_client()

        # 深度分析用的Orchestrator（延迟初始化，只在deep_analyze时创建）
        self._orchestrator = None
        # ADR-02：以 config dict 形态持有装配参数，_get_orchestrator 统一走
        # build_live_orchestrator 工厂（与 main/chat 同一装配契约）
        self._orchestrator_config = {
            "skills": {"dir": skills_dir, "enabled": enabled_skills, "types": skill_types},
            "decision": {"signal_weights": signal_weights},
            "ai": ai_config,
            "entry_exit": entry_exit_config,
        }

    def _get_orchestrator(self) -> Orchestrator:
        """延迟初始化Orchestrator（避免不必要的import开销）"""
        if self._orchestrator is None:
            # ISS-090：scan 深析接入 RAG 门控——懒加载（深析真正发生时才
            # 触发模型加载），scan 启动阶段不吃 18s；MUYUN_CLI_RAG=0 关闭
            from src.core.runtime import build_live_orchestrator
            rag_service = None
            try:
                from src.rag.service import get_cli_rag_service
                rag_service = get_cli_rag_service()
            except Exception:
                pass
            self._orchestrator = build_live_orchestrator(
                self._orchestrator_config, rag_service=rag_service)
        return self._orchestrator

    def _init_match_client(self):
        """初始化用于板块/概念纠偏的AI客户端。"""
        if not self._ai_config or not self._ai_config.get("enabled", True):
            return

        provider = self._ai_config.get("provider", "deepseek")
        provider_cfg = self._ai_config.get(provider, {})
        api_key = provider_cfg.get("api_key") or os.environ.get(f"{provider.upper()}_API_KEY", "")
        base_url = provider_cfg.get("base_url", "")
        model = provider_cfg.get("model", "")

        if not api_key or not model:
            return

        try:
            from openai import OpenAI

            self._match_client = OpenAI(api_key=api_key, base_url=base_url)
            self._match_model = model
            self._match_provider = provider
        except Exception as exc:
            logger.debug(f"ScannerEngine: 初始化主题匹配AI失败: {exc}")

    def quick_scan(
        self,
        rule_name: str = "healthy_pullback",
        market_query: str = None,
        exclude_codes: set[str] = None,
    ) -> tuple[list[ScanCandidate], dict]:
        """快速扫描（仅初筛，不深度分析）

        用缓存的全市场行情数据执行过滤，秒级返回。
        rule_name 支持模糊匹配（如"缩量"→shrink_pullback, "动量"→strong_momentum）。

        Args:
            rule_name: 使用的规则集名称（支持模糊匹配）
            market_query: 统一主题词，自动匹配相关行业/概念并按并集过滤
            exclude_codes: 排除的股票代码集合

        Returns:
            (candidates, scan_info)
            candidates: ScanCandidate列表
            scan_info: 扫描元数据{rule_name, total_stocks, filtered, elapsed, cache_status}
        """
        import time
        start_time = time.time()

        # 模糊匹配规则名
        resolved = self.resolve_rule_name(rule_name)
        if not resolved:
            available = [r["name"] for r in self.get_available_rules()]
            display_names = [r["display_name"] for r in self.get_available_rules()]
            logger.error(f"ScannerEngine: 规则 '{rule_name}' 不存在")
            return [], {
                "error": f"规则 '{rule_name}' 不存在",
                "available_keys": available,
                "available_names": display_names,
            }

        # 获取规则
        rule = self.rules.get("rules", {}).get(resolved)
        # （resolved已验证存在，此处无需再检查）

        # 获取全市场行情
        df = self.market_cache.get_all_stocks()
        if df.empty:
            return [], {"error": "全市场行情数据获取失败"}

        cache_status = self.market_cache.get_cache_status()
        stocks_status = cache_status.get("stocks", {})
        if stocks_status.get("cached") and stocks_status.get("expired"):
            return [], {
                "error": "全市场行情刷新失败，仅有过期行情缓存；本次不生成新候选",
                "cache_status": cache_status,
            }

        total_count = len(df)

        # 全局排除
        global_excludes = self.rules.get("global_exclude", [])
        df = ScannerFilter.apply_global_exclude(df, global_excludes)
        after_exclude = len(df)

        theme_info = None
        # 过滤状态：none（无主题）/ theme_ok / alt_source / market_fallback
        self.last_theme_filter_status = "none"
        self.last_alt_boards = []
        self.last_theme_filter_failed = False
        self._theme_query = market_query
        if market_query:
            theme_info = self.resolve_market_theme(market_query)
            _alt_df = None
            if not theme_info["industries"] and not theme_info["concepts"]:
                _alt_df = self._alt_theme_filter(df, [market_query])
            if _alt_df is not None:
                df = _alt_df
                after_theme = after_industry = after_concept = len(df)
            elif not theme_info["industries"] and not theme_info["concepts"]:
                logger.warning(
                    f"ScannerEngine: 主题词 '{market_query}' 未匹配到行业/概念，回退为全市场规则扫描"
                )
                theme_info["fallback_unfiltered"] = True
                self.last_theme_filter_failed = True
                self.last_theme_filter_status = "market_fallback"
                after_theme = after_exclude
                after_industry = after_exclude
                after_concept = after_exclude
            else:
                df = self._apply_market_theme_filter(
                    df,
                    theme_info["industries"],
                    theme_info["concepts"],
                )
                if getattr(self, "last_theme_filter_failed", False):
                    self.last_theme_filter_status = "market_fallback"
                    # v0.8.7.5 审计修复 A13：成分股拉取失败→主题过滤失效，归入 fallback_unfiltered
                    # 让 UI 显示"主题匹配失败，已回退为全市场规则扫描"，不再假装主题匹配成功
                    theme_info["fallback_unfiltered"] = True
                    after_theme = after_exclude
                    after_industry = after_exclude
                    after_concept = after_exclude
                else:
                    after_theme = len(df)
                    after_industry = after_theme
                    after_concept = after_theme
            if theme_info is not None:
                theme_info["filter_status"] = self.last_theme_filter_status
                theme_info["alt_boards"] = list(self.last_alt_boards)
        else:
            after_industry = after_exclude
            after_theme = after_exclude
            after_concept = after_industry

        # 排除已持仓股票
        if exclude_codes:
            if "代码" in df.columns:
                df = df[~df["代码"].astype(str).isin(exclude_codes)]

        # 应用规则过滤器
        filters = rule.get("filters", [])
        df = self._apply_filters_with_kline_enrich(df, filters, rule.get("sort_by"))

        # 排序
        sort_by = rule.get("sort_by", "change_pct")
        sort_desc = rule.get("sort_desc", True)
        col_name = ScannerFilter.FIELD_MAP.get(sort_by)
        col_in_source = bool(col_name) and col_name in df.columns
        # 审查修复 M-G / ISS-078：排序列数据源缺失（如 change_60d 新浪/efinance 都没有）
        # 且候选量在 60d 富集上限(_enrich_trend_data 的 50)内 → 推迟排序：先富集、
        # 再排序、再截断，让 sort_by 真正生效（旧行为 head 先截断=「按60d取前N」实为任意N）。
        # 超上限富集太贵，退回旧行为（截断+警告）。
        deferred_sort = (not col_in_source) and len(df) <= 50
        if not col_in_source:
            if deferred_sort:
                logger.info(
                    f"ScannerEngine: sort_by '{sort_by}'(列'{col_name}')数据源缺失，"
                    f"改为先富集60d再排序再截断（候选{len(df)}≤50，M-G 修复生效）")
            else:
                logger.warning(
                    f"ScannerEngine: sort_by '{sort_by}'(列'{col_name}')在数据源不存在且候选"
                    f"超富集上限，排序跳过--head({rule.get('max_candidates', 30)})取前N非按 {sort_by} 排序")
        if col_in_source:
            df = df.sort_values(
                by=col_name,
                ascending=not sort_desc,
                na_position="last"
            )

        # 限制候选数量（deferred_sort 时截断推迟到富集排序之后）
        max_candidates = rule.get("max_candidates", 30)
        if not deferred_sort and len(df) > max_candidates:
            df = df.head(max_candidates)

        # 转换为 ScanCandidate 列表
        candidates = self._df_to_candidates(df, resolved)

        # v0.8.4: enrich with 60d change
        candidates = self._enrich_trend_data(candidates)

        if deferred_sort:
            # ISS-078 监督审查 P1：None 必须按排序方向沉底（与上方 na_position="last"
            # 约定一致）。元组 (is None, ...) 写法在 reverse=True 时反而把 None 顶到
            # 最前——60d 富集失败的候选（次新/停牌/单股拉取失败）会挤掉真实候选。
            _sentinel = float("-inf") if sort_desc else float("inf")
            candidates.sort(
                key=lambda c: (getattr(c, sort_by, None)
                               if getattr(c, sort_by, None) is not None else _sentinel),
                reverse=sort_desc,
            )
            candidates = candidates[:max_candidates]

        elapsed = time.time() - start_time
        scan_info = {
            "rule_name": resolved,
            "rule_input": rule_name,
            "rule_display_name": rule.get("name", resolved),
            "total_stocks": total_count,
            "after_exclude": after_exclude,
            "after_theme": after_theme,
            "after_industry": after_industry,
            "after_concept": after_concept,
            "filtered": len(df),
            "candidates_count": len(candidates),
            "elapsed_seconds": round(elapsed, 2),
            "cache_status": cache_status,
        }
        if theme_info:
            scan_info.update({
                "market_query": market_query,
                "matched_industries": theme_info["industries"],
                "matched_concepts": theme_info["concepts"],
                "match_source": theme_info["source"],
                "fallback_unfiltered": theme_info.get("fallback_unfiltered", False),
            })

        logger.info(
            f"ScannerEngine: 初筛完成 "
            f"规则={rule.get('name', rule_name)}, "
            f"{total_count}只→{len(candidates)}只, "
            f"{elapsed:.1f}秒"
        )

        return candidates, scan_info

    def deep_analyze(
        self,
        stock_codes: list[str],
        candidates: list[ScanCandidate] = None,
        ai_enabled: bool = True,
        ai_debug: bool = False,
        progress_callback: Optional[Callable] = None,
        ranking_config: Optional[dict] = None,
        *,
        deadline: float | None = None,
        portfolio_risk_profile: Optional[dict] = None,
    ) -> list[dict]:
        """对选定的候选股逐只执行深度分析（走Orchestrator七层）

        Args:
            stock_codes: 要深度分析的股票代码列表
            candidates: 初筛候选股列表（提供流动性/波动性数据，用于排名）
            ai_enabled: 是否启用AI调节层
            ai_debug: 是否开启AI调试模式
            progress_callback: 进度回调 callback(step, current, total, message)
            ranking_config: 排名层配置（None时使用默认配置）
            deadline: 可选绝对截止点（调用方已算好的 `time.monotonic()` 值）。
                None 表示不启用预算、不取 clock；非法值（bool/非数/非有限）在
                任何业务动作前抛 ValueError；过去的有限时点视为已到期。
                到期只阻止“开始下一只股票”，已开始取数的股票允许整股跑完；
                未开始的剩余股票由本调度器标 `not_started=True` /
                `stop_reason="budget_exhausted"`，绝不从缺失/未知结果倒推。

        Returns:
            分析结果列表，每项为 dict:
            {
                "stock_code": str,
                "stock_name": str,
                "success": bool,
                "decision_result": DecisionResult,
                "strategy_decision": StrategyDecision,
                "execution_eval": ExecutionEvaluation,
                "ai_result": Optional[AIModifierResult],
                "candidate": Optional[ScanCandidate],
                "ranking": Optional[RankingResult],  # 排名结果
                "error": Optional[str],
                "not_started": bool,               # 仅预算未开始时出现
                "stop_reason": str,               # "budget_exhausted"
            }
        """
        import math

        # T05-O：deadline 校验必须在任何业务 import/账户/编排器/取数之前；
        # 不重起钟、不把非法值静默降级成“无预算”。
        _deadline = None
        if deadline is not None:
            if isinstance(deadline, bool) or not isinstance(deadline, (int, float)):
                raise ValueError("deadline 必须是 time.monotonic() 数值")
            try:
                _deadline = float(deadline)
            except (TypeError, ValueError, OverflowError):
                raise ValueError("deadline 必须是 time.monotonic() 数值")
            if not math.isfinite(_deadline):
                raise ValueError("deadline 必须是有限数值")

        from src.data.portfolio import PortfolioManager

        # 构建 candidates 索引 {stock_code: ScanCandidate}
        candidate_map = {}
        if candidates:
            candidate_map = {c.stock_code: c for c in candidates}

        results = []
        total = len(stock_codes)

        def _expired() -> bool:
            return _deadline is not None and time.monotonic() >= _deadline

        def _mark_not_started(start_index: int) -> None:
            """只由本调度器确证「从未开始」的后缀生成 typed 预算未开始项。"""
            for rest_code in stock_codes[start_index:]:
                results.append({
                    "stock_code": rest_code,
                    "success": False,
                    "candidate": candidate_map.get(rest_code),
                    "not_started": True,
                    "stop_reason": "budget_exhausted",
                })

        if _expired():
            _mark_not_started(0)
            logger.info("ScannerEngine: 深度分析入口已到期，全部未开始")
            return results

        orchestrator = self._get_orchestrator()
        if _expired():
            _mark_not_started(0)
            logger.info("ScannerEngine: 编排器准备后已到期，全部未开始")
            return results

        pm = PortfolioManager()
        if _expired():
            _mark_not_started(0)
            logger.info("ScannerEngine: 账户准备后已到期，全部未开始")
            return results

        # v0.8.9.5（彻查批 P3）：持仓一次性读出建索引（原在循环内逐只
        # list_positions()，30 只候选 × N 次全量解析 portfolio.yaml）
        positions_by_code = {}
        try:
            for pos in pm.list_positions():
                positions_by_code[pos.stock_code] = pos
        except Exception as e:
            logger.warning(f"持仓读取失败，本次深度分析按空仓处理: {e}")

        if _expired():
            _mark_not_started(0)
            logger.info("ScannerEngine: 持仓准备后已到期，全部未开始")
            return results

        holding_quotes = {}
        if portfolio_risk_profile is not None:
            from src.data.account_valuation import default_quote_fn, nav_quotes_enabled
            if nav_quotes_enabled():
                def quote_once(codes):
                    quotes = default_quote_fn(codes)
                    holding_quotes.update(quotes)
                    return quotes
                _acct_facts = pm.request_account_facts(estimate_nav=True, quote_fn=quote_once)
            else:
                _acct_facts = pm.request_account_facts()
        else:
            _acct_facts = pm.request_account_facts()
        if _expired():
            _mark_not_started(0)
            return results

        for i, code in enumerate(stock_codes):
            # T05-O：每次真实业务调用前、progress 输出后都核同一绝对截止；
            # 一旦开始本只取数，旧路径允许整股完成，不再插入截止判断。
            if _expired():
                _mark_not_started(i)
                logger.info(f"ScannerEngine: 预算已到期，剩余 {total - i} 只未开始")
                break
            if progress_callback:
                progress_callback("deep_analyze", i + 1, total, f"分析 {code}")
            if _expired():
                _mark_not_started(i)
                logger.info(f"ScannerEngine: progress 输出后已到期，剩余 {total - i} 只未开始")
                break

            result = {"stock_code": code, "success": False}

            # 附加候选股数据（用于排名层的流动性/波动性评分）
            result["candidate"] = candidate_map.get(code)

            # 防御性校验：跳过北交所代码（初筛应已排除，此处为兜底）
            # A26 修复：补 430xxx 老代码段
            if code.startswith("920") or code.startswith("8") or code.startswith("4"):
                result["error"] = "北交所股票不支持深度分析"
                result["stock_name"] = code
                logger.info(f"ScannerEngine: 跳过北交所股票 {code}")
                results.append(result)
                continue

            try:
                # 获取完整技术指标数据
                stock_data = AKShareClient.calculate_indicators(code)
                if not stock_data:
                    # 降级：尝试仅获取行情
                    quote = AKShareClient.get_realtime_quote(code)
                    if quote:
                        result["stock_name"] = quote.get("stock_name", code)
                        result["error"] = "无法获取技术指标（K线数据缺失）"
                    else:
                        result["error"] = "无法获取行情数据"
                    results.append(result)
                    continue

                # 名称修复：Baostock日K线不返回股票名称，优先用候选股的中文名
                name = stock_data.stock_name or code
                if (name == code or not name.strip()) and code in candidate_map:
                    name = candidate_map[code].stock_name or name
                result["stock_name"] = name

                # 获取持仓状态（如果有）
                strategy_state = None
                has_position = False
                entry_price = None
                pos = (_acct_facts.projection_for(code) if portfolio_risk_profile is not None
                       else positions_by_code.get(code))
                # N0（R13 X1 同类点）：ctx 装配不以投影存在为前置——账本有仓无投影
                # 不得按空仓分析；has_position 由 ctx 三态判定
                # 持仓权重和组合NAV使用同一批冻结估值；技术分析仍消费 stock_data。
                account_price = getattr(stock_data, "price", None)
                account_price_at = getattr(stock_data, "quote_as_of", None)
                if portfolio_risk_profile is not None:
                    from src.data.portfolio import _normalize_stock_code
                    frozen_quote = next((q for c,q in holding_quotes.items()
                                         if _normalize_stock_code(c) == _normalize_stock_code(code)), None)
                    if frozen_quote is not None:
                        account_price = frozen_quote.get("price")
                        account_price_at = frozen_quote.get("effective_at")
                _acct_ctx = _acct_facts.context_for(
                    code, price=account_price, price_as_of=(str(account_price_at or "") or None))
                strategy_state = pm.to_strategy_state(
                    code, price=account_price, price_as_of=account_price_at,
                    nav=_acct_facts.nav, nav_as_of=_acct_facts.nav_day,
                    account_context=_acct_ctx)
                has_position = _acct_ctx.position_state in ("HELD", "UNKNOWN")
                if pos is not None:
                    entry_price = pos.entry_price

                # 调用Orchestrator七层分析（含买卖点 Layer 3.75）
                # v0.8.9.5（彻查批 P3）：补 high_since_entry/trade_plan 透传——手动选股
                # 可输入持仓代码（初筛虽排除持仓，交互选择不拦），此前漏传使 Chandelier
                # 止损与大顶信号在持仓股上失效（chat H1 同类缺口）
                decision_result, strategy_decision, execution_eval, ai_result = orchestrator.analyze(
                    data=stock_data,
                    current_position_ratio=(strategy_state.current_position_ratio
                                            if strategy_state is not None else 0.0),
                    strategy_state=strategy_state,
                    ai_enabled=ai_enabled,
                    has_position=has_position,
                    entry_price=entry_price,
                    high_since_entry=getattr(pos, "high_since_entry", None) if pos else None,
                    trade_plan=getattr(pos, "trade_plan", None) if pos else None,
                )

                packet = None
                if portfolio_risk_profile is not None:
                    from src.core.analysis_service import build_decision_packet
                    try:
                        packet = build_decision_packet(decision_result, strategy_decision, execution_eval,
                            confirmed_ratio=_acct_ctx.confirmed_weight, position_state=_acct_ctx.position_state,
                            account_version=_acct_ctx.account_version, source='scan market deep')
                    except (ValueError, TypeError, AttributeError) as exc:
                        logger.warning(f'本轮终态决策包未核定({code}): {exc}')

                result.update({
                    "success": True,
                    "account_context": _acct_ctx,
                    "decision_packet": packet,
                    "decision_result": decision_result,
                    "strategy_decision": strategy_decision,
                    "execution_eval": execution_eval,
                    "ai_result": ai_result,
                })

            except Exception as e:
                result["error"] = str(e)
                logger.warning(f"ScannerEngine: 深度分析 {code} 失败: {e}")

            results.append(result)

        success_count = sum(1 for r in results if r["success"])
        processed_results = [r for r in results if r.get("not_started") is not True]
        not_started_results = [r for r in results if r.get("not_started") is True]
        logger.info(
            f"ScannerEngine: 深度分析完成 "
            f"{success_count}/{total}只成功"
            + (f"，预算未开始 {len(not_started_results)} 只"
               if not_started_results else "")
        )

        # 排名层：只对已处理结果按四维评分排序；预算未开始项排除后再原样附回，
        # 不改排名算法/分数，也不把未开始项当失败或零分参与排名。
        if ranking_config is None or ranking_config.get("enabled", True):
            if processed_results:
                from src.core.ranking_layer import RankingLayer
                ranking_layer = RankingLayer(ranking_config)
                processed_results = ranking_layer.rank(
                    processed_results, ai_enabled=ai_enabled)

        first = next((r for r in processed_results if r.get("success") is True), None)
        if portfolio_risk_profile is not None and first is not None:
            if _expired():
                first["portfolio_budget"] = {"status":"CONDITIONAL",
                    "reason":"启动预算已到期，本轮组合预算未开始",
                    "account_version":_acct_facts.account_version}
            else:
                first["portfolio_budget"] = self._joint_scan_budget(
                    pm, _acct_facts, holding_quotes, processed_results, portfolio_risk_profile)
        return processed_results + not_started_results

    @staticmethod
    def _joint_scan_budget(pm, facts, holding_quotes, rows, profile):
        """同一合法账户快照上的连续研究额度，不产生可申报数量。"""
        import math
        from datetime import datetime
        from zoneinfo import ZoneInfo
        from src.core.decision_contract import DesiredAction, ExecutionStatus
        from src.core.portfolio_policy import AddProposal, HoldingWeight, BudgetConstraints, solve_budget
        from src.core.source_time import parse_source_time, source_time_in_future
        from src.data.account_service import AccountService, DEFAULT_LEDGER_PATH
        from src.data.portfolio import POSITION_HELD, POSITION_NONE, _normalize_stock_code, _file_fingerprint
        from src.scanner.market_cache import MarketCache, _within_ttl
        version = facts.account_version
        def conditional(reason, status='CONDITIONAL'):
            return {'status': status, 'account_version': version, 'reason': reason}

        successful = [r for r in rows if r.get('success') is True]
        if any(r.get('decision_packet') is None for r in successful):
            return conditional('本轮终态决策包存在缺口，组合额度不假精确')
        requested = [r for r in successful
                     if r['decision_packet'].desired_action in (DesiredAction.OPEN, DesiredAction.ADD)
                     and r['decision_packet'].execution_status is not ExecutionStatus.BLOCKED]
        if not requested:
            return conditional('本轮无未受阻的新增意图', 'NO_ADDS')
        snap = facts.account_snapshot
        entries, incomplete = facts.holding_entries()
        if (incomplete or snap is None or snap.data_completeness != 'QUANTITY_LEVEL'
                or not version or snap.account_version != version):
            return conditional('账户数量/清单未对账，不把未知持仓当空仓')
        if (snap.cash_deployable is None or snap.nav is None or not math.isfinite(snap.nav)
                or snap.nav <= 0 or snap.nav_priced_at is None):
            return conditional('净现金或同源NAV估值缺失，不给可买额度')
        quantities = {_normalize_stock_code(h.security_id): h.quantity for h in snap.holdings if h.quantity > 0}
        quotes = {_normalize_stock_code(c): q for c,q in holding_quotes.items()}
        holdings = {}
        for e in entries:
            code = _normalize_stock_code(e.stock_code)
            q = quotes.get(code) or {}
            ctx = facts.context_for(e.stock_code, price=q.get('price'), price_as_of=q.get('effective_at'))
            if ctx.position_state == POSITION_NONE:
                continue
            if (ctx.position_state != POSITION_HELD or ctx.quantity is None or ctx.confirmed_weight is None
                    or quantities.get(code) != ctx.quantity):
                return conditional(f'{e.stock_code} 持仓数量或同源权重未核定，组合资金不假精确')
            holdings[code] = ctx.confirmed_weight
        if set(holdings) != set(quantities):
            return conditional('组合持仓核对不完整')
        if not isinstance(profile, dict):
            return conditional('用户风险档缺失')
        pressure = profile.get('default_pressure_loss_rate')
        if not isinstance(pressure,(int,float)) or isinstance(pressure,bool) or not math.isfinite(pressure) or pressure <= 0:
            return conditional('用户压力损失率未设置或未知')
        if profile.get('horizon_budgets') or profile.get('portfolio_loss_budget') is not None:
            return conditional('额外周期/组合压力约束尚无本入口核定输入')
        nav_at = parse_source_time(snap.nav_priced_at)
        snap_at = parse_source_time(snap.as_of)
        now = datetime.now(ZoneInfo('Asia/Shanghai'))
        if (nav_at is None or snap_at is None or nav_at[0].date() != now.date()
                or snap_at[0].date() != now.date() or source_time_in_future(snap.nav_priced_at, now)):
            return conditional('NAV来源非本交易日或时点无法核定，组合额度待重估')
        proposals = []
        unknown_execution = []
        for r in requested:
            packet = r['decision_packet']
            code = _normalize_stock_code(r['stock_code'])
            ctx = r['account_context']
            stock = r['decision_result'].stock
            quoted = parse_source_time(stock.quote_as_of)
            want = POSITION_NONE if packet.desired_action is DesiredAction.OPEN else POSITION_HELD
            if (not code or _normalize_stock_code(packet.security_id) != code
                    or ctx.account_version != version or packet.portfolio_revision != version
                    or ctx.position_state != want or ctx.confirmed_weight is None
                    or packet.confirmed_weight != ctx.confirmed_weight or packet.target_weight is None
                    or not math.isfinite(stock.price) or stock.price <= 0 or quoted is None
                    or quoted[0].date() != nav_at[0].date() or source_time_in_future(stock.quote_as_of, now)):
                return conditional(f'{r["stock_code"]} 新增目标/账户或同日价格时点未核定')
            ranking = r.get('ranking')
            score = ranking.total_score if ranking else r['decision_result'].score * 100
            proposals.append(AddProposal(stock_code=code, stock_name=r.get('stock_name',''),
                target_weight=packet.target_weight, horizon=packet.horizon.value, pressure_loss_rate=pressure, score=score))
            if packet.execution_status is not ExecutionStatus.ELIGIBLE:
                unknown_execution.append(code)
        group = None; group_ts = None
        if profile.get('industry_max') is not None:
            relevant = set(holdings) | {p.stock_code for p in proposals}
            for label, codes in sorted(MarketCache._shared_industry_stocks.items()):
                ts = MarketCache._shared_industry_stocks_ts.get(label)
                if _within_ttl(ts, MarketCache.INDUSTRY_STOCKS_TTL) and relevant.issubset({_normalize_stock_code(c) for c in codes}):
                    group, group_ts = label, ts
                    break
            if group is None:
                return conditional('行业上限已设置，但无同一新鲜行业名单正向覆盖全部持仓与候选，不能推定行业暴露')
        tags = [group] if group else []
        for proposal in proposals:
            proposal.industries = list(tags)
        try:
            current = [HoldingWeight(stock_code=c, weight=w, industries=list(tags), horizon='LEGACY') for c,w in holdings.items()]
            constraints = BudgetConstraints(cash_nav=snap.cash_deployable/snap.nav,
                per_stock_max=profile.get('per_stock_max'), industry_max=profile.get('industry_max'),
                tradeable_nav=profile.get('tradeable_nav'), max_adds=profile.get('max_adds'))
        except ValueError as exc:
            return conditional(f'用户风险档或账户权重无法核定：{exc}')
        solution = solve_budget(proposals, current, constraints, sell_eligible_nav=0.)
        if (AccountService(DEFAULT_LEDGER_PATH).account_version() != version
                or _file_fingerprint(pm.portfolio_path) != pm._loaded_fingerprint):
            return conditional('账户在本轮分析中变化，须重新扫描；本轮不展示旧额度', 'STALE')
        return {'status':'INDICATIVE','account_version':version,'solution':solution,
                'cash_nav':constraints.cash_nav,'group':group,'group_ts':group_ts,'unknown_execution':unknown_execution}


    def get_available_rules(self) -> list[dict]:
        """获取可用的规则集列表

        Returns:
            [{"name": str, "display_name": str, "description": str}, ...]
        """
        rules_cfg = self.rules.get("rules", {})
        result = []
        for key, rule in rules_cfg.items():
            result.append({
                "name": key,
                "display_name": rule.get("name", key),
                "description": rule.get("description", ""),
            })
        return result

    def resolve_rule_name(self, user_input: str) -> Optional[str]:
        """模糊匹配规则名

        支持以下匹配方式（按优先级）：
        1. 精确匹配 key（如 "healthy_pullback", "shrink_pullback"）
        2. 精确匹配中文显示名（如 "放量突破", "缩量回调"）
        3. 包含匹配 key（如 "shrink" → "shrink_pullback"）
        4. 包含匹配中文显示名（如 "缩量" → "缩量回调", "动量" → "强势动量"）

        Args:
            user_input: 用户输入的规则名

        Returns:
            匹配到的规则key，无匹配返回None
        """
        if not user_input:
            return "healthy_pullback"

        rules_cfg = self.rules.get("rules", {})

        # 1. 精确匹配key
        if user_input in rules_cfg:
            return user_input

        # 2. 精确匹配中文显示名
        for key, rule in rules_cfg.items():
            if rule.get("name", "") == user_input:
                return key

        # v0.8.7.5 审计修复 A36：单字母/单字符 ASCII 子串匹配过宽（'e'/'a' 都会命中
        # healthy_pullback）。包含匹配要求 ASCII 至少 2 个字符；单个中文字（如"缩"）
        # 仍允许（中文单字信息量足够）。
        _is_cjk = any(ord(c) > 127 for c in user_input)
        if not _is_cjk and len(user_input) < 2:
            return None

        # 3. 包含匹配key
        for key in rules_cfg:
            if user_input in key:
                return key

        # 4. 包含匹配中文显示名
        for key, rule in rules_cfg.items():
            display_name = rule.get("name", "")
            if user_input in display_name:
                return key

        return None

    def get_industry_list(self, keyword: str = None) -> list[dict]:
        """获取行业板块列表（含涨跌幅）

        Args:
            keyword: 可选关键词过滤（模糊匹配板块名称）

        Returns:
            [{"name": str, "change_pct": float, "up_count": int, "down_count": int, "lead_stock": str}, ...]
        """
        df = self.market_cache.get_industry_boards()
        if df.empty:
            return []

        # 查找列名（精确匹配优先）
        name_col = None
        change_col = None
        up_col = None
        down_col = None
        lead_col = None
        for col in df.columns:
            if col == "板块名称":
                name_col = col
            if col == "涨跌幅":
                change_col = col
            if col == "上涨家数":
                up_col = col
            if col == "下跌家数":
                down_col = col
            if col == "领涨股票":
                lead_col = col
        # 兜底模糊匹配
        if name_col is None:
            for col in df.columns:
                if "名称" in col:
                    name_col = col
                    break
                if "板块" in col and "代码" not in col:
                    name_col = col
                    break

        if not name_col:
            return []

        # 关键词过滤
        if keyword:
            mask = df[name_col].astype(str).str.contains(keyword, case=False, na=False)
            df = df[mask]

        result = []
        for _, row in df.iterrows():
            item = {"name": str(row[name_col])}
            if change_col:
                try:
                    item["change_pct"] = float(row[change_col])
                except (ValueError, TypeError):
                    item["change_pct"] = 0.0
            if up_col:
                try:
                    item["up_count"] = int(row[up_col])
                except (ValueError, TypeError):
                    item["up_count"] = 0
            if down_col:
                try:
                    item["down_count"] = int(row[down_col])
                except (ValueError, TypeError):
                    item["down_count"] = 0
            if lead_col:
                item["lead_stock"] = str(row[lead_col])
            result.append(item)

        return result

    def get_concept_list(self, keyword: str = None) -> list[dict]:
        """获取概念板块列表（含涨跌幅）"""
        df = self.market_cache.get_concept_boards()
        if df.empty:
            return []

        name_col = None
        change_col = None
        lead_col = None
        for col in df.columns:
            if col == "板块名称":
                name_col = col
            if col == "涨跌幅":
                change_col = col
            if col == "领涨股":
                lead_col = col
        if name_col is None:
            for col in df.columns:
                if "名称" in col:
                    name_col = col
                    break
                if "板块" in col and "代码" not in col:
                    name_col = col
                    break

        if not name_col:
            return []

        if keyword:
            mask = df[name_col].astype(str).str.contains(keyword, case=False, na=False)
            df = df[mask]

        result = []
        for _, row in df.iterrows():
            item = {"name": str(row[name_col])}
            if change_col:
                try:
                    item["change_pct"] = float(row[change_col])
                except (ValueError, TypeError):
                    item["change_pct"] = 0.0
            if lead_col:
                item["lead_stock"] = str(row[lead_col])
            result.append(item)
        return result

    def resolve_market_theme(self, query: str) -> dict:
        """将统一主题词解析为相关行业/概念。

        优先本地模糊匹配；若AI可用，则用AI在候选池里做一次纠偏。
        """
        terms = self._split_market_query(query)
        if not terms:
            return {"query": "", "industries": [], "concepts": [], "source": "none"}

        industries = self.get_industry_list()
        concepts = self.get_concept_list()
        board_entries = [
            *[{"name": item["name"], "type": "industry"} for item in industries],
            *[{"name": item["name"], "type": "concept"} for item in concepts],
        ]

        selected = []
        source = "local"
        for term in terms:
            local_matches = self._find_board_candidates(term, board_entries)
            term_matches = local_matches
            ai_matches = self._resolve_market_theme_with_ai(term, board_entries, local_matches)
            if ai_matches:
                term_matches = ai_matches
                source = "ai"
            if not term_matches:
                term_matches = self._resolve_market_theme_direct(term)
                if term_matches:
                    source = "direct"
            selected.extend(term_matches)

        result = {"query": ",".join(terms), "industries": [], "concepts": [], "source": source}
        seen_industries = set()
        seen_concepts = set()
        for item in selected:
            if item["type"] == "industry" and item["name"] not in seen_industries:
                seen_industries.add(item["name"])
                result["industries"].append(item["name"])
            elif item["type"] == "concept" and item["name"] not in seen_concepts:
                seen_concepts.add(item["name"])
                result["concepts"].append(item["name"])
        return result

    def _resolve_market_theme_direct(self, query: str) -> list[dict]:
        """当板块列表不可用时，直接探测行业/概念成分股接口。"""
        query = (query or "").strip()
        if not query:
            return []

        selected = []
        try:
            industry_codes = self.market_cache.get_stocks_by_industry(query)
            if industry_codes:
                selected.append({"name": query, "type": "industry"})
        except Exception as exc:
            logger.debug(f"ScannerEngine: 直接探测行业失败 {query}: {exc}")

        try:
            concept_codes = self.market_cache.get_stocks_by_concept(query)
            if concept_codes:
                selected.append({"name": query, "type": "concept"})
        except Exception as exc:
            logger.debug(f"ScannerEngine: 直接探测概念失败 {query}: {exc}")

        if selected:
            logger.info(f"ScannerEngine: 直接探测主题词 {query} -> {selected}")
        return selected

    @staticmethod
    def _split_market_query(query: str) -> list[str]:
        """按英文逗号拆分多个主题词。"""
        raw = (query or "").strip()
        if not raw:
            return []
        return [part.strip() for part in raw.split(",") if part.strip()]

    def _find_board_candidates(self, query: str, board_entries: list[dict], limit: int = 12) -> list[dict]:
        """按本地规则选出最相关的行业/概念候选。"""
        query = query.strip()
        if not query:
            return []

        scored = []
        query_lower = query.lower()
        for item in board_entries:
            name = str(item.get("name", "")).strip()
            if not name:
                continue

            score = 0.0
            name_lower = name.lower()
            if name == query:
                score = 100.0
            elif name_lower == query_lower:
                score = 95.0
            elif query_lower in name_lower:
                score = 80.0 + min(len(query_lower), 10)
            else:
                similarity = SequenceMatcher(None, query_lower, name_lower).ratio()
                if similarity >= 0.35:
                    score = similarity * 100

            if score > 0:
                scored.append((score, item))

        scored.sort(key=lambda pair: (-pair[0], pair[1]["name"]))
        deduped = []
        seen = set()
        for _, item in scored:
            key = (item["type"], item["name"])
            if key in seen:
                continue
            seen.add(key)
            deduped.append(item)
            if len(deduped) >= limit:
                break
        return deduped

    def _resolve_market_theme_with_ai(
        self,
        query: str,
        board_entries: list[dict],
        local_matches: list[dict],
    ) -> list[dict]:
        """使用AI从候选行业/概念中纠偏匹配名称。"""
        if not self._match_client or not board_entries:
            return []

        candidate_pool = local_matches or board_entries[:120]
        if not candidate_pool:
            return []

        prompt_lines = [f"{item['type']}: {item['name']}" for item in candidate_pool[:120]]
        system_prompt = (
            "你是A股行业和概念板块名称纠偏助手。"
            "用户会给一个主题词，你需要从候选名单里选出最相关的行业或概念名称。"
            "只能从候选名单里选择，输出严格 JSON："
            '{"industries": ["行业名"], "concepts": ["概念名"]}'
        )
        user_prompt = (
            f"用户主题词: {query}\n"
            "候选名单:\n"
            + "\n".join(prompt_lines)
            + "\n请返回最相关的行业和概念，可为空数组。"
        )

        try:
            response = self._match_client.chat.completions.create(
                model=self._match_model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                response_format={"type": "json_object"},
                **thinking_disabled_body(self._match_model),
            )
            content = response.choices[0].message.content or "{}"
            parsed = json.loads(content)
            industries = set(parsed.get("industries", []) or [])
            concepts = set(parsed.get("concepts", []) or [])
            selected = []
            for item in candidate_pool:
                if item["type"] == "industry" and item["name"] in industries:
                    selected.append(item)
                if item["type"] == "concept" and item["name"] in concepts:
                    selected.append(item)
            return selected
        except Exception as exc:
            logger.debug(f"ScannerEngine: AI主题纠偏失败，回退本地匹配: {exc}")
            return []

    def _load_rules(self, rules_path: str) -> dict:
        """加载扫描规则YAML

        Args:
            rules_path: YAML文件路径

        Returns:
            规则字典
        """
        if not os.path.exists(rules_path):
            logger.warning(f"ScannerEngine: 规则文件不存在 {rules_path}，使用空规则")
            return {"rules": {}}

        try:
            with open(rules_path, "r", encoding="utf-8") as f:
                rules = yaml.safe_load(f)
            # ISS-078：加载期校验过滤器（validate_filters 此前从未被调用，字段/操作符
            # 拼写错误会静默跳过、规则悄悄变宽松）。只告警不阻断，坏条件按原降级路径跳过。
            # global_exclude 走 apply_global_exclude（操作符集含 starts_with/contains/
            # is_nan），必须用 validate_excludes；拿 VALID_OPS 套会把合法配置误报
            # 「未知操作符」（2026-09-04 bz scan 实测误报4条×2轮）。
            try:
                from src.scanner.scanner_filter import ScannerFilter as _SF
                for _err in _SF.validate_excludes((rules or {}).get("global_exclude") or []):
                    logger.warning(f"ScannerEngine: 规则'global_exclude'过滤器校验失败: {_err}")
                for _name, _rule in ((rules or {}).get("rules", {}) or {}).items():
                    for _err in _SF.validate_filters((_rule or {}).get("filters") or []):
                        logger.warning(f"ScannerEngine: 规则'{_name}'过滤器校验失败: {_err}")
            except Exception as _ve:
                logger.debug(f"ScannerEngine: 过滤器校验器自身异常（不阻断加载）: {_ve}")
            logger.info(f"ScannerEngine: 规则加载成功 ({len(rules.get('rules', {}))}个规则集)")
            return rules
        except Exception as e:
            logger.error(f"ScannerEngine: 规则加载失败: {e}")
            return {"rules": {}}

    def _apply_market_theme_filter(
        self,
        df: pd.DataFrame,
        industries: list[str],
        concepts: list[str],
    ) -> pd.DataFrame:
        """统一主题过滤：行业和概念按并集筛选。

        v0.8.7.5 审计修复 A13：板块成分股拉取失败(all_codes空)时原样放行全市场且无
        任何标记，下游把它当正常"主题匹配后N只"展示，用户不知道主题过滤已失效。
        fail-open 设计保留（回退全市场），但置 self.last_theme_filter_failed=True，
        由 quick_scan 归入 fallback_unfiltered 让 UI 诚实提示。
        """
        self.last_theme_filter_failed = False
        if not industries and not concepts:
            return df

        all_codes = set()
        resolved_industries = self._resolve_industry_names(industries) if industries else []
        resolved_concepts = self._resolve_concept_names(concepts) if concepts else []

        for industry_name in resolved_industries:
            all_codes.update(self.market_cache.get_stocks_by_industry(industry_name))
        for concept_name in resolved_concepts:
            all_codes.update(self.market_cache.get_stocks_by_concept(concept_name))

        if not all_codes:
            kws = [getattr(self, "_theme_query", None)] + list(industries or []) + list(concepts or [])
            alt = self._alt_theme_filter(df, [k for k in kws if k])
            if alt is not None:
                return alt
            logger.warning(
                f"ScannerEngine: 统一主题过滤无结果(板块接口可能超时/失效)，行业={industries}，概念={concepts}，"
                f"fail-open 放行全市场并置失败标记供 UI 诚实提示"
            )
            self.last_theme_filter_failed = True
            return df

        self.last_theme_filter_status = "theme_ok"
        if "代码" in df.columns:
            result = df[df["代码"].astype(str).isin(all_codes)]
            logger.info(
                "ScannerEngine: 统一主题过滤 "
                f"行业={resolved_industries}, 概念={resolved_concepts} -> {len(all_codes)}只成分股 -> 匹配{len(result)}只"
            )
            return result

        return df

    def _alt_theme_filter(self, df: pd.DataFrame, keywords: list[str]):
        """主题成分股接口失败时的替代源（新浪申万行业成分股，真实数据+磁盘缓存兜底）。

        成功返回过滤后的 df 并置 last_theme_filter_status='alt_source'；失败返回 None。
        """
        try:
            from src.data.board_members_alt import alt_theme_members
            codes, used = alt_theme_members(list(dict.fromkeys(keywords)))
        except Exception as e:  # noqa: BLE001
            logger.warning(f"ScannerEngine: 替代成分股源异常: {e}")
            return None
        if not codes or "代码" not in df.columns:
            return None
        result = df[df["代码"].astype(str).isin(codes)]
        if result.empty:
            return None
        self.last_theme_filter_status = "alt_source"
        self.last_theme_filter_failed = False
        self.last_alt_boards = used
        logger.warning(f"ScannerEngine: 主题接口失败，改用替代源 {used} -> {len(codes)}只 -> 匹配{len(result)}只")
        return result

    def _resolve_industry_names(self, industries: list[str]) -> list[str]:
        """将行业过滤词解析为准确行业名，支持模糊匹配。"""
        industry_list = self.get_industry_list()
        return self._resolve_board_names(industries, industry_list, "行业")

    def _resolve_concept_names(self, concepts: list[str]) -> list[str]:
        """将概念过滤词解析为准确概念名，支持模糊匹配。"""
        concept_list = self.get_concept_list()
        return self._resolve_board_names(concepts, concept_list, "概念")

    @staticmethod
    def _resolve_board_names(inputs: list[str], board_list: list[dict], board_type: str) -> list[str]:
        """将用户输入解析为板块精确名称。

        匹配顺序：
        1. 精确匹配
        2. 忽略大小写精确匹配
        3. 包含匹配（关键词命中多个板块时取并集）

        如果板块列表为空，或某个输入没有匹配项，则保留原始输入，避免因缓存/接口异常导致误伤。
        """
        if not inputs:
            return []
        if not board_list:
            return inputs

        names = [str(item.get("name", "")).strip() for item in board_list if item.get("name")]
        resolved = []

        for raw_input in inputs:
            query = str(raw_input).strip()
            if not query:
                continue

            exact = [name for name in names if name == query]
            if exact:
                resolved.extend(exact)
                continue

            query_lower = query.lower()
            exact_casefold = [name for name in names if name.lower() == query_lower]
            if exact_casefold:
                resolved.extend(exact_casefold)
                continue

            fuzzy = [name for name in names if query_lower in name.lower()]
            if fuzzy:
                logger.info(f"ScannerEngine: {board_type}过滤模糊匹配 {query} -> {fuzzy}")
                resolved.extend(fuzzy)
                continue

            resolved.append(query)

        deduped = []
        seen = set()
        for name in resolved:
            if name not in seen:
                seen.add(name)
                deduped.append(name)
        return deduped

    # 快照（新浪/腾讯）不带「量比」「60日涨跌幅」时，用日 K 线就地补算（仅对已过其它
    # 过滤条件的小集合），避免 volume_ratio/change_60d 条件被静默跳过。
    KLINE_DERIVED_COLS = ("量比", "60日涨跌幅")
    KLINE_ENRICH_MAX = 200
    KLINE_TOTAL_TIMEOUT_S = 20.0

    def _apply_filters_with_kline_enrich(self, df, filters, sort_by=None):
        filters = filters or []
        need = set()
        for f in filters:
            col = ScannerFilter.FIELD_MAP.get(f.get("field", ""))
            if col in self.KLINE_DERIVED_COLS and col not in df.columns:
                need.add(col)
        sort_col = ScannerFilter.FIELD_MAP.get(sort_by or "")
        if not need:
            return ScannerFilter.apply(df, filters)
        first = [f for f in filters if ScannerFilter.FIELD_MAP.get(f.get("field", "")) not in need]
        later = [f for f in filters if ScannerFilter.FIELD_MAP.get(f.get("field", "")) in need]
        df = ScannerFilter.apply(df, first)
        if df.empty:
            return df
        df = df.copy()
        if sort_col in self.KLINE_DERIVED_COLS:
            need.add(sort_col)
        for col in need:
            if col not in df.columns:
                df[col] = None
        metrics = {}
        if "代码" in df.columns and len(df) <= self.KLINE_ENRICH_MAX:
            metrics = self._kline_metrics(df["代码"].astype(str).tolist())
        elif len(df) > self.KLINE_ENRICH_MAX:
            logger.warning(f"ScannerEngine: 候选 {len(df)} 只超 K 线补算上限 "
                           f"{self.KLINE_ENRICH_MAX}，{sorted(need)} 条件按缺失处理")
        if "代码" in df.columns:
            codes = df["代码"].astype(str)
            for col in need:
                df[col] = codes.map(lambda code, column=col: metrics.get(code, {}).get(column))
        valid = df[list(need)].notna().all(axis=1) if need else pd.Series(True, index=df.index)
        got = int(valid.sum())
        logger.info(f"ScannerEngine: K线补算量比/60日涨跌幅 {got}/{len(df)} 只"
                    f"（量比=最近一根日K成交量/前5日均量；缺K线者不满足该条件）")
        # 缺失派生字段的行不得以 neq/not_in 等操作符蒙混过关：先按所需列齐全过滤。
        return ScannerFilter.apply(df[valid], later)

    @staticmethod
    def kline_metrics_from_rows(rows, as_of=None, start_date=None):
        """rows: [(date, close, volume), ...] 或 [(date, code, close, volume), ...]。

        返回 {量比, 60日涨跌幅}（不足则 None）。T05-E：日期必须是完整非补零
        YYYY-MM-DD；显式 as_of/start_date 非法直接返回两 None；as_of=None 采用
        当前日（不允许默认未来）；生产传实际 start_d/end_d，只统计 [start, as_of]
        窗口。按日期升序；同日同值去重、同日冲突整组 None；close 有限正、
        volume 有限非负，bool/NaN/Inf 拒绝。6/61 期门槛与公式不变。
        """
        import math
        import re
        from datetime import datetime

        out = {"量比": None, "60日涨跌幅": None}

        def parse_day(value):
            text = str(value).strip()
            if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
                return None
            try:
                return datetime.strptime(text, "%Y-%m-%d").date()
            except ValueError:
                return None

        end_day = datetime.now().date() if as_of is None else parse_day(as_of)
        if end_day is None:
            return out
        start_day = None
        if start_date is not None:
            start_day = parse_day(start_date)
            if start_day is None or start_day > end_day:
                return out
        by_date = {}
        conflict = False
        for row in rows or []:
            if not isinstance(row, (list, tuple)) or len(row) < 3:
                continue
            if len(row) >= 4:
                date_raw, close_raw, volume_raw = row[0], row[2], row[3]
            else:
                date_raw, close_raw, volume_raw = row[0], row[1], row[2]
            day = parse_day(date_raw)
            if day is None:
                continue
            if start_day is not None and day < start_day:
                continue
            if day > end_day:
                continue
            if isinstance(close_raw, bool) or isinstance(volume_raw, bool):
                continue
            try:
                close, volume = float(close_raw), float(volume_raw)
            except (TypeError, ValueError):
                continue
            if not math.isfinite(close) or not math.isfinite(volume):
                continue
            if close <= 0 or volume < 0:
                continue
            prior = by_date.get(day)
            if prior is not None:
                if prior != (close, volume):
                    conflict = True
                continue
            by_date[day] = (close, volume)
        if conflict:
            return out
        ordered = [by_date[day] for day in sorted(by_date)]
        closes = [value[0] for value in ordered]
        vols = [value[1] for value in ordered]
        if len(vols) >= 6:
            prior = vols[-6:-1]
            avg = sum(prior) / 5.0
            if avg > 0 and vols[-1] > 0:
                out["量比"] = round(vols[-1] / avg, 3)
        if len(closes) >= 61 and closes[-61] > 0:
            out["60日涨跌幅"] = round((closes[-1] / closes[-61] - 1) * 100, 2)
        return out

    def _kline_metrics(self, codes):
        import re
        from datetime import datetime, timedelta

        budget = float(getattr(self, "KLINE_TOTAL_TIMEOUT_S", 20.0))
        end_d = datetime.now().strftime("%Y-%m-%d")
        start_d = (datetime.now() - timedelta(days=130)).strftime("%Y-%m-%d")
        # 截止锚在调用线程、worker 启动之前；worker 晚启动/慢导入不能重新领预算。
        deadline = time.monotonic() + budget

        def check_deadline():
            if time.monotonic() >= deadline:
                raise _KlineBudgetExceeded()

        def row_matches(raw, code, prefix):
            if not re.fullmatch(r"\d{6}", code):
                return False
            text = str(raw or "").strip().lower()
            # 只接受完整词元：sh.600519 / sh600519 / 600519.sh（交易所与代码均精确）。
            # 不做六位子串搜索，裸六位也不拿请求上下文补交易所。
            for pattern in (rf"{prefix}\.{code}", rf"{prefix}{code}", rf"{code}\.{prefix}"):
                if re.fullmatch(pattern, text):
                    return True
            return False

        def collect():
            baostock_session.check()
            check_deadline()
            from src.data.akshare_client import _ensure_baostock_login
            import baostock as bs

            baostock_session.check()
            check_deadline()
            if not _ensure_baostock_login():
                return {}
            baostock_session.check()
            check_deadline()
            query = bs.query_history_k_data_plus
            out = {}
            for code in codes:
                baostock_session.check()
                check_deadline()
                code = str(code)
                prefix = "sh" if code.startswith(("6", "9")) else ("bj" if code.startswith(("4", "8")) else "sz")
                try:
                    rs = query(f"{prefix}.{code}", "date,code,close,volume",
                               start_date=start_d, end_date=end_d,
                               frequency="d", adjustflag="2")
                    baostock_session.check()
                    check_deadline()
                    error = rs.error_code
                    baostock_session.check()
                    check_deadline()
                    if error != "0":
                        continue
                    rows = []
                    while True:
                        check_deadline()
                        if not rs.next():
                            break
                        baostock_session.check()
                        check_deadline()
                        rows.append(rs.get_row_data())
                        baostock_session.check()
                        check_deadline()
                    baostock_session.check()
                    check_deadline()
                    valid_rows = []
                    for row in rows:
                        if not isinstance(row, (list, tuple)) or len(row) < 4:
                            valid_rows = []
                            break
                        if not row_matches(row[1], code, prefix):
                            valid_rows = []
                            break
                        valid_rows.append(row)
                    if not valid_rows:
                        continue
                    metrics = self.kline_metrics_from_rows(valid_rows, as_of=end_d, start_date=start_d)
                    if metrics and any(value is not None for value in metrics.values()):
                        out[code] = metrics
                except (_KlineBudgetExceeded, baostock_session.BaostockTimeout,
                        baostock_session.BaostockAbandoned):
                    raise
                except Exception as e:
                    logger.debug(f"kline metrics {code} 失败: {type(e).__name__}")
                    continue
            return out

        try:
            return baostock_session.run(collect, timeout=budget, label="bs-scan-kline")
        except (baostock_session.BaostockTimeout, baostock_session.BaostockBusy):
            logger.warning(f"ScannerEngine: K线补算超过总预算 {budget:.0f}s，本批返回空")
            return {}
        except _KlineBudgetExceeded:
            logger.warning(f"ScannerEngine: K线补算超过总预算 {budget:.0f}s，本批返回空")
            return {}
        except Exception as e:
            logger.debug(f"kline metrics 批处理失败: {type(e).__name__}")
            return {}

    def _enrich_trend_data(self, candidates: list) -> list:
        """Enrich candidates with 60-day price change via Baostock (v0.8.4).

        Only runs when candidates <= 50. Fails silently on error.
        """
        if len(candidates) > 50 or len(candidates) == 0:
            return candidates

        try:
            from src.data.akshare_client import _ensure_baostock_login
            import baostock as bs
            from datetime import datetime, timedelta
            import pandas as pd

            end_d = datetime.now().strftime("%Y-%m-%d")
            start_d = (datetime.now() - timedelta(days=100)).strftime("%Y-%m-%d")
            updated = 0

            for cand in candidates:
                try:
                    code = cand.stock_code
                    prefix = "sh" if code.startswith(("6", "9")) else "sz"
                    bs_code = f"{prefix}.{code}"

                    def _read_rows(bs_code=bs_code):
                        if not _ensure_baostock_login():
                            return None
                        baostock_session.check()
                        rs = bs.query_history_k_data_plus(
                            bs_code, "date,close",
                            start_date=start_d, end_date=end_d,
                            frequency="d", adjustflag="2"
                        )
                        baostock_session.check()
                        if rs.error_code != "0":
                            return None
                        rws = []
                        while True:
                            baostock_session.check()
                            if not ((rs.error_code == "0") and rs.next()):
                                break
                            baostock_session.check()
                            rws.append(rs.get_row_data())
                            baostock_session.check()
                        baostock_session.check()
                        return rws

                    try:
                        rows = baostock_session.run(
                            _read_rows, timeout=15, label=f"bs-enrich-{code}")
                    except (baostock_session.BaostockTimeout, baostock_session.BaostockBusy) as e:
                        logger.debug(f"60d enrich {code} 读取失败: {type(e).__name__}")
                        continue
                    if rows is None or len(rows) < 20:
                        continue

                    df = pd.DataFrame(rows, columns=["date", "close"])
                    df["close"] = pd.to_numeric(df["close"], errors="coerce")
                    df = df.dropna(subset=["close"])

                    # v0.8.7.5 审计修复 A28：不足 60 个交易日（次新股）跳过——
                    # 原 ago_idx=max(0, len-60) 会把"上市至今涨幅"当 60 日涨幅，
                    # 次新股显示 +100%+ 伪涨幅污染 bz scan 排名
                    if len(df) < 60:
                        continue

                    latest = df["close"].iloc[-1]
                    ago = df["close"].iloc[-60]

                    if ago > 0:
                        cand.change_60d = round((latest - ago) / ago * 100, 2)
                        updated += 1
                except Exception:
                    continue

            logger.info(f"60d change enriched: {updated}/{len(candidates)}")
        except Exception as e:
            logger.debug(f"60d enrichment failed: {e}")

        return candidates

    def _df_to_candidates(
        self, df: pd.DataFrame, rule_name: str
    ) -> list[ScanCandidate]:
        """将DataFrame行转换为ScanCandidate列表

        Args:
            df: 过滤后的行情DataFrame
            rule_name: 匹配的规则名

        Returns:
            ScanCandidate列表
        """
        candidates = []
        for _, row in df.iterrows():
            candidate = ScanCandidate(
                stock_code=str(row.get("代码", "")),
                stock_name=str(row.get("名称", "")),
                price=self._safe_float(row.get("最新价")),
                change_pct=self._safe_float(row.get("涨跌幅")),
                turnover_rate=self._safe_float(row.get("换手率")),
                volume_ratio=self._safe_float(row.get("量比")),
                amplitude=self._safe_float(row.get("振幅")),
                amount=self._safe_float(row.get("成交额")),
                pe_ratio=self._safe_float(row.get("市盈率-动态")),
                pb_ratio=self._safe_float(row.get("市净率")),
                total_mv=self._safe_float(row.get("总市值")),
                matched_rules=[rule_name],
            )
            candidates.append(candidate)

        return candidates

    @staticmethod
    def _safe_float(value) -> Optional[float]:
        """安全转换为float，失败返回None"""
        if value is None or (isinstance(value, float) and pd.isna(value)):
            return None
        try:
            return float(value)
        except (ValueError, TypeError):
            return None
