# LEDGER：src/core 顶层全量审计

- 审计时间：2026-11-08 20:42 Asia/Hong_Kong
- HEAD：`dbbca69ae86ef8eea9691e1ca0c5d358eaa979d7`（短写 `dbbca69`）
- 范围：仅 `src/core/*.py` 顶层 38 个文件；**不含** benzong / entry_exit / exit_signals / expectation / fear_index / trade_plan 子包
- 读法：本机打开每个文件全部字节，按物理行（含空行）计数；sha256 前 16 位校验
- 对照：`_INVENTORY.md` 的行数是 PowerShell Measure-Object -Line（偏非空行口径）；下表「非空行」作对照，**以本机物理行为准**
- 结论：38/38 已读=是；全部可 ast.parse

| # | 文件 | 已读 | 本机物理行 | 非空行(对照) | bytes | sha256前16 | 顶层类 | 顶层函数 |
|---:|---|:---:|---:|---:|---:|---|---:|---:|
| 1 | `__init__.py` | 是 | 1 | 1 | 26 | `372fad39869ee423` | 0 | 0 |
| 2 | `ai_model.py` | 是 | 167 | 131 | 8316 | `efa038c191fcb950` | 0 | 5 |
| 3 | `ai_modifier.py` | 是 | 637 | 530 | 26926 | `0577b025873d720b` | 1 | 0 |
| 4 | `analysis_service.py` | 是 | 252 | 233 | 13228 | `b777bb568a12018e` | 0 | 1 |
| 5 | `backtest_engine.py` | 是 | 1271 | 1120 | 62993 | `c6f2ca3193000be0` | 2 | 0 |
| 6 | `backtest_reporter.py` | 是 | 958 | 843 | 42360 | `f98b676fb7cd56b4` | 0 | 34 |
| 7 | `backtest_validator.py` | 是 | 765 | 687 | 35108 | `bfbae8a2c13b44cb` | 0 | 24 |
| 8 | `bias_auditor.py` | 是 | 233 | 196 | 8888 | `1e087dc764ed4204` | 2 | 0 |
| 9 | `candidate_pool.py` | 是 | 374 | 321 | 18474 | `947ae420036e9a11` | 5 | 6 |
| 10 | `cash_industry_qualification.py` | 是 | 146 | 130 | 7107 | `ed981cb4e3fc99d1` | 1 | 6 |
| 11 | `cash_material_intake.py` | 是 | 440 | 405 | 25280 | `f2c904513347d76c` | 1 | 14 |
| 12 | `cash_numeric_verification.py` | 是 | 454 | 415 | 24544 | `60266837ea9422b4` | 0 | 18 |
| 13 | `cash_observations.py` | 是 | 435 | 402 | 24122 | `5720b0ab57e864b0` | 5 | 8 |
| 14 | `cash_source_qualification.py` | 是 | 409 | 383 | 22889 | `077a4c016ad28917` | 1 | 11 |
| 15 | `claim_extraction.py` | 是 | 1140 | 1012 | 65806 | `b48f9cbbb6352ea2` | 10 | 20 |
| 16 | `claim_llm_extractor.py` | 是 | 239 | 219 | 11919 | `25892df03d509c4e` | 1 | 2 |
| 17 | `decision_contract.py` | 是 | 521 | 428 | 29287 | `bc10dd01ca59608d` | 14 | 4 |
| 18 | `decision_engine.py` | 是 | 1108 | 987 | 59001 | `c422446776d6034d` | 2 | 2 |
| 19 | `decision_policy.py` | 是 | 408 | 360 | 27052 | `4d192dfae6761cc5` | 3 | 3 |
| 20 | `event_layer.py` | 是 | 1016 | 849 | 45460 | `e034279c47876452` | 1 | 0 |
| 21 | `execution_layer.py` | 是 | 269 | 228 | 12259 | `04b9c7d6b584c075` | 2 | 0 |
| 22 | `experiment.py` | 是 | 628 | 541 | 37628 | `55b62b409f6487d7` | 12 | 5 |
| 23 | `factor_compute.py` | 是 | 270 | 234 | 16241 | `bd54c24d5ba6cdec` | 1 | 9 |
| 24 | `factor_registry.py` | 是 | 277 | 260 | 18673 | `129dc7a316ca3016` | 1 | 2 |
| 25 | `orchestrator.py` | 是 | 781 | 710 | 49517 | `23f84dd474bd8b00` | 1 | 3 |
| 26 | `plan_guard.py` | 是 | 324 | 284 | 19179 | `e0ccf18e05093513` | 1 | 6 |
| 27 | `portfolio_policy.py` | 是 | 251 | 207 | 13255 | `84e13613ea7bc454` | 6 | 1 |
| 28 | `ranking_layer.py` | 是 | 424 | 348 | 15747 | `e5cb19722929e985` | 1 | 0 |
| 29 | `research.py` | 是 | 500 | 423 | 27314 | `cbcddc718fd5b90c` | 7 | 12 |
| 30 | `research_application.py` | 是 | 815 | 757 | 47926 | `6931b1ce99ab0b28` | 2 | 3 |
| 31 | `research_service.py` | 是 | 616 | 557 | 34327 | `6ccb7b87ae9dd3bc` | 2 | 12 |
| 32 | `review.py` | 是 | 123 | 102 | 5084 | `a5b864388eb13ad9` | 0 | 7 |
| 33 | `runtime.py` | 是 | 37 | 30 | 1576 | `4c6081a3b64ffed7` | 0 | 1 |
| 34 | `shadow_diff.py` | 是 | 1277 | 1165 | 76256 | `1aef9a7cc83124fa` | 2 | 20 |
| 35 | `skill_engine.py` | 是 | 836 | 733 | 40190 | `766b70c349d8171b` | 3 | 0 |
| 36 | `source_time.py` | 是 | 72 | 64 | 3272 | `fb93f93d45919548` | 0 | 2 |
| 37 | `strategy_layer.py` | 是 | 1272 | 1124 | 63357 | `51061ac18cd4c8a5` | 1 | 0 |
| 38 | `tech_context.py` | 是 | 391 | 322 | 14187 | `f2d24ee4aed032b0` | 1 | 0 |

