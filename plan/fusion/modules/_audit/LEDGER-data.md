# LEDGER-data — 数据 / 扫描 / 知识 全量审计台账

- 仓库本机路径：`G:\Tools\暮云思辨投资助手`
- HEAD：`dbbca69`（完整 `dbbca69ae86ef8eea9691e1ca0c5d358eaa979d7`）
- 审计范围：`src/data/**/*.py` + `src/scanner/**/*.py` + `src/rag/**/*.py` + scanner yaml；`knowledge/` 只列目录不改内容
- 方式：本机全文通读（禁止 `/workspace/MuyunTradeAssistant` 过期克隆）
- 未改：`knowledge/index/**`、`portfolio.yaml`；不 commit

## 汇总

- Python 文件数：**37**
- YAML 文件数：**2**
- Python 总行数：**18688**
- 全量已读：是（每文件 `full_read=true`）

## 逐文件台账

| 路径 | 行数 | sha256前16 | 顶层函数 | 类 | 全文已读 |
|---|---:|---|---:|---:|:---:|
| `src/data/__init__.py` | 1 | `95d63a812efa423d` | 0 | 0 | 是 |
| `src/data/account_service.py` | 695 | `c591db019b141e50` | 5 | 5 | 是 |
| `src/data/account_snapshot.py` | 593 | `0ffb7780f4bd9816` | 1 | 12 | 是 |
| `src/data/account_valuation.py` | 113 | `856e8bebde14f42f` | 4 | 0 | 是 |
| `src/data/akshare_client.py` | 2000 | `68828d8be1808b28` | 4 | 1 | 是 |
| `src/data/baostock_session.py` | 317 | `52d03cd28b630d8f` | 11 | 4 | 是 |
| `src/data/board_members_alt.py` | 102 | `78f4455ed1ada180` | 4 | 0 | 是 |
| `src/data/bs_shim.py` | 403 | `226f334c58bbf52b` | 23 | 3 | 是 |
| `src/data/calendar_client.py` | 237 | `787d1e59c460c0b2` | 2 | 1 | 是 |
| `src/data/data_feeder.py` | 839 | `cb79aa8493f34139` | 1 | 1 | 是 |
| `src/data/financial_data.py` | 624 | `e03306a4825572aa` | 11 | 2 | 是 |
| `src/data/horizon_plans.py` | 372 | `3766d00e28fa0072` | 1 | 1 | 是 |
| `src/data/industry_data.py` | 966 | `3ca738420db3f829` | 31 | 0 | 是 |
| `src/data/models.py` | 738 | `b6a15c8013657c6f` | 1 | 23 | 是 |
| `src/data/net_guard.py` | 130 | `ea8e668fef241c3b` | 0 | 2 | 是 |
| `src/data/news_client.py` | 282 | `7537feca86d6aaf1` | 0 | 1 | 是 |
| `src/data/portfolio.py` | 1979 | `c9375331a8e6327d` | 12 | 8 | 是 |
| `src/data/proposals.py` | 321 | `da919aa1acc2a04d` | 2 | 5 | 是 |
| `src/data/research_snapshot.py` | 1047 | `85974924063b6b93` | 18 | 4 | 是 |
| `src/data/research_store.py` | 476 | `065b36e4e7f0cbfb` | 3 | 3 | 是 |
| `src/data/robust_fetch.py` | 212 | `3f97eb950b4f328e` | 14 | 0 | 是 |
| `src/data/source_check.py` | 454 | `1fb5e9019d31c64c` | 10 | 0 | 是 |
| `src/data/timeout_call.py` | 179 | `21e1dbf394b761b6` | 3 | 2 | 是 |
| `src/scanner/__init__.py` | 7 | `00eb3ea032d384a1` | 0 | 0 | 是 |
| `src/scanner/market_cache.py` | 1113 | `d9e8b4e1d8a5344c` | 9 | 1 | 是 |
| `src/scanner/scanner_engine.py` | 1426 | `6b81e9500ad6fe70` | 0 | 2 | 是 |
| `src/scanner/scanner_filter.py` | 335 | `cd683e439f774927` | 0 | 1 | 是 |
| `src/rag/__init__.py` | 27 | `c37d1f0474b33b88` | 0 | 0 | 是 |
| `src/rag/context.py` | 120 | `cacc232e14c3dfe0` | 3 | 0 | 是 |
| `src/rag/embedding.py` | 420 | `9be533010f14cd27` | 3 | 3 | 是 |
| `src/rag/ingestion.py` | 508 | `ece9e60d055f5667` | 13 | 0 | 是 |
| `src/rag/models.py` | 98 | `ef98250e3fe58546` | 0 | 4 | 是 |
| `src/rag/reranker.py` | 101 | `97f26d273b3ec64f` | 0 | 1 | 是 |
| `src/rag/retrieval.py` | 423 | `55dbbf3cff5715e7` | 0 | 2 | 是 |
| `src/rag/service.py` | 533 | `820994901f3e6304` | 2 | 1 | 是 |
| `src/rag/store.py` | 449 | `06033c7825452ea3` | 2 | 3 | 是 |
| `src/rag/userdict.py` | 48 | `ac95d212b56eae9c` | 1 | 0 | 是 |
| `src/scanner/event_rules.yaml` | 194 | `8ffd76cb53e4284a` | - | - | 是 |
| `src/scanner/scan_rules.yaml` | 158 | `42fd4e8937b57c6e` | - | - | 是 |

## knowledge/ 目录（只列，不改）

- 目录 `index`
- 目录 `index.bak_20260905`
- 文件 `index/config.json`，31 bytes
- 文件 `index/docs.json`，1504907 bytes
- 文件 `index/embedder_metadata.json`，68 bytes
- 文件 `index/fingerprint.json`，22783 bytes
- 文件 `index/index.faiss`，1714221 bytes

## 包内互相引用（谁 import 谁）

### `src/data/account_service.py`
- `src.data.horizon_plans`
- `src.data.account_snapshot`

### `src/data/account_valuation.py`
- `src.data.akshare_client`

### `src/data/akshare_client.py`
- `src.data.timeout_call`
- `src.data`
- `src.data.net_guard`
- `src.data.models`

### `src/data/baostock_session.py`
- `src.data.timeout_call`

### `src/data/board_members_alt.py`
- `src.data`

### `src/data/bs_shim.py`
- `src.data`

### `src/data/calendar_client.py`
- `src.data`
- `src.data.akshare_client`

### `src/data/data_feeder.py`
- `src.data`
- `src.data.models`
- `src.data.akshare_client`

### `src/data/financial_data.py`
- `src.data`
- `src.data.research_snapshot`
- `src.data.akshare_client`

### `src/data/net_guard.py`
- `src.data.net_guard`

### `src/data/news_client.py`
- `src.data.source_check`

### `src/data/portfolio.py`
- `src.data.akshare_client`
- `src.data.account_service`
- `src.data.proposals`
- `src.data.account_snapshot`
- `src.data.models`
- `src.data.account_valuation`

### `src/data/research_snapshot.py`
- `src.data.akshare_client`

### `src/data/robust_fetch.py`
- `src.data.timeout_call`

### `src/data/source_check.py`
- `src.data.akshare_client`
- `src.data`
- `src.data.calendar_client`
- `src.data.timeout_call`
- `src.scanner.market_cache`

