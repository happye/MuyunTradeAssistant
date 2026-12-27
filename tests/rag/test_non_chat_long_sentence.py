"""回归：正常导入的长句不能因为每块预算不足而丢掉全部原文。"""
from pathlib import Path

from src.core.event_layer import EventLayer
from src.rag.context import _source_excerpt
from src.rag.embedding import create_embedder
from src.rag.ingestion import load_strategy_files
from src.rag.models import RetrievalResult
from src.rag.retrieval import HybridRetriever
from src.rag.service import RAGService
from src.rag.store import FAISSVectorStore

# 独立审查复现的新增测试笔记，没有关于实际股票的事实声明。
LONG_NOTES = [
    '在市场出现暴跌、持仓风险明显升高并且需要制定应对策略的情境中，我们应当先明确区分已有的交易计划与临时情绪引发的判断，记录当初建立持仓时依据的主要信息，核实市场已经公布的消息和尚未被证实的传言，检查之前约定的风险条件是否触发，再结合账户当前承担的总风险判断是否需要采取措施，整个过程中应当避免把价格一时波动当成确定的长期趋势，避免因为已经遭遇亏损就放弃此前约定的条件，同时保留每次判断所用的事实来源和数据日期，等相关交易数据与公告都经过核验后重新检视计划的依据是否仍然成立，记录触发条件以及没有触发条件的证据，便于事后分析这次决策究竟依据了哪一项事实。',
    '如果突然的市场暴跌让投资者担心持仓风险，这类应对策略应当优先处理判断所依据的信息是否齐全的问题，首先整理本次收到的公告和公开消息并区分已经确认的经营变化与尚处于讨论状态的预期，再核对这些信息发生的先后顺序以及消息发布时间是否早于作出判断的时刻，然后检查账户此前已经设定的风险边界是否适用于眼前的情况，并且对还没有得到确认的因素保留明确的待核记录，不应当因为看到几条措辞相似的消息就认为自己掌握了几个独立证据，不应当用另一家公司发生过的事件来替代本公司缺少的事实，最后修订风险记录时应保留旧计划的依据，用经过核验的独立证据说明为什么需要或不需要改变已有计划。',
    '面对连续波动或市场暴跌这一类事件时，持仓风险的应对策略首先需要知道有哪些可用且已经核验的证据，可以把价格变化作为需要进一步观察的线索，而不是直接把变化归因于某一个仍未获得证实的新闻，判断过程中应当先核查数据对应的交易日期和证券对象，避免不同时点或者不同公司的材料被错误拼接，核查原计划里写明的观察条件与结束观察的条件，复查每条条件背后的依据是否已经失效，再把仍有待验证的不确定因素记入分析记录，在没有新的可核验事实之前不要将过去经验擅自改写成当前事件已经发生的结论，尤其应该避免用历史案例的结果去推断眼下某一个特定交易日必然出现相同结果。',
]
QUERY = "市场暴跌 持仓风险 应对策略"


def import_notes(folder: Path):
    for i, note in enumerate(LONG_NOTES, 41):
        (folder / f"第{i}章 风险记录验收.txt").write_text(note, encoding="utf-8")
    return load_strategy_files(str(folder))


def assert_event_keeps_originals(result: RetrievalResult, context: str):
    assert len(result.documents) == 3
    assert len(context) <= 800
    assert "不是行情或事实核验结果" in context
    chunks = context.split("\n\n---\n\n")
    assert len(chunks) == 3
    for chunk, doc in zip(chunks, result.documents):
        header, sep, body = chunk.partition("】\n")
        assert sep and "原文节选" in header
        assert doc.id in header and Path(doc.source_file).name in header
        assert doc.content != body and body and body in doc.content
        assert "Decision" in doc.metadata["applicable_layers"]
        assert all(term in body for term in ("暴跌", "持仓风险", "应对策略"))


def test_imported_long_sentences_reach_real_event(tmp_path):
    # 走真实策略导入、混合检索和事件入口；快速回归用项目提供的 TF-IDF，
    # 单独的离线原生 BGE/FAISS 探针复核同一输入，无需付费模型。
    docs = import_notes(tmp_path)
    assert len(docs) == 3
    embedder = create_embedder("tfidf")
    store = FAISSVectorStore()
    store.add(docs, embedder.embed([d.content for d in docs]))
    retriever = HybridRetriever(embedder, store)
    retriever.index_documents(docs)
    service = RAGService({"enabled": True})
    service._retriever = retriever
    service._initialized = True
    result = service.retrieve(QUERY, top_k=3, layer="Decision")
    event = EventLayer({"enabled": False}, rag_service=service)
    context = event._get_rag_context_for_event(QUERY)
    assert_event_keeps_originals(result, context)


def test_excerpt_prefers_complete_sentence_over_truncated_long_sentence():
    short = "已有事实需先核实。"
    text = "暴跌持仓风险应对策略" * 30 + "。" + short
    excerpt = _source_excerpt(text, 100, {"暴跌", "持仓风险", "应对策略"})
    assert excerpt == short
