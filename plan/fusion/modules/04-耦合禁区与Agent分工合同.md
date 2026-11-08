# 04 · 耦合禁区与 Agent 分工合同

> 本机 HEAD **dbbca69** 全量审计。依据四份 LEDGER 的依赖摘要 + 本机 grep（`build_live_orchestrator` / `BaostockBusy` / `confirm_fill` / `PortfolioManager` / `CACHE_VERSION` / `analyze_packet`）。
> 用途：以后把活交给不同 Agent 时，直接把对应车道复制进任务单。说人话，写清「能改啥、别碰啥、会踩谁」。

---

## 1. 真实耦合（不是想象出来的）

### 1.1 中心粘连（改一处牵一片）

| 粘连点 | 谁在用 | 为什么危险 |
|---|---|---|
| `runtime.build_live_orchestrator` | cli.main、chat.tools、scanner_engine | 装配口唯一；调用方却有三处入口壳/扫描 |
| `Orchestrator.analyze` / `analyze_packet` | 七层内部 + analysis_service | 顺序一变，事件/AI/策略/守卫/退出一起变 |
| `decision_contract.DecisionPacket` | analysis_service、research*、shadow、CLI 展示 | 契约字段=全仓展示与策略合同 |
| `src/data/models.py` | core、scanner、壳、几乎所有人 | DTO 合同纸；改字段等于全仓通知 |
| `research_application` | cash_*、financial、factor、decision_policy、shadow | 第二门面，研究/现金/草稿都从这进出 |
| `baostock_session` 租约 | akshare、feeder、financial、calendar、scanner、event、benzong、exit_signals、fear… | 进程级单会话；双开或乱 logout 会互踩 |
| `PortfolioManager` + `confirm_fill` | cli、chat、tui、web、scanner 读；写入走确认 | 建议写仓回潮是事故 |
| `session_state` ↔ `benzong.batch_scorer` | 预算/配置指纹白名单 | 两边字段必须一起改 |
| `chat.tools.run_command` → `start.parse_input/run_cli` | Chat 打进整个 REPL | 权限与确认语义跨壳 |

### 1.2 建议 vs 持仓（铁律）

```
core / scanner / rag / chat 分析  →  只能出建议、草稿、分数、DecisionPacket
portfolio.yaml 持仓事实          →  只许 data.portfolio 确认成交路径改
proposals / account_*            →  建议账本与数量级事件，别和分析结论混写
```

本机 `confirm_fill` 出现在：`cli/main.py`、`account_service`、`account_snapshot`、`portfolio`、`proposals`。没有 core 文件在写仓。

### 1.3 共享资源避让表

| 资源 | 性质 | 并行时怎么避 |
|---|---|---|
| Baostock 登录态 | 进程级唯一租约；忙则 `BaostockBusy` 降级 | 同一时刻只让一个任务占网；batch 必须串行；别另起 login |
| `timeout_call` 放弃语义 | 超时后 worker 可能还活着 | 改超时合同要回归 T05；别让迟到写缓存 |
| `~/.muyun/**` 缓存 | benzong_cache、fear 历史、research、kline 磁盘缓存等 | 测试用临时目录；改 CACHE_VERSION 要声明 |
| `portfolio.yaml` | 用户真仓 | **默认禁止改**；任务单写死只读 |
| `knowledge/index/**` | 向量库二进制/指纹 | **默认禁止改**；重建要用户点头 |
| `MarketCache` 类级共享 | 多实例曾永不命中 | 测试要清共享状态，避免用例互染 |
| live 预算 / 配置指纹 | session_state + batch_scorer | 改描述字段开合同卡，两边一起改 |
| AI 模型字面量 | `ai_model.py` | 禁止在 chat/ai_modifier 再散落模型名判断 |

---

## 2. 可并行 vs 会踩脚

### 2.1 相对适合并行（低踩脚）

只要各自守白名单，下面这些可以同时开：