合计：38 个文件，物理行 20137，字节 1054774。

## 读完证据

- 每个文件 read_bytes → UTF-8 解码 → ast.parse 成功
- 逐行 splitlines(True) 的字符长度之和等于原文长度（防截断）
- 结构化结果：同目录 `_core_root_fullscan.json`（辅助材料）

## 顶层互相 import（core 根文件互引）

- `ai_modifier.py` → `ai_model`, `tech_context`
- `analysis_service.py` → `decision_contract`
- `backtest_engine.py` → `bias_auditor`, `execution_layer`, `orchestrator`
- `backtest_validator.py` → `orchestrator`
- `cash_industry_qualification.py` → `cash_material_intake`
- `cash_observations.py` → `decision_contract`
- `cash_source_qualification.py` → `cash_material_intake`
- `claim_extraction.py` → `decision_contract`
- `claim_llm_extractor.py` → `claim_extraction`
- `decision_policy.py` → `decision_contract`, `research`
- `event_layer.py` → `ai_model`
- `execution_layer.py` → `decision_contract`, `source_time`
- `orchestrator.py` → `decision_engine`, `execution_layer`, `skill_engine`, `strategy_layer`
- `research.py` → `decision_contract`
- `research_application.py` → `research_service`
- `research_service.py` → `claim_extraction`, `decision_contract`, `research`
- `shadow_diff.py` → `source_time`
- `strategy_layer.py` → `decision_engine`

## 懒加载里摸到的跨层粘连（摘要）

- backtest_engine → benzong.rule_scorer / trade_plan（子包，不在本片正式范围，但顶层回测会摸到）
- orchestrator → ai_modifier / event_layer / entry_exit / exit_signals / plan_guard / analysis_service（装配中心）
- event_layer → news_client / MarketCache / baostock_session（数据和扫描）
- research_application → cash_* 全家桶 + financial_data + factor_compute + decision_policy + shadow_diff
- shadow_diff → decision_policy / analysis_service / research_service / account_service / horizon_plans
- plan_guard → trade_plan.conditions / strategy_layer / source_time
- decision_engine → source_time（评估时点资格）
- cash_* 彼此交叉：material_intake ↔ numeric_verification ↔ source_qualification ↔ industry ↔ observations

## 齐全性

- `_INVENTORY.md` 中 src/core 顶层条目：38
- 本机 glob `src/core/*.py`：38
- LEDGER：38/38 已读=是 → **齐全**

