# DRAFT-02：核心决策与持仓（core 顶层）

> 这是**草稿**，不是正式 `02-核心决策与持仓.md`。  
> 范围只覆盖 `src/core/*.py` 顶层 38 个文件。子包（benzong / entry_exit / exit_signals / expectation / fear_index / trade_plan）另开账本。  
> 审计 HEAD：`dbbca69`。时间：2026-11-08 20:43 Asia/Hong_Kong。  
> 说话规矩：说人话，写清楚「干什么 / 别碰谁 / 粘在哪」。

---

## 1. 这一片到底是什么

`src/core` 顶层不是「一个模块」，而是**投资决策内核的一锅炖**：

1. **七层实盘流水线**：技能信号 → 决策聚合 → 事件 → AI 调节 → 策略约束 → 计划守卫 → 执行资格  
2. **统一决策契约**：末端结果收成 `DecisionPacket`，给 CLI / chat / 影子对照共用  
3. **研究链**：主张提取 → 核验 → 因子 → 命题评估 → 周期草稿 / 决策表  
4. **现金与证据旁路**：材料入库、算术核验、来源资格、行业分类、只读观测（故意不进买卖）  
5. **回测与实验**：回测引擎、报告、验证、偏差审计、实验矩阵  
6. **影子对照**：新周期策略只旁路记差异，不改主结论、不回写持仓

入口壳（`start.py` / `cli` / `chat`）不在本片。数据抓取（`src/data`）也不在本片，但本片到处**调用**它们。

---

## 2. 按职责切块（方便以后分给不同 Agent）

下面每块给三句话：**管什么、主要文件、默认别碰的邻居**。

### A. 装配与七层主链（最热、最容易互相踩）

| 文件 | 人话职责 |
|---|---|
| `runtime.py` | live Orchestrator 的**唯一装配口**（ADR-02）。别再手写 6 处装配。 |
| `orchestrator.py` | 七层总调度。`analyze()` 走完整链路；`analyze_packet()` 再收成 DecisionPacket。 |
| `skill_engine.py` | 读 YAML 技能、打出 SkillSignal；管 base/regulator 花名册。 |
| `decision_engine.py` | 信号聚合器（不是最终拍板）。市场状态机 + 加权 + 动作信号覆盖。 |
| `event_layer.py` | 宏观/持仓事件扫描；关键词优先，AI 二次确认；可挂 RAG。 |
| `ai_modifier.py` | 看新闻/情绪，**调节**分数与仓位上限；不直接下买卖令。 |
| `strategy_layer.py` | 惯性、确认、冷却、反转成本——让决策别一天一个样。 |
| `plan_guard.py` | 交易计划守卫：弱卖信号可以压成 HOLD，气宗还能压趋势退出。 |
| `execution_layer.py` | 执行资格（能不能下、滑点/涨跌停等）；不是成交事实。 |
| `analysis_service.py` | 末端 → 唯一 `DecisionPacket` 适配器；零 AI、不改裁决参数。 |

**边界**：改这一坨等于改「实盘大脑」。回测也走 Orchestrator，所以别以为「只动 live」。  
**粘连**：`orchestrator` 懒加载几乎半个 core（AI、事件、entry_exit、exit_signals、PlanGuard）。这是**中心粘连点**。

### B. 契约与周期策略（融合新架构）

| 文件 | 人话职责 |
|---|---|
| `decision_contract.py` | DecisionPacket 及枚举：动作、研究状态、逻辑状态、阻塞项……非法组合构造期就炸。 |
| `decision_policy.py` | 中期/长期决策表 + HorizonPlan；首个命中条件优先；复核日≠强制卖。 |
| `portfolio_policy.py` | 组合预算统一求解：禁止每只股票各自按满额加仓。 |
| `candidate_pool.py` | 技术/产业/质量三路并集候选池，谱系可追溯，配额按来源排名截。 |
| `ranking_layer.py` | 深分析后的四维打分排序（偏扫描展示，不是持仓终裁）。 |

**边界**：契约层应尽量「只出类型、不碰 IO」。`decision_policy` 是纯函数策略，开关在调用方。  
**粘连**：`shadow_diff`、`research_service`、`research_application`、`analysis_service` 都围着契约转。

### C. 研究链与主张核验