### `src/rag/__init__.py`
- `src.rag.models`
- `src.rag.service`

### `src/rag/context.py`
- `src.rag.models`

### `src/rag/embedding.py`
- `src.rag.models`
- `src.rag.userdict`

### `src/rag/ingestion.py`
- `src.rag.models`

### `src/rag/reranker.py`
- `src.rag.models`

### `src/rag/retrieval.py`
- `src.rag.reranker`
- `src.rag.embedding`
- `src.rag.models`
- `src.rag.userdict`
- `src.rag.store`

### `src/rag/service.py`
- `src.rag.reranker`
- `src.rag.embedding`
- `src.rag.models`
- `src.rag.ingestion`
- `src.rag.context`
- `src.rag.store`
- `src.rag.retrieval`

### `src/rag/store.py`
- `src.rag.models`

### `src/rag/userdict.py`
- `src.rag.userdict`

### `src/scanner/__init__.py`
- `src.scanner.scanner_engine`
- `src.scanner.market_cache`
- `src.scanner.scanner_filter`

### `src/scanner/market_cache.py`
- `src.data.timeout_call`
- `src.data.robust_fetch`

### `src/scanner/scanner_engine.py`
- `src.data.akshare_client`
- `src.data`
- `src.scanner.market_cache`
- `src.data.models`
- `src.rag.service`
- `src.data.board_members_alt`
- `src.data.portfolio`
- `src.scanner.scanner_filter`

## 对外依赖桶（按文件）

### `src/data/account_service.py`
- **data**：`src.data.horizon_plans`, `src.data.account_snapshot`
- **external_notable**：`dataclasses`, `pathlib`, `os`, `pydantic`, `logging`, `threading`, `datetime`, `math`, `json`, `typing`, `hashlib`
- **external_other**：`fcntl`, `msvcrt`

### `src/data/account_snapshot.py`
- **external_notable**：`pathlib`, `pydantic`, `enum`, `logging`, `datetime`, `math`, `json`, `typing`, `hashlib`

### `src/data/account_valuation.py`
- **core**：`src.core.source_time`
- **data**：`src.data.akshare_client`
- **external_notable**：`logging`, `math`, `datetime`, `os`, `typing`
- **external_other**：`__future__`

### `src/data/akshare_client.py`
- **core**：`src.core.benzong.data_provider`
- **data**：`src.data.timeout_call`, `src.data`, `src.data.net_guard`, `src.data.models`
- **external_notable**：`pathlib`, `time`, `random`, `typing`, `logging`, `baostock`, `datetime`, `requests`, `os`, `json`, `pandas`, `akshare`

### `src/data/baostock_session.py`
- **data**：`src.data.timeout_call`
- **external_notable**：`time`, `logging`, `contextlib`, `baostock`, `threading`, `math`, `typing`, `importlib`
- **external_other**：`__future__`

### `src/data/board_members_alt.py`
- **data**：`src.data`
- **external_notable**：`json`, `logging`, `typing`
- **external_other**：`__future__`

### `src/data/bs_shim.py`
- **data**：`src.data`
- **external_notable**：`time`, `logging`, `baostock`, `threading`, `datetime`, `requests`, `os`, `pandas`, `functools`, `akshare`
- **external_other**：`__future__`

### `src/data/calendar_client.py`
- **core**：`src.core.benzong.data_provider`
- **data**：`src.data`, `src.data.akshare_client`
- **external_notable**：`time`, `logging`, `baostock`, `datetime`, `pandas`, `typing`, `akshare`

### `src/data/data_feeder.py`
- **data**：`src.data`, `src.data.models`, `src.data.akshare_client`
- **external_notable**：`typing`, `numpy`, `logging`, `baostock`, `datetime`, `os`, `pandas`

### `src/data/financial_data.py`
- **data**：`src.data`, `src.data.research_snapshot`, `src.data.akshare_client`
- **external_notable**：`re`, `pydantic`, `logging`, `baostock`, `datetime`, `typing`, `hashlib`
- **external_other**：`calendar`

### `src/data/horizon_plans.py`
- **core**：`src.core.decision_policy`
- **external_notable**：`pathlib`, `pydantic`, `logging`, `datetime`, `os`, `json`, `typing`, `hashlib`

### `src/data/industry_data.py`
- **external_notable**：`copy`, `time`, `pathlib`, `re`, `logging`, `threading`, `datetime`, `yaml`, `pandas`, `akshare`

### `src/data/models.py`
- **external_notable**：`pydantic`, `enum`, `typing`

### `src/data/net_guard.py`
- **data**：`src.data.net_guard`
- **external_notable**：`threading`, `time`, `random`, `typing`

### `src/data/news_client.py`
- **data**：`src.data.source_check`
- **external_notable**：`time`, `pathlib`, `logging`, `datetime`, `json`, `typing`, `akshare`

### `src/data/portfolio.py`
- **core**：`src.core.source_time`
- **data**：`src.data.akshare_client`, `src.data.account_service`, `src.data.proposals`, `src.data.account_snapshot`, `src.data.models`, `src.data.account_valuation`
- **external_notable**：`copy`, `dataclasses`, `pathlib`, `typing`, `logging`, `math`, `datetime`, `yaml`, `os`, `shutil`, `uuid`, `hashlib`

### `src/data/proposals.py`
- **external_notable**：`pathlib`, `typing`, `pydantic`, `enum`, `logging`, `tempfile`, `datetime`, `os`, `json`, `uuid`, `hashlib`

### `src/data/research_snapshot.py`
- **core**：`src.core.decision_contract`, `src.core.benzong.data_provider`
- **data**：`src.data.akshare_client`
- **external_notable**：`typing`, `pydantic`, `logging`, `datetime`, `json`, `uuid`, `hashlib`

### `src/data/research_store.py`
- **core**：`src.core.research`
- **external_notable**：`pathlib`, `re`, `pydantic`, `logging`, `uuid`, `tempfile`, `datetime`, `os`, `json`, `typing`, `hashlib`
- **external_other**：`stat`

### `src/data/robust_fetch.py`
- **data**：`src.data.timeout_call`
- **external_notable**：`time`, `pathlib`, `re`, `logging`, `pickle`, `math`, `tempfile`, `requests`, `os`, `typing`, `hashlib`
- **external_other**：`__future__`

### `src/data/source_check.py`
- **core**：`src.core.exit_signals.sector`, `src.core.fear_index.history`, `src.core.ai_model`, `src.core.exit_signals.macro`
- **data**：`src.data.timeout_call`, `src.data`, `src.data.calendar_client`, `src.data.akshare_client`
- **external_notable**：`time`, `pathlib`, `logging`, `baostock`, `sys`, `datetime`, `os`, `typing`, `akshare`
- **external_other**：`certifi`, `openai`
- **other_src**：`src.config`
- **scanner**：`src.scanner.market_cache`

### `src/data/timeout_call.py`
- **external_notable**：`threading`, `time`, `queue`

### `src/rag/__init__.py`
- **rag**：`src.rag.models`, `src.rag.service`

### `src/rag/context.py`
- **external_notable**：`logging`, `typing`
- **rag**：`src.rag.models`

