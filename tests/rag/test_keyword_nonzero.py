"""A zero BM25 score cannot add keyword rank credit."""
import pytest

from src.rag.models import RAGDocument
from src.rag.retrieval import HybridRetriever, KeywordRetriever
from src.rag.embedding import create_embedder
from src.rag.store import FAISSVectorStore


@pytest.fixture
def docs():
    return [
        RAGDocument(id="risk", content="止损计划需考虑波动。"),
        RAGDocument(id="valuation", content="盈利质量反映估值。"),
    ]


def test_no_lexical_hits_returns_empty(docs):
    keyword = KeywordRetriever()
    keyword.index(docs)
    assert keyword.search("688256", top_k=5) == []


def test_positive_lexical_hits_are_not_padded_with_zeroes(docs):
    keyword = KeywordRetriever()
    keyword.index(docs)
    results = keyword.search("止损", top_k=5)
    assert [doc_id for doc_id, score in results] == ["risk"]
    assert results[0][1] > 0


def test_hybrid_uses_only_semantic_rank_when_no_lexical_hit(docs):
    embedder = create_embedder("tfidf")
    store = FAISSVectorStore()
    store.add(docs, embedder.embed([d.content for d in docs]))
    hybrid = HybridRetriever(embedder, store, keyword_weight=0.4, semantic_weight=0.6)
    hybrid.index_documents(docs)
    sem = hybrid.retrieve("688256", top_k=2, method="semantic")
    result = hybrid.retrieve("688256", top_k=2, method="hybrid")
    assert [d.id for d in result.documents] == [d.id for d in sem.documents]
    assert result.scores == pytest.approx([0.6 / 61, 0.6 / 62])