- `entry_exit` 规则 ↔ `fear_index` ↔ `expectation`（展示）
- `scanner_filter` + `scan_rules.yaml` ↔ `rag/*`（不重建 index）
- `news_client` / `calendar_client` ↔ `industry_data` 数据包
- Chat 提示词文案（不动工具写仓语义）↔ TUI 按键布局
- `cash_*` **内部**若只改一个文件且不动 research_application——仍建议串行，见下

### 2.2 禁止并行（会踩脚）

| 组合 | 原因 |
|---|---|
| 两个 Agent 同时改 Orchestrator / StrategyLayer / PlanGuard | 同一条七层链 |
| 改 DecisionPacket 同时改 CLI 展示映射（未跟随） | 契约漂移 |
| 改 `baostock_session` / `timeout_call` 同时改 akshare / feeder / fear history | 租约与超时语义 |
| 改 `models.py` 夹在功能卡里 | 全仓合同 |
| 改 portfolio 写入语义 + Chat `manage_portfolio` | 双通道确认 |
| 改 benzong 公式不 bump 缓存 + 另一边信缓存 | 旧分假装新规则 |
| 改 exit_signals 硬绑定 + 另一边改 PlanGuard | 清仓权限打架 |
| cash_* 与 research_application 同周并行 | 第二门面互锁 |
| 扫描深析超时预算 + 七层行为同一 PR | 战线搅在一起 |

---

## 3. Agent 车道合同（复制进任务单用）

下面每条都是「一个老板」。**默认禁止改白名单外的生产代码。**

### 车道 S — 入口壳

| 子车道 | 可写 | 禁止 | 共享避让 |
|---|---|---|---|
| S1 REPL | `start.py`（解析/分发/预算门） | `cli/main` 业务签名；core/data 写入 | 与 S2 双入口回归 |
| S2 CLI 业务 | `src/cli/main.py`、today/evidence/action_view/plain_errors | core 算法；portfolio 写入语义 | Baostock；真仓只读 |
| S3 会话落盘 | `session_state.py` | 扫描引擎、评分公式 | 与 batch_scorer 指纹合同 |
| S4 Chat | `src/chat/**` | Flask/TUI；擅自放开写仓 | `run_command` 桥、manage_portfolio 确认 |
| S5 TUI/Web | `tui/**`、`web/**`、start_tui/web | 在 Web 重写七层 | 复用 chat.tools/cli |
| S0 配置 | `src/config.py` | 频繁改路径锚 | 全仓依赖深合并 |

### 车道 C — 核心决策

| 子车道 | 可写 | 禁止 | 共享避让 |
|---|---|---|---|
| C-Pipeline | runtime/orchestrator/skill/decision/strategy/execution/plan_guard/ai_modifier/event/tech_context/analysis_service | 直接写 portfolio；私造 source_time | Orchestrator 单写；Baostock via event |
| C-Contract | decision_contract/policy、portfolio_policy、candidate_pool、ranking | 偷偷改 CLI 文案顶替契约 | 契约变更单独 MR |
| C-Research | claim_*、research*、factor_* | 把 ResearchBundle 当 DecisionPacket | research_application 门面 |
| C-Cash | cash_* 五件 | 进买卖；并行改两件 | 经 research_application 进出 |
| C-Backtest | backtest_*、bias_auditor、experiment | 走 live 装配口「优化」 | data_feeder；benzong.rule_scorer |
| C-Shadow | shadow_diff、source_time、review、ai_model | 影子回写持仓 | source_time 单地主 |
| C-BZ | `benzong/**` | registry 偷搬权重；硬否决 risk invalidate | CACHE_VERSION；batch 串行 |
| C-TP | `trade_plan/**` | 写盘、Y/n、搬 PlanGuard 进包 | benzong 返回字段 |
| C-EE | `entry_exit/**` | 引入 AI | 基本可并行 |
| C-XS | `exit_signals/**` | 擅自 research→硬清仓 | 产品批准硬绑定 |
| C-FEAR | `fear_index/**` | 缺成分补 50；回测乱联网 | net_guard；历史序列 |
| C-EXP | `expectation/**` | 接到 CLOSE_ALL | 保持只展示 |