### `src/rag/embedding.py`
- **external_notable**：`time`, `pathlib`, `numpy`, `logging`, `jieba`, `os`, `typing`, `sentence_transformers`
- **external_other**：`huggingface_hub`, `torch`, `sklearn`
- **rag**：`src.rag.models`, `src.rag.userdict`

### `src/rag/ingestion.py`
- **external_notable**：`pathlib`, `re`, `collections`, `logging`, `typing`
- **rag**：`src.rag.models`

### `src/rag/models.py`
- **external_notable**：`pydantic`, `enum`, `typing`

### `src/rag/reranker.py`
- **external_notable**：`logging`, `typing`, `sentence_transformers`
- **rag**：`src.rag.models`

### `src/rag/retrieval.py`
- **external_notable**：`collections`, `numpy`, `logging`, `jieba`, `typing`
- **rag**：`src.rag.reranker`, `src.rag.embedding`, `src.rag.models`, `src.rag.userdict`, `src.rag.store`

### `src/rag/service.py`
- **external_notable**：`pathlib`, `logging`, `os`, `json`, `typing`
- **other_src**：`src.config`
- **rag**：`src.rag.reranker`, `src.rag.embedding`, `src.rag.models`, `src.rag.ingestion`, `src.rag.context`, `src.rag.store`, `src.rag.retrieval`

### `src/rag/store.py`
- **external_notable**：`pathlib`, `numpy`, `logging`, `faiss`, `os`, `json`, `typing`
- **rag**：`src.rag.models`

### `src/rag/userdict.py`
- **external_notable**：`jieba`, `logging`, `pathlib`
- **rag**：`src.rag.userdict`

### `src/scanner/__init__.py`
- **scanner**：`src.scanner.scanner_engine`, `src.scanner.market_cache`, `src.scanner.scanner_filter`

### `src/scanner/market_cache.py`
- **data**：`src.data.timeout_call`, `src.data.robust_fetch`
- **external_notable**：`io`, `time`, `pathlib`, `re`, `random`, `logging`, `math`, `contextlib`, `threading`, `tempfile`, `datetime`, `requests`, `os`, `pandas`, `yaml`, `typing`, `akshare`
- **external_other**：`numbers`, `py_mini_racer`, `efinance`, `bs4`

### `src/scanner/scanner_engine.py`
- **core**：`src.core.orchestrator`, `src.core.runtime`, `src.core.ai_model`, `src.core.ranking_layer`
- **data**：`src.data.akshare_client`, `src.data`, `src.data.models`, `src.data.board_members_alt`, `src.data.portfolio`
- **external_notable**：`time`, `re`, `logging`, `math`, `baostock`, `yaml`, `datetime`, `os`, `json`, `typing`, `pandas`
- **external_other**：`difflib`, `openai`
- **rag**：`src.rag.service`
- **scanner**：`src.scanner.market_cache`, `src.scanner.scanner_filter`

### `src/scanner/scanner_filter.py`
- **external_notable**：`pandas`, `logging`, `typing`

## 每个文件在干什么（按 docstring + 公开面）

### `src/data/__init__.py`

Docstring 开头：

```
数据层模块
```

### `src/data/account_service.py`

Docstring 开头：

```
账户确认提交协议（plan/fusion iteration3 J2，DELIVERY_PLAN「成交提交协议」）。

一个账户事件日志 = 已确认成交的唯一事实源；portfolio/proposals/today 读模型为
可重建投影。复用 JSONL，暂不引入数据库服务：

1. `confirm_fill(fill_id, expected_account_version, payload)` 在**同账户文件锁内**执行
   （Windows msvcrt.locking + 进程内 threading 键锁——跨进程/同进程争写都串行）
2. 相同 fill_id + 相同规范化 payload → 返回原回执（幂等）；同 ID 不同内容 →
```

类：
- `_AccountFileLock`（L56，基类 ['object']）方法：__init__, __enter__, __exit__
- `FillInput`（L92，基类 ['BaseModel']）方法：normalized, fingerprint, core_fingerprint
- `FillReceipt`（L135，基类 ['BaseModel']）方法：
- `AccountService`（L151，基类 ['object']）方法：__init__, snapshot, account_version, confirm_fill, _confirm_locked, _validate, opening_import, _append_opening, _append_opening_locked
- `QuantityConfirmOutcome`（L532，基类 ['object']）方法：

顶层函数：
- `_fill_seq(related_fill_id)` @L501
- `pick_reusable_fill_id(events, prefix, payload_fingerprint)` @L514
- `confirm_quantity_from_proposal(pm, target, stock_code, fill_action, qty, price)` @L563
- `_event_fingerprint(event)` @L659
- `_fsync_ledger(path)` @L682

### `src/data/account_snapshot.py`

Docstring 开头：

```
账户事实快照、事件账本与离散数量分配（plan/fusion iteration2 R5，RESEARCH_LOOP §5）。

三件事：
1. **AccountSnapshot**：账户事实（account_id/as_of/cash_available/cash_reserved/
   holdings(数量/成本/批次)/NAV 及定价时点/data_completeness/version）。
   百分比仓位旧数据只能构造**权重假设视图**（RATIO_ONLY）——不能悄悄推成确切
   数量/可用现金（缺什么如实标 data_completeness）。
2. **AccountEventLog**：账户事件追加账本（BUY/SELL/费用/分红/存取款各自独立事件，
```

类：
- `AccountLedgerCorruptError`（L41，基类 ['RuntimeError']）方法：
- `HoldingLot`（L49，基类 ['BaseModel']）方法：
- `AccountHolding`（L58，基类 ['BaseModel']）方法：
- `AccountSnapshot`（L71，基类 ['BaseModel']）方法：cash_deployable
- `EventType`（L114，基类 ['str', 'Enum']）方法：
- `AccountEvent`（L124，基类 ['BaseModel']）方法：
- `AccountEventLog`（L141，基类 ['object']）方法：__init__, _load_detailed, _load, append, events, content_version, replay
- `LotRules`（L398，基类 ['BaseModel']）方法：
- `TradeRulesAdapter`（L411，基类 ['object']）方法：lot_rules, fee_model
- `FeeModel`（L422，基类 ['BaseModel']）方法：buy_fee, sell_fee
- `AllocationState`（L437，基类 ['str', 'Enum']）方法：
- `TradeAllocation`（L443，基类 ['BaseModel']）方法：

顶层函数：
- `allocate_tradeable_budget(lines, snapshot, rules)` @L462

### `src/data/account_valuation.py`

Docstring 开头：

```
账户 NAV 估值（AccountSnapshot.nav / nav_priced_at 的唯一生产者）。

此前 AccountService.snapshot() 只做纯文件重放，没有任何代码给 nav 赋值，导致数量账户
的 _qualified_weight 永远"缺价格或NAV"、所有持仓都显示"权重待核"，加仓也被冻结。

口径：
- NAV = 账本现金（cash_available + cash_reserved）+ Σ(数量 × 同日行情价)
- 行情来源和 l/la 定价相同：AKShareClient 批量实时行情，并写入 _QUOTE_PREFETCH，
```

顶层函数：
- `default_quote_fn(codes)` @L31
- `nav_quotes_enabled()` @L43
- `compute_nav(snapshot, quote_fn)` @L47
- `priced_snapshot(snapshot, quote_fn)` @L101

