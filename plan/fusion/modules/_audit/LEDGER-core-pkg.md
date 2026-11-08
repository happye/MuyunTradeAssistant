# LEDGER · core 子包全量审计

- 仓库路径：`G:\Tools\暮云思辨投资助手`
- HEAD：`dbbca69`（`dbbca69ae86ef8eea9691e1ca0c5d358eaa979d7`）
- 审计时间：2026-11-08（Asia/Hong_Kong）
- 范围：`src\core\benzong\**`、`trade_plan\**`、`entry_exit\**`、`exit_signals\**`、`fear_index\**`、`expectation\**`
- 文件数：**46**（包内每个 `.py`，含 `__init__.py`）
- 读法：本机 `utf-8-sig` 全文读取 + AST 抽符号；**禁止** `/workspace/MuyunTradeAssistant`
- 行数口径：`splitlines()` 物理行（含空行）；PowerShell `Measure-Object -Line` 会少算空行，例如 batch_scorer 物理 552 / 非空约 434

## 齐全性

| 检查项 | 结果 |
|---|---|
| 清单文件数 | 46 |
| LEDGER 有笔记条数 | 46 |
| 缺笔记 | 0 |
| HEAD 与开工约定一致 | 是（dbbca69） |

## 按包统计

| 包 | 文件数 |
|---|---:|
| `benzong` | 17 |
| `trade_plan` | 6 |
| `entry_exit` | 5 |
| `exit_signals` | 5 |
| `fear_index` | 9 |
| `expectation` | 4 |
| **合计** | **46** |

## 逐文件已读清单