### 车道 D — 数据 / 扫描 / 知识

| 子车道 | 可写 | 禁止 | 共享避让 |
|---|---|---|---|
| D-Net | net_guard、timeout_call、baostock_session、bs_shim、robust_fetch、source_check | 夹带业务规则 | **基础设施卡**；Baostock 单租约 |
| D-Quote | akshare_client、data_feeder | 混用 live/backtest 缓存路径 | 成交量口径（手→股） |
| D-Fund | financial、research_snapshot、research_store | 写持仓 | PIT 时点诚实 |
| D-Intel | news、calendar、industry_data、board_members_alt | 交易确认 | 单项失败不整垮 |
| D-Account | portfolio、proposals、account_*、horizon_plans | 分析写仓；碰用户真仓做实验 | 测试隔离临时目录 |
| D-Scan | scanner/**、scan_rules.yaml | 顺手改 Orchestrator 七层 | MarketCache 共享；深析预算属 T05 |
| D-RAG | rag/**（源码） | 改 index 二进制；检索分接下单 | knowledge/index 只读 |

### 车道 X — 跨模块契约卡（谁开谁扛）

这些文件**不要**夹在功能卡里偷改：

- `src/data/models.py`
- `src/core/decision_contract.py`
- `src/data/baostock_session.py`、`src/data/timeout_call.py`
- `src/core/ai_model.py`
- portfolio 确认成交协议 / proposals 状态机
- session_state ↔ batch_scorer 预算指纹白名单
- `event_rules.yaml`（文件在 scanner，语义属 Event Layer）

开契约卡的规则：先写/补接口测试 → 再改 → 通知所有消费车道跑回归。

---

## 4. 建议怎么拆成几路 Agent（实操）

给主人的直接建议：**常备 4～6 路并行上限**，再多容易在契约文件上撞车。

### 推荐常备四路

1. **壳车道**（S1+S2 或 S4）— 命令/展示/Chat  
2. **决策车道**（C-Pipeline 或 C-BZ/TP 其一）— 一次只开一个热区  
3. **数据或扫描车道**（D-Quote / D-Scan / D-RAG 选一）  
4. **文档/测试车道**— 补 LEDGER、黄金测试、合同测试  

### 可以临时加的第五/六路（必须低耦合）

- C-EE 或 C-EXP 或 C-FEAR  
- D-Intel（新闻/日历/行业包）  

### 不要同时开的例子

- C-Pipeline + D-Scan 深析预算  
- C-BZ 改公式 + C-TP 改 mode 映射 + D-Net 改超时  
- D-Account + S4 manage_portfolio  

---

## 5. 任务单模板（复制即用）

```text
【车道】例如 C-BZ
【可写】src/core/benzong/** 、对应 tests/
【只读】src/data/models.py 、portfolio.yaml 、knowledge/index/**
【禁止】改 scorer 权重却不 bump CACHE_VERSION；改 risk 为硬否决
【共享避让】Baostock 租约（batch 串行）；真仓不动
【验收】相关单测绿；若动公式：缓存版本已 bump；全量或子集回归说明
【依据】plan/fusion/modules/02 + _audit/LEDGER-core-pkg.md
```

---

## 6. 出事时怎么查

1. 先看 00 总览确认模块归属  
2. 打开对应 LEDGER 找文件与依赖摘要  
3. 用本机 grep 符号（不要信过期克隆）  
4. 若 HEAD 已离开 `dbbca69`，先对 diff 文件补审计再改合同  

---

## 7. 一句话

能并行的是「边界清楚的院子」；不能并行的是「同一把锁、同一张合同纸、同一条七层链」。  
派 Agent 之前先锁：**真仓、索引、Baostock 租约、DecisionPacket、models.py**。这五样碰了，就走契约卡，别走功能卡。
