# LEDGER-shell — 入口与交互壳全量审计台账

本机 HEAD：**dbbca69**
审计范围：start.py / start_tui.py / start_web.py / src/config.py / src/__init__.py / src/cli/** / src/tui/** / src/web/** / src/chat/**
行数口径：本机实测非空行（PowerShell `Measure-Object -Line` 同口径）；括号内为物理行（含空行）。
规则：范围内每个 `.py` 整文件读完才标「已读=是」。缺一文件本台账不算完。

| # | 已读 | 非空行 | 物理行 | 路径 | 主要符号 | 依赖摘要 |
|---:|:---:|---:|---:|---|---|---|
| 1 | 是 | 3282 | 3616 | `start.py` | VERSION, find_python, show_banner, _display_width, show_help, _is_stock_code, _resolve_index_arg, _iter_code_pieces_raw, _iter_code_pieces, _extract_codes, _distinct_code_pieces, _parse_budget_seconds, _BUDGET_HELP, _BUDGET_SCOPE, _SCAN_MARKET_BUDGET_SCOPE, _SCAN_MARKET_BUDGET_INVALID, _BUDGET_HINT, _SCAN_BUDGET_HINT …共71 | cli→src.cli.main, src.cli.plain_errors, src.cli.session_state; chat→src.chat.agent; core→src.core.backtest_engine, src.core.benzong, src.core.exit_signals; data→src.data.akshare_client, src.data.industry_data, src.data.portfolio, src.data.source_check; scanner→src.scanner.scanner_engine |
| 2 | 是 | 22 | 29 | `start_tui.py` | （无顶层 def/class，仅导入或常量） | tui→src.tui.app; data→src.data.source_check |
| 3 | 是 | 27 | 34 | `start_web.py` | （无顶层 def/class，仅导入或常量） | web→src.web.app; data→src.data.source_check |
| 4 | 是 | 58 | 71 | `src/config.py` | _ROOT, PROJECT_ROOT, _DEFAULT_PATH, _LOCAL_PATH, resolve_under_root, _deep_merge, load_config | 无项目内依赖（仅标准库/第三方或空） |
| 5 | 是 | 8 | 10 | `src/__init__.py` | （无顶层 def/class，仅导入或常量） | data→src.data.bs_shim |
| 6 | 是 | 1 | 1 | `src/cli/__init__.py` | （无顶层 def/class，仅导入或常量） | 无项目内依赖（仅标准库/第三方或空） |
| 7 | 是 | 133 | 154 | `src/cli/action_view.py` | VERDICT_EXIT, VERDICT_REDUCE, VERDICT_ADD, VERDICT_OPEN, VERDICT_HOLD, VERDICT_WAIT, VERDICT_REVIEW, _ACTION_CN, terminal_verdict, action_headline, render_action_card | 无项目内依赖（仅标准库/第三方或空） |
| 8 | 是 | 306 | 332 | `src/cli/evidence.py` | _STATE_DIR, _EVIDENCE_FILE, _REPORT_DIR, record_evidence, _write_card, list_diffable, load_evidence, _diff_records, diff_evidence | cli→src.cli.action_view |
| 9 | 是 | 6163 | 6764 | `src/cli/main.py` | normalize_stock_code, load_config, apply_ai_overrides, create_sample_data, _cli_rag, analyze_interactive, analyze_json, display_result, analyze_portfolio, class LiveOutcome{}, _live_stock_config_copy, analyze_live, _print_daily_research_view, _render_daily_research_view, run_backtest, run_batch_validation, display_backtest_result, _try_attach_trade_plan …共74 | config→src.config.load_config; cli→src.cli.action_view, src.cli.evidence, src.cli.plain_errors, src.cli.session_state, src.cli.today_service; chat→src.chat.agent; core→src.core.ai_model, src.core.analysis_service, src.core.backtest_engine, src.core.backtest_reporter, src.core.backtest_validator, src.core.benzong, src.core.decision_contract, src.core.decision_policy, src.core.event_layer, src.core.exit_signals, src.core.expectation, src.core.fear_index, src.core.research, src.core.research_application, src.core.research_service, src.core.review, src.core.runtime, src.core.shadow_diff, src.core.trade_plan; data→src.data.account_service, src.data.akshare_client, src.data.financial_data, src.data.horizon_plans, src.data.industry_data, src.data.models, src.data.portfolio, src.data.research_store, src.data.source_check; scanner→src.scanner.scanner_engine, src.scanner.scanner_filter; rag→src.rag.service |
| 10 | 是 | 258 | 279 | `src/cli/plain_errors.py` | WARNING_PATTERNS, translate, class PlainLanguageFilter{filter}, install, drain_new, render_summary | 无项目内依赖（仅标准库/第三方或空） |
| 11 | 是 | 956 | 1089 | `src/cli/session_state.py` | _STATE_DIR, _LAST_SCAN_FILE, _SCAN_HISTORY_FILE, _DEEP_ANALYZED_FILE, DEEP_ANALYZED_COMPLETE, _REPORT_DIR, _STALE_MINUTES, _atomic_write_json, class ScanSaveResult{__bool__}, save_last_scan, append_scan_history, _read_scan_history_rows, get_scan_history, _valid_last_scan, get_last_scan, resolve_index, last_scan_count, _stale_warning …共67 | core→src.core.benzong |
| 12 | 是 | 254 | 280 | `src/cli/today_service.py` | _ACTION_CN, class TodayCard{}, class TodayView{needs_action_count}, build_today_view, render_today | data→src.data.portfolio |
| 13 | 是 | 1 | 1 | `src/tui/__init__.py` | （无顶层 def/class，仅导入或常量） | 无项目内依赖（仅标准库/第三方或空） |
| 14 | 是 | 313 | 338 | `src/tui/app.py` | class MuyunTUI{__init__,compose,on_mount,_init_engines,action_scan,action_analyze,_analyze_work,action_add_pos…} | config→src.config.load_config; chat→src.chat.tools; data→src.data.akshare_client, src.data.models, src.data.portfolio |
| 15 | 是 | 1 | 1 | `src/web/__init__.py` | （无顶层 def/class，仅导入或常量） | 无项目内依赖（仅标准库/第三方或空） |
| 16 | 是 | 375 | 428 | `src/web/app.py` | _init_engines, _scan_work, _analyze_work, _backtest_work, index, ping, scan, scan_status, analyze, analyze_status, backtest, backtest_status, pos_add, pos_list, events, calendar, reports, _bz_work …共20 | config→src.config.load_config; cli→src.cli.main; web→src.web.tasks; chat→src.chat.tools; core→src.core.backtest_engine, src.core.benzong, src.core.expectation; data→src.data.akshare_client, src.data.models, src.data.news_client, src.data.portfolio |
| 17 | 是 | 58 | 70 | `src/web/tasks.py` | _DONE_TTL_SECONDS, _prune_done_tasks_locked, start_task, get_task | 无项目内依赖（仅标准库/第三方或空） |
| 18 | 是 | 3 | 5 | `src/chat/__init__.py` | （无顶层 def/class，仅导入或常量） | chat→src.chat.agent |
| 19 | 是 | 28 | 35 | `src/chat/__main__.py` | main | config→src.config.load_config; chat→src.chat.agent |
| 20 | 是 | 889 | 1002 | `src/chat/agent.py` | DEFAULT_MAX_HISTORY, DEFAULT_MAX_TOOL_ROUNDS, DEFAULT_MAX_RESULT_LENGTH, DEFAULT_MAX_TOKENS, CHAT_REPORT_DIR, DEFAULT_SESSION_PERSIST, DEFAULT_MAX_FAILED_ROUNDS, DEFAULT_CONTEXT_BUDGET_RATIO, DEFAULT_KEEP_RECENT_TOOL_RESULTS, _FAKE_TOOL_CALL_RE, _FOLDED_MARK, class ChatAgent{__init__,hard_tool_round_limit,_init_ai_client,_should_pass_temperature,_build_params,_call_api,_call_api_stream,_trim_messages…}, _offer_session_resume, run_chat_repl | chat→src.chat.prompts, src.chat.session_store, src.chat.tools; core→src.core.ai_model |
| 21 | 是 | 239 | 274 | `src/chat/formatter.py` | format_industry_list, format_basic_quote, format_analysis_result, format_scan_result, format_portfolio, format_news | cli→src.cli.action_view |
| 22 | 是 | 392 | 407 | `src/chat/prompts.py` | CHAT_SYSTEM_PROMPT, TOOL_DEFINITIONS | 无项目内依赖（仅标准库/第三方或空） |
| 23 | 是 | 177 | 206 | `src/chat/session_store.py` | SESSION_FILE_VERSION, _VALID_ROLES, class SessionStore{__init__,dir,current_path,current_exists,save,peek,load,_read_current…} | 无项目内依赖（仅标准库/第三方或空） |
| 24 | 是 | 1314 | 1495 | `src/chat/tools.py` | TOOL_ERROR_MARK, _normalize_code, init_engines, shutdown_engines, search_stocks_by_sector, _get_stock_data_with_timeout, _split_codes_arg, analyze_stock, _analyze_stock_single, scan_market, get_portfolio, get_news, TOOL_REGISTRY, search_knowledge, _industry_account_view, analyze_industry, get_main_business, save_chain_graph …共41 | cli→src.cli.evidence, src.cli.main, src.cli.plain_errors, src.cli.session_state; chat→src.chat.formatter; core→src.core.analysis_service, src.core.fear_index, src.core.runtime, src.core.shadow_diff, src.core.trade_plan; data→src.data.akshare_client, src.data.baostock_session, src.data.industry_data, src.data.models, src.data.news_client, src.data.portfolio; scanner→src.scanner.scanner_engine; rag→src.rag.context, src.rag.service |

## 汇总

- 文件数：**24**（应有 24，实际 24）
- 非空行合计：15258
- 物理行合计：16921
- 全部已读：是
- SHA16（防串版）：见各文件 `_shell_ast.json`

## 按文件补注（读完后的要点，不是抽样）

### `start.py`

- 已读：是；非空行 3282；物理行 3616；sha256前16=`f05023444c529697`
- 要点：交互 REPL 总入口。parse_input 吐出约 43 种 mode；run_cli 按 mode 调 src.cli.main 里的业务函数。T04 抽出的 _dispatch_*（pos/benzong/live/scan/observe/ops/fusion/backtest）都在本文件。笨总扫描 run_benzong_scan 也在这里直接碰 scanner/benzong。带命令行参数时代理给 src.cli.main。

### `start_tui.py`

- 已读：是；非空行 22；物理行 29；sha256前16=`3a26c5ccc3d16aea`
- 要点：薄启动器：修 SSL 路径后起 MuyunTUI。

### `start_web.py`

- 已读：是；非空行 27；物理行 34；sha256前16=`249f1fb28ba24861`
- 要点：薄启动器：修 SSL 路径后起 Flask app。

### `src/config.py`

- 已读：是；非空行 58；物理行 71；sha256前16=`602385c39c3ab3a5`
- 要点：配置加载唯一实现（ADR-02）。resolve_under_root + settings.yaml/local 深合并。cli.main.load_config 只是兼容出口。

### `src/__init__.py`

- 已读：是；非空行 8；物理行 10；sha256前16=`9c46ef6906309a8f`
- 要点：包初始化时可能装 baostock shim（maybe_install_from_env）。

### `src/cli/__init__.py`

- 已读：是；非空行 1；物理行 1；sha256前16=`a1da985cbc95d21c`
- 要点：空包标记。

### `src/cli/action_view.py`

- 已读：是；非空行 133；物理行 154；sha256前16=`0928942490ce1469`
- 要点：终态行动判定 + 行动卡人话。CLI/chat 共用文案锚点。

### `src/cli/evidence.py`

- 已读：是；非空行 306；物理行 332；sha256前16=`ffd9003a9a22d2c3`
- 要点：深分析证据 JSONL + 人话卡落盘；diff 对比纯函数。

### `src/cli/main.py`

- 已读：是；非空行 6163；物理行 6764；sha256前16=`e0987bfcd0a8802e`
- 要点：CLI 引擎本体（非空约 6163 行）。analyze_live/scan_market/manage_positions/doctor/diff/today/shadow/plan2/research/backtest 等实现都在这。独立 argparse 入口 main()。被 start.run_cli、web、chat.tools 反向调用。

### `src/cli/plain_errors.py`

- 已读：是；非空行 258；物理行 279；sha256前16=`49c3f8a57c45c4ea`
- 要点：logging 过滤器：技术告警翻成人话并汇总。

### `src/cli/session_state.py`

- 已读：是；非空行 956；物理行 1089；sha256前16=`965e361205d4a247`
- 要点：会话落盘：last_scan、scan_history、deep_analyzed、watch、batch_tasks、live 预算/配置指纹。写盘规则多，测试敏感。

### `src/cli/today_service.py`

- 已读：是；非空行 254；物理行 280；sha256前16=`023397d6c0302f05`
- 要点：today 视图纯读取：持仓事实→行动卡，零网络。

### `src/tui/__init__.py`

- 已读：是；非空行 1；物理行 1；sha256前16=`5b282115ed0c8f86`
- 要点：空包标记。

### `src/tui/app.py`

- 已读：是；非空行 313；物理行 338；sha256前16=`177dffe8317bd1b2`
- 要点：Textual TUI。扫描/分析/加仓；引擎初始化复用 chat.tools。

### `src/web/__init__.py`

- 已读：是；非空行 1；物理行 1；sha256前16=`7a587aabc8b09e71`
- 要点：空包标记。

### `src/web/app.py`

- 已读：是；非空行 375；物理行 428；sha256前16=`46e37807115f0d04`
- 要点：Flask：scan/analyze/backtest/pos/events/calendar/reports/bz + 任务轮询。后台线程跑核心。

### `src/web/tasks.py`

- 已读：是；非空行 58；物理行 70；sha256前16=`6c06e5ba27aafe45`
- 要点：内存任务表 start_task/get_task，带完成 TTL。

### `src/chat/__init__.py`

- 已读：是；非空行 3；物理行 5；sha256前16=`309201d8f6806034`
- 要点：导出 ChatAgent。

### `src/chat/__main__.py`

- 已读：是；非空行 28；物理行 35；sha256前16=`b690892b2c0c1818`
- 要点：python -m src.chat 入口，进 REPL。

### `src/chat/agent.py`

- 已读：是；非空行 889；物理行 1002；sha256前16=`6268b04047a446f9`
- 要点：ChatAgent：function calling 循环、流式、上下文护栏、会话落盘/恢复。

### `src/chat/formatter.py`

- 已读：是；非空行 239；物理行 274；sha256前16=`1feb05422adbbe73`
- 要点：分析结果/扫描/持仓/新闻纯文本格式化；借用 action_view。

### `src/chat/prompts.py`

- 已读：是；非空行 392；物理行 407；sha256前16=`10f2b64cbcbb423f`
- 要点：CHAT_SYSTEM_PROMPT + TOOL_DEFINITIONS（15 个工具 schema）。

### `src/chat/session_store.py`

- 已读：是；非空行 177；物理行 206；sha256前16=`a6232fb868a772bf`
- 要点：current.json 读写与归档，线程锁。

### `src/chat/tools.py`

- 已读：是；非空行 1314；物理行 1495；sha256前16=`447a5df232bf4955`
- 要点：TOOL_REGISTRY 15 工具实现；init_engines 拉 orchestrator/scanner/portfolio/rag；run_command 桥回 start.parse_input/run_cli；manage_portfolio 写持仓带 confirm 门。