### `src/data/akshare_client.py`

Docstring 开头：

```
AKShare数据获取模块 - Phase 2

支持多数据源：
1. AKShare (东方财富/新浪) - 实时行情
2. Baostock - 历史K线备用
```

类：
- `AKShareClient`（L93，基类 ['object']）方法：_get_random_ua, _retry_with_backoff, _extract_pure_code, _normalize_stock_code, get_realtime_quote, _em_volume_to_shares, _fetch_sina_batch, _parse_sina_batch, get_realtime_quotes, prefetch_realtime_quotes, get_historical_kline, _kline_cache_dir, _kline_disk_load, _kline_disk_save, _get_historical_kline_uncached, get_stock_basic_name, get_latest_forecast, _fetch_baostock_realtime, _baostock_quote_from_row, _fetch_baostock_kline …(+12)

顶层函数：
- `_call_with_timeout(fn)` @L36
- `_ensure_baostock_login()` @L48
- `_baostock_ping()` @L65
- `_baostock_logout()` @L81

### `src/data/baostock_session.py`

Docstring 开头：

```
Process-wide non-blocking coordinator for the Baostock shared session.

The supplier keeps one socket in module globals.  All login, heartbeat, query
creation, pagination and logout work for one process must therefore run on one
leased daemon worker.  A new caller either gets that lease immediately or
degrades with ``BaostockBusy``; it never starts a second session.

The only object that releases the lease is the worker's ``finally`` block.  A
```

类：
- `BaostockBusy`（L40，基类 ['RuntimeError']）方法：
- `BaostockTimeout`（L44，基类 ['TimeoutError']）方法：
- `BaostockAbandoned`（L48，基类 ['BaostockTimeout']）方法：
- `SessionCall`（L52，基类 ['object']）方法：__init__, check, is_abandoned

顶层函数：
- `current()` @L75
- `check()` @L80
- `is_logged_in()` @L87
- `_quiet_loginout()` @L92
- `_login_impl()` @L122
- `_logout_impl()` @L157
- `result_is_healthy(rs)` @L172
- `reset_connection()` @L213
- `ensure_login()` @L221
- `logout()` @L231
- `run(fn)` @L243

### `src/data/board_members_alt.py`

Docstring 开头：

```
板块成分股替代源（THS/东财概念板块接口失败时使用）。

只用真实数据：新浪行情中心的申万行业节点（sw1_/sw2_/sw3_）成分股。
- 常用主题词 → 申万行业节点的静态映射（军工/电力/煤炭/石油油气/电网设备/银行/半导体…）
- 未命中静态映射时，按新浪节点名模糊匹配（节点表 getHQNodes 走磁盘缓存）
- 成分股列表经 robust_fetch.robust_call 磁盘缓存（ttl 1 天，过期兜底 30 天）
```

顶层函数：
- `_fetch_nodes()` @L40
- `_fetch_members(node)` @L55
- `resolve_nodes(keywords, node_fetcher)` @L66
- `alt_theme_members(keywords, member_fetcher, node_fetcher)` @L88

### `src/data/bs_shim.py`

Docstring 开头：

```
Baostock 兼容垫片（本地原型，仅在 MUYUN_DATA_SHIM=tencent 时启用）。

背景：部分网络环境（如海外云主机）无法连通 Baostock TCP 10030 与东方财富 push2his，
但腾讯 web.ifzq.gtimg.cn K线与新浪 hq.sinajs.cn 可达。本模块在**不改动调用方**的前提下，
把 baostock 模块的常用查询函数替换为基于腾讯/新浪的等价实现，返回同构的 ResultData
（error_code / error_msg / fields / next() / get_row_data() / get_data()）。

已知差异（务必知悉）：
```

类：
- `WafBlocked`（L57，基类 ['ConnectionError']）方法：
- `ShimResult`（L79，基类 ['object']）方法：__init__, next, get_row_data, get_data
- `_LoginResult`（L98，基类 ['object']）方法：

顶层函数：
- `_is_broken(url)` @L61
- `_mark_broken(url)` @L71
- `reset_breakers()` @L75
- `_throttle()` @L103
- `_retries()` @L111
- `_get(url, params, headers)` @L115
- `_tx_code(bs_code)` @L139
- `_tx_fetch(url, tx_code, period, adj, s, e)` @L143
- `_sina_daily(tx_code, s, e)` @L165
- `_resample(daily, freq)` @L182
- `_is_index(tx)` @L198
- `_fetch_kline(tx_code, freq, adj, start, end)` @L202
- `_disk_cache_on()` @L239
- `_tx_kline(tx_code, freq, adj, start, end)` @L244
- `_fmt(x)` @L262
- `query_history_k_data_plus(code, fields, start_date, end_date, frequency, adjustflag)` @L268
- `_sina_name(sina_code)` @L306
- `query_stock_basic(code, code_name)` @L316
- `query_trade_dates(start_date, end_date)` @L328
- `_empty()` @L359
- `_empty_with(name)` @L371
- `install(force)` @L376
- `maybe_install_from_env()` @L399

### `src/data/calendar_client.py`

Docstring 开头：

```
预期事件日历数据源客户端（v0.8.7 预期管理 Phase 1）

数据源：
1. AKShare bond_zh_us_rate(start_date) - 中美国债收益率历史（东方财富，含中国10年期）
2. AKShare stock_report_disclosure(market, period) - 财报预约披露日历（巨潮资讯）
3. Baostock sh.000300 日K - 沪深300历史 close（point-in-time 安全）

缓存机制（TTL 差异化）：
```

类：
- `CalendarClient`（L51，基类 ['object']）方法：get_bond_yield_history, get_cn_10y_rate_series, get_index_close_history, get_stock_disclosure, clear_cache

顶层函数：
- `_is_disclosure_season()` @L27
- `current_disclosure_periods()` @L32

### `src/data/data_feeder.py`

Docstring 开头：

```
历史数据回放器 - 回测框架专用

从Baostock获取历史K线，对每个交易日重建完整的StockData（含技术指标+大盘数据）。
与akshare_client.calculate_indicators不同，本模块可以"回到过去"：
  - 输入截止日期 → 返回该日期的完整技术指标
  - 均线/RSI/MACD等基于截止日期前的历史数据计算
  - 大盘趋势也基于截止日期的指数数据判断
```

类：
- `DataFeeder`（L32，基类 ['object']）方法：__init__, load, iterate, get_date_count, get_kline_until, get_next_trading_day, get_open_price, _ensure_precomputed, _precompute_stock_columns, _precompute_index_columns, _precompute_timeframe_buckets, _build_timeframe_snapshot, _timeframe_snapshot_at, _build_stock_data, _get_index_at_date, _fetch_stock_kline, _fetch_index_kline, _safe_rolling, _calc_macd, _calc_rsi …(+4)

顶层函数：
- `_use_legacy_sma_indicators()` @L23

### `src/data/financial_data.py`

Docstring 开头：

