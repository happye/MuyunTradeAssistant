# start.py parse_input return modes
backtest, batch_backtest, batch_tasks, benzong, benzong_all, benzong_multi, benzong_scan, chat, concepts, debug, diff_evidence, diff_list, doctor, events, expect, fear, help, industries, live, live_all, live_multi, live_scan_all, noai, plan2, pos_add, pos_confirm, pos_list, pos_opening, pos_openinglot, pos_overweight, pos_plan, pos_remove, pos_verify, quit, research, rules, scan, scan_market, scan_review, scan_review_import, shadow, today, watch_pool
count=43

# show_help L75-191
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
135|    L.append(_cmd("bz --manual", "旧交互式手动打分（兜底）"))
136|    L.append(_row())
137|    L.append(_row("● 观察池"))
138|    L.append(_cmd("watch", "在池股 入池价→现价 + 走势（即复盘）"))
139|    L.append(_cmd("watch add <代码|#N> [名] [价]", "手动入池（缺省拉实时价）"))
140|    L.append(_cmd("watch rm <代码>", "移出（出池后分析 WATCH 会重新入池）"))
141|    L.append(_row("  分析出 WATCH 的票自动入池；scan review 用 ✓ 标注在池股"))
142|    L.append(_row())
143|    L.append(_row("● 持仓"))
144|    L.append(_cmd("pos [list]", "持仓列表"))
145|    L.append(_cmd("pos add <代码> [名] [价] [仓位]", "建仓（带价格才生成计划草稿）"))
146|    L.append(_cmd("pos confirm <代码> [--qty 股数 --price 价]", "确认实际成交（带 --qty 入事件账本）"))
147|    L.append(_cmd("pos opening <现金> / openinglot <码 量 成本 [日]>", "期初导入（现金锚定/持仓批次）"))
148|    L.append(_cmd("pos rm <代码>", "删除持仓记录"))
149|    L.append(_cmd("pos plan <代码>|all [--update]", "查看 / 生成 / 更新交易计划"))
150|    L.append(_cmd("pos overweight <代码> [依据]", "超配策略（教学十，只出手一次）"))
151|    L.append(_row())
152|    L.append(_row("● 回测"))
153|    L.append(_cmd("b <代码> [起 止 资金]", "单只回测（默认近1年，10万）"))
154|    L.append(_cmd("bb <代码,代码> [起 止]", "批量回测验证"))
155|    L.append(_row())
156|    L.append(_row("● 市场情报"))
157|    L.append(_cmd("expect [天数]", "预期事件日历 + 透支面板（默认30天）"))
158|    L.append(_cmd("events", "事件驱动预警（事后）"))
159|    L.append(_cmd("fear", "市场恐慌指数 0-100（越高越恐慌）"))
160|    L.append(_cmd("fear history", "多周期回顾 + 走势图（--no-chart 跳绘图）"))
161|    L.append(_cmd("fear backfill [天数]", "涨停池历史回填（断点续传，首次建议跑）"))
162|    L.append(_cmd("chains", "产业链图谱列表 / 管理"))
163|    L.append(_row())
164|    L.append(_row("● 工具与开关"))
165|    L.append(_cmd("doctor", "运行诊断（环境/依赖/配置/缓存）"))
166|    L.append(_cmd("tasks", "批量任务：run 身份/已完成/降级/失败/未记录结果"))
167|    L.append(_cmd("noai / debug", "切换 AI 开关 / AI 调试模式"))
168|    L.append(_cmd("chat", "AI 对话（自然语言跑任意命令+改持仓）"))
169|    L.append(_row("  h | help | ?  显示本菜单        q | quit  退出"))
170|    L.append(_row())
171|    L.append(_row("● 扫描规则速查（scan market / bz scan <规则> 通用）"))
172|    L.append(_row("  healthy_pullback 健康回调★   steady_advance  温和上涨"))
173|    L.append(_row("  shrink_pullback 缩量回调      value_pick      低估值"))
174|    L.append(_row("  theme_members   主题成分      oversold_watch  超跌错杀"))
175|    L.append(_row("  （来源：B站「笨笨的韭菜」教学体系；rules 可看全部参数）"))
176|    L.append(_row())
177|    L.append(_row("● 示例"))
178|    L.append(_row("  scan market AI,半导体    主题扫描 → l all → tasks 看进度"))
179|    L.append(_row("  bz scan 氮化镓 --top 5   主题选股评分"))
180|    L.append(_row("  pos add #1 融捷股份 35.20 0.20   扫描第1只直接建仓"))
181|    L.append(_row("  b 000001 2025-01-01 2026-01-01 200000   自定义区间回测"))
182|    L.append(_row())
183|    L.append(_row("● 提示"))
184|    L.append(_row("  数据源超时会停止等待并降级；底层请求可能仍在运行，避免连续重试"))
185|    L.append(_row("  已放弃的嵌套取数同样跳过快照/K线缓存写入"))
186|    L.append(_row("  主题代码查询与读取共用15秒等待，登录同会话"))
187|    L.append(_row("  备用行情查询与读取共用30秒等待，登录同会话"))
188|    L.append(_row("  Baostock 共享会话忙或超时：立即降级，不另起会话"))
189|    L.append("└" + "─" * (W + 2) + "┘")
190|    print("\n".join(L))
191|    print()

