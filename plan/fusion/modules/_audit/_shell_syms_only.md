## top-level symbols
- def find_python L47-52 doc=优先使用项目 .venv 中的 Python
- def show_banner L56-63 doc=
- def _display_width L66-72 doc=终端显示宽度：全角字符（中文、中文标点）按 2 列，框线/符号（─│★●，
- def show_help L75-191 doc=命令菜单（v0.8.17 重排）：行宽由 _display_width 程序化对齐，杜绝参差。
- def _is_stock_code L195-202 doc=判断是否为6位纯数字股票代码或带后缀格式 (000001.SZ)
- def _resolve_index_arg L205-225 doc=解析 #N 引用：取最近 scan 第 N 只（1-based）。返回 (code, name) 或 None。
- def _iter_code_pieces_raw L228-233 doc=单个 token 按中英文逗号/顿号/分号切出的全部非空片段（含 - 开头的片段）。
- def _iter_code_pieces L236-241 doc=把 token 按中英文逗号/顿号/分号切成片段（跳过空片段与 - 开头的 flag）。
- def _extract_codes L244-273 doc=从 token 列表提取股票代码（v0.8.9.0 ISS-087 多代码支持）。
- def _distinct_code_pieces L276-284 doc=纯语法计数（T05-L）：不同的「代码形状」片段数，不解析 #N（不读扫描状态）。
- def _parse_budget_seconds L287-301 doc=解析启动预算秒数（T05-J）：只接受有限正数；返回 (秒数, 错误说明)。
- def _scan_budget_notice L334-338 doc=bz scan 预算语义：从入口计时（准备也计入），到期只阻止开始下一阶段。
- def _scan_positive_int L341-354 doc=limit/top 正整数校验：解析层从文本转 int，程序化入口只接受 int（排除 bool）。
- def _scan_limit_codes L357-359 doc=候选去重后按原顺序取前 limit 个（limit 是送评分名单上限，不是发现调用上限）。
- def _scan_round_robin L362-372 doc=在规则贡献桶上轮询选取最多 cap 只，避免先跑的规则占满截断。
- def _scan_prep_stop L375-379 doc=准备阶段到期：不开始后续业务，不落盘（已完成的调用保留）。
- def _scan_candidates_incomplete L382-385 doc=候选阶段到期且名单未完整形成：显式不完整，本批不评分、不落盘。
- def _scan_candidates_complete_no_scoring L388-391 doc=候选已完整但截止已到：不开始评分阶段，不把未评分名单当完整结果落盘。
- def _split_budget_option L395-426 doc=分离启动预算选项（T05-J）：返回 (budget_seconds|None, 其余 token, 错误说明|None)。
- def _budget_notice_text L429-433 doc=预算语义的用户可见说明（确认前打印；计时从确认后/批次入口才开始）。
- def _scan_budget_tokens L436-458 doc=扫描预算 option token（T05-J fix2）：返回 (是否出现合法预算选项, 未知预算形状)。
- def parse_input L461-1170 doc=解析用户输入，返回 (mode, args_dict) 或 None
- def _suggest_command L1202-1212 doc=未知命令时按编辑距离给「猜你想输」建议；像代码就顺带提示格式。
- def _ask_score L1216-1225 doc=交互式询问 0-100 分数，回车用默认值。
- def run_benzong_scoring L1228-1251 doc=v0.8.6.2：笨总「超景气价值投机」6 维评分。
- def _run_benzong_auto L1254-1374 doc=v0.8.6.2 自动 AI 评分（默认路径）。
- def _persist_benzong_report L1377-1516 doc=v0.8.6.7：把笨总 6 维评分完整报告持久化为 Markdown，方便回头阅读。
- def run_benzong_scan L1519-2228 doc=v0.8.6.3 笨总选股初筛（ISS-041 方向 A）。
- def _run_benzong_manual L2231-2319 doc=v0.8.6.1 交互式手动打分（兜底，保留）。
- def _dispatch_pos_cli L2324-2390 doc=T04-E：pos_* 命令分发表（从 run_cli 抽出的连贯一块）。
- def _dispatch_benzong_cli L2394-2543 doc=T04-F：benzong_* 连贯分发助手（从 run_cli 抽出行为等价一块）。
- def _batch_ledger_begin L2547-2569 doc=C2/T05-H：登记一次独立批量运行并显示 run 身份；返回令牌（None=记录不可用）。
- def _batch_task_mark L2572-2586 doc=C2/T05-H：逐项记账（必须携带本次 run 令牌）；返回记录是否可信。
- def _batch_task_not_started L2589-2596 doc=T05-L：登记调度器确认“从未开始”的代码（预算到期）；返回记录是否可信。
- def _batch_ledger_finish L2599-2612 doc=C2/T05-H：跑完显示已完成/降级/失败/未记录结果计数；记录不可信时明确提示。
- def _monotonic L2617-2619 doc=live 批启动预算的单调钟入口（同一批只取一次截止点；测试可替换为假钟）。
- def _live_deadline_expired L2622-2623 doc=
- def _live_budget_notice L2632-2637 doc=live 预算语义的用户可见说明（l all 确认后才计时；la/l 多代码从入口计时）。
- def _live_budget_desc L2640-2650 doc=取 live 预算描述：(描述|None, 是否可继续)。统一门已先拒坏值，这里防直接调用绕过。
- def _dedupe_live_codes L2653-2664 doc=保序去重（执行名单 = 账本 roster = 计数口径）；空值忽略。
- def _freeze_live_config L2675-2711 doc=在预算起点之后、首只股票之前只加载一次配置并深拷贝冻结（T05-M）。
- def _live_config_descriptor L2714-2722 doc=从冻结配置派生 live 配置指纹描述；不可安全派生时返回 None（不冒称已冻结）。
- def _report_live_config L2725-2738 doc=启动行：配置已冻结 + 规范指纹 + 范围说明；返回账本用的指纹描述或 None。
- def _run_live_batch_loop L2741-2825 doc=T05-L：live 批逐股循环（l 多代码 / la / l all 共用）。
- def _print_live_batch_summary L2828-2857 doc=T05-L：live 批收尾——完成/仅行情/未知/预算未开始/失败分开计，预算语义如实说明。
- def _dispatch_live_cli L2860-3107 doc=T04-G：live_* 连贯分发助手（从 run_cli 抽出行为等价一块）。
- def _dispatch_scan_cli L3109-3218 doc=T04-H：scan_* 相关分发助手（从 run_cli 抽出，行为等价一挪）。
- def _dispatch_observe_cli L3222-3249 doc=T04-I：expect/fear/watch_pool 观察类分发助手（从 run_cli 抽出，行为等价一挪）。
- def _dispatch_ops_cli L3253-3294 doc=T04-J：doctor/diff_*/batch_tasks/today 运维诊断类分发助手（从 run_cli 抽出，行为等价一挪）。
- def _dispatch_fusion_cli L3298-3327 doc=T04-K：shadow/plan2/research fusion 类分发助手（从 run_cli 抽出，行为等价一挪）。
- def _dispatch_backtest_cli L3331-3368 doc=T04-L：backtest/batch_backtest 回测类分发助手，从 run_cli 抽出行为等价一块。
- def _reject_budget_request L3379-3419 doc=T05-J fix2：run_cli 最前统一预算门（在确认/扫描/缓存/网络/AI/账本之前）。
- def run_cli L3422-3536 doc=调用 CLI 主程序执行分析
- def main L3540-3612 doc=
## key function excerpts
### show_help L75-191
### parse_input L461-1170
### run_cli L3422-3536
### main L3540-3612
### _dispatch_pos_cli L2324-2390
### _dispatch_benzong_cli L2394-2543
### _dispatch_live_cli L2860-3107
### _dispatch_scan_cli L3109-3218
### _dispatch_observe_cli L3222-3249
### _dispatch_ops_cli L3253-3294
### _dispatch_fusion_cli L3298-3327
### _dispatch_backtest_cli L3331-3368
### _ask_score L1216-1225
### run_benzong_scoring L1228-1251
## top-level symbols with ranges
- def normalize_stock_code L59-62 doc=规范化股票代码，修复 PowerShell 数字参数吞掉前导零的问题。
- def load_config L65-68 doc=加载配置文件（ADR-02 兼容出口：实现已迁 src/config.py，路径不依赖 cwd）。
- def apply_ai_overrides L71-90 doc=应用AI参数覆盖到配置（v0.8.0）
- def create_sample_data L93-122 doc=创建示例股票数据
- def _cli_rag L125-131 doc=CLI/REPL/scan 分析路径的 RAG 门控（ISS-090 接线，MUYUN_CLI_RAG=0 关闭）。
- def analyze_interactive L134-189 doc=交互式分析模式
- def analyze_json L192-212 doc=从JSON文件分析股票数据
- def display_result L215-414 doc=格式化显示分析结果（v0.8.0 含AI调节层信息）
- def analyze_portfolio L417-823 doc=一键分析当前所有持仓股
- class LiveOutcome L826-834 methods=[]
- def _live_stock_config_copy L837-850 doc=live 批冻结配置的逐股独立副本（T05-M）。
- def analyze_live L853-1117 doc=实时行情分析模式（通过AKShare）
- def _print_daily_research_view L1120-1138 doc=l/la共用的本地只读查询；失败不阻断技术分析或独立退出。
- def _render_daily_research_view L1141-1171 doc=展示主槽与候选的真实版本，不用候选冒充接受态。
- def run_backtest L1174-1297 doc=回测模式
- def run_batch_validation L1300-1411 doc=多标的批量回测验证。
- def display_backtest_result L1414-1611 doc=展示回测结果
- def _try_attach_trade_plan L1614-1698 doc=v0.8.5 阶段 1.2：建仓后生成 TradePlan 草稿 + Y/n 交互。
- def _cached_benzong_brief L1722-1754 doc=读当日笨总缓存（与 _print_benzong_summary 同源），返回 (归一化分, 有效级别, 原始级别) 或 None。
- def _plain_stage L1757-1761 doc=Weinstein 阶段标记 → 白话。
- def _watch_pool_touch L1764-1798 doc=WATCH 语义且无持仓时把股票放入观察池（v0.8.12，兑现摘要「放进观察池」的承诺）。
- def _print_plain_summary L1801-2034 doc=l 输出顶部的白话结论面板：该做什么/为什么/什么阶段/笨总怎么看。
- def _ba_conf_usable L2037-2041 doc=展示层置信度可用性：缺失/0/非数值/NaN/越界都按未评出处理（与 batch_scorer 降级口径一致）。
- def _ba_dim_cell L2044-2055 doc=v0.8.8.6（ISS-082）：ba 表格单维格子——降级/未评出显示"未评出"。
- def benzong_batch_analyze L2058-2358 doc=ba 命令：对最近一次扫描找到的股票批量笨总评分（缓存优先，排序输出白话点评）。
- def _print_benzong_summary L2362-2425 doc=v0.8.6.2: l 命令末尾打印笨总评分摘要（缓存优先，不强制 AI 调用）。
- def _display_trade_plan L2428-2455 doc=展示某持仓的完整 TradePlan（从 plan 分支抽出复用）。
- def _generate_or_update_plan L2458-2544 doc=为单只持仓生成或更新 TradePlan。返回是否成功。
- def manage_positions L2548-2959 doc=持仓管理子命令
- def _scan_market_theme_fallback L2962-3045 doc=法C AI 报股兜底：主题词非行业/概念名时，用 locate_theme_stocks 定位 A 股公司。
- def scan_market L3048-3598 doc=全市场扫描 — 初筛候选股 + 可选深度分析
- def _review_index_bars L3609-3647 doc=沪深300 日线 [{date: 'YYYY-MM-DD', close: float}]（升序），覆盖 start_date-10 天至今。
- def _review_base_from_kline L3650-3686 doc=K线兜底：取 ≤ scan_date 的最后一根日线收盘（不复权，与扫描快照价同口径）。
- def scan_review L3705-4048 doc=扫描复盘（v0.8.11）：核对近 N 天扫描历史每只票「扫描价→现价」的累计涨跌与
- def scan_review_import L4051-4165 doc=把落盘扫描报告（分析报告/scan/*.md）导入 scan_history.jsonl。
- def doctor L4183-4337 doc=运行诊断（v0.8.16，plan/ M6）：只读零 AI 的环境体检。
- def _bz_industry_sources_line L4340-4346 doc=C6：行业景气来源摘要行（rich）。来源列表抽取下沉 draft_prep，文案不变。
- def _industry_sources_rich_line L4349-4352 doc=
- def _diff_change_text L4355-4383 doc=diff 结果 → 紧凑变化清单文本（AI 解读的输入；只给事实不给解读）。
- def _ai_diff_interpretation L4386-4427 doc=diff 变化清单 → 一次性 AI 人话解读（可选层；失败/未配 key 返回空串不影响事实对比）。
- def diff_evidence_cmd L4430-4491 doc=分析对比（C1，v0.8.17）：同股最近两次深分析的关键证据比较——较上次为何变化。
- def _fusion_risk_profile L4494-4502 doc=用户风险档（settings.yaml fusion.risk_profile，ISS-108）——today 单股额度显示用。
- def diff_list_cmd L4505-4516 doc=diff（无参数）→ 列出可对比的股票（证据 ≥2 条；用户走查 2026-09-26 需求）。
- def plan2_command L4519-4658 doc=plan2 计划V2（plan/fusion F5/F7）：中期/长期投资计划——先讲清楚投资逻辑，
- def today_command L4661-4688 doc=today 统一行动工作台（F7，plan/fusion ADR-F08）：先持仓风险，再等条件。
- def shadow_command L4691-4700 doc=shadow 影子对照报告（plan/fusion 影子阶段前置，ROLLOUT §1/§4）。
- def _safe_batch_roster L4703-4714 doc=账本 codes 的安全只读视图：类型非法不猜、不抛；返回 (roster, issues)。
- def _safe_batch_status_map L4717-4739 doc=done/degraded/failed 的安全只读视图：坏类型/坏键/坏值只标异常，绝不 .items 崩溃。
- def _safe_batch_not_started_map L4742-4767 doc=T05-J：not_started 的安全只读视图：只认白名单原因，坏键/坏值只标异常。
- def _ba_budget_lines L4770-4813 doc=T05-J：ba 启动预算描述的只读展示行（纯文本；只渲染白名单校验通过的值）。
- def _batch_config_lines L4816-4870 doc=批量 run 的「配置」身份只读展示行（T05-I ba 执行参数快照；T05-M live 指纹）。
- def batch_tasks_cmd L4873-5029 doc=批量任务账本（C2，v0.8.17；T05-H 运行身份；T05-I ba 执行参数快照；T05-J 启动预算）。
- def watch_pool L5032-5244 doc=观察池（v0.8.12）：WATCH 语义自动入池 + watch add/rm 手动管理。
- def _scan_progress_callback L5247-5250 doc=扫描进度回调
- def _display_scan_deep_results L5253-5318 doc=展示深度分析结果排名表（v0.8.0 Phase 4 按综合评分排序）
- def _display_ranked_results L5321-5498 doc=展示带排名的深度分析结果
- def _exit_action_cn L5501-5520 doc=把内部动作枚举翻译成中文执行语义+子类型标签。
- def _weinstein_stage L5523-5560 doc=Weinstein四阶段分类（基于StockData技术指标）
- def _format_entry_exit_brief L5563-5594 doc=买卖点简要摘要，用于扫描表格列。
- def _display_unranked_results L5597-5678 doc=展示无排名的深度分析结果（兜底，排名层未启用时使用）
- def show_expect L5681-5698 doc=预期事件日历 + 预期透支度（v0.8.7 预期管理 Phase 1，纯展示不进决策链）
- def show_fear L5701-5746 doc=市场恐慌指数（v0.8.10）：总览 / 多周期回顾 / 涨停池历史回填。
- def scan_events L5749-5884 doc=事件驱动扫描 - 检测重大市场事件并预警
- def _validate_scan_budget_cli L5887-5942 doc=独立 CLI 的 `--budget` 接线门（T05-O）。
- def main L5945-6354 doc=主入口
- def research_command L6361-6646 doc=research 单股研究工作台（plan/fusion iteration2 R8 + iteration3 J3 接线）。
- def _load_research_claims_file L6649-6710 doc=K2a：主张文件 → documents 形态（公开解析器输入——本地 JSON，零模型调用）。
- def _render_research_result L6713-6764 doc=研究结果渲染（唯一适配器——CLI 视图；--json 与此同数据源）。
## around ArgumentParser L5952
### BODY main L5945-6354 (first 80)