```
baostock 季频财务接口 → 研究证据层窄适配（plan/fusion 影子批后续 + iteration2 R1）。

探查锚定（2026-09-26，tests/data_sources/probe_fin_pubdate.py + 贵州茅台 2023Q4/2024Q1 实测）：
- 五接口（query_profit/balance/cash_flow/operation/growth_data）均带 pubDate 官方公布日
  （2023Q4→2024-04-03；2024Q1→2024-04-27）——PIT 判据成立
- **数值口径实测**：货币字段为元（netProfit≈775 亿量级 ✓）；比例字段为**小数比值**
  （roeAvg 0.3618 = 36.18%——baostock 文档标 % 但实测非百分数，unit 一律登记"倍"，
  不做二次换算）；缺失值是空串 ""，映射 None（绝不补 0 假装存在）
```

类：
- `FinancialFieldDefinition`（L74，基类 ['BaseModel']）方法：
- `UnitDriftMapping`（L234，基类 ['BaseModel']）方法：

顶层函数：
- `field_definition(metric)` @L229
- `_hash_evidence(evidence)` @L264
- `_mapping_scope_state(m, fin)` @L309
- `apply_unit_drift_mapping(fin)` @L328
- `select_ended_quarters(as_of, n)` @L384
- `register_mapping_affected(store, mapping, affected_refs)` @L399
- `_to_baostock_code(stock_code)` @L414
- `_query_one(fn_name, bs_code, year, quarter, timeout)` @L423
- `_response_security_id(value, bs_code)` @L464
- `get_financial_quarterly(stock_code, year, quarter)` @L480
- `capture_quarterly_evidence(stock_code, year, quarter)` @L564

### `src/data/horizon_plans.py`

Docstring 开头：

```
PlanV2 持久化存储（plan/fusion F5/F7 登记项：HorizonPlan 侧挂对象落盘 + 用户确认流）。

设计（与 proposals.json 同款纪律）：
- ~/.muyun/horizon_plans.json：{version, plans: {"<code>:<HORIZON>": HorizonPlan}}——
  **每股每周期一份**（mid/long 正交，F5 硬约束：同股两套计划并存）；revision 递增；
  历史不删（ADR-F09）
- M5 同款指纹冲突拒绝：判据是**加载态快照** vs 磁盘（保存前内存已含本次修改，
  对比内存态永远失配——2026-09-26 审查修正）；写入被拒后 self._data 置 None 强制重读
```

类：
- `HorizonPlanStore`（L38，基类 ['object']）方法：__init__, _load, _save, corrupted, _key, read_snapshot, _parse, get, save, save_candidate, get_candidate, list_candidates, accept, is_accepted_version, get_accepted_ref, set_active_ref, get_active_ref, clear_active_ref, remove, list_plans

顶层函数：
- `_fingerprint(data)` @L32

### `src/data/industry_data.py`

Docstring 开头：

```
行业数据层 (v1, ISS-061) - chat 行业分析的结构化数据供给。

三层职责：
1. 产业链图谱（configs/industry_chains.yaml）：环节-公司-关键变量静态知识 + 持仓交叉定位
2. 动态数据（akshare 实测接口）：商品价格/现货基差/仓单/需求月度数据
3. 组装：build_industry_report 拼接"行业数据包"给 chat analyze_industry 工具

设计约束：
```

顶层函数：
- `_clean_query(query)` @L100
- `_fetch_with_timeout(fn, timeout)` @L107
- `_cached(key, fn)` @L127
- `load_chains()` @L155
- `save_auto_chain(name, graph)` @L177
- `graph_source(name)` @L222
- `_auto_graph_age_note(cfg)` @L228
- `list_graphs()` @L243
- `delete_auto_graph(name)` @L259
- `match_chain(query, chains)` @L281
- `_company_codes(chain_cfg)` @L307
- `match_commodity(query)` @L320
- `get_generic_commodity_section(query)` @L336
- `fetch_main_business(stock_code)` @L370
- `_lcs_len(a, b)` @L427
- `_resolve_board(query, scanner_engine)` @L439
- `_board_section(query, positions, scanner_engine)` @L488
- `build_generic_report(query, positions, scanner_engine, board)` @L558
- `_to_float(series)` @L609
- `format_daily(df, var)` @L616
- `format_spot(df, vars_needed)` @L653
- `format_inventory(df)` @L679
- `format_demand(dfs)` @L696
- `format_macro()` @L747
- `_spot_dates(n)` @L771
- `get_commodity_section(chain_cfg)` @L779
- `get_demand_section(chain_cfg, cache_key)` @L816
- `generic_demand_section(query)` @L851
- `format_chain_graph(name, chain_cfg, positions)` @L865
- `build_industry_report(query, positions, scanner_engine)` @L905
- `clear_cache()` @L964

### `src/data/models.py`

Docstring 开头：

```
数据模型定义 - Pydantic
```

类：
- `SignalType`（L8，基类 ['str', 'Enum']）方法：
- `MarketState`（L16，基类 ['str', 'Enum']）方法：
- `PositionAction`（L24，基类 ['str', 'Enum']）方法：
- `TradeLifecycle`（L68，基类 ['str', 'Enum']）方法：
- `TradePlan`（L85，基类 ['BaseModel']）方法：
- `StockData`（L167，基类 ['BaseModel']）方法：
- `StrategyState`（L269，基类 ['BaseModel']）方法：push_signal, update_stability, tick_cooldown, tick_reduce_protection, tick_min_hold, tick_add_protection
- `ExecutionConstraint`（L371，基类 ['BaseModel']）方法：
- `StrategyDecision`（L392，基类 ['BaseModel']）方法：
- `AIModifierResult`（L442，基类 ['BaseModel']）方法：
- `SkillSignal`（L481，基类 ['BaseModel']）方法：
- `DecisionTrace`（L501，基类 ['BaseModel']）方法：
- `DecisionResult`（L508，基类 ['BaseModel']）方法：
- `TradeRecord`（L542，基类 ['BaseModel']）方法：
- `DailySnapshot`（L557，基类 ['BaseModel']）方法：
- `BacktestResult`（L568，基类 ['BaseModel']）方法：
- `ScanCandidate`（L613，基类 ['BaseModel']）方法：
- `MarketEvent`（L631，基类 ['BaseModel']）方法：
- `DimensionScore`（L657，基类 ['BaseModel']）方法：
- `RankingResult`（L666，基类 ['BaseModel']）方法：
- `CalendarEvent`（L677，基类 ['BaseModel']）方法：
- `ExpectationOverdraw`（L696，基类 ['BaseModel']）方法：
- `SignalFinding`（L713，基类 ['BaseModel']）方法：

顶层函数：
- `infer_action_semantic(position_action, decision, reasons, trade_action)` @L34

### `src/data/net_guard.py`

Docstring 开头：

```
全局网络防护层（v0.8.9.1，ISS-088）：按源节流 + 失败熔断。

背景：项目此前各数据模块独立请求，无全局节奏控制——批量场景（l 多代码/la/
bz scan）对同一数据源的突发连发是触发反爬限流的主要形态。本模块提供两个
进程级原语，供数据调用点按"数据源 key"使用：

- RateLimiter：同 key 两次调用之间的最小间隔 + ±JITTER 随机抖动，
  打散请求节奏（固定 2^n 退避已有，这里补"请求前节流"）。
```

类：
- `RateLimiter`（L38，基类 ['object']）方法：__init__, wait
- `CircuitBreaker`（L78，基类 ['object']）方法：__init__, allow, record_success, record_failure

### `src/data/news_client.py`

Docstring 开头：