# run_cli body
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
3482|    elif _dispatch_fusion_cli(
3483|        mode,
3484|        args,
3485|        shadow_command=shadow_command,
3486|        plan2_command=plan2_command,
3487|        research_command=research_command,
3488|    ):
3489|        pass
3490|
3491|    elif mode == "noai":
3492|        _no_ai = not _no_ai
3493|        status = "已禁用（纯技术面）" if _no_ai else "已启用"
3494|        print(f"  AI调节层: {status}")
3495|
3496|    elif mode == "debug":
3497|        _ai_debug = not _ai_debug
3498|        status = "开启" if _ai_debug else "关闭"
3499|        print(f"  AI调试模式: {status}")
3500|
3501|    elif _dispatch_backtest_cli(
3502|        mode,
3503|        args,
3504|        run_backtest=run_backtest,
3505|        run_batch_validation=run_batch_validation,
3506|    ):
3507|        pass
3508|
3509|    elif _dispatch_pos_cli(mode, args, manage_positions):
3510|        pass
3511|
3512|    elif mode == "chat":
3513|        # 子进程化（ISS-060遗留）：chat退出即OS整体回收（含torch等导入开销~440MB，
3514|        # 进程内无法卸载模块），主进程零残留、永不import chat/RAG/torch。
3515|        # 仅交互终端走子进程：管道模式下父进程input()预读缓冲会导致子进程丢失stdin行
3516|        if sys.stdin.isatty():
3517|            completed = subprocess.run([find_python(), "-m", "src.chat"], cwd=os.getcwd())
3518|            if completed.returncode != 0:
3519|                print(f"\n  [!] chat 子进程异常退出（code={completed.returncode}）")
3520|        else:
3521|            try:
3522|                from src.chat.agent import run_chat_repl
3523|                from src.cli.main import load_config
3524|            except ImportError as e:
3525|                print(f"\n  [!] Chat 依赖缺失: {e}")
3526|                print("  [!] 请先安装依赖（事实源 requirements.txt）: pip install -r requirements.txt")
3527|                return
3528|            run_chat_repl(load_config())
3529|
3530|    elif _dispatch_benzong_cli(mode, args):
3531|        pass
3532|
3533|    else:
3534|        # 防御兜底：mode 名是 chat run_command 桥 + confirm 硬门的协议，
3535|        # 正常 parse_input 不会产生未知 mode；出现说明桥接层被改坏，宁告警勿静默
3536|        print(f"  [!] 未知执行模式: {mode}（内部协议名，请检查 parse_input/run_cli 派发）")

# start.main body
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
3600|
3601|        # 底栏提示
3602|        tags = []
3603|        if _no_ai:
3604|            tags.append("[NO-AI]")
3605|        if _ai_debug:
3606|            tags.append("[DEBUG]")
3607|        tag_str = " " + " ".join(tags) if tags else ""
3608|        print()
3609|        print("─" * 56)
3610|        print(f"  l+代码 分析 | b+代码 回测 | scan 扫描 | pos 持仓 | h 帮助{tag_str}")
3611|        print("─" * 56)
3612|        print()

# cli.main main() L5945-6354 full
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

# choices lists
"framework_strict", "legacy_compatible"
"decision_only", "decision_strategy", "decision_strategy_execution"
"deepseek", "kimi"

# FILE src/config.py phys=71 nonempty=58
SRC_IMPORTS: 
- assign _ROOT L11
- assign PROJECT_ROOT L12
- assign _DEFAULT_PATH L13
- assign _LOCAL_PATH L14
- def resolve_under_root L17-28 :: 把相对路径锚到仓库根；绝对路径原样 resolve。
- def _deep_merge L31-39 :: 递归合并 override 到 base（override 优先），返回新 dict 不改入参。
- def load_config L42-71 :: 加载配置文件。

# FILE src/__init__.py phys=10 nonempty=8
SRC_IMPORTS: src.data.bs_shim.maybe_install_from_env