| # | 路径 | 行数 | SHA256前12 | BOM | 公开符号摘要 | 读后一句话 |
|---:|---|---:|---|---|---|---|
| 1 | `src\core\benzong\__init__.py` | 27 | `ec2b301e1edb` |  |  | 包入口。只再导出 scorer 的 BenzhongScore/score_one/liquidity_coefficient，以及 auto_score/AutoScoredResult。不碰公式、不碰数据。 |
| 2 | `src\core\benzong\auto_scorer.py` | 462 | `93e9f13575e6` |  | class AutoScoredResult, normalize_ai_exec_params(), resolve_ai_exec_params(), auto_score() | 单票调度：拉 data_summary → 六维查缓存/打分 → 装 BenzhongScore → 附 meta/自主可控/旗手。建 AI client、透传 model。依赖 cache/data_provider/scorer/dimensions/ai_model。 |
| 3 | `src\core\benzong\batch_scorer.py` | 552 | `3e95ad020351` |  | EXEC_SNAPSHOT_SCHEMA, class _FrozenConfigUnavailable, FROZEN_CONFIG_UNAVAILABLE, freeze_batch_config(), derive_exec_snapshot(), validate_exec_snapshot(), BUDGET_SCHEMA, BUDGET_POLICY, BUDGET_STOP_REASON, validate_budget_descriptor(), budget_descriptor(), dedupe_batch_codes()… | 批量选股初筛。client 建一次、强制串行（Baostock 登录态不安全）、预算/截止、exec_snapshot 冻结、result_cb/progress_cb。调 auto_score + get_market_turnover。 |
| 4 | `src\core\benzong\cache.py` | 301 | `fd5322afc7b4` |  | CACHE_VERSION, get_cache_dir(), get(), set(), clear(), list_cache() | 文件缓存 ~/.muyun/benzong_cache/{code}_{date}_{dim}.json。get/set/clear/list。带 CACHE_VERSION；脏缓存丢弃。无 src 依赖，纯 stdlib。 |
| 5 | `src\core\benzong\data_provider.py` | 595 | `ceb77f40bbc5` |  | DATA_CALL_TIMEOUT, INDUSTRY_METRICS_TIMEOUT_S, INDUSTRY_SECTION_TIMEOUT_S, get_business_introduction(), get_recent_announcements(), get_industry_info(), get_recent_kline(), get_market_turnover(), get_industry_metrics(), get_data_summary() | 笨总数据适配层。包 AKShare/Baostock 成业务介绍/公告/行业/K线/成交额/行业指标。失败返回空，不编造。依赖 src.data.timeout_call。上层不缓存。 |
| 6 | `src\core\benzong\dimensions\__init__.py` | 211 | `52961c72a817` |  |  | 维度公共约定：score 返回字段、缺失/AI失败中性50、_call_ai_for_score JSON 容错、_lazy_load_dimensions。 |
| 7 | `src\core\benzong\dimensions\business_purity.py` | 69 | `ce7fba79b297` |  | SYSTEM_PROMPT, score() | 维2 主业纯度：AI 读主营介绍。 |
| 8 | `src\core\benzong\dimensions\industry_leader.py` | 78 | `d8c3aa4f981c` |  | SYSTEM_PROMPT, score() | 维4 细分龙头：AI 判断。 |
| 9 | `src\core\benzong\dimensions\industry_prosperity.py` | 145 | `3cab1dc9705f` |  | SYSTEM_PROMPT, score() | 维1 行业景气：AI+新闻+可选RAG。权重最高。 |
| 10 | `src\core\benzong\dimensions\market_recognition.py` | 72 | `e1f20b263bc1` |  | SYSTEM_PROMPT, score() | 维5 市场辨识度：AI 判断。 |
| 11 | `src\core\benzong\dimensions\risk_deduction.py` | 119 | `445142566eaf` |  | SYSTEM_PROMPT, score() | 维6 风险扣分：读公告；AI invalidate 只作候选、不硬否决（ISS-117）。无新闻则中性50。 |
| 12 | `src\core\benzong\dimensions\valuation_position.py` | 130 | `50f8d19b4a81` |  | score() | 维3 历史估值位置：纯算法（现价相对3年最低涨幅），不调 AI。 |
| 13 | `src\core\benzong\registry.py` | 32 | `724d4a96d31b` |  | DIM_ORDER, DIM_CN, CACHE_KEY_FIELDS | ADR-07 元数据：DIM_ORDER/DIM_CN/CACHE_KEY_FIELDS。只声明展示顺序和中文名，不搬权重公式。测试锁它和 scorer 权重键一致。 |
| 14 | `src\core\benzong\rule_scorer.py` | 266 | `670d33081607` |  | RISK_KEYWORDS, rule_score() | 回测用规则近似五维 AI（粗糙代理）+ 复用 valuation_position 纯算法。返回结构和 auto_score 兼容。不是生产精度。 |
| 15 | `src\core\benzong\scorer.py` | 246 | `9fa3c638205f` |  | WEIGHT_INDUSTRY_PROSPERITY, WEIGHT_BUSINESS_PURITY, WEIGHT_VALUATION_POSITION, WEIGHT_INDUSTRY_LEADER, WEIGHT_MARKET_RECOGNITION, WEIGHT_RISK_DEDUCTION, LIQUIDITY_LOW_THRESHOLD, LIQUIDITY_HIGH_THRESHOLD, LIQUIDITY_LOW_COEFF, LIQUIDITY_HIGH_COEFF, LIQUIDITY_NORMAL_COEFF, POSITIVE_WEIGHT_SUM… | 公式唯一地主：六维权重、流动性系数、BenzhongScore、normalized_score、grade、大前提警告。改公式必须 bump CACHE_VERSION。无外部 src 依赖。 |
| 16 | `src\core\benzong\self_reliance.py` | 53 | `0b0cd99a8310` |  | detect_self_reliance(), detect_self_reliance_from_summary() | 自主可控关键词命中提示。只打研究标签，不改 mode/期限/止损。 |
| 17 | `src\core\benzong\theme_locator.py` | 331 | `4c3a791cca31` |  | SYSTEM_PROMPT, locate_theme_stocks() | 主题/旗手/渗透率阶段 AI 标注辅助。给板块层信号和 TradePlan 旗手字段用。依赖 ai_model。 |
| 18 | `src\core\entry_exit\__init__.py` | 41 | `ec839ed76d46` |  |  | 买卖点包入口。导出 Calculator 与规则/价位函数。 |
| 19 | `src\core\entry_exit\calculator.py` | 213 | `1b84b83faec8` |  | class EntryExitResult, class EntryExitCalculator | 协调买卖点：先卖后买优先级在实现里；输出 EntryExitResult。依赖 entry_rules/exit_rules + StockData。 |
| 20 | `src\core\entry_exit\entry_rules.py` | 147 | `35b492c443c6` |  | class EntrySignal, check_breakout(), check_pullback(), check_northbound() | 买点：突破、回调、北向确认。输出 EntrySignal。 |
| 21 | `src\core\entry_exit\exit_rules.py` | 244 | `ec6cf30f3f86` |  | class ExitSignal, check_chandelier(), check_trend_break(), check_take_profit() | 卖点：Chandelier、趋势破坏、止盈。输出 ExitSignal。 |
| 22 | `src\core\entry_exit\price_level.py` | 94 | `9ac01d3d42c6` |  | calc_atr_stop_price(), calc_breakout_price(), calc_pullback_price(), calc_trailing_stop_price(), calc_stop_loss_atr() | 纯价位公式：ATR止损、突破价、回调价、移动止损。 |
| 23 | `src\core\exit_signals\__init__.py` | 310 | `c2ebb520d5db` |  | authorize_hard_findings(), check_top_signals() | 高位止盈总装：汇合 macro/stock/sector；authorize_hard_findings 区分硬绑定与研究提示；check_top_signals 入口。 |
| 24 | `src\core\exit_signals\fundamental.py` | 122 | `a39f6f9d3338` |  | LOSS_FORECAST_TYPES, check_fundamental_alert(), check_fundamental_findings(), clear_cache() | 基本面硬退出：ST/预亏预减。独立 fundamental_alert 通道。带缓存与诚实回测前瞻声明。 |
| 25 | `src\core\exit_signals\macro.py` | 151 | `4c293e0112f8` |  | MARKET_TURNOVER_TOP_TRILLION, LIQUIDITY_EXHAUSTED, LIQUIDITY_TIGHT, LIQUIDITY_ABUNDANT, check_macro_top_signal(), assess_liquidity_state(), BREADTH_WASHOUT_RATIO, BREADTH_BROAD_RALLY_RATIO, assess_market_breadth() | 宏观：成交额破10万亿硬顶；流动性温度/市场宽度为 advisory。诚实声明储蓄搬家/金牌无数据源。 |
| 26 | `src\core\exit_signals\sector.py` | 227 | `8e0abd765c22` |  | FLAGBEARER_LAG_RATIO, FLAGBEARER_LOOKBACK_DAYS, FLAGBEARER_MIN_STOCK_GAIN, check_sector_top_signal(), penetration_research_reminder() | 板块层：旗手滞涨硬规则；渗透率30+ 已降级研究提醒；新赛道虹吸 TODO。 |
| 27 | `src\core\exit_signals\stock.py` | 444 | `030e86433166` |  | SHRINK_VOLUME_RATIO, SHRINK_GAIN_PCT, TRIPLE_UP_MULTIPLE, HOLDER_COUNT_SURGE_PCT, MARGIN_SURGE_PCT, check_stock_top_signal() | 个股层：缩量加速、减持线索、三倍定律、股东户数/融资（部分 research）。换手率>40% 已移除死代码。 |
| 28 | `src\core\expectation\__init__.py` | 9 | `f8f3143239b6` |  |  | 预期管理入口。纯展示不进决策链。 |
| 29 | `src\core\expectation\calendar.py` | 207 | `974b218ea3a0` |  | class EventCalendar | 静态 yaml + 财报披露日历。point-in-time 诚实说明。 |
| 30 | `src\core\expectation\display.py` | 110 | `109ae32e57c4` |  | show_expect() | Rich 展示 show_expect。 |
| 31 | `src\core\expectation\overdraw.py` | 115 | `f8beb31358ff` |  | class ExpectationOverdrawCalculator | 透支度环境温度计（利率/估值/动能代理）。非真正预期差。 |
| 32 | `src\core\fear_index\__init__.py` | 223 | `2e55ecaf3b67` |  | FEAR_CACHE_VERSION, get_fear_report(), get_fear_history_summary(), run_backfill() | 恐慌指数公共入口：get_fear_report/历史摘要/回填。纯客观、零 AI。拼 aggregator+metrics+history。 |
| 33 | `src\core\fear_index\aggregator.py` | 81 | `a54889a800ad` |  | DEFAULT_WEIGHTS, aggregate(), TIERS, tier_of(), tier_color() | 加权聚合；缺成分剔权重，不补50。档位映射。 |
| 34 | `src\core\fear_index\charts.py` | 109 | `c62e1af56f33` |  | render_market_chart() | matplotlib 走势图，失败不影响文字。 |
| 35 | `src\core\fear_index\display.py` | 159 | `cf9089df83e6` |  | show_overview(), show_history(), print_backfill_progress() | Rich 展示。 |
| 36 | `src\core\fear_index\history.py` | 825 | `fdee1ab3cf64` |  | FEAR_VERSION, BASE_DIR, INDEX_CODE, TURNOVER_CODES, INDEX_LOOKBACK_DAYS, ZT_BACKFILL_DEFAULT_DAYS, trading_days(), recent_trade_date(), ensure_light_history(), fetch_zt_counts(), load_zt_series(), backfill_zt_pools()… | 最大文件。本地序列库、交易日历、指数/成交额/融资/ERP、涨停池回填、快照、合成历史。依赖 net_guard。 |
| 37 | `src\core\fear_index\metrics\__init__.py` | 41 | `fc635a78430c` |  | class MetricValue | MetricValue 数据结构。 |
| 38 | `src\core\fear_index\metrics\market_metrics.py` | 273 | `fa55e092c124` |  | compute_market_components() | 七成分计算（六进聚合+涨跌停展示）。读 history 序列。 |
| 39 | `src\core\fear_index\normalizer.py` | 91 | `2a5c1096dcb1` |  | MIN_PCT_SAMPLES, PCT_WINDOW, pct_rank(), percentile_panic(), threshold_panic(), clamp_score() | 分位/阈值 → 0-100 恐慌分。样本不足返回 None。 |
| 40 | `src\core\fear_index\scope.py` | 33 | `4ed22210948a` |  | class Scope, parse_scope() | 目前只上线 market；个股/板块解析框架返回未上线。 |
| 41 | `src\core\trade_plan\__init__.py` | 36 | `72089e803bcf` | 是 |  | 子系统入口（文件带 UTF-8 BOM）。导出 Generator/Adjuster/draft_prep/plan_update_prep。注明 PlanGuard 在 plan_guard.py，不在本包。 |
| 42 | `src\core\trade_plan\adjuster.py` | 261 | `6f9ebb62d86f` |  | TRAILING_TRIGGER_MIN_GAIN_PCT, TRAILING_ATR_MULTIPLIER, MAX_HOLD_WARNING_DAYS, class TradePlanAdjuster | 持仓期建议：trailing 上移、止盈触及、超期警告、失效触发。suggest 不落盘；apply 需用户确认语义。 |
| 43 | `src\core\trade_plan\conditions.py` | 89 | `288f25299995` |  | positive(), combine(), evaluate_conditions() | 失效条件三值逻辑（TRUE/FALSE/UNKNOWN）。只认 plan-condition-v1 完整谓词，半截中文不判死。依赖 decision_contract/source_time。 |
| 44 | `src\core\trade_plan\draft_prep.py` | 182 | `c5235310dbce` |  | TP_DATA_UNAVAILABLE, TP_GENERATE_FAILED, TP_READY, class TradePlanDraftOutcome, industry_sources_from_score(), prepare_trade_plan_draft() | T04-C 编排：拉行情→笨总评分→generate。无打印/无input/不写盘。可注入桩。默认依赖 akshare_client/auto_scorer/rag。 |
| 45 | `src\core\trade_plan\generator.py` | 444 | `3a6d3ac0ef6b` |  | ATR_MULTIPLIER, DEFAULT_TAKE_PROFIT_PCTS, MAX_HOLD_DAYS_BY_STAGE, OUTLOOK_HOLD_MULTIPLIER, QIZONG_MIN_HOLD_DAYS, JIANZONG_MAX_HOLD_DAYS, JIANZONG_ATR_MULTIPLIER, generate_plan_draft(), class TradePlanGenerator | 建仓草稿：规则版止损/持有/止盈必有；AI thesis 可选。mode 由笨总 grade+景气+市场状态决定气宗/剑宗。输出 TradePlan。 |
| 46 | `src\core\trade_plan\plan_update_prep.py` | 264 | `2392e7102d68` | 是 | PU_NO_POSITION, PU_DATA_UNAVAILABLE, PU_GENERATE_FAILED, PU_READY_NEW, PU_READY_UPDATE, class PlanGenUpdateOutcome, accept_plan_update(), prepare_generate_or_update_plan() | T04-D 编排（UTF-8 BOM）：有仓才更新；更新可跳过笨总沿用旧 mode；accept_plan_update 合并预览。调用方负责 Y/n 与 attach。 |

