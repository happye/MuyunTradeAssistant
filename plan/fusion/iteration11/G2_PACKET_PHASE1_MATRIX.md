# G2-PACKET-1 首期：既有入口消费矩阵和黄金场景（只读独立审查）

基线 `e2b1be6`，2026-12-26；与 `plan/fusion/iteration11/PLAN.md` §4、`PROGRESS.json` V1-G2-PACKET 及 `DESIGN.md` ADR-F01/02/03/08 对齐。首期仅冻结消费者、差异及可执行验收，不变更工程/验收状态或权重，二期消除差异后方可工程 +3/98、验收 +3/111。当前 release 为 capture_only；统一展示不是把融合影子策略升级为生产主策略，也不改变持仓或成交权限。

## 1. 数据与权威边界

末端七层 `Orchestrator.analyze()` → `build_decision_packet(dr, sd, ee, confirmed_ratio=ctx.confirmed_weight, position_state=ctx.position_state, account_version=ctx.account_version)`。目前 `Orchestrator.analyze_packet` 已存在但生产消费者仍多为单独调用 builder；同一次分析应只建一个终态 packet。诊断（原始 dr/末端旧 sd）、真正终态 packet、用户已确认持仓事实三者分别显示。跨入口一致性针对同 `decision_id`、账户快照、策略/计划版本，不要求相隔数小时重新计算得相同结果。过往建议仍是原时点记录，账户变化标待核，不用新账户暗改旧 packet。`today` 是待办读取，不执行分析，不重建历史包、不联网；账户确认 `pos confirm` 才记成交。

| 入口 | 现有实际读取/输出链 | 首期状态与确切落点（基线行号） | 二期验收 |
|---|---|---|---|
| l / l 多代码 / l all | `start.py` REPL→`src/cli/main.py::analyze_live`，账户ctx→7层→builder→record_evidence/capture_shadow→`_print_plain_summary(packet=...)`; `display_result` 独立吃旧dr/sd；`record_proposal` 吃旧sd | 摘要已有包，详版215、1213仍使用 `result.decision/position_action`；写建议1197无包 | 同对象给摘要、详版、证据与建议；诊断明确标签；无终态不授权新建议；现有live预算/观察池/无AI缓存不动 |
| la / CLI -p | `analyze_portfolio` 417，批级账户事实→每股ctx→builder 646，证据655、shadow；建议683；后续summary/table直接用末端动作/结果 | 证据有包，用户总览/排序动作仍旧字段；已冻结账户事实继续复用 | 同一批每股一包、同账户版本；汇总按packet动作，不将失败/未开始当WAIT，不隐去受阻退出 |
| chat analyze_stock / run_command l/la | `src/chat/tools.py::analyze_stock` 335–435，builder361→证据372→formatter392；旧sd写建议425。run_command桥读REPL输出 | formatter已调用 `terminal_verdict(packet=...)` 且原始聚合标诊断；未统一显示ID/周期/时点/触发/引用；模型自由复述不等于终态 | 工具返回首屏确定性行动包，包含完整必需字段可追溯；工具截断/会话折叠不能吞硬阻塞；模型解释不能作为另一次裁决。真实DeepSeek尚未验，不称对所有生成文本保证 |
| today | `today_command`4947→`today_service.build_today_view`58，pending113→props127从独立建议簿重建 action/target/reason，无packet字段；`render_today`252 | 真正生产不一致：Proposal类型68及`PortfolioManager.record_proposal`1329只取raw sd；同日去重`ProposalStore.add_proposal`236也只刷新旧字段。历史无decision_id | 新建议随其唯一packet引用与必要终态字段原子保存；HOLD/WAIT/REVIEW不制造新增待办，既有失效/部分成交仍保持；BLOCKED明示待办与实际未成交；旧Proposal标历史未记录/待核，不反向伪造packet或删除旧账。today继续零网络/AI/写入 |
| Web | `src/web/app.py::_analyze_work`75，ctx→旧四元组129→raw sd写149→result dict；POST /analyze→GET /analyze-task/<id> 236→Jinja `analysis_panel.html`18–21读dr/sd | 未建包；终态和执行blocked无摘要，渲染无依据/冲突/触发；分析右下➕按钮是旧手工持仓管理，非成交资格 | worker生成同包，真实任务轮询完成模板显示共享终态；保留账户事实告警；独立手工登记不冒充授权操作；Flask pytest + 实际preview浏览器验视觉，不以存在HTML等价真实交互 |
| TUI | `src/tui/app.py::_analyze_work`176→旧四元组226→raw sd写245→tuple249；`action_analyze`146→`_render_analysis`304，311/316读dr/sd | 未建包，与Web相同 | 同包传Worker结果给真实RichLog，Textual pilot覆盖选中股分析后最终面板；保留错误/无数据状态、手工持仓按钮及现有账户语义 |
| evidence/diff/旧档 | `src/cli/evidence.py::record_evidence`26/88已追加 decision_id/action/target/exec/research/policy/reasons 等，`_write_card`124跟包headline；`diff_evidence`327读JSONL | 缺对完整包可复原的绑定（horizon/as_of/snapshot_id/plan revision/evidence+dissent refs/next_check等），老 ts 是落盘时间；旧dr/sd保留为诊断 | 现有JSONL追加式保存必需包字段或序列化同包（不另造数据库/新包），旧记录缺字段原样“当时未记录”，按decision_id核对，不拿生成时刻冒行情截止；diff 保留原证据和未记录状态 |