# FILE start_tui.py phys=29 nonempty=22
SRC_IMPORTS: src.data.source_check.fix_curl_ssl_paths, src.tui.app.MuyunTUI

# FILE start_web.py phys=34 nonempty=27
SRC_IMPORTS: src.data.source_check.fix_curl_ssl_paths, src.web.app.app

# FILE src/cli/action_view.py phys=154 nonempty=133
SRC_IMPORTS: 
- assign VERDICT_EXIT L21
- assign VERDICT_REDUCE L22
- assign VERDICT_ADD L23
- assign VERDICT_OPEN L24
- assign VERDICT_HOLD L25
- assign VERDICT_WAIT L26
- assign VERDICT_REVIEW L27
- assign _ACTION_CN L29
- def terminal_verdict L40-103 :: 末端 StrategyDecision → 终态行动判定（PROBES A/B 的接线回归锚点）。
- def action_headline L106-124 :: Same first sentence in CLI/chat/cards; qualification never becomes a fill promise.
- def render_action_card L127-154 :: 行动卡人话渲染（DESIGN ADR-F08 顺序：行动+周期→决定理由→阻塞→下次触发→时点）。

# FILE src/cli/evidence.py phys=332 nonempty=306
SRC_IMPORTS: src.cli.action_view.action_headline
- assign _STATE_DIR L21
- assign _EVIDENCE_FILE L22
- assign _REPORT_DIR L23
- def record_evidence L26-121 :: 从一次深分析结果提取证据：JSONL 追加 + 人话证据卡落盘。
- def _write_card L124-211 :: 人话证据卡 → 分析报告/analysis/{ts}_{code}_{name}.md（同分钟同股 _2/_3 防覆盖）。
- def list_diffable L214-239 :: 证据里至少有两条记录的股票（`diff` 无参数时的可对比清单；用户走查 2026-09-26：
- def load_evidence L242-267 :: 读某股最近 limit 条证据（按文件出现序取尾部——JSONL 追加序即时间序，
- def _diff_records L270-324 :: 两条证据记录的字段级比较（S2a 补修 D 组抽纯函数，测试可直调）。
- def diff_evidence L327-332 :: 同股最近两次证据比较。不足两条返回 None（调用方提示需先积累）。

# FILE src/cli/plain_errors.py phys=279 nonempty=258
SRC_IMPORTS: 
- assign WARNING_PATTERNS L23
- def translate L198-203 :: 按映射表翻译。返回 (人话, 影响级别) 或 (None, None)=不认识，透传。
- class PlainLanguageFilter L206-226 meth=['filter'] :: 挂在根 handler 上：命中的告警改写为「⚠ 人话｜原始：…」，并记入会话汇总。
- def install L229-240 :: 把过滤器挂到根 logger 的所有 handler（幂等，重复调用只装一次）。
- def drain_new L243-248 :: 取走自上次 drain 后新产生的 (人话, 级别) 列表（供命令结束时的汇总）。
- def render_summary L251-279 :: 把本轮告警渲染成一行汇总（C 方案）。无告警返回 None。

