# start.py deep
physical=3616 measure_nonempty=3282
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
75|def show_help():
76|    """命令菜单（v0.8.17 重排）：行宽由 _display_width 程序化对齐，杜绝参差。"""
77|    W = 70   # 内容区显示宽度
78|
79|    def _row(text: str = "") -> str:
80|        pad = W - _display_width(text)
81|        return "│ " + text + " " * max(pad, 0) + " │"
82|
83|    def _cmd(cmd: str, desc: str) -> str:
84|        """命令行：命令列左对齐 26 列，说明列跟随。"""
85|        gap = 26 - _display_width(cmd)
86|        return _row("  " + cmd + " " * max(gap, 1) + desc)
87|
88|    L = []
89|    L.append("┌" + "─" * (W + 2) + "┐")
90|    L.append(_row("暮云思辨投资助手 · 命令菜单"))
91|    L.append(_row("典型流程: today 看待办 → scan / bz scan 选股 → l all 深分析 → pos add 建仓"))
92|    L.append(_row("          → diff 看变化 → scan review 复盘检验"))
93|    L.append(_row())
94|    L.append(_row("● 每日入口"))
95|    L.append(_cmd("today", "今日工作台（待办/持仓/等待——建议≠成交）"))
96|    L.append(_cmd("shadow", "影子对照报告（legacy vs fusion 决策表差异观察）"))
97|    L.append(_cmd("plan2 <代码> mid|long <意图>", "立中期/长期投资计划（影子出真判断的前提）"))
98|    L.append(_cmd("research <代码>", "研究工作台：--cash-materials 清单.json 导入材料；--cash-verify 回执ID 核对数字，加 --source-check 核官方字段，再加 --industry-check 查询SSE行业适用性并比较现金；--capture 采财务；--claims/--checkpoint 绑证据"))
99|    L.append(_row())
100|    L.append(_row("● 分析"))
101|    L.append(_cmd("l <代码>", "实时深分析（证据卡+本地只读研究状态）"))
102|    L.append(_cmd("l <代码>,<代码2>", "多代码批量（逗号/空格分隔均可）"))
103|    L.append(_cmd("l 600519,000001 --budget 600", "可选时限；到点不开新只，当前只分析完"))
104|    L.append(_cmd("l all [-f]", "批量深分析最近扫描（-f 强制重析当天已析）"))
105|    L.append(_cmd("l all [-f] --budget 600", "可选，确认后计时；当前只分析完返回"))
106|    L.append(_cmd("la", "一键分析所有持仓（简明卡）"))
107|    L.append(_cmd("la --budget 600", "可选，默认不启用；到点不开新只"))
108|    L.append(_cmd("<6位代码>", "直接输代码，等同 l <代码>"))
109|    L.append(_cmd("#N", "取最近扫描第 N 只（l/bz/pos 通用）"))
110|    L.append(_cmd("diff", "列出可对比的股票（要两次分析记录）"))
111|    L.append(_cmd("diff <代码>", "同股最近两次分析对比（变化点）"))
112|    L.append(_row())
113|    L.append(_row("● 扫描与复盘"))
114|    L.append(_cmd("scan [s]", "一键分析所有持仓（非全市场扫描）"))
115|    L.append(_cmd("scan market [规则|主题]", "全市场扫描（主题词如 AI,半导体）"))
116|    L.append(_cmd("scan market deep", "扫描 + 自动深度分析"))
117|    L.append(_cmd("scan market deep --budget 600", "自动深析可选；到期不开新只，当前只跑完"))
118|    L.append(_cmd("scan review [天数]", "复盘近N天扫描涨跌+按方法分组（默认7）"))
119|    L.append(_cmd("scan review import", "一次性导入旧扫描报告（幂等可重跑）"))
120|    L.append(_cmd("rules", "列出全部扫描规则"))
121|    L.append(_cmd("industries [词] / concepts [词]", "行业 / 概念板块"))
122|    L.append(_row())
123|    L.append(_row("● 笨总评分（超景气价值投机）"))
124|    L.append(_cmd("bz <代码>[,代码2]", "AI 6维评分排名（当日缓存不重复计费）"))
125|    L.append(_cmd("bz <代码> --refresh", "强制刷新单只评分"))
126|    L.append(_cmd("bz scan [主题] [--top N]", "主题选股初筛 + 批量评分排名"))
127|    L.append(_cmd("bz scan <规则> [主题]", "规则初筛 + 评分（规则名可模糊匹配）"))
128|    L.append(_cmd("bz scan --allrules", "五规则全跑合并去重（各 Top5）"))
129|    L.append(_cmd("bz scan --budget 600 --limit 15", "可选；默认不启用，到期不开新阶段"))
130|    L.append(_cmd("bz scan ... --backtest [起 止]", "评分后批量回测验证"))
131|    L.append(_cmd("ba", "批量评分最近扫描结果（缓存优先）"))
132|    L.append(_cmd("ba --budget 60", "可选，默认不启用；到点不开新只"))
133|    L.append(_cmd("bz 600519,000001 --budget 60", "可选；到点不开新只，当前只跑完返回"))
134|    L.append(_cmd("bz --check", "数据源连通性体检"))
... (57 more lines)
### parse_input L461-1170
461|def parse_input(user_input: str):
462|    """解析用户输入，返回 (mode, args_dict) 或 None"""
463|    # 兼容处理：在 GBK/Windows 命令行下，如果输入通过管道输入且含有 UTF-8 BOM，
464|    # 极易被误解码为 "锘" / "縝" 拼接词。此处在字节/字符层面予以智能过滤。
465|    try:
466|        raw_bytes = user_input.encode("gbk")
467|        if raw_bytes.startswith(b"\xef\xbb\xbf"):
468|            raw_bytes = raw_bytes[3:]
469|        elif raw_bytes.startswith(b"\xff\xfe"):
470|            raw_bytes = raw_bytes[2:]
471|        text = raw_bytes.decode("gbk").strip()
472|    except Exception:
473|        text = user_input.strip()
474|        for char in ["\ufeff", "锘", "縝", "锘?"]:
475|            text = text.replace(char, "")
476|        text = text.strip()
477|
478|    if not text:
479|        return None
480|
481|    parts = text.split()
482|    cmd = parts[0].lower()
483|
484|    # ── T05-J fix2：预算 option token 统一前置门（所有早返回之前）──
485|    # 未知预算形状（--budgetx/--budgets/--budget-any…）不得变成主题/位置参数或被
486|    # 忽略；合法 --budget 只属于 ba/bzall、bz 多代码共用批与（T05-L）l 多代码/la/
487|    # l all 批量深析，其余命令上的显式预算同样拒绝（不是静默忽略）。单只 l/裸代码
488|    # 由各自分支在解析 #N 之前拒绝。只核以 - 开头的 option token，普通文本不受影响。
489|    _has_budget_opt, _unknown_budget_opts = _scan_budget_tokens(parts[1:])
490|    if _unknown_budget_opts:
491|        print(f"  [!] 未知预算选项: {'、'.join(str(t) for t in _unknown_budget_opts[:3])}"
492|              "（只支持 --budget <秒> 或 --budget=<秒>）")
493|        print(f"        {_BUDGET_HELP}")
494|        return None
495|    if (_has_budget_opt
496|            and cmd not in ("ba", "bzall", "bz", "benzong", "笨总", "l", "live", "la", "lall",
497|                            "scan", "s")
498|            and not _is_stock_code(parts[0])):
499|        print(f"  [!] 该命令不支持 --budget（{_BUDGET_SCOPE}）")
500|        print(f"        {_BUDGET_HELP}")
501|        return None
502|
503|    # ── 基础命令 ──
504|    # v0.8.9.5（彻查批 P3）：原此处有一段与下方完全重复的 q/help/la/ba 解析块
505|    # （复制粘贴残留，第二份永不生效），已删除
506|    if cmd in ("q", "quit", "exit"):
507|        return ("quit", {})
508|    if cmd in ("h", "help", "?"):
509|        return ("help", {})
510|
511|    # ── 实时分析：l/live + 代码，或直接输入6位代码 ──
512|    if cmd in ("la", "lall"):
513|        # T05-L：la 支持可选启动预算；无预算时返回旧形状（不新增键）
514|        _budget, _rest, _budget_err = _split_budget_option(parts[1:])
515|        if _budget_err:
516|            print(f"  [!] {_budget_err}")
517|            print(f"        {_BUDGET_HELP}")
518|            return None
519|        if _budget is not None:
520|            return ("live_all", {"budget": _budget})
... (650 more lines)
### run_cli L3422-3536
3422|def run_cli(mode: str, args: dict):
3423|    """调用 CLI 主程序执行分析"""
3424|    global _ai_debug, _no_ai
3425|
3426|    # T05-J fix2：预算统一门必须在任何业务动作/import 之前（防程序化绕过 parse）
3427|    if _reject_budget_request(mode, args):
3428|        return
3429|
3430|    from src.cli.main import (
3431|        analyze_live, run_backtest, run_batch_validation,
3432|        manage_positions, load_config, analyze_portfolio,
3433|        console, scan_market, scan_events, show_expect, show_fear,
3434|        scan_review, scan_review_import, watch_pool, doctor, diff_evidence_cmd,
3435|        diff_list_cmd, batch_tasks_cmd, today_command, shadow_command, plan2_command,
3436|        research_command,
3437|    )
3438|
3439|    ai_overrides = {}
3440|    if _no_ai:
3441|        ai_overrides["disable_ai"] = True
3442|
3443|    if _dispatch_live_cli(mode, args, analyze_live, ai_overrides,
3444|                          load_config=load_config):
3445|        pass
3446|
3447|    elif mode == "scan":
3448|        analyze_portfolio(ai_overrides=ai_overrides, ai_debug=_ai_debug)
3449|
3450|    elif _dispatch_scan_cli(
3451|        mode,
3452|        args,
3453|        scan_market=scan_market,
3454|        scan_events=scan_events,
3455|        scan_review=scan_review,
3456|        scan_review_import=scan_review_import,
3457|        load_config=load_config,
3458|        console=console,
3459|    ):
3460|        pass
3461|
3462|    elif _dispatch_observe_cli(
3463|        mode,
3464|        args,
3465|        show_expect=show_expect,
3466|        show_fear=show_fear,
3467|        watch_pool=watch_pool,
3468|    ):
3469|        pass
3470|
3471|    elif _dispatch_ops_cli(
3472|        mode,
3473|        args,
3474|        doctor=doctor,
3475|        diff_evidence_cmd=diff_evidence_cmd,
3476|        diff_list_cmd=diff_list_cmd,
3477|        batch_tasks_cmd=batch_tasks_cmd,
3478|        today_command=today_command,
3479|    ):
3480|        pass
3481|
... (55 more lines)
### main L3540-3612
3540|def main():
3541|    global _ai_debug
3542|
3543|    # 带命令行参数时直接代理给 src.cli.main（支持全部 argparse 参数）
3544|    cli_args = sys.argv[1:]
3545|    if cli_args and cli_args != ["--debug"]:
3546|        python_exec = find_python()
3547|        completed = subprocess.run([python_exec, "-m", "src.cli.main", *cli_args], cwd=os.getcwd())
3548|        raise SystemExit(completed.returncode)
3549|
3550|    if "--debug" in sys.argv:
3551|        _ai_debug = True
3552|
3553|    show_banner()
3554|
3555|    if _ai_debug:
3556|        print("  ⚡ AI调试模式已启用（命令行 --debug）")
3557|        print()
3558|
3559|    while True:
3560|        try:
3561|            user_input = input("暮云> ")
3562|        except (EOFError, KeyboardInterrupt):
3563|            print("\n  再见！")
3564|            break
3565|
3566|        parsed = parse_input(user_input)
3567|        if parsed is None:
3568|            continue
3569|
3570|        mode, args = parsed
3571|
3572|        if mode == "quit":
3573|            print("  再见！")
3574|            break
3575|        if mode == "help":
3576|            show_help()
3577|            continue
3578|
3579|        try:
3580|            run_cli(mode, args)
3581|        except KeyboardInterrupt:
3582|            print("\n  [已中断]")
3583|        except SystemExit:
3584|            # v0.8.7.5 审计修复 A12：CLI 内部（如 l <代码> 数据获取失败 sys.exit(1)）会抛
3585|            # SystemExit，继承 BaseException，except Exception 抓不住 → 一次网络抖动把用户
3586|            # 踢出 REPL。REPL 内吞掉退出码回到提示符；独立 CLI 进程的退出码行为不受影响。
3587|            print("\n  [命令异常退出] 数据源可能暂时不可用，可稍后重试（不影响 REPL，输入 h 查看用法）")
3588|        except Exception as e:
3589|            print(f"\n  [错误] {e}")
3590|            print("  输入 h 查看用法")
3591|
3592|        # v0.8.7.3 方案C：命令结束后输出人话汇总（收集的是本条命令期间产生的降级告警）
3593|        try:
3594|            from src.cli.plain_errors import drain_new, render_summary
3595|            _summary = render_summary(drain_new())
3596|            if _summary:
3597|                print(_summary)
3598|        except Exception:
3599|            pass  # 汇总渲染失败不影响主流程
... (13 more lines)
### _dispatch_pos_cli L2324-2390
2324|def _dispatch_pos_cli(mode: str, args: dict, manage_positions) -> bool:
2325|    """T04-E：pos_* 命令分发表（从 run_cli 抽出的连贯一块）。
2326|
2327|    命中并执行后返回 True；非 pos_* mode 返回 False（供 run_cli 继续 elif）。
2328|    行为与抽出前逐分支等价——黄金测试 test_t04e_dispatch_golden 锁死。
2329|    """
2330|    if mode == "pos_list":
2331|        manage_positions("list")
2332|        return True
2333|    if mode == "pos_add":
2334|        manage_positions(
2335|            "add",
2336|            stock_code=args.get("stock_code", ""),
2337|            name=args.get("name", ""),
2338|            price=args.get("price", 0.0),
2339|            ratio=args.get("ratio", 0.20),
2340|        )
2341|        return True
2342|    if mode == "pos_remove":
2343|        manage_positions("remove", stock_code=args.get("stock_code", ""))
2344|        return True
2345|    if mode == "pos_confirm":
2346|        # F1：确认实际成交（账户事实唯一入口；含 J2：--qty 数量成交入账户事件账本）
2347|        manage_positions(
2348|            "confirm",
2349|            stock_code=args.get("stock_code", ""),
2350|            ratio=args.get("ratio"),
2351|            price=args.get("price", 0.0),
2352|            qty=args.get("qty"),
2353|            fee=args.get("fee", 0.0),
2354|            trade_date=args.get("trade_date", ""),
2355|            note=args.get("note", ""),
2356|        )
2357|        return True
2358|    if mode == "pos_verify":
2359|        # ISS-111：可记录核对确认（市值校准，不产生费用）
2360|        manage_positions("verify", stock_code=args.get("stock_code", ""))
2361|        return True
2362|    if mode == "pos_opening":
2363|        # J2 期初导入：现金锚定
2364|        manage_positions("opening", cash=args.get("cash"))
2365|        return True
2366|    if mode == "pos_openinglot":
2367|        # J2 期初导入：持仓批次
2368|        manage_positions(
2369|            "openinglot",
2370|            security_id=args.get("security_id", ""),
2371|            qty=args.get("quantity"),
2372|            cost_price=args.get("cost_price", 0.0),
2373|            acquired_at=args.get("acquired_at", ""),
2374|        )
2375|        return True
2376|    if mode == "pos_plan":
2377|        manage_positions(
2378|            "plan",
2379|            stock_code=args.get("stock_code", ""),
2380|            update=args.get("update", False),
2381|        )
2382|        return True
2383|    if mode == "pos_overweight":
... (7 more lines)
### _dispatch_benzong_cli L2394-2543
2394|def _dispatch_benzong_cli(mode: str, args: dict) -> bool:
2395|    """T04-F：benzong_* 连贯分发助手（从 run_cli 抽出行为等价一块）。
2396|
2397|    命中并执行后返回 True；非 benzong_* mode 返回 False，由 run_cli 继续 elif。
2398|    行为锁定靠 test_t04e_dispatch_golden（含 T04-F0 扩展）。
2399|    """
2400|    if mode == "benzong":
2401|        # v0.8.6.2: bz <code> 默认自动 AI 评分；--manual 走旧交互式
2402|        # v0.8.6.3: bz --check 数据源连通性体检（ISS-043）
2403|        if args.get("check"):
2404|            from src.data.source_check import check_all_sources, format_report
2405|            print(format_report(check_all_sources()))
2406|            return True
2407|        run_benzong_scoring(
2408|            meta=args.get("meta", ""),
2409|            manual=args.get("manual", False),
2410|            refresh=args.get("refresh", False),
2411|        )
2412|        return True
2413|
2414|    if mode == "benzong_all":
2415|        from src.cli import session_state
2416|        # T05-J：坏预算必须在读取扫描结果/缓存预览之前拒绝（正常 parse 已校验，
2417|        # 这里防绕过 parse 的程序化调用）
2418|        budget = args.get("budget")
2419|        budget_seconds = None
2420|        if budget is not None:
2421|            from src.core.benzong.batch_scorer import budget_descriptor
2422|            _budget_desc = budget_descriptor(budget)
2423|            if _budget_desc is None:
2424|                print("  [!] 预算参数无效（需有限正数秒）；本次未开始评分"
2425|                      "（不读取扫描结果、不调用 AI、不写账本）")
2426|                return True
2427|            budget_seconds = _budget_desc["budget_seconds"]
2428|        from src.core.benzong import cache as bz_cache
2429|        from datetime import datetime as _dt
2430|        last = session_state.get_last_scan()
2431|        if not last or not last.get("items"):
2432|            print("\n  [!] 还没有扫描结果。先跑：bz scan <主题> 或 scan market")
2433|            return True
2434|        items = last["items"]
2435|        src_label = last.get("source", "?")
2436|        when = (last.get("timestamp") or "")[:16].replace("T", " ")
2437|        try:
2438|            _age_min = max(0, round((_dt.now() - _dt.fromisoformat(last.get("timestamp") or "")).total_seconds() / 60))
2439|        except Exception:
2440|            _age_min = None
2441|        if _age_min is not None and _age_min > 30:
2442|            print(f"  [!] 注意：该扫描已是 {_age_min} 分钟前的结果，行情可能已变化")
2443|        today = _dt.now().strftime("%Y-%m-%d")
2444|        dims = ["industry_prosperity", "business_purity", "valuation_position",
2445|                "industry_leader", "market_recognition", "risk_deduction"]
2446|        print(f"\n  最近扫描：{src_label}（{when}），共 {len(items)} 只")
2447|        if budget_seconds is not None:
2448|            print(_budget_notice_text(budget_seconds, "ba 批量笨总评分"))
2449|        else:
2450|            # J7/final_gate E：正常无预算也主动告知可选时限，且必须在实际缓存预览
2451|            # （bz_cache.get）之前输出（无新确认、不改 kwargs）
2452|            print(_BUDGET_HINT)
2453|        uncached = sum(
... (90 more lines)
### _dispatch_live_cli L2860-3107
2860|def _dispatch_live_cli(mode: str, args: dict, analyze_live, ai_overrides: dict,
2861|                       load_config=None) -> bool:
2862|    """T04-G：live_* 连贯分发助手（从 run_cli 抽出行为等价一块）。
2863|
2864|    命中并执行后返回 True；非 live_* mode 返回 False，由 run_cli 继续 elif。
2865|    承接：live / live_multi / live_all / live_scan_all。
2866|    行为锁定：test_t04e_dispatch_golden（含 T04-G0 扩展）。
2867|    T05-L：三个批量入口只把 LiveOutcome.COMPLETE 记成功；可选 --budget 共用同一
2868|    单调截止点（到期不开始下一只，已开始的分析跑完）。
2869|    T05-M：三个批量入口在预算起点之后、首只股票之前只加载一次配置并深拷贝冻结，
2870|    并用同一冻结配置派生 live 配置指纹（启动行 + 账本 + tasks 同源）。load_config
2871|    缺省时按 main.load_config 处理（保持直接调用者的旧签名可用）。
2872|    """
2873|    global _ai_debug
2874|
2875|    _load = load_config
2876|    if _load is None:
2877|        from src.cli.main import load_config as _load_config
2878|
2879|        _load = _load_config
2880|
2881|    if mode == "live":
2882|        # T05-L：单只深析不支持预算——绕过 run_cli 统一门的直接调用也显式拒绝，不静默忽略
2883|        if isinstance(args, dict) and args.get("budget") is not None:
2884|            print(f"  [!] 单只深析不支持 --budget（{_BUDGET_SCOPE}）")
2885|            return True
2886|        # T05-M：单只保持既有行为（不传 config，analyze_live 照旧读盘）
2887|        analyze_live(args["stock_code"], ai_overrides=ai_overrides, ai_debug=_ai_debug)
2888|        return True
2889|
2890|    if mode == "live_multi":
2891|        # v0.8.9.0 ISS-087: 多代码一次性批量深分析（l 600519,000001 / l 600519 000001）。
2892|        # 模式对齐 l all：compact 卡片 + 单只失败跳过不拖垮批次 + 完整分析记当日已析
2893|        # （后续 l all 自动跳过，缓存化省钱）。显式点名的代码全部重析，不做当日跳过。
2894|        from src.cli import session_state as _ss
2895|        budget_desc, ok = _live_budget_desc(args)
2896|        if not ok:
2897|            return True
2898|        codes = _dedupe_live_codes(args.get("codes", []))
2899|        if not codes:
2900|            print("  [!] 没有可分析的代码")
2901|            return True
2902|        print(f"\n  批量深分析 {len(codes)} 只（每只约0.5~1分钟，含AI调用）：{'、'.join(codes)}")
2903|        # T05-L：手动多代码在预取/账户快照之前起算（同一截止点贯穿全批）
2904|        deadline = None
2905|        if budget_desc is not None:
2906|            deadline = _monotonic() + budget_desc["budget_seconds"]
2907|            print(_live_budget_notice(budget_desc["budget_seconds"], "l 多代码",
2908|                                      after_confirm=False))
2909|        else:
2910|            print(_LIVE_BUDGET_HINT)
2911|        # T05-M：预算起点之后、首只之前只加载一次配置并深拷贝冻结（含 noai 覆盖）。
2912|        # 冻结前预算已到期 → 不加载配置，按 T05-L 由调度器登记未开始。
2913|        _frozen, _config_desc = None, None
2914|        if not _live_deadline_expired(deadline):
2915|            _frozen, _frozen_ok = _freeze_live_config(_load, ai_overrides)
2916|            if not _frozen_ok:
2917|                return True
2918|            _config_desc = _report_live_config(_frozen)
2919|        # ISS-088：批量预取行情（新浪批量/东财全市场 1 次请求），逐只分析时
... (188 more lines)
### _dispatch_scan_cli L3109-3218
3109|def _dispatch_scan_cli(
3110|    mode: str,
3111|    args: dict,
3112|    *,
3113|    scan_market,
3114|    scan_events,
3115|    scan_review,
3116|    scan_review_import,
3117|    load_config,
3118|    console,
3119|) -> bool:
3120|    """T04-H：scan_* 相关分发助手（从 run_cli 抽出，行为等价一挪）。
3121|
3122|    本助手执行后返回 True；非 scan 相关 mode 返回 False，交 run_cli 继续 elif。
3123|    承接：scan_market / rules / industries / concepts / events /
3124|    scan_review / scan_review_import。
3125|    行为锁定见 test_t04e_dispatch_golden（含 T04-H0 扩展）。
3126|    """
3127|    global _ai_debug, _no_ai
3128|
3129|    if mode == "scan_market":
3130|        _scan_market_kwargs = {
3131|            "rule_name": args.get("rule_name", "healthy_pullback"),
3132|            "market_query": args.get("market_query"),
3133|            "ai_debug": _ai_debug,
3134|            "deep": args.get("deep", False),
3135|            "ai_enabled": not _no_ai,
3136|        }
3137|        if args.get("budget") is not None:
3138|            _scan_market_kwargs["budget_seconds"] = args["budget"]
3139|        scan_market(**_scan_market_kwargs)
3140|        return True
3141|
3142|    if mode == "rules":
3143|        from src.scanner.scanner_engine import ScannerEngine
3144|        from rich.table import Table
3145|        config = load_config()
3146|        scanner_cfg = config.get("scanner", {})
3147|        engine = ScannerEngine(rules_path=scanner_cfg.get("rules_path", "./src/scanner/scan_rules.yaml"))
3148|        rules = engine.get_available_rules()
3149|        table = Table(title="可用扫描规则")
3150|        table.add_column("规则名", style="cyan")
3151|        table.add_column("中文名", style="white")
3152|        table.add_column("描述")
3153|        for r in rules:
3154|            table.add_row(r["name"], r["display_name"], r["description"])
3155|        console.print(table)
3156|        return True
3157|
3158|    if mode == "industries":
3159|        from src.scanner.scanner_engine import ScannerEngine
3160|        engine = ScannerEngine()
3161|        keyword = args.get("keyword")
3162|        industries = engine.get_industry_list(keyword=keyword)
3163|        if industries:
3164|            label = f"搜索 \"{keyword}\", " if keyword else ""
3165|            print(f"\n  行业板块 ({label}{len(industries)}个):")
3166|            for ind in industries[:50]:
3167|                change = ind.get("change_pct", 0)
3168|                arrow = "↑" if change > 0 else "↓" if change < 0 else "→"
... (50 more lines)
### _dispatch_observe_cli L3222-3249
3222|def _dispatch_observe_cli(
3223|    mode: str,
3224|    args: dict,
3225|    *,
3226|    show_expect,
3227|    show_fear,
3228|    watch_pool,
3229|) -> bool:
3230|    """T04-I：expect/fear/watch_pool 观察类分发助手（从 run_cli 抽出，行为等价一挪）。
3231|
3232|    本助手执行后返回 True；非观察类 mode 返回 False，交 run_cli 继续 elif。
3233|    承接：expect / fear / watch_pool。
3234|    行为锁定见 test_t04e_dispatch_golden（含 T04-I0 扩展）。
3235|    """
3236|    if mode == "expect":
3237|        show_expect(days=args.get("days", 30))
3238|        return True
3239|
3240|    if mode == "fear":
3241|        show_fear(args)
3242|        return True
3243|
3244|    if mode == "watch_pool":
3245|        # v0.8.12：观察池——WATCH 自动入池，watch 复盘引擎看入池以来表现
3246|        watch_pool(args)
3247|        return True
3248|
3249|    return False
### _dispatch_ops_cli L3253-3294
3253|def _dispatch_ops_cli(
3254|    mode: str,
3255|    args: dict,
3256|    *,
3257|    doctor,
3258|    diff_evidence_cmd,
3259|    diff_list_cmd,
3260|    batch_tasks_cmd,
3261|    today_command,
3262|) -> bool:
3263|    """T04-J：doctor/diff_*/batch_tasks/today 运维诊断类分发助手（从 run_cli 抽出，行为等价一挪）。
3264|
3265|    本助手执行后返回 True；非运维诊断类 mode 返回 False，交 run_cli 继续 elif。
3266|    承接：doctor / diff_evidence / diff_list / batch_tasks / today。
3267|    行为锁定见 test_t04e_dispatch_golden（含 T04-J0 扩展）。
3268|    """
3269|    if mode == "doctor":
3270|        # v0.8.16：运行诊断——只读零 AI 环境体检（plan/ M6）
3271|        doctor()
3272|        return True
3273|
3274|    if mode == "diff_evidence":
3275|        # v0.8.17：分析对比——同股最近两次深分析的关键证据变化（plan/ C1）
3276|        diff_evidence_cmd(args.get("code", ""), use_ai=bool(args.get("ai")))
3277|        return True
3278|
3279|    if mode == "diff_list":
3280|        # 用户走查 2026-09-26：diff 无参数 → 可对比股票清单
3281|        diff_list_cmd()
3282|        return True
3283|
3284|    if mode == "batch_tasks":
3285|        # v0.8.17：批量任务账本——进度与失败项可见（plan/ C2）
3286|        batch_tasks_cmd()
3287|        return True
3288|
3289|    if mode == "today":
3290|        # v0.8.19：今日工作台——先持仓风险，再等条件（plan/fusion F7）
3291|        today_command()
3292|        return True
3293|
3294|    return False
### _dispatch_fusion_cli L3298-3327
3298|def _dispatch_fusion_cli(
3299|    mode: str,
3300|    args: dict,
3301|    *,
3302|    shadow_command,
3303|    plan2_command,
3304|    research_command,
3305|) -> bool:
3306|    """T04-K：shadow/plan2/research fusion 类分发助手（从 run_cli 抽出，行为等价一挪）。
3307|
3308|    本助手执行后返回 True；非 fusion 类 mode 返回 False，交 run_cli 继续 elif。
3309|    承接：shadow / plan2 / research。
3310|    行为锁定见 test_t04e_dispatch_golden（含 T04-K0 扩展）。
3311|    """
3312|    if mode == "shadow":
3313|        # plan/fusion 影子阶段前置：legacy vs fusion_mid/long 决策表差异观察报告
3314|        shadow_command()
3315|        return True
3316|
3317|    if mode == "plan2":
3318|        # plan/fusion F5/F7：中期/长期投资计划（草稿→确认激活）
3319|        plan2_command(args.get("rest") or [])
3320|        return True
3321|
3322|    if mode == "research":
3323|        # plan/fusion R8：单股研究工作台——中长期比较/系统草稿/待验证节点
3324|        research_command(args.get("rest") or [])
3325|        return True
3326|
3327|    return False
### _dispatch_backtest_cli L3331-3368
3331|def _dispatch_backtest_cli(
3332|    mode: str,
3333|    args: dict,
3334|    *,
3335|    run_backtest,
3336|    run_batch_validation,
3337|) -> bool:
3338|    """T04-L：backtest/batch_backtest 回测类分发助手，从 run_cli 抽出行为等价一块。
3339|
3340|    命中并执行后返回 True；非回测类 mode 返回 False，交 run_cli 继续 elif。
3341|    衔接：backtest / batch_backtest。
3342|    行为锁定：test_t04e_dispatch_golden（含 T04-L0 扩展）。
3343|    """
3344|    if mode == "backtest":
3345|        from datetime import datetime, timedelta
3346|        start_date = args.get("start_date") or (datetime.now() - timedelta(days=365)).strftime("%Y-%m-%d")
3347|        end_date = args.get("end_date") or datetime.now().strftime("%Y-%m-%d")
3348|        capital = args.get("capital", 100000.0)
3349|        run_backtest(
3350|            stock_code=args["stock_code"],
3351|            start_date=start_date,
3352|            end_date=end_date,
3353|            capital=capital,
3354|        )
3355|        return True
3356|
3357|    if mode == "batch_backtest":
3358|        from datetime import datetime, timedelta
3359|        start_date = args.get("start_date") or (datetime.now() - timedelta(days=365)).strftime("%Y-%m-%d")
3360|        end_date = args.get("end_date") or datetime.now().strftime("%Y-%m-%d")
3361|        run_batch_validation(
3362|            stock_codes=args["codes"],
3363|            start_date=start_date,
3364|            end_date=end_date,
3365|        )
3366|        return True
3367|
3368|    return False
### _ask_score L1216-1225
1216|def _ask_score(prompt: str, default: float = 0.0) -> float:
1217|    """交互式询问 0-100 分数，回车用默认值。"""
1218|    try:
1219|        ans = input(f"  {prompt}（0-100，回车={default}）: ").strip()
1220|        if not ans:
1221|            return default
1222|        v = float(ans)
1223|        return max(0.0, min(100.0, v))
1224|    except (ValueError, EOFError, KeyboardInterrupt):
1225|        return default
### run_benzong_scoring L1228-1251
1228|def run_benzong_scoring(meta: str = "", manual: bool = False, refresh: bool = False):
1229|    """v0.8.6.2：笨总「超景气价值投机」6 维评分。
1230|
1231|    默认（v0.8.6.2）：自动 AI 评分 — 输入代码直接出 6 维结果
1232|      bz 600519          → 自动 AI 评分（每维度调 1 次 AI，约 30-60s）
1233|      bz 600519 --refresh → 强制刷新（跳过缓存）
1234|      bz --manual         → 旧交互式手动打分（v0.8.6.1 兜底）
1235|    """
1236|    # ISS-091：评分缓存 90 天自动清理（跨日键本就失效，这里防文件无限累积）
1237|    try:
1238|        from datetime import datetime as _dt, timedelta as _td
1239|        from src.core.benzong import cache as _bz_cache
1240|        _removed = _bz_cache.clear(before_date=(_dt.now() - _td(days=90)).strftime("%Y-%m-%d"))
1241|        if _removed:
1242|            print(f"  🧹 已清理 {_removed} 个 90 天前的笨总评分缓存文件")
1243|    except Exception:
1244|        pass
1245|
1246|    # manual 模式走旧交互式
1247|    if manual or not meta:
1248|        return _run_benzong_manual(meta)
1249|
1250|    # 自动模式
1251|    return _run_benzong_auto(meta, force_refresh=refresh)

# src/cli/main.py deep
physical=6764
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
5941|                     + "）；本次未开始扫描")
5942|    return value
5943|
5944|
5945|def main():
5946|    """主入口"""
5947|    import argparse
5948|    from src.data.source_check import fix_curl_ssl_paths
5949|
5950|    fix_curl_ssl_paths()
5951|
5952|    parser = argparse.ArgumentParser(
5953|        description="暮云思辨投资助手 - AI驱动的A股交易行为约束系统",
5954|        formatter_class=argparse.RawDescriptionHelpFormatter,
5955|        epilog="""
5956|使用示例:
5957|  python -m src.cli.main                              # 交互模式
5958|  python -m src.cli.main sample_data.json             # JSON文件模式
5959|  python -m src.cli.main --live 600519               # 实时行情模式(通过AKShare)
5960|  python -m src.cli.main -l 000001                   # 实时行情模式
5961|  python -m src.cli.main -l 000001 --no-ai           # 实时行情但禁用AI调节
5962|  python -m src.cli.main -l 000001 --ai-provider kimi # 临时切换为Kimi API
5963|  python -m src.cli.main --backtest 600519           # 回测模式(默认近1年)
5964|  python -m src.cli.main --backtest 600519 -s 2024-01-01 -e 2025-01-01  # 自定义区间
5965|  python -m src.cli.main --backtest 600519 --capital 200000  # 自定义初始资金
5966|    python -m src.cli.main --backtest 600519 --backtest-mode legacy_compatible  # 旧版兼容门控
5967|
5968|持仓管理:
5969|  python -m src.cli.main --pos-list                                     # 查看所有持仓
5970|  python -m src.cli.main --pos-add 002192 --name 融捷股份 --price 35.20  # 添加持仓
5971|  python -m src.cli.main --pos-add 002192 --name 融捷股份 --ratio 0.40   # 添加持仓(指定仓位)
5972|  python -m src.cli.main --pos-remove 002192                           # 删除持仓
5973|
5974|一键扫描:
5975|  python -m src.cli.main --portfolio                                   # 分析所有持仓股
5976|    python -m src.cli.main --scan                                        # 全市场默认扫描
5977|    python -m src.cli.main --scan 缩量                                   # 按规则扫描（规则模糊匹配）
5978|    python -m src.cli.main --scan AI                                     # 单个主题词扫描
5979|    python -m src.cli.main --scan AI,半导体,机器人                        # 多个主题词扫描（英文逗号分隔）
5980|    python -m src.cli.main --scan AI --scan-deep --budget 600           # 自动深度分析可选启动预算
5981|
5982|AI配置:
5983|  在 configs/settings.yaml 的 ai 节填写 API Key
5984|  DeepSeek: ai.deepseek.api_key 或环境变量 DEEPSEEK_API_KEY
5985|  Kimi: ai.kimi.api_key 或环境变量 KIMI_API_KEY
5986|        """
5987|    )
5988|    parser.add_argument(
5989|        "file",
5990|        nargs="?",
5991|        help="JSON数据文件路径"
5992|    )
5993|    parser.add_argument(
5994|        "-l", "--live",
5995|        metavar="STOCK_CODE",
5996|        help="实时行情模式，通过AKShare获取股票数据"
5997|    )
5998|    parser.add_argument(
5999|        "-b", "--backtest",
6000|        metavar="STOCK_CODE",
6001|        help="回测模式，用历史数据验证策略"
6002|    )
6003|    parser.add_argument(
6004|        "--batch-backtest-codes",
6005|        metavar="CODES",
6006|        help="批量回测验证股票代码，使用逗号分隔，例如 002192,600519,000001"
6007|    )
6008|    parser.add_argument(
6009|        "-s", "--start",
6010|        metavar="DATE",
6011|        help="回测起始日期 (YYYY-MM-DD)，默认为1年前"
6012|    )
6013|    parser.add_argument(
6014|        "-e", "--end",
6015|        metavar="DATE",
6016|        help="回测结束日期 (YYYY-MM-DD)，默认为今天"
6017|    )
6018|    parser.add_argument(
6019|        "--capital",
6020|        type=float,
6021|        default=100000.0,
6022|        help="回测初始资金 (默认: 100000)"
6023|    )
6024|    parser.add_argument(
6025|        "--backtest-mode",
6026|        choices=["framework_strict", "legacy_compatible"],
6027|        default="framework_strict",
6028|        help="回测执行模式：framework_strict(默认，按最新框架) / legacy_compatible(保留旧门控)"
6029|    )
6030|    parser.add_argument(
6031|        "--layer-mode",
6032|        choices=["decision_only", "decision_strategy", "decision_strategy_execution"],
6033|        default="decision_strategy_execution",
6034|        help="回测分层模式：decision_only / decision_strategy / decision_strategy_execution(默认)"
6035|    )
6036|    parser.add_argument(
6037|        "--export-analysis-json",
6038|        metavar="PATH",
6039|        help="导出 AI 分析用 JSON 载荷（含汇总指标、交易记录、每日快照）"
6040|    )
6041|    parser.add_argument(
6042|        "--export-analysis-txt",
6043|        metavar="PATH",
6044|        help="导出 AI 分析用文本摘要"
6045|    )
6046|    parser.add_argument(
6047|        "--export-layer-comparison-json",
6048|        metavar="PATH",
6049|        help="导出 decision_only / decision_strategy / decision_strategy_execution 三层对照 JSON"
6050|    )
6051|    parser.add_argument(
6052|        "--export-layer-comparison-txt",
6053|        metavar="PATH",
6054|        help="导出三层对照文本分析报告（含逐日层间分歧明细）"
6055|    )
6056|    parser.add_argument(
6057|        "--export-validation-json",
6058|        metavar="PATH",
6059|        help="导出 lookahead / 样本内外 / walk-forward 验证 JSON"
6060|    )
6061|    parser.add_argument(
6062|        "--export-validation-txt",
6063|        metavar="PATH",
6064|        help="导出 lookahead / 样本内外 / walk-forward 验证文本"
6065|    )
6066|    parser.add_argument(
6067|        "--export-batch-validation-json",
6068|        metavar="PATH",
6069|        help="导出多标的批量验证 JSON 汇总"
6070|    )
6071|    parser.add_argument(
6072|        "--export-batch-validation-txt",
6073|        metavar="PATH",
6074|        help="导出多标的批量验证文本汇总"
6075|    )
6076|    parser.add_argument(
6077|        "-v", "--version",
6078|        action="version",
6079|        # v0.8.17：分析证据层+分析对比；版本号与 start.py/AGENTS.md 统一
6080|        version="%(prog)s v0.8.42 (笨总评分+跳法A气宗/剑宗+PlanGuard+买卖点精确触发+预期事件日历+chat全命令桥+上下文护栏+市场恐慌指数+扫描复盘+观察池+持仓事实分离+统一终态+共享账户today工作台+影子对照+本地只读研究视图+证据数值与单位核验+行业账户待核提示+TUI/Web账户事实统一+显式快照同源+共享配置入口+缓存异常时间隔离+缓存原子写入+研究归档现金资料+财务返回主体与期间核对+本地财报材料归档+本地现金数字核对+当次官方财报字段核对+现金跨期条件化观察)"
6081|    )
6082|    parser.add_argument(
6083|        "--verbose",
6084|        action="store_true",
6085|        help="显示详细日志（INFO级别），默认只显示警告"
6086|    )
6087|    parser.add_argument(
6088|        "--debug",
6089|        action="store_true",
6090|        help="显示调试日志（DEBUG级别），包含所有内部信息"
6091|    )
6092|
6093|    # ===== AI调节层参数（v0.8.0）=====
6094|    ai_group = parser.add_argument_group("AI调节层")
6095|    ai_group.add_argument(
6096|        "--no-ai",
6097|        action="store_true",
6098|        help="禁用AI调节层（仅使用技术面分析）"
6099|    )
6100|    ai_group.add_argument(
6101|        "--ai-provider",
6102|        metavar="PROVIDER",
6103|        choices=["deepseek", "kimi"],
6104|        help="临时切换AI提供商（deepseek/kimi）"
6105|    )
6106|
6107|    # ===== 持仓管理子命令 =====
6108|    pos_group = parser.add_argument_group("持仓管理")
6109|    pos_group.add_argument(
6110|        "--pos-add",
6111|        metavar="STOCK_CODE",
6112|        help="手动添加持仓记录（如：--pos-add 002192 --name 融捷股份 --price 35.20 --ratio 0.20）"
6113|    )
6114|    pos_group.add_argument(
6115|        "--pos-list",
6116|        action="store_true",
6117|        help="列出所有持仓记录"
6118|    )
6119|    pos_group.add_argument(
6120|        "--pos-remove",
6121|        metavar="STOCK_CODE",
6122|        help="删除持仓记录"
6123|    )
6124|    pos_group.add_argument(
6125|        "--name",
6126|        metavar="STOCK_NAME",
6127|        help="持仓添加时的股票名称"
6128|    )
6129|    pos_group.add_argument(
6130|        "--price",
6131|        type=float,
6132|        metavar="PRICE",
6133|        help="持仓添加时的开仓价格"
6134|    )
6135|    pos_group.add_argument(
6136|        "--ratio",
6137|        type=float,
6138|        default=0.20,
6139|        metavar="RATIO",
6140|        help="持仓添加时的仓位比例（默认0.20即20%%）"
6141|    )
6142|    pos_group.add_argument(
6143|        "-p", "--portfolio",
6144|        action="store_true",
6145|        help="一键扫描所有持仓股，逐个分析并汇总"
6146|    )
6147|
6148|    # ===== 全市场扫描参数（v0.8.0 Phase 2）=====
6149|    scan_group = parser.add_argument_group("全市场扫描")
6150|    scan_group.add_argument(
6151|        "--scan",
6152|        nargs="?",
6153|        # v0.8.7.5 审计修复 A30：const 原为 "default"，--scan 裸用会把它当规则名去模糊匹配，
6154|        # 必打一条"主题词 'default' 未匹配"告警。直接落默认规则名。
6155|        const="healthy_pullback",
6156|        metavar="RULE_OR_QUERY",
6157|        help="全市场扫描。可传规则名/规则关键词，也可直接传单个或多个主题词；多个主题请用英文逗号分隔，如 AI,半导体,机器人"
6158|    )
6159|    scan_group.add_argument(
6160|        "--scan-deep",
6161|        action="store_true",
6162|        help="扫描时自动执行深度分析（跳过用户选择）"
6163|    )
6164|    scan_group.add_argument(
6165|        "--budget",
6166|        action="append",
6167|        metavar="SECONDS",
6168|        default=None,
6169|        help="可选启动预算秒数（有限正数；仅与 --scan ... --scan-deep 自动深度分析同用；"
6170|             "到期不再开始新股票，当前股票会跑完；非强制中断、非费用上限）"
6171|    )
6172|    scan_group.add_argument(
6173|        "--scan-list-rules",
6174|        action="store_true",
6175|        help="列出所有可用的扫描规则"
6176|    )
6177|    scan_group.add_argument(
6178|        "--scan-list-industries",
6179|        action="store_true",
6180|        help="列出所有行业板块（含涨跌幅）"
6181|    )
6182|    scan_group.add_argument(
6183|        "--scan-list-concepts",
6184|        action="store_true",
6185|        help="列出所有概念板块（含涨跌幅）"
6186|    )
6187|
6188|    # ===== 事件驱动参数（v0.8.0 Phase 3）=====
6189|    event_group = parser.add_argument_group("事件驱动")
6190|    event_group.add_argument(
6191|        "--events",
6192|        action="store_true",
6193|        help="扫描重大市场事件并预警（宏观+持仓+规则）"
6194|    )
6195|
6196|    # Chat Agent参数
6197|    chat_group = parser.add_argument_group("Chat Agent")
6198|    chat_group.add_argument(
6199|        "--chat",
6200|        action="store_true",
6201|        help="进入Chat Agent对话模式（自然语言交互）"
6202|    )
6203|
6204|    args = parser.parse_args()
6205|
6206|    # T05-O：--budget 只属于 --scan --scan-deep 自动深度分析；坏值/混用在业务前拒绝
6207|    _cli_scan_budget = _validate_scan_budget_cli(parser, args)
6208|
6209|    # 根据参数调整日志级别
6210|    if args.debug:
6211|        logging.getLogger().setLevel(logging.DEBUG)
6212|    elif args.verbose:
6213|        logging.getLogger().setLevel(logging.INFO)
6214|
6215|    # ===== AI参数处理（v0.8.0）=====
6216|    # --no-ai 全局禁用AI；--ai-provider 临时切换提供商
6217|    # 这通过修改 load_config 返回的 dict 中的 ai 配置来实现
6218|    _ai_override = {}
6219|    if hasattr(args, 'no_ai') and args.no_ai:
6220|        _ai_override['disable_ai'] = True
6221|    if hasattr(args, 'ai_provider') and args.ai_provider:
6222|        _ai_override['provider'] = args.ai_provider
6223|
6224|    # ===== 持仓管理子命令 =====
6225|    if args.pos_list:
6226|        manage_positions("list")
6227|    elif args.pos_add:
6228|        manage_positions("add", args.pos_add, args.name, args.price, args.ratio)
6229|    elif args.pos_remove:
6230|        manage_positions("remove", args.pos_remove)
6231|    elif args.portfolio:
6232|        analyze_portfolio(ai_overrides=_ai_override)
6233|    elif hasattr(args, 'scan_list_rules') and args.scan_list_rules:
6234|        # 列出可用扫描规则
6235|        from src.scanner.scanner_engine import ScannerEngine
6236|        config = load_config()
6237|        scanner_cfg = config.get("scanner", {})
6238|        engine = ScannerEngine(rules_path=scanner_cfg.get("rules_path", "./src/scanner/scan_rules.yaml"))
6239|        rules = engine.get_available_rules()
6240|        table = Table(title="可用扫描规则")
6241|        table.add_column("规则名", style="cyan")
6242|        table.add_column("中文名", style="white")
6243|        table.add_column("描述")
6244|        for r in rules:
6245|            table.add_row(r["name"], r["display_name"], r["description"])
6246|        console.print(table)
6247|    elif hasattr(args, 'scan_list_industries') and args.scan_list_industries:
6248|        # 列出行业板块
6249|        from src.scanner.scanner_engine import ScannerEngine
6250|        engine = ScannerEngine()
6251|        industries = engine.get_industry_list()
6252|        if not industries:
6253|            console.print("[yellow]行业板块数据获取失败[/yellow]")
6254|        else:
6255|            table = Table(title=f"行业板块 ({len(industries)}个)")
6256|            table.add_column("行业", style="cyan")
6257|            table.add_column("涨跌幅%", justify="right")
6258|            for ind in industries[:50]:  # 只显示前50个
6259|                change = ind.get("change_pct", 0)
6260|                style = "red" if change > 0 else "green" if change < 0 else "white"
6261|                table.add_row(ind["name"], f"[{style}]{change:+.2f}[/{style}]")
6262|            console.print(table)
6263|            if len(industries) > 50:
6264|                console.print(f"  [dim]... 共{len(industries)}个行业，仅显示前50个[/dim]")
6265|    elif hasattr(args, 'scan_list_concepts') and args.scan_list_concepts:
6266|        from src.scanner.scanner_engine import ScannerEngine
6267|        engine = ScannerEngine()
6268|        concepts = engine.get_concept_list()
6269|        if not concepts:
6270|            console.print("[yellow]概念板块数据获取失败[/yellow]")
6271|        else:
6272|            table = Table(title=f"概念板块 ({len(concepts)}个)")
6273|            table.add_column("概念", style="cyan")
6274|            table.add_column("涨跌幅%", justify="right")
6275|            for item in concepts[:50]:
6276|                change = item.get("change_pct", 0)
6277|                style = "red" if change > 0 else "green" if change < 0 else "white"
6278|                table.add_row(item["name"], f"[{style}]{change:+.2f}[/{style}]")
6279|            console.print(table)
6280|            if len(concepts) > 50:
6281|                console.print(f"  [dim]... 共{len(concepts)}个概念，仅显示前50个[/dim]")
6282|    elif hasattr(args, 'scan') and args.scan:
6283|        # 全市场扫描（无预算保持旧调用形状；显式预算只附加 budget_seconds）
6284|        _scan_market_kwargs = {
6285|            "rule_name": args.scan or "healthy_pullback",
6286|            "market_query": None,
6287|            "deep": getattr(args, 'scan_deep', False),
6288|            "ai_enabled": not _ai_override.get('disable_ai', False),
6289|        }
6290|        if _cli_scan_budget is not None:
6291|            _scan_market_kwargs["budget_seconds"] = _cli_scan_budget
6292|        scan_market(**_scan_market_kwargs)
6293|    elif hasattr(args, 'events') and args.events:
6294|        # 事件驱动扫描
6295|        scan_events(ai_debug=getattr(args, 'debug', False))
6296|    elif getattr(args, 'batch_backtest_codes', None):
6297|        # 批量回测验证模式
6298|        from datetime import datetime, timedelta
6299|        stock_codes = [normalize_stock_code(item) for item in args.batch_backtest_codes.split(",") if item.strip()]
6300|        if not stock_codes:
6301|            console.print("[red]批量回测验证至少需要一个股票代码[/red]")
6302|            sys.exit(1)
6303|        start_date = args.start or (datetime.now() - timedelta(days=365)).strftime("%Y-%m-%d")
6304|        end_date = args.end or datetime.now().strftime("%Y-%m-%d")
6305|        run_batch_validation(
6306|            stock_codes=stock_codes,
6307|            start_date=start_date,
6308|            end_date=end_date,
6309|            capital=args.capital,
6310|            backtest_mode=args.backtest_mode,
6311|            export_batch_validation_json_path=args.export_batch_validation_json,
6312|            export_batch_validation_txt_path=args.export_batch_validation_txt,
6313|            layer_mode=args.layer_mode,
6314|        )
6315|    elif args.backtest:
6316|        # 回测模式
6317|        from datetime import datetime, timedelta
6318|        start_date = args.start or (datetime.now() - timedelta(days=365)).strftime("%Y-%m-%d")
6319|        end_date = args.end or datetime.now().strftime("%Y-%m-%d")
6320|        run_backtest(
6321|            args.backtest,
6322|            start_date,
6323|            end_date,
6324|            args.capital,
6325|            args.backtest_mode,
6326|            args.export_analysis_json,
6327|            args.export_analysis_txt,
6328|            args.export_layer_comparison_json,
6329|            args.export_layer_comparison_txt,
6330|            args.export_validation_json,
6331|            args.export_validation_txt,
6332|            args.layer_mode,
6333|        )
6334|    elif args.live:
6335|        # 实时行情模式
6336|        analyze_live(args.live, ai_overrides=_ai_override)
6337|    elif args.file:
6338|        # 文件模式
6339|        json_path = args.file
6340|        if not Path(json_path).exists():
6341|            console.print(f"[red]文件不存在: {json_path}[/red]")
6342|            sys.exit(1)
6343|        analyze_json(json_path)
6344|    elif args.chat:
6345|        # Chat Agent对话模式
6346|        from src.chat.agent import run_chat_repl
6347|        config = load_config()
6348|        run_chat_repl(config)
6349|    else:
6350|        # 交互模式
6351|        try:
6352|            analyze_interactive()
6353|        except KeyboardInterrupt:
6354|            console.print("\n[yellow]已取消操作[/yellow]")
6355|
6356|
6357|if __name__ == "__main__":
6358|    main()
6359|
6360|
6361|def research_command(rest: list):
6362|    """research 单股研究工作台（plan/fusion iteration2 R8 + iteration3 J3 接线）。
6363|
6364|    一次单股研究即有中长期比较、系统草稿、待验证节点——不用用户编事实解锁。
6365|    J3：归档读取/按需补采 → 合格因子 → 评估持久化 → 草稿入计划库（可 plan2 找回）。
6366|    用法:
6367|      research <代码>            研究链（归档证据优先；无归档给具体缺口）
6368|      research <代码> --capture  缺失季度联网补采（baostock，真实网络；已归档零重复抓取）
6369|      research <代码> --json     输出机器可读结果（跨入口一致的数据源）
6370|      research <代码> --cash-materials 位置清单.json [--json]
6371|                                 本地原件与供应商留样独立归档待核，不生成研究草稿
6372|      research <代码> --cash-verify 材料ID [--source-check [--industry-check]] [--json]
6373|                                 默认离线比较；source-check当次核对官方PDF及字段，再加industry-check，
6374|                                 合计PDF一次、SSE一次查询本次行业适用性；历史资格仍待核，不生成草稿
6375|      research <代码> --claims 主张.json --checkpoint 描述 --confirm-risk [--ref 证据ID]
6376|        --review-at 2026-10-30T16:00:00+08:00 --refute-if 推翻事实 --on-expiry REVIEW_REQUIRED
6377|                                 检查点从公开入口绑定已核验证据（L2/V4：--ref 可重复；
6378|                                 未给引用列可选证据与缺口；伪引用/错主体拒绝）
6379|    输出：MID/LONG 各一句资格结论与理由 + 系统草稿（已存计划库，未激活） +
6380|    待验证节点 + 严格快照拒收摘要。chat/Web/TUI 未适配研究入口（显式未支持）。
6381|    """
6382|    from rich.console import Console as _C
6383|    from datetime import datetime
6384|    rest = [p for p in (rest or []) if p.strip()]
6385|    if "--cash-verify" in rest or "--source-check" in rest or "--industry-check" in rest:
6386|        from rich.text import Text
6387|        from src.core.research_application import ResearchApplicationService
6388|        from src.data.research_store import ResearchStore
6389|        import json as _json
6390|        def verify_error(code, reason):
6391|            if "--json" in rest:
6392|                print(_json.dumps({"result": "FAILED", "error": code, "reason": reason}, ensure_ascii=False))
6393|            else:
6394|                console.print(Text("现金数值核对失败：" + reason))
6395|        flags = [p for p in rest if p.startswith("--")]
6396|        if any(p not in ("--cash-verify", "--source-check", "--industry-check", "--json") for p in flags):
6397|            verify_error("mixed_research_flags", "不能混用材料导入、采集、主张、检查点或风险参数；请单独核对")
6398|            return
6399|        if ("--cash-verify" not in rest or flags.count("--source-check") > 1
6400|                or flags.count("--industry-check") > 1
### BODY main L5945-6354 (first 80)
5945|def main():
5946|    """主入口"""
5947|    import argparse
5948|    from src.data.source_check import fix_curl_ssl_paths
5949|
5950|    fix_curl_ssl_paths()
5951|
5952|    parser = argparse.ArgumentParser(
5953|        description="暮云思辨投资助手 - AI驱动的A股交易行为约束系统",
5954|        formatter_class=argparse.RawDescriptionHelpFormatter,
5955|        epilog="""
5956|使用示例:
5957|  python -m src.cli.main                              # 交互模式
5958|  python -m src.cli.main sample_data.json             # JSON文件模式
5959|  python -m src.cli.main --live 600519               # 实时行情模式(通过AKShare)
5960|  python -m src.cli.main -l 000001                   # 实时行情模式
5961|  python -m src.cli.main -l 000001 --no-ai           # 实时行情但禁用AI调节
5962|  python -m src.cli.main -l 000001 --ai-provider kimi # 临时切换为Kimi API
5963|  python -m src.cli.main --backtest 600519           # 回测模式(默认近1年)
5964|  python -m src.cli.main --backtest 600519 -s 2024-01-01 -e 2025-01-01  # 自定义区间
5965|  python -m src.cli.main --backtest 600519 --capital 200000  # 自定义初始资金
5966|    python -m src.cli.main --backtest 600519 --backtest-mode legacy_compatible  # 旧版兼容门控
5967|
5968|持仓管理:
5969|  python -m src.cli.main --pos-list                                     # 查看所有持仓
5970|  python -m src.cli.main --pos-add 002192 --name 融捷股份 --price 35.20  # 添加持仓
5971|  python -m src.cli.main --pos-add 002192 --name 融捷股份 --ratio 0.40   # 添加持仓(指定仓位)
5972|  python -m src.cli.main --pos-remove 002192                           # 删除持仓
5973|
5974|一键扫描:
5975|  python -m src.cli.main --portfolio                                   # 分析所有持仓股
5976|    python -m src.cli.main --scan                                        # 全市场默认扫描
5977|    python -m src.cli.main --scan 缩量                                   # 按规则扫描（规则模糊匹配）
5978|    python -m src.cli.main --scan AI                                     # 单个主题词扫描
5979|    python -m src.cli.main --scan AI,半导体,机器人                        # 多个主题词扫描（英文逗号分隔）
5980|    python -m src.cli.main --scan AI --scan-deep --budget 600           # 自动深度分析可选启动预算
5981|
5982|AI配置:
5983|  在 configs/settings.yaml 的 ai 节填写 API Key
5984|  DeepSeek: ai.deepseek.api_key 或环境变量 DEEPSEEK_API_KEY
5985|  Kimi: ai.kimi.api_key 或环境变量 KIMI_API_KEY
5986|        """
5987|    )
5988|    parser.add_argument(
5989|        "file",
5990|        nargs="?",
5991|        help="JSON数据文件路径"
5992|    )
5993|    parser.add_argument(
5994|        "-l", "--live",
5995|        metavar="STOCK_CODE",
5996|        help="实时行情模式，通过AKShare获取股票数据"
5997|    )
5998|    parser.add_argument(
5999|        "-b", "--backtest",
6000|        metavar="STOCK_CODE",
6001|        help="回测模式，用历史数据验证策略"
6002|    )
6003|    parser.add_argument(
6004|        "--batch-backtest-codes",
6005|        metavar="CODES",
6006|        help="批量回测验证股票代码，使用逗号分隔，例如 002192,600519,000001"
6007|    )
6008|    parser.add_argument(
6009|        "-s", "--start",
6010|        metavar="DATE",
6011|        help="回测起始日期 (YYYY-MM-DD)，默认为1年前"
6012|    )
6013|    parser.add_argument(
6014|        "-e", "--end",
6015|        metavar="DATE",
6016|        help="回测结束日期 (YYYY-MM-DD)，默认为今天"
6017|    )
6018|    parser.add_argument(
6019|        "--capital",
6020|        type=float,
6021|        default=100000.0,
6022|        help="回测初始资金 (默认: 100000)"
6023|    )
6024|    parser.add_argument(