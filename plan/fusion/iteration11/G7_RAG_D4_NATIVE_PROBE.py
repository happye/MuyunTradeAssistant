"""D4 native offline probe: measure evidence/results before answer generation."""
import hashlib
import json
import sys
from pathlib import Path

QUESTIONS_SHA = "328411ec46dbf01373cf6b1b5636e003940f5597e580297b2f05c1dc5ca022c7"


def deny_connections(event, _args):
    if event in {"socket.connect", "socket.getaddrinfo", "subprocess.Popen"}:
        raise RuntimeError(f"Offline probe denied {event}")


def run(tree, source_index, snapshot, questions_path, output_path):
    sys.addaudithook(deny_connections)
    sys.path.insert(0, str(tree))
    import yaml
    from src.chat import tools
    from src.rag.service import RAGService, TARGET_LAYER_MAP

    question_bytes = questions_path.read_bytes()
    assert hashlib.sha256(question_bytes).hexdigest() == QUESTIONS_SHA
    questions = json.loads(question_bytes)
    config = yaml.safe_load((tree / "configs/settings.yaml").read_text())["rag"]
    assert config["embedding"]["provider"] == "sentence" and not config["reranker"]["enabled"]
    assert config["retrieval_method"] == "hybrid"
    config["index_dir"] = str(source_index)
    config["embedding"]["model"] = str(snapshot)
    config["knowledge_dir"] = str(tree / "投资策略（持续更新）")
    assert (snapshot / "config.json").is_file()

    # Both versions load the exact same immutable comparison snapshot. Initialize the
    # native retrieval components without rewriting/migrating the shipped index metadata.
    svc = RAGService(config)
    svc._embedder = svc._prepare_embedder()
    from src.rag.embedding import SentenceEmbedder
    from src.rag.store import create_vector_store
    assert isinstance(svc._embedder, SentenceEmbedder), "No fallback embedding allowed"
    svc._store = create_vector_store(prefer_faiss=True)
    assert svc._store.load(svc.index_dir) and svc._store.size == 837
    assert svc._store.__class__.__name__.lower().startswith("faiss")
    assert svc._embedder.embed_query("投资研究").shape == (512,)
    svc._create_retriever()
    svc._initialized = True
    tools._rag_service = svc

    results = {}
    for q in questions:
        layer = TARGET_LAYER_MAP[q["entry"]]
        res = svc.retrieve(q["query"], top_k=5, layer=layer)
        if q["entry"] == "chat":
            context = tools.search_knowledge(q["query"])
        else:
            context = svc.get_context(q["query"], target=q["entry"], top_k=5)
        assert res.documents and context, q["id"]
        results[q["id"]] = {
            "top": [doc.id for doc in res.documents],
            "context": context,
        }
    receipt = {
        "questions_sha256": QUESTIONS_SHA,
        "corpus_sha256": hashlib.sha256((source_index / "docs.json").read_bytes()).hexdigest(),
        "index_sha256": hashlib.sha256((source_index / "index.faiss").read_bytes()).hexdigest(),
        "snapshot": snapshot.name,
        "results": results,
    }
    output_path.write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    run(*(Path(arg).resolve() for arg in sys.argv[1:]))