# FILE src/cli/session_state.py phys=1089 nonempty=956
SRC_IMPORTS: src.core.benzong.batch_scorer.validate_budget_descriptor, src.core.benzong.batch_scorer.BUDGET_STOP_REASON, src.core.benzong.batch_scorer.validate_exec_snapshot
- assign _STATE_DIR L35
- assign _LAST_SCAN_FILE L36
- assign _SCAN_HISTORY_FILE L40
- assign _DEEP_ANALYZED_FILE L44
- assign DEEP_ANALYZED_COMPLETE L46
- assign _REPORT_DIR L49
- assign _STALE_MINUTES L52
- def _atomic_write_json L55-85 :: 原子写 JSON 快照（M2，v0.8.13）。
- class ScanSaveResult L88-101 meth=['__bool__'] :: save_last_scan 结果：快照与历史分别报告，部分成功不冒充全成（M2）。
- def save_last_scan L104-124 :: 存最近 scan 结果列表，并追加一条结构化历史（scan review 复盘用）。
- def append_scan_history L127-150 :: 追加一条扫描历史（JSONL，一行一条，scan review 复盘用）。
- def _read_scan_history_rows L153-184 :: 读历史原始行。返回 (可解析行列表, 损坏行数)。文件不存在返回空。
- def get_scan_history L187-200 :: 读扫描历史。按 timestamp 倒序；days 非空时只保留最近 N 天。
- def _valid_last_scan L203-224 :: last_scan 快照结构校验（M2）：根 dict / timestamp 字符串可解析 /
- def get_last_scan L227-243 :: 读最近 scan。返回 {timestamp, source, count, items} 或 None。
- def resolve_index L246-259 :: 取最近 scan 第 n 只（1-based）。供 #N 快捷用（Step 2）。
- def last_scan_count L262-265 :: 最近 scan 的数量（无 scan 返回 0）。供 #N 越界提示用。
- def _stale_warning L268-279 :: 若 scan 超 _STALE_MINUTES 分钟，返回过期提示，否则空串。
- def get_deep_analyzed L282-303 :: 今天的已深分析记录 {code: {"time": "HH:MM", "source": str}}。非今天返回 {}。
- def deep_record_complete L306-312 :: 当日已析记录是否带完成资格标记（T05-L）。
- def mark_deep_analyzed L315-351 :: 把今天**完整**深分析的股票记入 deep_analyzed.json（带完成资格标记）。失败不抛异常。
- assign _WATCH_FILE L358
- def append_watch_event L361-378 :: 追加观察池事件。action 仅限 add/remove；失败返回 False（调用方决定措辞）。
- def get_watch_events L381-415 :: 读观察池全部事件（按时间升序）。
- def get_watch_active L418-448 :: 重放事件得「在池记录」：remove 抵消对应 code 的 add。
- assign _BATCH_TASKS_FILE L459
- assign _BATCH_TASKS_KEEP L460
- def _load_batch_tasks L463-474 :: 读批量任务账本。根类型/结构坏 → 重置（可见性数据，损坏不值得人工抢救）。
- def _new_batch_run_id L477-482 :: 本 run 的不可混淆令牌：启动时间 + 完整 UUID（同秒连续启动也不会重复）。
- def _canonical_batch_snapshot L485-498 :: 配置身份描述的写入端按 kind 白名单门（T05-I；T05-M 按 kind 选门）。
- assign LIVE_BATCH_KINDS L504
- assign LIVE_BUDGET_SCHEMA L505
- assign LIVE_BUDGET_POLICY L506
- assign LIVE_BUDGET_STOP_REASON L507
- assign _LIVE_BUDGET_KEYS L508
- def _finite_positive_seconds L511-521 :: 有限正数秒归一化；bool/非数值/nan/inf/<=0 一律 None（不静默当无预算）。
- def validate_live_budget_descriptor L524-538 :: 校验 live 批启动预算描述：schema/精确键集/策略/有限正数秒全过才返回规范化副本。
- def live_budget_descriptor L541-546 :: 有限正数秒 → live 批账本预算描述；非法返回 None（写侧与读侧同一道门）。
- def validate_batch_budget L549-559 :: 按 kind 选预算描述门：ba → batch_scorer 原合同；live 三类 → live 合同；其它 None。
- def batch_budget_stop_reason L562-569 :: 该 kind 的白名单预算终止原因；不支持预算的 kind 返回 None。
- assign LIVE_CONFIG_SCHEMA L578
- assign LIVE_CONFIG_SCOPE L579
- assign _LIVE_CONFIG_KEYS L580
- assign _LIVE_CONFIG_SECTIONS L581
- assign _LIVE_AI_KEYS L582
- assign _DEFAULT_AI_PROVIDER L587
- assign _SECRET_KEY_WORDS L591
- assign _SECRET_KEY_SUFFIXES L596
- assign _URL_TOKEN_RE L598
- assign _SK_TOKEN_RE L599
- assign _LIVE_SHA256_RE L600
- assign _LIVE_CONFIG_MAX_DEPTH L602
- assign _DROPPED L603
- def _secret_key_name L606-620 :: 键名是否密钥/凭据/端点类（大小写、下划线/连字符/驼峰变体都算）。
- def _secret_string L623-633 :: 值是否含**独立** URL 或 sk- 凭据 token（前后空白/标点/引号/中文相邻/文本中均可）。
- def _sanitize_live_config L636-681 :: 白名单配置的非秘密规范化副本。
- def _live_config_view L684-710 :: 按实际配置结构取白名单有效值；结构不可安全解释时返回 None（fail-closed）。
- def derive_live_config_descriptor L713-736 :: 从批冻结后的有效配置派生 live 配置指纹描述；不可安全派生返回 None。
- def validate_live_config_descriptor L739-754 :: 校验账本/内存里的 live 配置指纹：schema/固定 scope/精确键集/64 位小写 hex。
- def validate_batch_snapshot L757-768 :: 按 kind 选配置身份门（T05-M）：ba 原执行参数快照合同，live 三类配置指纹。
- def _canonical_batch_budget L771-784 :: 启动预算描述的写入端白名单门（T05-J；T05-L 按 kind 选门）。
- def batch_task_start L787-844 :: 批量任务启动：新建独立 run 并返回令牌；写入失败返回 None（不抛）。
- def batch_task_mark L847-904 :: 批量任务逐项状态更新；返回是否真的记账成功（失败不抛，返回 False）。
- def batch_task_not_started L907-976 :: 登记调度器确认「从未开始」的代码（T05-J 预算到期）；返回是否真的记账成功。
- def get_recent_batch_tasks L979-982 :: 读最近 n 个批量任务（最新在前）。坏记录跳过。
- def watch_entry_of L985-993 :: 某股票的在池信息 {timestamp(入池时间), source, item}；不在池返回 None。
- def persist_scan_report L996-1089 :: scan 结果落盘 markdown 列表。返回路径；失败返回空串。

