"""Native non-Chat RAG consumers must not hide just-selected evidence behind a prefix."""
from types import SimpleNamespace

import pytest

from src.core.ai_modifier import AIModifier
from src.core.event_layer import EventLayer
from src.data.news_client import NewsClient
from src.rag.context import build_event_context, build_modifier_context
from src.rag.embedding import create_embedder
from src.rag.models import RAGDocument, RetrievalResult
from src.rag.retrieval import HybridRetriever
from src.rag.service import RAGService
from src.rag.store import FAISSVectorStore


EVIDENCE = "暴跌应对应该先验证止损条件，再评估持仓风险。"
SOURCE = "风险方法.txt"


def doc(id, text, layers=("AI_Modifier", "Decision"), source=SOURCE, series="cognition"):
    return RAGDocument(id=id, content=text, source_file=f"C:\\strategy\\{source}",
                       metadata={"chapter":"风险复盘", "applicable_layers":list(layers), "series":series})


def late_evidence(id="risk_late_p2"):
    # 有意义的、句尾完整的证据位于250字前缀之后。
    return doc(id, "普通背景陈述与个人历史经历。\n" * 24 + EVIDENCE)


@pytest.mark.parametrize("builder,budget", [
    (build_modifier_context, 1500), (build_event_context, 800), (build_modifier_context, 600),
])
def test_late_evidence_reaches_context_and_origin(builder, budget):
    d = late_evidence()
    context = builder(RetrievalResult(query="暴跌应对 止损 持仓风险", documents=[d]), max_length=budget)
    assert len(context) <= budget
    assert EVIDENCE in context
    assert d.id in context and SOURCE in context and d.chapter in context
    assert "C:\\" not in context
    assert "不是行情或事实核验结果" in context


@pytest.mark.parametrize("builder,budget", [(build_modifier_context, 600), (build_event_context, 800)])
def test_competing_candidates_get_original_sentence_not_hard_prefix(builder, budget):
    docs = [late_evidence("risk_late_p2"), late_evidence("risk_late_p3"),
            doc("short_p1", "止损只能约束风险。")]
    context = builder(RetrievalResult(query="暴跌应对 止损 持仓风险", documents=docs), max_length=budget)
    assert len(context) <= budget
    assert context.count(EVIDENCE) == 2
    ids = [context.index(d.id) for d in docs]
    assert ids == sorted(ids)
    assert "原文节选" in context
    assert "止损只能约束风险。" in context


@pytest.mark.parametrize("builder", [build_modifier_context, build_event_context])
def test_total_budget_includes_header_and_separator(builder):
    d = doc("short_p1", "止损只能约束风险。")
    result = RetrievalResult(query="止损", documents=[d])
    full = builder(result, max_length=1500)
    assert builder(result, max_length=len(full)) == full
    assert builder(result, max_length=1) == ""
    assert not builder(RetrievalResult(query="风险"), max_length=800)


def service():
    docs = [late_evidence(),
            doc("jrz14_p1", "暴跌应对、止损、持仓风险，小说情节不应注入交易分析。", ("Chat",), "金融战争.txt", "war"),
            doc("background_p1", "市场环境需要核实。")]
    embedder = create_embedder("tfidf")
    store = FAISSVectorStore()
    store.add(docs, embedder.embed([d.content for d in docs]))
    retriever = HybridRetriever(embedder, store)
    retriever.index_documents(docs)
    service = RAGService({"enabled": True})
    service._retriever = retriever
    service._initialized = True
    return service


def test_real_event_consumer_gets_late_evidence_within_800():
    obj = EventLayer({"enabled": False}, rag_service=service())
    context = obj._get_rag_context_for_event("持仓风险 暴跌")
    assert EVIDENCE in context
    assert "risk_late_p2" in context
    assert len(context) <= 800
    assert "jrz14_p1" not in context and "小说情节" not in context


def test_real_modifier_consumer_places_rag_in_request_without_paid_api(monkeypatch):
    # 不伪造模型答复；只截获真实分析入口构造的请求，随即中断。
    class StopBeforeGeneration(BaseException):
        pass

    sent = []

    def capture(**kwargs):
        sent.append(kwargs)
        raise StopBeforeGeneration

    def local_news(*args):
        return {"stock_code":"600000","stock_news":[{"title":"盘中暴跌（测试消息）"}],"macro_news":[]}

    monkeypatch.setattr(NewsClient,"gather_news_for_analysis",local_news)
    obj = AIModifier({"enabled":False,"modifier":{"tech_context_enabled":False}},rag_service=service())
    obj.enabled = True
    obj._model = "deepseek-flash"
    obj._client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=capture)))
    sd = SimpleNamespace(stock_name="测试证券",stock_code="600000",price=10.0,change_pct=-4.2)
    with pytest.raises(StopBeforeGeneration):
        obj.analyze(sd)
    assert len(sent) == 1
    messages = sent[0]["messages"]
    assert [m["role"] for m in messages] == ["system", "user"]
    rag = messages[1]["content"].split("--- 策略知识参考 ---\n", 1)[1]
    assert EVIDENCE in rag and SOURCE in rag and "risk_late_p2" in rag
    assert len(rag) <= 1500
    assert "jrz14_p1" not in rag and "小说情节" not in rag
    assert "不是行情或事实核验结果" in rag
