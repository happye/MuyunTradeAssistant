# V1-G7-RAG-QUALITY：修复原文节选的独立审查退化

## 为什么改

独立审查用三篇允许进入事件研判层的新增策略笔记（275、278、269字；分别只有一个完整句），通过项目真实的文本导入、BGE-small-zh-v1.5嵌入、FAISS、混合检索和持仓事件研判入口复现。“市场暴跌 持仓风险 应对策略”检出了三段；旧固定截断曾输出643字符，上阶段改为优先完整句后，三段都超过各自能分到的预算，实际输出变成0。客户新导入这种资料时，AI会失去本来已查到的策略参考。

这次仅改 `src/rag/context.py` 的 `_source_excerpt`：完整句段优先的规则不变，若一段完整句都放不下，按原检索词覆盖规则取可放入预算的连续原文窗口。仍标“原文节选”，同一文件名、唯一块号和自然排序，不改召回、排序、适用层、数据、模型、总字符预算或 Chat。不会拼凑或改写原文；长句节选可能在句中结束。

## 可测的结果

- 同一真实导入的三篇测试笔记、同一BGE快照和项目原生事件入口，修前/后排序均为 `rz41_p1`、`rz43_p1`、`rz42_p1`。输出从0字符/0块恢复至 **800字符/3块**，其中连续原文210、209、209字；余量用于明确的策略参考提示、来源标签和分隔。三个片段有真实文件名、块号及原文位置与SHA256，均核对为来源原文。仍然满足原800字总预算。测试笔记是独立审查公开的受控复现材料，不声称其内容是证券事实。
- 新导入回归先1失败、1通过，修后与既有上下文回归一起11/11通过。另一断言保证有完整句时仍优先完整句，不让节选取代正常内容。
- 现有RAG、实际消费者及相关计划/事件功能回归：218通过、1跳过（真实付费AI未启用）、0失败，网络、DNS和子进程尝试为0。
- 原9条冻结独立开发题用同真实837块索引、同BGE快照回放，输出结果JSON逐项完全一致，原本已取回且包含同源证据的5/5不变，未据冻结题调参。

没有执行付费生成模型，没有将这次修复当作检索准确率或投资效果的改善。

## 复验

在仓库根运行：

```bash
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 MUYUN_RAG_MAX_THREADS=2
python -B plan/fusion/iteration11/G7_RAG_LONG_SENTENCE_NATIVE_PROBE.py . tests/rag/test_non_chat_long_sentence.py /path/to/local/BGE-snapshot /tmp/long-sentence-results.json
python -B -m pytest tests/rag/test_non_chat_long_sentence.py tests/rag/test_non_chat_evidence_context.py -q
```

结果见 `G7_RAG_LONG_SENTENCE_RESULTS.json`。本次只修该退化，不改变已冻结的 D4 标签、指标和正式验收状态。
