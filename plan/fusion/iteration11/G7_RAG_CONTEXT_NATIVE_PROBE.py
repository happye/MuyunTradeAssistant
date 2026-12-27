"""Native BGE/FAISS evidence-visibility probe (no generation and no external requests)."""
import hashlib
import json
import sys
from pathlib import Path

DEV_SHA = "89b6f2748f14141864089ef9ceec792fcef54ec5e71da9dd792deefb5d46424c"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def block_network(event, args):
    if event in {"socket.connect", "socket.getaddrinfo", "subprocess.Popen"}:
        raise RuntimeError(f"Offline probe denied {event}")


def run(tree, index, snapshot, dev, output):
    sys.addaudithook(block_network)
    sys.path.insert(0, str(tree))
    import yaml
    from src.rag.service import RAGService, TARGET_LAYER_MAP
    from src.rag.embedding import SentenceEmbedder
    from src.rag.store import create_vector_store
    from src.core.event_layer import EventLayer

    assert sha(dev.read_bytes()) == DEV_SHA
    config = yaml.safe_load((tree/"configs/settings.yaml").read_text())["rag"]
    config["index_dir"] = str(index)
    config["knowledge_dir"] = str(tree/"投资策略（持续更新）")
    config["embedding"]["model"] = str(snapshot)
    svc = RAGService(config)
    svc._embedder = svc._prepare_embedder()
    assert isinstance(svc._embedder, SentenceEmbedder)
    svc._store = create_vector_store(prefer_faiss=True)
    assert svc._store.load(str(index)) and svc._store.size == 837
    assert svc._embedder.embed_query("投资研究").shape == (512,)
    svc._create_retriever()
    svc._initialized = True
    docs = {d.id:d for d in svc._store._docs}
    cases = []
    for q in json.loads(dev.read_bytes()):
        d = docs[q["docid"]]
        witness = d.content[q["witness_begin"]:q["witness_end"]]
        assert sha(witness.encode()) == q["witness_sha256"]
        top_k = 5 if q["budget"] == 600 else 3
        target = q["target"]
        layer = TARGET_LAYER_MAP[target]
        res = svc.retrieve(q["query"], top_k=top_k, layer=layer)
        text = svc.get_context(q["query"], target=target, top_k=top_k, max_length=q["budget"])
        eligible = all(layer in r.metadata.get("applicable_layers",[]) for r in res.documents)
        assert eligible
        event_text_matches = None
        if target == "event":
            event = EventLayer({"enabled":False},rag_service=svc)
            event_text_matches = event._get_rag_context_for_event(q["query"]) == text
        source_header = f" | {d.id} | {d.source_file.replace(chr(92), '/').rsplit('/',1)[-1]}"
        linked_witness = any(source_header in part.partition("】\n")[0] and witness in part.partition("】\n")[2]
                             for part in text.split("\n\n---\n\n"))
        cases.append({"id":q["id"], "rank":[x.id for x in res.documents], "linked_witness_visible":linked_witness,
                      "expected_retrieved": d.id in {x.id for x in res.documents},
                      "witness_visible": witness in text, "source_block_visible":d.id in text,
                      "chars":len(text),"budget":q["budget"],"within_budget":len(text)<=q["budget"],
                      "eligible":eligible,"native_event_caller_equal":event_text_matches})
    output.write_text(json.dumps({"dev_sha":DEV_SHA,"docs_sha":sha((index/"docs.json").read_bytes()),
                                 "index_sha":sha((index/"index.faiss").read_bytes()),"snapshot":snapshot.name,
                                 "cases":cases},ensure_ascii=False,indent=2)+"\n")
    print(json.dumps(cases,ensure_ascii=False,indent=2))


if __name__=="__main__":
    run(*(Path(a).resolve() for a in sys.argv[1:]))