# FILE src/cli/today_service.py phys=280 nonempty=254
SRC_IMPORTS: src.data.portfolio.PortfolioManager, src.data.portfolio._normalize_stock_code
- assign _ACTION_CN L24
- class TodayCard L27-38 meth=[] :: 一张行动卡（今天该做什么——顺序：行动→理由→阻塞→下次关注）。
- class TodayView L41-55 meth=['needs_action_count'] :: today 视图（三组 + 提示；紧急风险不因分组隐藏）。
- def build_today_view L58-249 :: 从持仓事实+待确认建议构建 today 视图（纯读取，零写入零网络）。
- def render_today L252-280 :: 人话渲染（REPL 用；chat/Web 复用同一服务时自行包 UI）。

# FILE src/tui/app.py phys=338 nonempty=313
SRC_IMPORTS: src.data.akshare_client.AKShareClient, src.data.models.StockData, src.chat.tools._orchestrator, src.chat.tools._scanner_engine, src.chat.tools.init_engines, src.data.portfolio.PortfolioManager, src.config.load_config, src.data.portfolio.POS_ADDED, src.data.portfolio.POS_ALREADY_HELD, src.data.portfolio.POS_INVALID_PRICE, src.data.portfolio.POS_INVALID_RATIO, src.data.portfolio.POS_MISSING_CODE, src.data.portfolio.POS_SAVE_FAILED, src.data.portfolio.add_position_checked, src.data.models.StrategyState, src.data.models.TradeLifecycle
- class MuyunTUI L27-338 meth=['__init__', 'compose', 'on_mount', '_init_engines', 'action_scan', 'action_analyze', '_analyze_work', 'action_add_pos', '_account_text', '_render_analysis', '_selected_code'] :: 暮云思辨 TUI 主界面

# FILE src/web/app.py phys=428 nonempty=375
SRC_IMPORTS: src.web.tasks.get_task, src.web.tasks.start_task, src.data.akshare_client.AKShareClient, src.data.models.StockData, src.core.backtest_engine.BacktestEngine, src.config.load_config, src.cli.main.normalize_stock_code, src.core.benzong.auto_score, src.data.news_client.NewsClient, src.core.expectation.EventCalendar, src.core.expectation.ExpectationOverdrawCalculator, src.data.portfolio.PortfolioManager, src.chat.tools._orchestrator, src.chat.tools._scanner_engine, src.chat.tools.init_engines
- def _init_engines L28-47 :: lazy 初始化引擎（加锁后线程安全：多线程调时只 init 一次，后续 return True）
- def _scan_work L50-69 :: 后台：_init_engines + quick_scan（不阻塞请求）
- def _analyze_work L72-151 :: 后台：_init_engines + _orchestrator.analyze
- def _backtest_work L154-179 :: 后台：_init_engines + BacktestEngine.run
- def index L183-184 :: 
- def ping L188-189 :: 
- def scan L193-199 :: 触发扫描（后台线程，progress 立即返回，_init_engines 在后台）
- def scan_status L203-220 :: 
- def analyze L224-229 :: 触发深度分析（后台，progress 立即）
- def analyze_status L233-248 :: 
- def backtest L252-261 :: 触发回测（后台，progress 立即，结果去 #backtest-panel 不覆盖分析）
- def backtest_status L265-280 :: 
- def pos_add L284-304 :: 加仓（接 PortfolioManager.add_position）
- def pos_list L308-312 :: 
- def events L316-325 :: 事件预警（宏观新闻）
- def calendar L329-358 :: 预期事件日历 + 预期透支度（v0.8.7 预期管理 Phase 1，纯展示不进决策链）
- def reports L362-373 :: 列分析报告（bz/scan markdown，持久化整合）
- def _bz_work L376-392 :: 后台：笨总6维评分 auto_score
- def bz L396-404 :: 触发笨总评分（code 在 form，结果去 #bz-panel）
- def bz_status L408-423 :: 