```
新闻数据获取客户端 - v0.8.0 AI Modifier配套

数据源：
1. AKShare stock_news_em(symbol) — 个股新闻（标题+内容+时间+来源）
2. AKShare stock_info_global_em() — 全球宏观快讯（标题+摘要+时间）

缓存机制：
- 个股新闻：同会话同一股票只抓一次（内存缓存）
```

类：
- `NewsClient`（L22，基类 ['object']）方法：configure, _news_disk_path, _news_disk_load, _news_disk_save, get_stock_news, get_macro_news, gather_news_for_analysis, format_news_for_ai, clear_cache

### `src/data/portfolio.py`

Docstring 开头：

```
持仓记录管理器 - 方案B（自动+手动混合）

功能：
1. 读取 portfolio.yaml → 初始化 StrategyState
2. 分析后记录观察量与建议（F1：不再把建议当持仓事实回写）
3. 用户确认实际成交（confirm_fill）才改变持仓
4. 支持手动添加/删除/列出持仓

```

类：
- `SaveResult`（L78，基类 ['NamedTuple']）方法：
- `PositionRecord`（L131，基类 ['object']）方法：__init__, quantity_held, weight_unknown, to_dict, from_dict
- `HoldingEntry`（L387，基类 ['object']）方法：
- `AccountContext`（L418，基类 ['object']）方法：
- `RequestAccountFacts`（L437，基类 ['object']）方法：__init__, read_failed, _ledger_quantity, projection_for, storage_key_for, trade_plan_for, _weight_for, context_for, holding_entries
- `PortfolioManager`（L718，基类 ['object']）方法：__init__, _load, _save, get_position, has_position, list_positions, get_total_position_ratio, account_nav, strategy_state_for, request_account_facts, to_strategy_state, add_position, remove_position, update_position_fields, attach_plan, _fresh_strategy_state, verify_holding, record_analysis_observation, record_proposal, _applied_fills …(+8)
- `PositionOpOutcome`（L1819，基类 ['object']）方法：
- `OverweightOpOutcome`（L1906，基类 ['object']）方法：

顶层函数：
- `_file_fingerprint(path)` @L89
- `_validate_ratio(value, field)` @L98
- `_validate_price(value, field)` @L112
- `_notice_legacy_unverified_once(stock_code)` @L121
- `_validate_projection_metadata(pos, raw)` @L272
- `_validate_trade_plan_metadata(plan)` @L315
- `_parse_source_time(raw)` @L334
- `_qualified_weight(quantity, price, price_as_of, nav, nav_as_of)` @L340
- `_normalize_stock_code(raw)` @L405
- `add_position_checked(pm, stock_code, name, price, ratio)` @L1839
- `remove_position_checked(pm, stock_code)` @L1878
- `activate_overweight_checked(pm, stock_code, basis)` @L1921

### `src/data/proposals.py`

Docstring 开头：

```
分析建议与成交确认记录（plan/fusion F1，DESIGN ADR-F03）：分析不写成交。

背景：旧 `PortfolioManager.update_from_strategy_decision` 把策略建议（目标仓位、
生命周期、清仓）整包当真实持仓回写——"建议已卖被当成实际已卖"（用户根本没卖，
系统却记成仓位 0 + 进入冷却期，还把 EXIT 意图吞掉 5 天）。F1 拆成三层：

1. 观察量（PortfolioManager.record_analysis_observation）：研究观察与信号历史；
   不动已确认数量/成本/开仓日期/lifecycle/冷却
```

类：
- `ProposalStatus`（L58，基类 ['str', 'Enum']）方法：
- `Proposal`（L68，基类 ['BaseModel']）方法：
- `FillRecord`（L89，基类 ['BaseModel']）方法：
- `FillResult`（L106，基类 ['NamedTuple']）方法：__bool__
- `ProposalStore`（L148，基类 ['object']）方法：__init__, _load, refresh, _save, _expire_stale, add_proposal, expire_pending, get_pending, list_pending, mark_confirmed, mark_rejected, record_fill, has_fill, count_recently_expired

顶层函数：
- `_file_fingerprint(path)` @L38
- `_atomic_write_json(path, data, indent)` @L117

### `src/data/research_snapshot.py`

Docstring 开头：

```
研究证据快照与时点（PIT）数据资格（plan/fusion F3 + iteration2 R1，DESIGN ADR-F05 + DATA_TRUST §1/§3）。

三件事：
1. **EvidenceRecord**：带完整时点语义的证据记录——published_at（来源公布）/available_at
   （系统可用）/fetched_at（本次抓取）三分立；period_end ≠ available；元/万元/亿元
   与累计/单季口径显式字段；来源 hash 与 revision 支持后发重述。R1 版本化扩展：
   knowledge_basis（历史版本可得性四级）/document_version_id/first_seen_at/
   version_available_at/timestamp_precision/provenance_evidence_ids +
```

类：
- `EvidenceRecord`（L48，基类 ['BaseModel']）方法：_norm_security_id, _aware_datetimes, pit_confident, content_fingerprint
- `RequiredEvidence`（L151，基类 ['BaseModel']）方法：
- `EvidenceEligibility`（L178，基类 ['BaseModel']）方法：
- `EvidenceSnapshot`（L246，基类 ['BaseModel']）方法：_aware_as_of, build, _content_hash, _avail_key, latest, revisions_of, qualify, _normalized_value_key, _has_true_conflict, _is_stale

顶层函数：
- `assess_evidence_eligibility(record)` @L186
- `normalize_amount(value, unit, target)` @L497
- `_quarter_index(period_end)` @L509
- `_derivation_lineage_guard(records, op)` @L522
- `_derive_version_provenance(records)` @L546
- `derive_single_quarter_from_cumulative(prev, curr)` @L565
- `derive_ttm_from_single_quarters(records)` @L640
- `screen_semantic_anomalies(records)` @L711
- `_now_aware()` @L762
- `_hash_content(content)` @L766
- `market_bar_record(security_id, bar, source_uri, adjust)` @L774
- `forecast_record(security_id, forecast)` @L819
- `announcement_record(security_id, ann, official_date)` @L851
- `financial_record(security_id, fin)` @L888
- `user_asserted_record(security_id, metric, value)` @L959
- `rag_method_record(doc_uri, excerpt, available_at)` @L991
- `fetch_announcement_evidence_live(security_id, official_only)` @L1015
- `fetch_forecast_evidence_live(security_id)` @L1032

### `src/data/research_store.py`

Docstring 开头：

```
研究数据最小存储（plan/fusion iteration2 R1，DATA_TRUST §5）。

复用现有 JSON/JSONL + 原子写纪律，首版不引入消息队列/图数据库/分布式工作流：

    <research_dir>/raw/<sha256>.json                 原始响应/正文与采集元数据；写入一次不可覆盖
    <research_dir>/observations/<YYYY-MM-DD>.jsonl   观测索引；引用原件 hash 而非重复大正文
    <research_dir>/snapshots/<snapshot_id>.json      截止时点清单、版本、拒收原因；写一次
    <research_dir>/invalidations.jsonl               数据纠错/源撤销与受影响对象（追加式）
```