`build_decision_packet`（`src/core/analysis_service.py`202–250）目前只构建legacy policy/horizon，as_of为生成墙钟、market_phase固定CLOSE，`evidence_ids/dissent_ids/next_check/invalidation_rules` 多为默认空。二期界限：真实上游确有来源/触发时透传；缺失显示未知/未记录，不能为通过验收编造时间、逻辑、计划版本或引用；完整市场时点数据资格仍按现有非本卡相关任务。G2-READ已验只读研究层（`_print_daily_research_view`、`ResearchApplicationService.get_daily_view`）应复用其 accepted/draft/缺口视图，不把比较研究覆盖 legacy 终态。`scan market deep` 属G5-SNAPSHOT施工，首期不抢改或新增任务。

## 2. 实际基线测量（2个黄金场景，仅确定性合成输入）

复用 `tests/core/test_p_action_explanation.py::case`，临时 HOME 和独立 portfolio/proposals，真 builder、真摘要/detail/chat formatter、Flask真实模板、Textual真实渲染方法、真建议持久化+today读取；无真实账户、网络、AI调用。未走整套Web/TUI交互，二期须补真实路由/Pilot；不把渲染单测冒充全链。

- A01：输入当前30%、旧ADD目标30%、执行ELIGIBLE。真实 builder 输出 HOLD/NOT_NEEDED、target=None；CLI摘要与chat都输出“继续持有，当前没有增减仓建议”。但 CLI详版 `决策:BUY / 仓位动作:空仓观望`，Web/TUI `BUY / 加仓`；实际 `record_proposal` 产生 ADD 0.3、无decision_id；today显示“建议加仓 → 目标仓位30%…实际成交后: pos confirm 600519”。这是实测完整业务冲突，不只是测试命名差异。
- A02：输入确认持有30%、旧CLOSE_ALL、执行BLOCKED（fixture execution block）。包 EXIT/BLOCKED、目标0；CLI摘要/chat输出“退出/卖出，当前执行受阻、无法成交…原动作意图保留”。CLI详版仍 `SELL / 空仓观望`，Web/TUI只显示清仓；实际建议簿今天的清仓建议目标0且缺执行阻塞，仍裸提示 pos confirm。修后退出待办仍保留，但非成交资格、不能假称已卖/继续看好。

