# 草稿 02 · core 子包（笨总 / 计划 / 买卖点 / 止盈信号 / 恐慌 / 预期）

写给人看的。范围就是上面 LEDGER 那 46 个文件。HEAD=`dbbca69`。

## 这六坨各自干什么

一句话版：

| 包 | 一句话 | 能不能单独交给一个 Agent |
|---|---|---|
| `benzong` | 给股票打六维分（AI+算法），批量筛、缓存、规则回测版 | 能，但别动公式和缓存版本号规矩 |
| `trade_plan` | 建仓时写计划草稿，持仓期给调整建议，失效条件怎么判 | 能，但别把 PlanGuard/写盘/确认搬进来 |
| `entry_exit` | 技术面买卖点是否触发（突破/回调/Chandelier…） | 能，边界最干净 |
| `exit_signals` | 高位该不该跑：宏观/个股/板块/基本面硬规则 | 能，但动「硬绑定」等于动清仓权限 |
| `fear_index` | 全市场恐慌温度计，纯客观算分画图 | 能，几乎自闭环 |
| `expectation` | 未来事件日历 + 透支温度，**只展示** | 能，且必须继续不进决策 |

## 1. benzong（17 个文件）

### 它怎么串起来

```
CLI/batch
  → auto_score / auto_score_batch
      → data_provider.get_data_summary（一次拉齐）
      → 六个 dimensions.score（先 cache.get，未命中再算）
      → scorer.score_one / BenzhongScore（唯一公式）
      → 附带 self_reliance / theme_locator 标注
```

### 谁说了算

- **分数怎么算**：只有 `scorer.py`。权重、流动性系数、等级切分都在这。
- **展示叫啥**：`registry.py`（中文名、顺序）。
- **钱贵不贵、重不重复算**：`cache.py`，键是 code+date+dim，版本号 `CACHE_VERSION`。
- **数据从哪来**：`data_provider.py`，失败就空着，让维度自己报 conf=0。
- **五维靠嘴（AI）、一维靠数**：景气/纯度/龙头/辨识/风险走 AI；估值位置纯 K 线算法。
- **回测省钱**：`rule_scorer.py` 用粗糙代理，不指望和生产 AI 分一模一样，只求排序大概像。
- **批量**：`batch_scorer.py` 必须串行；还能冻执行快照、卡预算时间。

### 对外耦合

- 上游：CLI（`bz`）、选股批量、`trade_plan.draft_prep`（建仓前评分）。
- 下游数据：`src.data.timeout_call`，以及运行时 AKShare/Baostock（在 data_provider 里）。
- AI：`src.core.ai_model`（模型名、关 thinking、无温度名单）。
- 可选 RAG：auto_score 里按需建。

### 别踩的坑

- 改维度公式或 prompt 语义，要想清楚要不要 bump 缓存版本，否则旧分会假装是新规则。
- 风险维 AI 说 invalidate，**现在不会直接一票否决**，只是警告候选。别「好心」改回去硬否决，除非产品重新拍板。
- 无公告时风险分是中性 50，不是 0。改成 0 会让总分虚高。

## 2. trade_plan（6 个文件）

### 它怎么串起来

```
建仓/更新 CLI
  → draft_prep / plan_update_prep（编排，不打印不写盘）
      → 拉 StockData
      →（可选）auto_score 拿 grade/景气/旗手
      → TradePlanGenerator.generate → TradePlan 草稿
  → 调用方展示 + 用户确认 + attach_plan（本包不管）

每日 scan
  → TradePlanAdjuster.suggest → 建议列表
  → conditions.evaluate_conditions → 失效三值结果
```

### 边界

- **本包负责**：草稿长什么样、建议怎么算、条件怎么评。
- **本包不负责**：PlanGuard（在 `src/core/plan_guard.py`）、仓位落盘、Y/n 交互、Orchestrator 最终动作。
- `draft_prep` / `plan_update_prep` 是 T04 从 CLI 抽出来的：方便单测，也方便以后 chat 共用。
- `__init__.py` 和 `plan_update_prep.py` 带 BOM，工具链要用 `utf-8-sig`。

### 和笨总的关系

建仓默认会跑笨总，用等级帮你选气宗/剑宗等 mode。更新计划可以 `skip_benzong`，沿用旧 mode，避免天天改性格。

## 3. entry_exit（5 个文件）