类：
- `ResearchStore`（L61，基类 ['object']）方法：__init__, save_cash_material_bytes, load_cash_material_bytes, list_cash_material_receipts, list_cash_numeric_proofs, list_cash_source_checks, archive_raw, raw_path, load_raw, append_observation, query_observations, has_quarter_evidence, save_original_verification, list_original_verifications, save_snapshot_manifest, append_invalidation, list_invalidations
- `AssessmentStore`（L331，基类 ['object']）方法：__init__, assessment_id_of, save, load
- `IndustryMembership`（L434，基类 ['BaseModel']）方法：strict_eligible_at

顶层函数：
- `_atomic_write_jsonl_append(path, record)` @L39
- `_atomic_write_json(path, payload)` @L47
- `industry_membership_from_current(security_id, industry_id)` @L468

### `src/data/robust_fetch.py`

Docstring 开头：

```
免费第三方数据源的稳健调用层：短超时 + 有限重试退避 + 磁盘「最近一次成功」缓存（TTL + 过期兜底）。

背景：同花顺概念板块 / stock_zyjs_ths / stock_individual_info_em 等免费接口夜间常超时或
返回非 JSON（JSONDecodeError），导致笨总评分维度全部降级。本模块：
- fresh：缓存未过 TTL 直接返回（不打网络）
- 否则调用 fn（每次硬超时 timeout 秒，失败按 backoff 退避重试 retries 次）
- 成功 → 写盘（pickle）；失败 → 返回过期但未超 stale_max 的旧值，并标 stale
- 都没有 → None（不编造数据）
```

顶层函数：
- `cache_dir()` @L34
- `_path(name, key)` @L41
- `_load(name, key)` @L47
- `_save(name, key, value)` @L69
- `_is_empty(v)` @L91
- `_call_timeout(fn, timeout)` @L103
- `robust_call(name, key, fn)` @L107
- `_http_get(url, timeout)` @L147
- `_mkt(code)` @L154
- `_num(x)` @L158
- `tencent_quote_fundamentals(code)` @L166
- `_strip_html(h)` @L181
- `sina_corp_info(code)` @L186
- `sina_industry_concepts(code)` @L200

### `src/data/source_check.py`

Docstring 开头：

```
数据源连通性体检工具（ISS-043）

一键批量测试所有金融数据源 + AI 接口的连通性，输出结构化结果。
用途：
1. 开发时调任何数据源前先 `check_all_sources()` 验证前提（落实 LRN-20260619-001）
2. 用户网络异常时自检定位「哪个源挂了」
3. REPL/CLI 命令 `bz --check` / `check sources` 调用展示

```

顶层函数：
- `_windows_cert_trusted_for_tls_server_auth(trust)` @L49
- `_der_to_pem(der_bytes)` @L63
- `_load_windows_cert_pems(enum_certificates)` @L69
- `fix_curl_ssl_paths()` @L89
- `_disable_proxy()` @L127
- `_classify_error(err_str)` @L133
- `_probe(label, fn)` @L153
- `_probe_t(label, fn, timeout)` @L168
- `check_all_sources(code)` @L194
- `format_report(result)` @L434

### `src/data/timeout_call.py`

Docstring 开头：

```
单次超时调用：三个数据源包装器共用（T05-B）；并行版见 run_parallel_with_deadline（T05-D）。

契约：
- `fn` 在独立 daemon 线程执行；调用方最多等待 `timeout` 秒。
- `timeout` 为 None 时无限等待；负数或 NaN 预算按 0 处理，立即抛
  `TimeoutError`（与旧 `Future.result` 行为一致）；正常正数预算不变。
- 到点抛 `TimeoutError`；worker 可能继续运行，迟到结果只进本次调用的队列并被丢弃。
- 正常完成时原样返回 `fn` 的返回值，`None` 是合法值，不是哨兵。
```

类：
- `_AbandonStack`（L29，基类 ['object']）方法：__init__, snapshot, install, clear, is_abandoned
- `ParallelTimeout`（L103，基类 ['TimeoutError']）方法：__init__

顶层函数：
- `is_call_abandoned()` @L52
- `call_with_timeout(fn)` @L61
- `run_parallel_with_deadline(fns)` @L112

### `src/scanner/__init__.py`

Docstring 开头：

```
Scanner模块 - 全市场技术面扫描
```

### `src/scanner/market_cache.py`

Docstring 开头：

```
全市场行情数据缓存 - Scanner基础设施

核心职责：
1. 获取全市场A股/ETF行情数据（efinance批量接口）
2. 内存缓存 + TTL过期策略
3. 行业板块 / 概念板块数据缓存
4. 盘中/盘后/非交易日区分

```

类：
- `MarketCache`（L229，基类 ['object']）方法：__init__, _without_proxy, _snapshot_quality_ok, _accept_snapshot, get_all_stocks, _fetch_sina_market, _normalize_sina_columns, _fetch_efinance_market, _normalize_efinance_columns, get_all_etfs, _get_ths_board_stocks_by_name, get_industry_boards, _board_stocks_fallback, get_stocks_by_industry, get_concept_boards, get_stocks_by_concept, is_trading_hours, _is_expired, refresh, get_cache_status

顶层函数：
- `_disk_key(key)` @L50
- `_disk_enabled()` @L56
- `_cache_age(timestamp)` @L68
- `_within_ttl(timestamp, ttl)` @L85
- `_disk_load(key)` @L90
- `_disk_save(key, data)` @L106
- `_live_cache_write_allowed()` @L141
- `_get_sina_market_url()` @L147
- `_retry_akshare(func, max_retries, base_delay)` @L169

### `src/scanner/scanner_engine.py`

Docstring 开头：

```
Scanner引擎 - 全市场技术面初筛 + 深度分析调度

工作流程：
1. 加载 scan_rules.yaml（YAML声明式规则）
2. 通过 MarketCache 获取全市场行情数据
3. 执行全局排除（ST/停牌/北交所等）
4. 执行行业板块过滤（可选）
5. 执行技术面初筛（ScannerFilter，基于行情数据）
```

类：
- `_KlineBudgetExceeded`（L38，基类 ['RuntimeError']）方法：
- `ScannerEngine`（L42，基类 ['object']）方法：__init__, _get_orchestrator, _init_match_client, quick_scan, deep_analyze, get_available_rules, resolve_rule_name, get_industry_list, get_concept_list, resolve_market_theme, _resolve_market_theme_direct, _split_market_query, _find_board_candidates, _resolve_market_theme_with_ai, _load_rules, _apply_market_theme_filter, _alt_theme_filter, _resolve_industry_names, _resolve_concept_names, _resolve_board_names …(+6)

### `src/scanner/scanner_filter.py`

Docstring 开头：

```
声明式扫描过滤器 - Scanner初筛

与Skill Engine的CONDITION_REGISTRY独立：
- Skill Engine: 作用于StockData（含技术指标），52个条件
- ScannerFilter: 作用于DataFrame行情行（仅实时行情字段），field/op/value三元组

原因：Scanner初筛只有行情数据，没有K线和技术指标。
```

类：
- `ScannerFilter`（L18，基类 ['object']）方法：apply, _apply_single, validate_filters, validate_excludes, apply_global_exclude

### `src/rag/__init__.py`

Docstring 开头：

```
RAG子系统 - 检索增强生成 (v0.8.1)

核心原则：RAG是信息增强组件，不参与交易决策。

架构：
  用户查询/新闻/事件
        ↓
   Embedding模块（BGE中文模型）
```

