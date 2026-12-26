"""Chat must expose the evidence block, not merely the opening anecdote."""
from src.rag.models import RAGDocument, RetrievalResult
from src.chat import tools
from src.rag.embedding import create_embedder
from src.rag.retrieval import HybridRetriever
from src.rag.service import RAGService
from src.rag.store import FAISSVectorStore


def _doc(doc_id="ot_cycle_p1", series="other", source_file="/knowledge/周期研究.md"):
    return RAGDocument(
        id=doc_id,
        content="行业周期背景。" * 47 + "实际判断：低价持续累库表示过剩未出清。",
        metadata={"chapter": "周期方法论", "applicable_layers": ["Chat"], "series": series},
        source_file=source_file,
    )


def test_chat_keeps_the_key_evidence_after_300_chars():
    d = _doc()
    context = RetrievalResult(query="周期", documents=[d], scores=[0.01]).format_context(3000)
    assert len(d.content) > 300
    assert d.content in context
    assert "周期研究.md" in context and d.id in context and d.chapter in context
    assert "/knowledge/" not in context
    assert "相关度:0.01" not in context


def test_context_budget_includes_headers_and_separators_without_partial_blocks():
    docs = [_doc("ot_cycle_p1"), _doc("ot_cycle_p2")]
    result = RetrievalResult(query="周期", documents=docs, scores=[0.01, 0.01])
    full = result.format_context(3000)
    just_below_full = result.format_context(len(full) - 1)
    assert docs[0].content in just_below_full
    assert docs[0].id in just_below_full and docs[1].id not in just_below_full
    assert len(just_below_full) <= len(full) - 1
    assert result.format_context(len(just_below_full) - 1) == ""


def test_native_search_knowledge_publishes_full_evidence_and_marks_fiction(monkeypatch):
    d = _doc("jrz14_p1", "war", r"C:\knowledge\金融战争第14章.txt")
    embedder = create_embedder("tfidf")
    store = FAISSVectorStore()
    store.add([d], embedder.embed([d.content]))
    retriever = HybridRetriever(embedder, store)
    retriever.index_documents([d])
    rag = RAGService({"enabled": True})
    rag._retriever = retriever
    rag._initialized = True
    monkeypatch.setattr(tools, "_rag_service", rag)
    result = tools.search_knowledge("行业周期")
    assert d.content in result
    assert d.id in result and "金融战争第14章.txt" in result
    assert "纪实小说" in result and "C:\\" not in result
    assert "相关度" not in result