最干净的一块。输入主要是 `StockData` + 配置，输出买卖点信号。

- 买：突破、回调、北向。
- 卖：Chandelier、趋势破坏、止盈。
- `price_level` 只算价，不算「该不该」。
- `EntryExitCalculator` 把规则拢在一起。

**和其他包的关系**：不依赖 benzong/trade_plan。它是流水线上偏技术触发的一层；真正能不能压过持仓计划，要看外面的 PlanGuard/Orchestrator，不在这 5 个文件里。

## 4. exit_signals（5 个文件）

笨总「何时止盈」工程化。原则写得很死：**客观硬规则，不靠 AI 现场拍板该不该卖**。

| 层 | 文件 | 现在能干什么 |
|---|---|---|
| 宏观 | macro.py | 成交额极端顶；流动性温度只是提醒 |
| 个股 | stock.py | 缩量加速、减持线索、三倍定律等；多数已收成 research |
| 板块 | sector.py | 旗手滞涨；渗透率 30+ 已降级提醒 |
| 基本面 | fundamental.py | ST/预亏预减，独立通道 |
| 总装 | __init__.py | 汇总 + `authorize_hard_findings` 发通行证 |

**权限是这块的核心**：现象被检测到，不等于获准改动作。ISS-117 之后，很多信号只能当研究提示。Agent 若「帮你加强强制清仓」，等于改产品权限，必须单独拍板。

## 5. fear_index（9 个文件）

自闭环温度计。

```
get_fear_report
  → history 保证本地序列/日历
  → market_metrics 算成分
  → normalizer 映射 0-100
  → aggregator 加权
  → display/charts 给人看
```

- 零 AI。
- 缺数据就标 MISSING，**绝不补 50 分装没事**。
- 目前 scope 只上线全市场；个股/板块解析会明确说未上线。
- `history.py` 最肥（825 行），动它要小心交易日历和回测禁网约定。

## 6. expectation（4 个文件）

事前看日历、看透支温度。文档和实现都按 **纯展示** 做的，别偷偷接到 CLOSE_ALL。

- `calendar`：静态 yaml + 披露日历。
- `overdraw`：用利率/估值/短动能代理「透支」——作者自己写了，这不是真·预期差。
- `display`：Rich 表格。

## 模块之间会不会互相踩

| 从 → 到 | 怎么耦合 | 分工时怎么防踩 |
|---|---|---|
| trade_plan → benzong | 建仓评分、mode | 约定 auto_score 返回字段别改名；trade_plan 侧用注入桩测 |
| trade_plan → data/rag | 懒加载行情与 RAG | 编排层可注入，别在 generator 里写死 CLI |
| exit_signals → trade_plan 字段 | 旗手码、渗透率标注 | 字段名是契约；降级策略在 sector 注释里 |
| exit_signals → benzong/theme | 标注来源 | 标注失败不应变成假硬信号 |
| entry_exit ↔ 其他五包 | 基本无直接 import | 可并行改 |
| fear/expectation ↔ 决策包 | 无决策写回 | 保持只读展示 |
| 六包 → `src.data.models` | TradePlan/StockData/SignalFinding… | 改模型字段要全库通知，不单改一包 |

## 建议怎么切给不同 Agent

1. **Agent-BZ**：只碰 `benzong/`（可再拆 dimensions vs 调度/缓存）。验收：单测 + 不擅自 bump 缓存除非公式变。
2. **Agent-TP**：只碰 `trade_plan/`。验收：编排仍无副作用；BOM 文件保持可解析。
3. **Agent-EE**：只碰 `entry_exit/`。验收：规则单测，不引入 AI。
4. **Agent-XS**：只碰 `exit_signals/`。验收：任何「research→硬清仓」必须单独产品批准。
5. **Agent-FEAR**：只碰 `fear_index/`。验收：缺成分不补分；回测路径不联网。
6. **Agent-EXP**：只碰 `expectation/`。验收：仍不进决策链。

共用契约变更（`src.data.models`、`decision_contract`、PlanGuard、CLI 分发）走**单独契约卡**，别夹在六包日常活里。

## 这稿子盖不住的

- `src/core` 顶层（orchestrator、plan_guard、strategies…）不在本次范围。
- CLI 怎么调这些包，见入口壳那份文档。
- 本草稿配合 `LEDGER-core-pkg.md`；逐文件证据以 LEDGER 行数/SHA 为准。