### `src/rag/context.py`

Docstring 开头：

```
RAG上下文构建 - 检索结果→结构化上下文 (v0.8.1)

将检索到的策略文档格式化为AI可用的上下文文本，
注入到不同接入点的prompt中。
```

顶层函数：
- `build_chat_context(retrieval_result, max_length)` @L15
- `build_event_context(retrieval_result, event_type, max_length)` @L30
- `build_modifier_context(retrieval_result, stock_name, max_length)` @L79

### `src/rag/embedding.py`

Docstring 开头：

```
RAG嵌入层 - 文本向量化 (v0.8.1)

主力：SentenceEmbedder (BAAI/bge-small-zh-v1.5, 512维)
降级：TFIDFEmbedder (jieba + TF-IDF)

BGE模型使用说明：
- bge-small-zh-v1.5: 33MB, 512维向量, 中文优化
- 首次使用自动下载模型到 ~/.cache/huggingface/
```

类：
- `Embedder`（L103，基类 ['ABC']）方法：embed, embed_query, dimension
- `SentenceEmbedder`（L137，基类 ['Embedder']）方法：_set_hf_endpoint, __init__, _ensure_model, embed, embed_query, dimension
- `TFIDFEmbedder`（L302，基类 ['Embedder']）方法：__init__, _ensure_vectorizer, embed, embed_query, dimension

顶层函数：
- `_resolve_local_snapshot(model_name)` @L46
- `_apply_thread_cap()` @L78
- `create_embedder(provider, model_name)` @L399

### `src/rag/ingestion.py`

Docstring 开头：

```
RAG数据摄入 - 加载策略txt文件并分块 (v0.8.1)

数据流：原始txt → 清洗分块 → 元数据标注 → RAGDocument列表

分块策略：
- 每个txt文件按自然段落切分
- 段落长度300-800字
- 超长段落按句号二次切分
```

顶层函数：
- `_detect_series(filename)` @L103
- `_get_series_number(filename, series)` @L123
- `_get_chapter_number(filename)` @L142
- `_get_category(chapter)` @L157
- `_get_quantifiability(chapter)` @L167
- `_get_applicable_layers(chapter)` @L177
- `_lookup_range(mapping, num, default)` @L187
- `_resolve_metadata(filename, series, num, fallback_stem)` @L197
- `_is_flow_state_content(text)` @L239
- `_split_into_chunks(text, chunk_size, chunk_overlap, min_chunk_size)` @L247
- `_split_by_sentences(text, chunk_size, min_chunk_size, chunk_overlap)` @L324
- `load_strategy_files(knowledge_dir, chunk_size, chunk_overlap)` @L380
- `_process_single_file(file_path, chunk_size, chunk_overlap)` @L442

### `src/rag/models.py`

Docstring 开头：

```
RAG数据模型 - Pydantic定义 (v0.8.1)
```

类：
- `StrategyCategory`（L14，基类 ['str', 'Enum']）方法：
- `Quantifiability`（L22，基类 ['str', 'Enum']）方法：
- `RAGDocument`（L29，基类 ['BaseModel']）方法：chapter, category, quantifiability
- `RetrievalResult`（L61，基类 ['BaseModel']）方法：format_context

### `src/rag/reranker.py`

Docstring 开头：

```
RAG 二阶段重排器（P3-C，v0.8.9.0）

为什么需要：双塔向量检索（BGE bi-encoder）把 query 和 doc 各自独立编码成向量，
只比余弦相似度，query 与 doc 之间没有交互，精度有天花板。
交叉编码器（CrossEncoder）把 (query, doc) 拼成一个序列喂给模型逐对打分，
query-doc 全交互，排序质量显著更高。

代价：不能像向量那样预先算好 doc 侧，检索时必须对每对实时推理。
```

类：
- `Reranker`（L24，基类 ['object']）方法：__init__, is_available, _ensure_model, rerank

### `src/rag/retrieval.py`

Docstring 开头：

```
RAG检索层 - 混合检索（关键词+语义）(v0.8.1)

检索策略：
1. 语义检索：向量相似度（BGE模型），对自然语言查询效果好
2. 关键词检索：BM25/jieba分词匹配，对专业术语精准
3. 混合检索：RRF(Reciprocal Rank Fusion)融合两种得分

权重配置：
```

类：
- `KeywordRetriever`（L33，基类 ['object']）方法：__init__, index, search, _bm25_score
- `HybridRetriever`（L140，基类 ['object']）方法：__init__, index_documents, retrieve, _dispatch, _dispatch_raw, _rerank_result, _apply_diversity, _filter_by_layer, _keyword_retrieve, _semantic_retrieve, _hybrid_retrieve

### `src/rag/service.py`

Docstring 开头：

```
RAG Service - 统一入口 (v0.8.1)

整合 ingestion → embedding → store → retrieval → context 的完整流程。

使用方式：
  service = RAGService(config)
  service.initialize()  # 加载/构建索引
  result = service.retrieve("止损怎么设")
```

类：
- `RAGService`（L46，基类 ['object']）方法：__init__, initialize, _prepare_embedder, _get_embedder_metadata, _embedder_metadata_path, _save_embedder_metadata, _is_index_embedder_compatible, _try_load_index, _get_reranker, _create_retriever, retrieve, get_context, is_available, doc_count, _get_knowledge_fingerprint, _save_knowledge_fingerprint, _check_knowledge_changed

顶层函数：
- `get_rag_service(config, auto_initialize)` @L474
- `get_cli_rag_service()` @L516

### `src/rag/store.py`

Docstring 开头：

```
RAG向量存储层 - FAISS + numpy (v0.8.1)

主力：FAISSVectorStore (IndexFlatIP, 内积搜索)
降级：NumpyVectorStore (numpy余弦相似度)

L2归一化后的内积等价于余弦相似度，因此使用IndexFlatIP。
```

类：
- `VectorStore`（L45，基类 ['ABC']）方法：add, query, save, load, size
- `FAISSVectorStore`（L92，基类 ['VectorStore']）方法：__init__, add, _drop_docs_by_ids, query, save, load, get_doc_by_id, size
- `NumpyVectorStore`（L311，基类 ['VectorStore']）方法：__init__, add, query, save, load, get_doc_by_id, size

顶层函数：
- `_faiss_path_call(file_path, fn)` @L23
- `create_vector_store(prefer_faiss)` @L433

### `src/rag/userdict.py`

Docstring 开头：

```
jieba 自定义词典统一加载（v0.8.9.0，修复 P2-C）

背景：此前全 src 无任何 load_userdict/add_word 调用，jieba 用默认词典分词，
"打板/低吸/气宗/剑宗/笨总"等领域词会被切碎，导致：
- KeywordRetriever 关键词召回对领域术语失灵
- TFIDFEmbedder 的 TF-IDF 特征被切碎稀释

本模块提供幂等的 load_userdict()，所有使用 jieba 分词的入口（检索层/嵌入层）
```

顶层函数：
- `load_userdict()` @L27

### `src/scanner/event_rules.yaml`

全文已读。内容概要：规则配置 YAML。

### `src/scanner/scan_rules.yaml`

全文已读。内容概要：规则配置 YAML。