## 跨包依赖（只列顶层 `from src...`）

见同目录 `_DEPS-core-pkg.tsv`（本机生成）。摘要：

- **benzong 内部闭环**：dimensions ↔ auto_scorer ↔ cache/data_provider/scorer；对外摸 `src.core.ai_model`、`src.data.timeout_call`。
- **trade_plan**：模型用 `src.data.models`；条件用 `decision_contract`/`source_time`；draft_prep **运行时**懒加载 `akshare_client`、`benzong.auto_scorer`、`rag.service`（AST 顶层 import 看不见，但全文有）。
- **entry_exit**：只依赖 `src.data.models` + 包内互调。
- **exit_signals**：`SignalFinding` + 包内四层；sector/fundamental 运行时摸 baostock/行情（全文）。
- **fear_index**：history 依赖 `src.data.net_guard`；其余包内。
- **expectation**：`src.data.models` + 包内；display 用 rich。

## 边界红线（写给分工 Agent）

1. **评分公式只许改 `benzong/scorer.py`**，改完必须 bump `cache.CACHE_VERSION`。
2. **registry 不许偷偷搬权重**；只做中文名/顺序。
3. **AI 维度失败必须 conf=0 + 中性分**，不许装成功。
4. **risk_deduction 的 AI invalidate 不是硬否决**（ISS-117）。
5. **exit_signals 硬绑定 vs 研究提示** 分流在 `authorize_hard_findings`；乱改会直接动清仓权。
6. **trade_plan 包不写盘、不 Y/n**；CLI/chat 才交互。PlanGuard 不在本包。
7. **expectation / fear 展示层不要塞进决策链**（expectation 文档已写明；fear 是环境温度）。
8. **batch_scorer 必须串行**（Baostock 登录态）。

## 已知本机细节

- `trade_plan\__init__.py`、`plan_update_prep.py` 带 UTF-8 BOM；用普通 utf-8 AST 会炸，读要用 `utf-8-sig`。
- 本审计不改业务代码、不 commit。