## 3. 冻结的 golden 测试矩阵（二期红→绿，既有绿色不重复写）

| 编号 | 独立场景 | 机器可验证断言 |
|---|---|---|
| A01 | 同额ADD→HOLD（上面实测） | 所有终态展示HOLD/NOT_NEEDED、target=None；新ADD建议不落盘，旧同代码未成交待办按原规则失效，真实成交和账户不动；原BUY/ADD仅诊断 |
| A02 | 硬退出被T+1/跌停阻塞（上面实测） | EXIT/BLOCKED/executable=None/目标0/具体阻塞，同一ID；持仓保留，待办不消失、不提示已成交或继续看好 |
| A03 | PlanGuard压制原SELL为HOLD、后置force_exit使原HOLD→EXIT | 复用 `test_action_view` PROBES A/B、`test_p_action_explanation` adopted basis；同一实际依据和原信号诊断，原始信号不得当标题 |
| A04 | OPEN/ADD/REDUCE/EXIT×UNKNOWN/BLOCKED/ELIGIBLE与确认空仓/未知权重 | 复用已有12个 `test_all_public_views_follow_packet_qualification`，补缺入口；UNKNOWN不许显示精确许可，实际资格与交易意图分开，未知持仓不是0 |
| A05 | 同一包含支持证据、反证、UNKNOWN失效条件、下一检查触发、完整数据缺口 | 固定已验证 `DecisionPacket` 测同一ID/时点/周期/政策/目标与各字段完整保留（折叠可展开）；旧档缺数据不补造；结构化缺口不混成风险提醒。样本使用真 builder 能产生的字段及现有 `sample_exit_blocked_packet` 合法包，后者仅验证展示能力，不声称上游已落地 |
| A06 | true portfolio restart after partial fill；旧历史proposal、旧 evidence无packet | 现有G1/T01账户合约保持；从存盘新实例读today，新待办绑定原packet且账户版本变动明示待核，部分成交实际现金/持仓字节不变；历史缺字段“当时未记录”，不以旧建议复算假包。today零AI/网络/写入 |
| A07 | 未生成packet/取数失败；同一decision_id经六端+evidence/diff | 显式无资格/失败，不从诊断字段伪造可执行终态与建议，不把失败/预算未开始显示成观望。相同包序列化内容在所有支持端一致，不要求不同独立请求生成相同uuid；Web轮询、TUI异步和chat模型文本仍分别注明实际验收范围 |

测试落点：扩展 `tests/core/test_p_action_explanation.py`（共享黄金包、CLI/detail、chat formatter、真实proposal→today和evidence roundtrip），复用 `tests/core/test_action_view.py`、`test_analysis_service.py`、`test_m0_account_terminal.py`、`test_p_public_account_closeout.py`、已完成G2只读合约；Web `tests/ui/test_web_account.py` 真实创建/轮询任务；TUI `tests/ui/test_tui_shared_account.py` Textual Pilot；仅必要上游行情/LLM叶替身和故障注入，核心终态/本地存储/公共入口真执行。用户可见前后逐项测，不以用例数代替功能。守卫I/O三项0、受保护哈希不变、全量及独立复核；真实Web preview和付费模型复述若受环境/授权限制准确列未验，禁止把普遍文本忠实保证由prompt或mock证明。

## 4. 实现边界（第二期）

尽量复用当前 `terminal_verdict(packet=...)` 与 `action_headline`，必要的结构化共用投影放已有 `src/cli/action_view.py` 或已有核心服务，不平行开发另一套决策引擎。先补生产建议写入入口消费packet（不修改confirm承诺），随后CLI详情/批汇总、Web/TUI、完整证据字段和today读取；保留现有工具调用/账号共享与观察量更新。不得将影子 MID/LONG 结果晋级主策略、把自由文字改数值/仓位、为测试虚构证据或强行引入市场查询。若必须分两期再交付，工程/验收未满足整条标准则不涨分。