| 文件 | 人话职责 |
|---|---|
| `claim_extraction.py` | 主张提取协议、确定性提取、去重、分层核验。大文件。 |
| `claim_llm_extractor.py` | 真 LLM 提取器（opt-in 花钱）；引用必须挂到输入文档。 |
| `research.py` | 投资逻辑 / 命题评估 / 失效条件三值真值。 |
| `research_service.py` | 纯研究编排（依赖注入，不 print、不读 HOME）。产出 ResearchBundle，不是 DecisionPacket。 |
| `research_application.py` | 应用层：归档 IO、补采、草稿、现金旁路入口；CLI/`l` 深分析共用。 |
| `factor_registry.py` | 因子登记表：只登记不计算。 |
| `factor_compute.py` | 因子纯计算：缺数就 UNKNOWN，不许补 0。 |

**边界**：研究结论**不是**买卖指令。ResearchBundle 禁止伪装成第二套 DecisionPacket。  
**粘连**：`research_application` 是第二中心——一手接 data 财务/归档，一手接 cash_* 与 decision_policy。

### D. 现金材料旁路（故意隔离交易）

| 文件 | 人话职责 |
|---|---|
| `cash_material_intake.py` | 本地现金材料入库；不发研究资格。 |
| `cash_numeric_verification.py` | 有界算术核验（如合并报表加减）。 |
| `cash_source_qualification.py` | 当前官方 PDF 来源资格。 |
| `cash_industry_qualification.py` | 当前上交所口径行业分类（不是历史验证器）。 |
| `cash_observations.py` | 离线只读 YTD 观测；**永远不当交易输入**。 |

**边界**：这五件互相引用多，但产品纪律写死了——观测/核验 ≠ 评估 ≠ 下单。  
**粘连**：彼此懒加载交叉；`research_application` 当门面往外开。

### E. 回测 / 验证 / 实验

| 文件 | 人话职责 |
|---|---|
| `backtest_engine.py` | 回测主引擎：模拟账户、T+1、费用、策略/执行层、Monte Carlo。 |
| `backtest_reporter.py` | 把 BacktestResult 导出成 AI/人可读分析载荷；不改统计口径。 |
| `backtest_validator.py` | 样本内外、walk-forward、时序一致性检查。 |
| `bias_auditor.py` | 前视偏差 / 数据质量 / 参数来源审计。 |
| `experiment.py` | 实验矩阵与组合回放基建；真跑 E0–E7 要 opt-in。 |

**边界**：回测自建 Orchestrator（`is_backtest=True`），**不走** `runtime.build_live_orchestrator`。  
**粘连**：`backtest_engine` 懒加载 benzong 规则分与 trade_plan——顶层和子包在这里碰头。

### F. 影子、复盘小工具、模型小规格

| 文件 | 人话职责 |
|---|---|
| `shadow_diff.py` | 影子对照捕获与报告；不改主结论、不回写持仓。 |
| `source_time.py` | 来源时点解析/是否未来——估值门与影子门共用。 |
| `review.py` | 复盘用的迷你走势、同窗对齐等纯计算（无 IO）。 |
| `ai_model.py` | DeepSeek/Kimi 思考开关、token 粗估、上下文窗口——单一事实源。 |
| `tech_context.py` | 从行情抽技术面摘要，喂给 AI Modifier。 |
| `bias_auditor` 已在 E；`__init__.py` 仅包说明。 |

---

## 3. 主链路（live）怎么串

人话版：

1. 入口拿 config，调 `runtime.build_live_orchestrator`（可注入 rag_service）  
2. `Orchestrator.analyze(StockData, …)`  
3. SkillEngine 跑 YAML → 一堆信号  
4. DecisionEngine 聚合成 DecisionResult（分数/方向，还不是最终仓位动作定论）  
5. EventLayer 扫事件；必要时转成调节结果  
6. AIModifier 看新闻/RAG，改分数与仓位上限（方向感知：看空不该削弱卖出强度）  
7. StrategyLayer 加惯性/确认/冷却等 → StrategyDecision  
8. 硬退出/基本面 finding、PlanGuard 可能再改一刀  
9. ExecutionLayer 评执行资格 → ExecutionEvaluation  
10. 需要统一契约时：`analyze_packet` / `build_decision_packet` → DecisionPacket  
11. 影子模式打开时：`shadow_diff.capture_shadow` 旁路记一笔

回测版：BacktestEngine 自己喂历史日，内部仍调 Orchestrator，但执行按开盘价/T+1 等回测纪律。

---

## 4. 粘连点清单（分工时必须写进合同）

按「谁动了会牵谁」排序：

1. **Orchestrator 中心粘连**  
   动 `analyze` 顺序或参数，等于同时动事件/AI/策略/计划守卫/退出信号。任何 Agent 改七层，必须先声明是否碰 Orchestrator。

2. **DecisionPacket 契约粘连**  
   `decision_contract` 字段一变，`analysis_service` / `decision_policy` / `shadow_diff` / CLI 展示全要跟。只加字段还好；改枚举语义是事故。

