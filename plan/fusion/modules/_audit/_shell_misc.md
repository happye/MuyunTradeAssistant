# TOOL_DEFINITIONS source len=11995
tool names: search_stocks_by_sector, analyze_stock, scan_market, get_portfolio, get_news, search_knowledge, analyze_industry, save_chain_graph, get_main_business, run_command, manage_portfolio, read_file, write_file, list_files, get_fear_index
TOOL_DEFINITIONS = [
    {
        "type": "function",
        "function": {
            "name": "search_stocks_by_sector",
            "description": "按行业/板块关键词搜索股票，返回该行业下的股票列表及涨跌幅信息",
            "parameters": {
                "type": "object",
                "properties": {
                    "keyword": {
                        "type": "string",
                        "description": "行业/板块关键词，如'半导体'、'锂电池'、'光模块'"
                    }
                },
                "required": ["keyword"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "analyze_stock",
            "description": "对A股进行深度分析（技术面+AI情绪面），包含7层分析流程的完整报告。支持多代码：一次传多只（英文逗号/中文逗号/空格分隔），批量返回每只简明卡；多代码属批量AI费用操作，必须先征得用户同意再带 confirm=true",
            "parameters": {
                "type": "object",
                "properties": {
                    "stock_code": {
                        "type": "string",
                        "description": "6位股票代码，支持多只：如'600519'、'600519,000001'、'600519 000001'（分隔符中英文逗号/空格均可）"
                    },
                    "confirm": {
                        "type": "boolean",
                        "description": "仅多代码时需要：用户已明确同意批量AI费用操作后传 true；单只无需传"
                    }
                },
                "required": ["stock_code"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "scan_market",
            "description": "全市场技术面扫描，按指定策略筛选候选股",
            "parameters": {
                "type": "object",
                "properties": {
                    "rule_name": {
                        "type": "string",
                        "description": "扫描策略名称，可选: healthy_pullback(健康回调), steady_advance(温和上涨), shrink_pullback(缩量回调), value_pick(低估值筛选), oversold_watch(超跌错杀观察), theme_members(主题成分股)。也可输入中文关键词如'缩量'、'低估值'。注：放量突破/强势动量/超跌反弹等旧规则已删（不做追涨）",
                        "default": "healthy_pullback"
                    },
                    "query": {
                        "type": "string",
                        "description": "可选的主题词，如'半导体'、'AI算力'、'机器人'、'光模块'。支持多个主题，使用英文逗号分隔，如'AI,半导体,机器人'；系统会自动匹配相关行业和概念，无需区分类型。"
                    }
                },
                "required": []
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_portfolio",
            "description": "获取用户当前持仓列表，包含股票代码、名称、仓位、开仓价、生命周期等信息",
            "parameters": {
                "type": "object",
                "properties": {},
                "required": []
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_news",
            "description": "获取指定股票的最新新闻（个股新闻+宏观快讯）",
            "parameters": {
                "type": "object",
                "properties": {
                    "stock_code": {
                        "type": "string",
                        "description": "6位股票代码，如'600519'"
                    },
                    "max_count": {
                        "type": "integer",
                        "description": "最多返回条数，默认5",
                        "default": 5
                    }
                },
                "required": ["stock_code"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "search_knowledge",
            "description": "搜索策略知识库，检索55+章交易策略和投资心理学内容。适用于用户询问止损止盈方法、交易心理问题、技术分析方法等。返回相关章节的摘要和核心观点。",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "查询内容，如'止损怎么设'、'套牢了怎么办'、'突破买入注意事项'、'大盘环境判断'"
                    }
                },
                "required": ["query"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "analyze_industry",
            "description": "全行业产业链分析（支持任意A股行业/板块/概念）。精链行业（锂电/光伏/半导体/AI算力/黄金/煤炭）返回完整图谱+商品价格+仓单+需求数据；其他行业（如白酒/军工/生猪/钢铁/化工等）自动解析同花顺板块成分股+市值Top8+主营构成抽样+商品价格锚（有期货品种的行业）。用户问任何行业/板块/产业链/供需/周期/上下游问题时必须先调用此工具。",
            "parameters": {
                "type": "object",
                "properties": {
                    "industry": {
                        "type": "string",
                        "description": "行业或主题词，如'锂矿'、'碳酸锂'、'光伏'、'半导体'、'AI算力'、'黄金'、'煤炭'"
                    }
                },
                "required": ["industry"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "save_chain_graph",
            "description": "沉淀产业链图谱：当你完成一个不在图谱内的行业的完整分析后，把你实际梳理出的产业链结构（上中下游环节+代表公司+特点+周期锚点）保存为图谱，下次分析同行业直接复用。graph_yaml格式：sections:{上游:[{环节:xx,特点:xx,代表公司:['002714 牧原股份(生猪养殖)']}],中游:[...],下游:[...]}，可加aliases/description/cycle_anchors/analysis_notes。代表公司只写工具结果里出现过的代码，不确定的不要写。",
            "parameters": {
                "type": "object",
                "properties": {
                    "name": {
        
# TOOL_REGISTRY keys: search_stocks_by_sector, analyze_stock, scan_market, get_portfolio, get_news, search_knowledge, analyze_industry, get_main_business, save_chain_graph, run_command, manage_portfolio, read_file, write_file, list_files, get_fear_index

# web app head L1-50
1|"""暮云思辨 web UI（flask + Jinja2 + Tailwind + htmx）
2|
3|Phase 1+2: scan + analyze + pos + backtest（threading 后台 + htmx 轮询）。
4|_init_engines 在 work 函数内（不阻塞请求，progress 立即显示）。
5|"""
6|
7|import logging
8|import threading
9|from pathlib import Path
10|
11|from flask import Flask, render_template, request
12|
13|from src.web.tasks import get_task, start_task
14|
15|logger = logging.getLogger(__name__)
16|
17|app = Flask(__name__, template_folder=str(Path(__file__).parent / "templates"))
18|app.secret_key = "muyun-dev"
19|
20|_scanner = None
21|_orchestrator = None
22|_portfolio = None
23|# v0.8.9.5（彻查批 A-3）：init 加锁——原 check-then-init 无锁，docstring 声称
24|# "线程安全"与实测不符，两个并发请求可同时通过检查并双重 init_engines
25|_init_lock = threading.Lock()
26|
27|
28|def _init_engines() -> bool:
29|    """lazy 初始化引擎（加锁后线程安全：多线程调时只 init 一次，后续 return True）"""
30|    global _scanner, _orchestrator, _portfolio
31|    with _init_lock:
32|        if _scanner is not None:
33|            return True
34|        try:
35|            from src.chat.tools import _orchestrator as orch, _scanner_engine, init_engines
36|            from src.config import load_config
37|            from src.data.portfolio import PortfolioManager
38|
39|            config = load_config()
40|            init_engines(config)
41|            _scanner = _scanner_engine
42|            _orchestrator = orch
43|            _portfolio = PortfolioManager()
44|            return True
45|        except Exception as e:
46|            logger.error(f"web 引擎初始化失败: {e}")
47|            return False
48|
49|
50|def _scan_work(rule="healthy_pullback", theme=None):

# web around routes - lines with rt or route or @
17|app = Flask(__name__, template_folder=str(Path(__file__).parent / "templates"))
182|@app.route("/")
187|@app.route("/api/ping")
192|@app.route("/scan", methods=["POST"])
202|@app.route("/scan/<task_id>")
223|@app.route("/analyze/<code>", methods=["POST"])
232|@app.route("/analyze-task/<task_id>")
251|@app.route("/backtest/<code>", methods=["POST"])
264|@app.route("/backtest-task/<task_id>")
283|@app.route("/pos/add", methods=["POST"])
307|@app.route("/pos", methods=["GET"])
315|@app.route("/events")
328|@app.route("/calendar")
361|@app.route("/reports")
395|@app.route("/bz", methods=["POST"])
407|@app.route("/bz-task/<task_id>")

# run_cli L3422-3536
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

# start.py imports involving src
1|#!/usr/bin/env python3
2|"""暮云思辨投资助手 - 交互式启动脚本
3|双击即可运行，自动进入交互循环模式。
4|命令行带参数时直接代理给 src.cli.main（支持所有 argparse 参数）。
5|"""
6|
7|import sys
8|import os
9|import copy
10|import math
11|import subprocess
12|import time
13|
14|# 确保工作目录为脚本所在目录
15|os.chdir(os.path.dirname(os.path.abspath(__file__)))
16|
17|# 清理代理环境变量 + NO_PROXY=*：金融数据API(新浪/东财/同花顺)直连更稳，
18|# 走代理会被clash拦截返回456/HTML。NO_PROXY=* 强制 requests/urllib3 对所有域名直连，
19|# 即使开着 clash 系统代理也能跑。必须在import数据模块前设。
20|# baostock 走自研socket不读NO_PROXY，无所谓；akshare/efinance 底层都是requests会读。
21|for _k in ["HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy", "ALL_PROXY", "all_proxy"]:
22|    os.environ.pop(_k, None)
23|os.environ["NO_PROXY"] = "*"   # 所有域名强制直连(绕过clash系统代理)
24|os.environ["no_proxy"] = "*"
25|
26|from src.data.source_check import fix_curl_ssl_paths
27|
28|fix_curl_ssl_paths()
29|
30|# Windows 下设置 UTF-8（通过环境变量，不替换sys.stdout避免与Rich冲突）
31|if sys.platform == "win32":
32|    os.environ.setdefault("PYTHONIOENCODING", "utf-8")
33|    os.system("chcp 65001 >nul 2>&1")
34|
35|VERSION = "v0.8.42"  # 当次行业适用性与现金条件化观察；验收状态见README。
36|
37|# ISS-078：REPL 内新增的降级告警走标准 logging（WARNING+ 无 handler 时经 lastResort
38|# 输出 stderr，plain_errors 过滤器若已挂根 handler 会同步做人话翻译与会话汇总）
39|import logging
40|logger = logging.getLogger("start")
41|
42|# ── 全局状态 ──────────────────────────────────────────────
43|_ai_debug = False   # AI 调试模式（显示完整 AI 交互日志）
44|_no_ai = False      # 禁用 AI 调节层（纯技术面分析）
45|
212|    from src.cli.session_state import resolve_index, last_scan_count
1004|        from src.data.industry_data import list_graphs, delete_auto_graph
1239|        from src.core.benzong import cache as _bz_cache
1256|    from src.core.benzong import auto_score
1341|        from src.core.exit_signals.macro import assess_liquidity_state, assess_market_breadth
1547|        from src.core.benzong.batch_scorer import budget_descriptor
1582|    from src.scanner.scanner_engine import ScannerEngine
1583|    from src.core.benzong.batch_scorer import auto_score_batch
1658|    from src.cli.main import load_config
1678|            from src.data.portfolio import PortfolioManager
1699|        from src.core.benzong.theme_locator import locate_theme_stocks
2031|            from src.cli.session_state import save_last_scan, persist_scan_report
2101|    from src.core.backtest_engine import BacktestEngine
2102|    from src.cli.main import normalize_stock_code
2233|    from src.core.benzong import score_one
2404|            from src.data.source_check import check_all_sources, format_report
2415|        from src.cli import session_state
2421|            from src.core.benzong.batch_scorer import budget_descriptor
2428|        from src.core.benzong import cache as bz_cache
2470|        from src.cli.main import benzong_batch_analyze
2481|        from src.cli.main import benzong_batch_analyze
2486|            from src.core.benzong.batch_scorer import budget_descriptor
2493|        from src.core.benzong import cache as bz_cache
2645|    from src.cli.session_state import live_budget_descriptor
2704|            from src.cli.main import apply_ai_overrides
2716|    from src.cli.session_state import derive_live_config_descriptor
2756|    from src.cli.main import LiveOutcome
2877|        from src.cli.main import load_config as _load_config
2894|        from src.cli import session_state as _ss
2923|                from src.data.akshare_client import AKShareClient
2936|            from src.data.portfolio import PortfolioManager as _PM_multi
2948|        from src.cli import session_state as _ss_la
2968|        from src.data.portfolio import PortfolioManager
3016|        from src.cli import session_state
3094|            from src.data.portfolio import PortfolioManager as _PM_all
3143|        from src.scanner.scanner_engine import ScannerEngine
3159|        from src.scanner.scanner_engine import ScannerEngine
3183|        from src.scanner.scanner_engine import ScannerEngine
3393|        from src.cli.session_state import live_budget_descriptor
3400|        from src.core.benzong.batch_scorer import budget_descriptor
3411|    from src.core.benzong.batch_scorer import budget_descriptor
3430|    from src.cli.main import (
3522|                from src.chat.agent import run_chat_repl
3523|                from src.cli.main import load_config
3543|    # 带命令行参数时直接代理给 src.cli.main（支持全部 argparse 参数）
3547|        completed = subprocess.run([python_exec, "-m", "src.cli.main", *cli_args], cwd=os.getcwd())
3594|            from src.cli.plain_errors import drain_new, render_summary

# agent.py classes/funcs
class ChatAgent L67-847
  __init__ L70-124 :: 初始化Chat Agent
  hard_tool_round_limit L127-132 :: 工具轮次硬上限 = max_tool_rounds × 2。
  _init_ai_client L134-166 :: 初始化AI客户端（复用settings.yaml的ai配置）
  _should_pass_temperature L169-175 :: 判断模型是否支持 temperature 参数。
  _build_params L177-194 :: 构造 create 参数（thinking/max_tokens 按模型分派）。返回 (params, max_tokens键名)。
  _call_api L196-224 :: 调用 chat.completions.create，注入 max_tokens 并兜底降级。
  _call_api_stream L226-292 :: 流式调用：增量打印到控制台，返回 (message, finish_reason)。
  _trim_messages L295-311 :: 裁剪对话历史（保留 system + 最近 N 条），保证 tool/tool_calls 配对完整。
  chat L313-344 :: 处理用户输入，返回AI回复
  _reply_parts L347-388 :: 整理AI回复为 (base正文, suffix追加提示)。
  _finalize_reply L391-394 :: 完整最终文本 = base + suffix（非流式路径）。
  _fold_old_tool_results L398-418 :: 把最早的 tool 结果折叠成短桩，保留最近 keep_recent 条。返回折叠条数。
  _guard_config L420-432 :: 读护栏配置 (启用, 预算比例, 保留最近N条, 窗口)。
  _guard_before_call L434-466 :: 请求前的上下文预算检查。返回 (是否可继续, 说明串)。
  _run_conversation L468-676 :: 执行一轮对话（含function calling循环）
  _is_tool_failure L679-685 :: 判断工具结果是否为失败（TOOL_ERROR_MARK 开头）。
  _execute_tool L687-714 :: 执行单个工具函数
  reset_history L716-735 :: 重置对话历史（保留system消息）。
  _persist_session L739-761 :: 会话状态原子落盘 current.json。
  peek_saved_session L763-774 :: 磁盘上是否有可恢复的会话（非system消息≥1）。
  resume_saved_session L776-804 :: 恢复磁盘会话到内存。返回恢复的对话消息数（不含system，0=未恢复）。
  archive_saved_session L806-817 :: 归档磁盘当前会话（重命名留档，不删除）。返回归档文件名或 None。
  list_sessions L819-824 :: 列出全部会话文件（current + 归档），按修改时间倒序。
  has_unanswered_tail L826-832 :: 会话尾部是否有未获回复的提问（发送失败/中断的标志）。
  _persist_turn L834-847 :: 对话落盘：分析报告/chat/YYYY-MM-DD.md（每天一个文件，追加）。失败不影响主流程。
def _offer_session_resume L850-879 :: 启动期中断恢复提示（ISS-092）：磁盘上有未归档会话 → 问是否恢复。
def run_chat_repl L882-1002 :: Chat REPL主循环

# main argparse section L5945-6200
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