# FILE src/web/tasks.py phys=70 nonempty=58
SRC_IMPORTS: 
- assign _DONE_TTL_SECONDS L15
- def _prune_done_tasks_locked L18-34 :: 清理超时的已完成任务（须持 _lock 调用）。running 任务永不清理。
- def start_task L37-64 :: 启动后台任务，返回 task_id。fn 返回结果或抛异常。
- def get_task L67-70 :: 查任务状态。返回 {status, result, error, started} 或 None。

# FILE src/chat/__main__.py phys=35 nonempty=28
SRC_IMPORTS: src.chat.agent.run_chat_repl, src.config.load_config
- def main L11-31 :: 

# FILE src/chat/agent.py phys=1002 nonempty=889
SRC_IMPORTS: src.chat.prompts.CHAT_SYSTEM_PROMPT, src.chat.prompts.TOOL_DEFINITIONS, src.chat.session_store.SessionStore, src.chat.tools.TOOL_REGISTRY, src.chat.tools.init_engines, src.chat.tools.shutdown_engines, src.chat.tools.TOOL_ERROR_MARK, src.core.ai_model.CONTEXT_WINDOW_FALLBACK, src.core.ai_model.NO_TEMPERATURE_MODELS, src.core.ai_model.estimate_messages_tokens, src.core.ai_model.is_deepseek_thinking_model, src.core.ai_model.resolve_context_window, src.core.ai_model.thinking_disabled_body
- assign DEFAULT_MAX_HISTORY L37
- assign DEFAULT_MAX_TOOL_ROUNDS L40
- assign DEFAULT_MAX_RESULT_LENGTH L41
- assign DEFAULT_MAX_TOKENS L45
- assign CHAT_REPORT_DIR L47
- assign DEFAULT_SESSION_PERSIST L50
- assign DEFAULT_MAX_FAILED_ROUNDS L53
- assign DEFAULT_CONTEXT_BUDGET_RATIO L56
- assign DEFAULT_KEEP_RECENT_TOOL_RESULTS L57
- assign _FAKE_TOOL_CALL_RE L61
- assign _FOLDED_MARK L64
- class ChatAgent L67-847 meth=['__init__', 'hard_tool_round_limit', '_init_ai_client', '_should_pass_temperature', '_build_params', '_call_api', '_call_api_stream', '_trim_messages', 'chat', '_reply_parts', '_finalize_reply', '_fold_old_tool_results', '_guard_config', '_guard_before_call', '_run_conversation', '_is_tool_failure', '_execute_tool', 'reset_history', '_persist_session', 'peek_saved_session', 'resume_saved_session', 'archive_saved_session', 'list_sessions', 'has_unanswered_tail', '_persist_turn'] :: Chat Agent — 自然语言对话代理
- def _offer_session_resume L850-879 :: 启动期中断恢复提示（ISS-092）：磁盘上有未归档会话 → 问是否恢复。
- def run_chat_repl L882-1002 :: Chat REPL主循环

# FILE src/chat/formatter.py phys=274 nonempty=239
SRC_IMPORTS: src.cli.action_view.action_headline, src.cli.action_view.terminal_verdict
- def format_industry_list L9-25 :: 格式化行业板块列表
- def format_basic_quote L28-36 :: 格式化基础行情（无技术指标时）
- def format_analysis_result L39-187 :: 格式化完整分析结果（纯文本版本）
- def format_scan_result L190-218 :: 格式化市场扫描结果
- def format_portfolio L221-248 :: 格式化持仓列表
- def format_news L251-274 :: 格式化新闻列表

# FILE src/chat/prompts.py phys=407 nonempty=392
SRC_IMPORTS: 
- assign CHAT_SYSTEM_PROMPT L3
- assign TOOL_DEFINITIONS L99

# FILE src/chat/session_store.py phys=206 nonempty=177
SRC_IMPORTS: 
- assign SESSION_FILE_VERSION L25
- assign _VALID_ROLES L28
- class SessionStore L31-206 meth=['__init__', 'dir', 'current_path', 'current_exists', 'save', 'peek', 'load', '_read_current', '_is_valid', '_count_conversation', 'archive_current', '_rename_unique', 'list_sessions'] :: chat 会话文件的读写与归档。所有方法线程安全（内部 IO 锁）。