3. **source_time 双消费者**  
   `execution_layer`、`shadow_diff`、`decision_engine`、`plan_guard` 都认这个时点口径。别再私造一份 parse。

4. **research_application 门面粘连**  
   现金五件套 + 因子 + 归档 + 草稿都从这里进出。拆 Agent 时：要么整包交给「研究应用」Agent，要么先把 cash_* 用接口冻住再拆。

5. **回测摸子包**  
   `backtest_engine` → `benzong` / `trade_plan`。本片 Agent 若改回测，必须协调子包 Agent，否则「顶层改完子包炸」。

6. **event_layer 摸扫描与行情**  
   直接依赖 `MarketCache`、`NewsClient`、baostock 会话。数据和扫描 Agent 改接口，事件层先挂。

7. **ai_model 字面量纪律**  
   模型名、思考开关、是否传 temperature，只许改 `ai_model.py`。`ai_modifier` / chat 必须引用这里，禁止再散落 `startswith("deepseek-v4")` 这种坑。

8. **cash_* 内环交叉**  
   五个文件互相懒加载。别让两个 Agent 并行改其中两个，除非先锁「公共 helper」（`_json`/`_sid`/`read_materials`）。

---

## 5. 建议的 Agent 分工切面（只谈 core 顶层）

原则：**一块一个老板；跨块只许走已有公共类型/函数，不许抄私有 `_` helper。**

| 建议车道 | 覆盖文件 | 可以独立做的事 | 必须会签的邻居 |
|---|---|---|---|
| Core-Pipeline | runtime, orchestrator, skill_engine, decision_engine, strategy_layer, execution_layer, plan_guard, ai_modifier, event_layer, tech_context, analysis_service | 七层行为、装配参数、退出与守卫接线 | decision_contract；exit_signals/entry_exit 子包；data.models |
| Core-Contract-Policy | decision_contract, decision_policy, portfolio_policy, candidate_pool, ranking_layer | 契约字段、周期表、预算、候选池 | shadow_diff；analysis_service；CLI 展示 |
| Core-Research | claim_*, research.py, research_service, research_application, factor_* | 提取核验、研究编排、因子 | data.research_* / financial_data；cash_*；decision_policy |
| Core-Cash | cash_* 五个 | 材料/算术/来源/行业/观测 | research_application 门面；彼此内部 helper |
| Core-Backtest | backtest_*, bias_auditor, experiment | 回测、报告、验证、实验基建 | orchestrator；benzong/trade_plan 子包；data_feeder |
| Core-Shadow-Util | shadow_diff, source_time, review, ai_model | 影子报告、时点、复盘曲线、模型规格 | decision_policy；account/horizon 数据层 |

冲突规则（写给人看的）：

- 同时改 Orchestrator 与 StrategyLayer：同一车道，禁止两 Agent 并行。  
- 改 DecisionPacket：Contract 车道开 MR，Pipeline/Shadow/Research 只许跟随适配，不许各改各的映射。  
- 改 source_time：Shadow-Util 开改，Pipeline/Backtest 跑相关测试。  
- cash_* 与 research_application 同周改：先合并 Research 车道，再动 Cash；或反过来，但不要并行。

---

## 6. 和 `_INVENTORY.md` 的对照结论

- 清单里 core 顶层 38 个文件，本机 glob 也是 38，**无漏扫、无多扫**。  
- 清单行数偏「Measure-Object」；本审计以物理行为准（合计 20137 物理行）。大户：`shadow_diff` 1277、`strategy_layer` 1272、`backtest_engine` 1271、`claim_extraction` 1140、`decision_engine` 1108、`event_layer` 1016。  
- 子包文件在清单里另有条目，**本 DRAFT 故意不写进正式结论**，避免和 core-pkg 审计抢话。

---

## 7. 还没写进正式 02 之前要补的洞

1. 子包全量 LEDGER（尤其 exit_signals / trade_plan / benzong）——主链懒加载重度依赖它们。  
2. 「谁被 CLI/chat 直接 import」的反向引用表（本片只扫了 core 顶层自己）。  
3. 正式 02 应用更短的「对外接口清单」（每个车道 5～10 个允许跨车道调用的符号），现在草稿只点到模块级。

---

## 8. 一句话总结

core 顶层 = **七层实盘大脑 + 融合契约/研究/现金旁路 + 回测影子工具箱**。  
真正难拆的不是文件多，而是 **Orchestrator / research_application / shadow_diff** 三处门面把别人的私货懒加载进来。分 Agent 时先锁这三扇门，再按上表切块，才不会互相踩。
