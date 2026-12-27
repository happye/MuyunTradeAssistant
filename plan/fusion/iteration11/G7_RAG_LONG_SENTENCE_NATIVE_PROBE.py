"""Real, offline BGE/FAISS probe of the long-sentence event regression."""
import hashlib
import importlib.util
import json
import sys
import tempfile
from pathlib import Path


def block_network(event, args):
    if event in {"socket.connect", "socket.getaddrinfo", "subprocess.Popen"}:
        raise RuntimeError(f"Offline probe denied {event}")


def run(repo, test_file, snapshot, output):
    sys.addaudithook(block_network)
    sys.path.insert(0, str(repo))
    import yaml
    from src.core.event_layer import EventLayer
    from src.rag.service import RAGService
    from src.rag.embedding import SentenceEmbedder
    from src.rag.store import create_vector_store

    spec = importlib.util.spec_from_file_location("long_sentence_fixture", test_file)
    fixture = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fixture)
    with tempfile.TemporaryDirectory(prefix="muyun-long-sentence-") as directory:
        tmp = Path(directory)
        sources = tmp / "sources"
        sources.mkdir()
        docs = fixture.import_notes(sources)
        assert len(docs) == 3
        config = yaml.safe_load((repo / "configs/settings.yaml").read_text())["rag"]
        config["index_dir"] = str(tmp / "index")
        config["knowledge_dir"] = str(sources)
        config["embedding"]["model"] = str(snapshot)
        svc = RAGService(config)
        svc._embedder = svc._prepare_embedder()
        assert isinstance(svc._embedder, SentenceEmbedder)
        svc._store = create_vector_store(prefer_faiss=True)
        vectors = svc._embedder.embed([d.content for d in docs])
        assert vectors.shape == (3, 512)
        svc._store.add(docs, vectors)
        svc._create_retriever()
        svc._initialized = True
        query = fixture.QUERY
        result = svc.retrieve(query, top_k=3, layer="Decision")
        event = EventLayer({"enabled": False}, rag_service=svc)
        actual_out = event._get_rag_context_for_event(query)
        assert actual_out == svc.get_context(query, target="event", top_k=3, max_length=800)
        # 记录旧版空值；修复后的非空结果依据同一回归断言核验。
        if actual_out:
            fixture.assert_event_keeps_originals(result, actual_out)
        excerpts = []
        for part in actual_out.split("\n\n---\n\n") if actual_out else []:
            header, _, body = part.partition("】\n")
            doc = next(doc for doc in result.documents if doc.id in header)
            start = doc.content.index(body)
            excerpts.append({
                "id": doc.id,
                "file": Path(doc.source_file).name,
                "start": start,
                "end": start + len(body),
                "chars": len(body),
                "sha256": hashlib.sha256(body.encode()).hexdigest(),
                "exact_source": body == doc.content[start:start + len(body)],
                "excerpt_label": "原文节选" in header,
            })
        record = {
            "query": query, "snapshot": snapshot.name, "embedding_shape": list(vectors.shape),
            "docs": [{"id": d.id, "chars": len(d.content), "allowed_layers": d.metadata["applicable_layers"],
                      "source_sha256": hashlib.sha256(d.content.encode()).hexdigest()} for d in docs],
            "rank": [d.id for d in result.documents],
            "chars": len(actual_out), "budget": 800,
            "within_budget": len(actual_out) <= 800, "same_native_consumer": True,
            "excerpts": excerpts,
        }
        output.write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n")
        print(json.dumps(record, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    run(*(Path(arg).resolve() for arg in sys.argv[1:]))