# FILE src/chat/tools.py phys=1495 nonempty=1314
SRC_IMPORTS: src.core.runtime.build_live_orchestrator, src.scanner.scanner_engine.ScannerEngine, src.data.portfolio.PortfolioManager, src.data.akshare_client.AKShareClient, src.data.portfolio.POSITION_HELD, src.data.portfolio.POSITION_UNKNOWN, src.data.portfolio._normalize_stock_code, src.data.industry_data.build_industry_report, src.data.industry_data.fetch_main_business, src.data.industry_data.save_auto_chain, src.data.portfolio.POS_MISSING_CODE, src.data.portfolio.POS_ALREADY_HELD, src.data.portfolio.POS_INVALID_PRICE, src.data.portfolio.POS_INVALID_RATIO, src.data.portfolio.POS_SAVE_FAILED, src.data.portfolio.POS_ADDED, src.core.trade_plan.draft_prep.prepare_trade_plan_draft, src.core.trade_plan.draft_prep.TP_DATA_UNAVAILABLE, src.core.trade_plan.draft_prep.TP_GENERATE_FAILED, src.core.trade_plan.draft_prep.TP_READY, src.data.akshare_client, src.data.baostock_session, src.rag.service, src.chat.formatter.format_industry_list, src.chat.formatter.format_analysis_result, src.chat.formatter.format_scan_result, src.chat.formatter.format_portfolio, src.data.news_client.NewsClient, src.chat.formatter.format_news, src.rag.service.TARGET_LAYER_MAP, src.rag.context.build_chat_context, src.cli.plain_errors.drain_new, src.cli.plain_errors.render_summary, src.cli.session_state.resolve_index, src.cli.session_state.last_scan_count, src.core.fear_index.get_fear_history_summary, src.core.fear_index.get_fear_report, src.rag.service.RAGService, src.cli.main._watch_pool_touch, src.core.analysis_service.build_decision_packet, src.cli.evidence.record_evidence, src.core.shadow_diff.capture_shadow, src.cli.session_state.save_last_scan, src.chat.formatter.format_basic_quote, src.data.models.StockData, src.data.portfolio.remove_position_checked, src.data.portfolio.activate_overweight_checked, src.data.portfolio.OW_MISSING_CODE, src.data.portfolio.OW_NOT_HELD, src.data.portfolio.OW_NO_PLAN, src.data.portfolio.OW_ALREADY_EXECUTED, src.data.portfolio.OW_RISE_REJECTED, src.data.portfolio.OW_SAVE_FAILED, src.data.portfolio.OW_ACTIVATED, src.data.portfolio.add_position_checked
- assign TOOL_ERROR_MARK L30
- def _normalize_code L33-50 :: 股票代码规范化（v0.8.7.8 裁决修复 H05）：
- def init_engines L59-123 :: 初始化所有底层引擎（ChatAgent启动时调用一次）
- def shutdown_engines L126-172 :: 释放Chat Agent占用的底层引擎资源（chat退出时调用）。
- def search_stocks_by_sector L175-189 :: 按行业/板块搜索股票
- def _get_stock_data_with_timeout L192-214 :: 带超时的 get_stock_data，防 akshare/baostock 挂起卡死 chat。
- def _split_codes_arg L217-237 :: 解析多代码参数（ISS-087）：英文逗号/中文逗号/顿号/分号/空格均可作分隔符。
- def analyze_stock L240-264 :: 对股票进行深度分析（支持单只或多只，多只用逗号/空格分隔）
- def _analyze_stock_single L267-439 :: 单只深度分析（原 analyze_stock 主体，供多代码调度器复用）
- def scan_market L442-504 :: 全市场扫描
- def get_portfolio L507-541 :: 获取持仓列表
- def get_news L544-561 :: 获取股票新闻
- assign TOOL_REGISTRY L565
- def search_knowledge L584-621 :: 搜索策略知识库（v0.8.1 RAG）
- def _industry_account_view L624-669 :: One account snapshot for industry location. Does not fetch a price.
- def analyze_industry L672-707 :: 行业产业链深度分析（ISS-061）。
- def get_main_business L710-734 :: 个股主营构成（ISS-061）--个股在产业链中的环节定位证据。
- def save_chain_graph L737-760 :: 图谱自举（ISS-061 v4）：AI把梳理出的产业链结构沉淀到 configs/industry_chains_auto.yaml。
- class _TeeBuf L777-800 meth=['__init__', 'write', 'flush'] :: 双写缓冲：命令输出实时回显终端 + 缓冲留存喂 AI。
- class _InputPatcher L803-847 meth=['__init__', '__enter__', '__exit__'] :: 临时替换 builtins.input：把命令内的交互确认映射到 confirm 参数。
- def _get_start_module L850-868 :: 惰性导入 start.py（REPL 入口），复用其 parse_input/run_cli。
- def _reload_portfolio_manager L871-885 :: 命令/持仓操作后无条件重读 portfolio.yaml。
- def _confirm_gate L888-912 :: 批量AI费用/写盘操作的 confirm 硬门：不带 confirm 直接拒绝（返回拒绝消息）。
- def _finalize_output L915-933 :: 命令输出收尾：追加人话告警汇总（plain_errors）+ 空输出兜底 + 尾注。
- def run_command L936-996 :: 执行 REPL 原生命令（v0.8.8 命令桥）。输出实时回显终端并捕获给 AI。
- def _plain_trade_plan_lines L1000-1032 :: T04-C：chat 展示 TradePlan 的纯文本行（对齐 CLI _display_trade_plan 去色后）。
- def _render_add_outcome L1035-1065 :: 按 T04-B/C CLI add 去色文案写入 chat 缓冲。
- def _chat_attach_trade_plan L1068-1131 :: T04-C：chat 侧生成草稿；confirm=True 视为 Y（对齐 _InputPatcher）。
- def manage_portfolio L1134-1322 :: 修改本地持仓文件 portfolio.yaml（v0.8.8，写操作带 confirm 硬门）。
- assign _REPO_ROOT L1330
- assign _FILES_READ_ROOT L1331
- assign _FILES_WRITE_ROOT L1332
- assign _SECRET_FILES L1334
- assign _MAX_FILE_IO_BYTES L1335
- assign _LIST_SKIP_DIRS L1336
- assign _LIST_MAX_ENTRIES L1338
- def _resolve_in_root L1341-1352 :: 把 AI 给的相对路径解析进 root 内，返回 resolve 后的绝对路径。
- def read_file L1355-1382 :: 读取仓库内的文本文件（沙箱：不能读仓库外的文件）。
- def write_file L1385-1403 :: 把文本写入 AI笔记/ 专属目录（可带子目录自动创建；已存在则覆盖）。
- def list_files L1406-1443 :: 列出仓库（或其子目录）内的文件与目录，供 AI 找文件。subdir 空=仓库根。
- def get_fear_index L1446-1495 :: 获取市场恐慌指数（v0.8.10，纯客观计算）：总分+成分明细+多周期摘要。

