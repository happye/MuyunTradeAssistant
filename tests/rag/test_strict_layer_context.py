"""Layer eligibility is a requirement, not a relevance preference."""
import pytest

from src.rag.embedding import create_embedder
from src.rag.models import RAGDocument
from src.rag.retrieval import HybridRetriever
from src.rag.service import RAGService
from src.rag.store import FAISSVectorStore


@pytest.fixture
def rag():
    docs = [
        RAGDocument(id="jrz14_p1", content="金融战争舆论攻防的具体过程。小说情节。",
                    metadata={"series": "war", "chapter": "金融战争第14章",
                              "applicable_layers": ["Chat"]}),
        RAGDocument(id="untyped_p1", content="金融战争舆论攻防的具体过程。",
                    metadata={"chapter": "未分类"}),
    ]
    embedder = create_embedder("tfidf")
    store = FAISSVectorStore()
    store.add(docs, embedder.embed([doc.content for doc in docs]))
    retriever = HybridRetriever(embedder, store)
    retriever.index_documents(docs)
    service = RAGService({"enabled": True})
    service._retriever = retriever
    service._initialized = True
    return service


@pytest.mark.parametrize("method", ["keyword", "semantic", "hybrid"])
@pytest.mark.parametrize("layer", ["Decision", "AI_Modifier", "Strategy", "Execution"])
def test_chat_only_never_returned_when_none_eligible(rag, method, layer):
    result = rag.retrieve("金融战争舆论攻防", method=method, layer=layer)
    assert result.documents == []
    assert result.scores == []


def test_chat_remains_available(rag):
    result = rag.retrieve("金融战争舆论攻防", layer="Chat")
    assert [doc.id for doc in result.documents] == ["jrz14_p1"]


@pytest.mark.parametrize("target", ["event", "modifier"])
def test_real_context_builder_does_not_receive_forbidden_story(rag, target):
    assert rag.get_context("金融战争舆论攻防", target=target) == ""


def test_mixed_candidates_keep_the_eligible_document_and_score(rag):
    from src.rag.models import RetrievalResult

    chat_only = RAGDocument(id="story", content="案例",
                            metadata={"applicable_layers": ["Chat"]})
    eligible = RAGDocument(id="method", content="方法",
                           metadata={"applicable_layers": ["Chat", "Decision"]})
    result = rag._retriever._filter_by_layer(
        RetrievalResult(query="风险", documents=[chat_only, eligible],
                        scores=[0.015, 0.012]),
        "Decision", 5, "风险", "hybrid",
    )
    assert result.documents == [eligible]
    assert result.scores == [0.012]
