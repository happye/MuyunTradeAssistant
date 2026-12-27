# V1-G7-RAG-QUALITY：让事件、AI修正入口拿到已检出的原文

## 解决的问题

此前 D4 真实检索显示：问为什么亏损票不舍得卖、盈利票反倒先卖，系统已找出对应的原文，送进 AI 修正请求却只截前250字，关键句没有送进去。

同类入口还包括：
- AI Modifier：top3、1500字；
- EventLayer 持仓新闻/事件研判：top3、800字，两处共用；
- TradePlanGenerator 的策略参考：600字，沿用原来 top5。它目前只将参考摘要当交易计划来源锚，不把它假装成已实现的真实模型 thesis。

均是 `src/rag/context.py` 同一种原因：每块固定取前250/200字，不看句子位置，同时老版总预算没计全部标题/分隔符。没有找到合同要求固定截断字符的规定。继续使用原调用方的总预算和已筛出的实际候选，不改 BGE、召回、排序、知识库、Chat 格式或模型参数。

## 做法

共享一个原文输出方法：
1. 全部块装得下就完整传入；装不下按正文预算均分，短块没用完的空间继续供其它候选使用。
2. 需要节选时，在真实原文内择连续句段，尽量覆盖 query 中已有检索词（不重新排序文档，不重查知识库，不用模型改写，也不拼接分散文本），明确标出节选。
3. 加原文唯一块号、文件名和章节；不暴露本地绝对路径，不把策略资料说成当前行情或事实核验。总预算包含题头、引用标签、分隔符和正文。

## 红绿与真实验证

在同一 `3d4ad40` 源码、相同 837 块及 BGE-small-zh-v1.5 原生索引与默认混合检索设置下：

- 回归初版：7 失败、2 通过；修复后 9/9 通过（含 EventLayer 真实消费者方法、AI Modifier 真实请求装配；后者仅在付费模型边界截获请求并中止，不伪造 AI 答复）。
- 定向现有 RAG、CLI 接线、事件、计划生成等回归：216 passed，1 skipped（真实 AI 默认未授权），0 failed，exit 0；DNS、socket 连接和子进程尝试均为 0；既有知识库保护检查通过。
- 另冻 9 条独立开发问题及源文证据位置（SHA256 `89b6f2748f14141864089ef9ceec792fcef54ec5e71da9dd792deefb5d46424c`），先跑旧版再修改。实际检索返回预选目标块的共5题，关键句可见 0/5 → **5/5，且全部能追溯到同一块和文件名**。9/9 排名逐条相同、9/9 严守原总预算、9/9 候选用途层正确、4/4 真正的事件研判入口输出与直接调用相同。其余4题指定证据块本来就没有找回，不把这类问题当作修复成功。E04 旧版曾从另一重叠块碰巧输出同样句子，节选后没显示该句；该问题的指定原文仍漏检，提示不能宣称每道题都改善。
- 这9个场景传入的策略正文及其引用合计 6278→9382字符（+49.4%），所有原有总上限保持。实际模型 token、费用与延迟并未测；本次只优化参考内容，不声称成本下降或投资准确率提升。
- 代码固定后，只读复跑此前 D4 冻结25题及同一批标签（不据它调参）：25/25排序相同，21 个 Chat 原文逐字相同；4个非 Chat 问题（原评测默认2000字符）中，6个检出的正例证据原文可见1/6→6/6，精确来源归属0/6→6/6。两条没有当前行情/公告证据的问题仍仅返回参考资料，新版加明确提示。没有运行生成模型验证选工具或最终回答。
- D4 原始 q08 按实际修正入口 top3/1500 额外复核：原块 `rz60_p3` 排名都为第二，关键句不可见→可见并带来源块标识，总字符801→1499，未超过预算。

## 复验

从旧版和本次修复版的仓库根分别运行同一 `G7_RAG_CONTEXT_NATIVE_PROBE.py`，输入仓库根、同一个已提交 `knowledge/index`、经验证的本地 BGE 快照目录及本次冻结 `G7_RAG_CONTEXT_DEV_SET.json`，最后参数是各自输出 JSON 路径。例如：

```bash
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 MUYUN_RAG_MAX_THREADS=2
python -B /path/G7_RAG_CONTEXT_NATIVE_PROBE.py . /path/knowledge/index /path/BGE-snapshot /path/G7_RAG_CONTEXT_DEV_SET.json /tmp/muyun-context-result.json
python -B -m pytest tests/rag tests/core/test_rag_eval_metrics.py tests/core/test_iss090_cli_rag.py \
  tests/core/test_iss117_q_batch.py tests/core/test_iss117_qr3_closeout.py \
  tests/core/test_signal_authority_iss117.py tests/core/test_trade_plan.py tests/core/test_tech_context_e2e.py -q
```

探针内部拦截 DNS、socket、子进程；正式测试额外由调用方在离线 guard 下执行。回执 `G7_RAG_CONTEXT_RESULTS.json` 记每一道题的前后实际排序、证据是否可见、原生响应字符数及预算。保留原冻结 D4，不动任务编号、分母或状态。未请求真实外部付费模型，预测能力及真人正式引用核验留原合同缺口。