# chat/tools TOOLS / schemas
found token AVAILABLE
dict-like keys sample: analyze_industry, analyze_stock, code, get_fear_index, get_main_business, get_news, get_portfolio, list_files, manage_portfolio, price, read_file, run_command, save_chain_graph, scan_market, search_knowledge, search_stocks_by_sector, turnover_rate, volume_ratio, write_file
name fields: 
top assign logger L26
top assign TOOL_ERROR_MARK L30
top assign _orchestrator L53
top assign _scanner_engine L54
top assign _portfolio_manager L55
top assign _rag_service L56
top assign TOOL_REGISTRY L565
top assign _start_module L774
top assign _REPO_ROOT L1330
top assign _FILES_READ_ROOT L1331
top assign _FILES_WRITE_ROOT L1332
top assign _SECRET_FILES L1334
top assign _MAX_FILE_IO_BYTES L1335
top assign _LIST_SKIP_DIRS L1336
top assign _LIST_MAX_ENTRIES L1338

# web routes patterns
@app\.(route|get|post|api_route) -> ['route', 'route', 'route', 'route', 'route', 'route', 'route', 'route', 'route', 'route', 'route', 'route', 'route', 'route', 'route']
Flask -> ['Flask', 'Flask']
web def _init_engines L28-47
web def _scan_work L50-69
web def _analyze_work L72-151
web def _backtest_work L154-179
web def index L183-184
web def ping L188-189
web def scan L193-199
web def scan_status L203-220
web def analyze L224-229
web def analyze_status L233-248
web def backtest L252-261
web def backtest_status L265-280
web def pos_add L284-304
web def pos_list L308-312
web def events L316-325
web def calendar L329-358
web def reports L362-373
web def _bz_work L376-392
web def bz L396-404
web def bz_status L408-423

# tui method docs
  __init__ L43-49 :: 
  compose L51-56 :: 
  on_mount L58-66 :: 
  _init_engines L68-87 :: 初始化底层引擎（复用 chat/tools.py）。失败不崩，降级提示。
  action_scan L90-143 :: scan market，worker 异步不卡 UI
  action_analyze L146-174 :: 深度分析选中股，worker 异步
  _analyze_work L176-249 :: 同步：取数据 + 调 _orchestrator.analyze（worker 线程跑，复用 tools.analyze_stock 模式）
  action_add_pos L252-293 :: 加仓选中股（默认 20%）
  _account_text L296-302 :: 
  _render_analysis L304-331 :: 渲染分析结果（结构化字段 -> 文本，不走 formatter）
  _selected_code L333-338 :: 取当前选中行的 row_key（=股票代码）