"""Prepare blind pool without showing reviewers rank, version or similarity."""
import argparse
import hashlib
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--docs", required=True, type=Path)
    parser.add_argument("--questions", required=True, type=Path)
    parser.add_argument("--old", required=True, type=Path)
    parser.add_argument("--new", required=True, type=Path)
    parser.add_argument("--workdir", required=True, type=Path)
    args = parser.parse_args()
    docs = {d["id"]:d for d in json.loads(args.docs.read_bytes())}
    questions = json.loads(args.questions.read_bytes())
    old, new = (json.loads(p.read_bytes()) for p in (args.old, args.new))
    assert old["corpus_sha256"] == hashlib.sha256(args.docs.read_bytes()).hexdigest()
    assert old["questions_sha256"] == hashlib.sha256(args.questions.read_bytes()).hexdigest()
    assert all(old[k] == new[k] for k in ("questions_sha256","corpus_sha256","index_sha256","snapshot"))
    mapped, blind = {}, {}
    for q in questions:
        id = q["id"]
        pool = set(old["results"][id]["top"] + new["results"][id]["top"] + q["source_anchors"])
        ordered = sorted(pool, key=lambda d: hashlib.sha256(f"muyun-D4-20261227|{id}|{d}".encode()).hexdigest())
        mapped[id] = {f"{i+1:02}":d for i,d in enumerate(ordered)}
        blind[id] = {
            "query": q["query"], "kind":q["kind"], "expected":q["expected_answer"], "layer":q["entry"],
            "candidates": [
                dict(slot=slot,title=docs[d]["metadata"]["file_name"],series=docs[d]["metadata"]["series"],
                    applicable_layers=docs[d]["metadata"]["applicable_layers"],full_chunk=docs[d]["content"])
                for slot,d in mapped[id].items()
            ]
        }
    for name, payload in (("pool-map.private.json",mapped),("blind-review.private.json",blind)):
        (args.workdir / name).write_text(json.dumps(payload,ensure_ascii=False,indent=2)+"\n", encoding="utf-8")
    report = args.workdir / "blind-review.private.json"
    print(len(blind),sum(map(len,mapped.values())),hashlib.sha256(report.read_bytes()).hexdigest())


if __name__=="__main__":
    main()
