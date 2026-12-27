"""D4 benchmark scoring; requires probe JSON locally, never generates relevance labels."""
import argparse
import collections
import hashlib
import json
import math
import statistics
from pathlib import Path

FROZEN_LABEL_SHA = "258cd55fb68f5c43755095177d00aff5037295c3d5958959eb75ea71722c8871"
FROZEN_CORPUS_SHA = "73c29b7765bddc12188cbe7f2202bba9ce6efc5865303c8e3028cdb58c81aa9f"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def load(path, expected_sha=None):
    b = path.read_bytes()
    if expected_sha:
        assert sha(b) == expected_sha, path
    return json.loads(b)


def dcg(grades):
    return sum(grade / math.log2(i + 2) for i, grade in enumerate(grades))


def avg(values):
    clean = [v for v in values if v is not None]
    return round(statistics.mean(clean), 6) if clean else None


def visible_evidence(doc, row, context, version, entry):
    raw = doc["content"]
    lo, hi = row["witness_begin"], row["witness_end"]
    witness = raw[lo:hi]
    assert 0 <= lo < hi <= len(raw)
    assert sha(witness.encode()) == row["witness_sha256"]
    chapter = doc["metadata"]["chapter"]
    file_name = row["source_file"].rsplit("/", 1)[-1]
    if entry == "chat" and version == "new":
        extra = " | 纪实小说，仅供对话参考" if row["series"] == "war" else ""
        visible = f"【{chapter} | {doc['id']} | {file_name}{extra}】\n{raw}" in context
        return visible, visible
    limits = {"chat": 300, "event": 200, "modifier": 250}
    partial = raw[:limits[entry]]
    present = bool(partial.strip()) and partial.strip() in context and chapter in context and hi <= len(partial)
    return present, False


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--docs", type=Path, required=True)
    parser.add_argument("--questions", type=Path, required=True)
    parser.add_argument("--labels", type=Path, required=True)
    parser.add_argument("--old", type=Path, required=True)
    parser.add_argument("--new", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    docs = {x["id"]: x for x in load(args.docs, FROZEN_CORPUS_SHA)}
    qrels = load(args.labels, FROZEN_LABEL_SHA)
    questions = load(args.questions, qrels["questions_sha256"])
    labels = collections.defaultdict(dict)
    for r in qrels["labels"]:
        assert r["block_id"] not in labels[r["question_id"]]
        assert r["grade"] in (0, 1, 2)
        assert r["source_file"] == docs[r["block_id"]]["source_file"].replace("\\", "/")
        labels[r["question_id"]][r["block_id"]] = r

    measurements = {}
    for version in ("old", "new"):
        probe = load(getattr(args, version))
        assert probe["questions_sha256"] == qrels["questions_sha256"]
        assert probe["corpus_sha256"] == FROZEN_CORPUS_SHA
        measurements[version] = {}
        for q in questions:
            qid = q["id"]
            row_labels = labels[qid]
            rec = probe["results"][qid]
            top = rec["top"]
            assert len(top) == len(set(top)) and set(top) <= set(row_labels)
            assert set(q["source_anchors"]) <= set(row_labels)
            grades = [row_labels[k]["grade"] for k in top]
            relevant = [r for r in row_labels.values() if r["grade"] > 0]
            ideal = sorted((r["grade"] for r in relevant), reverse=True)[:5]
            assert bool(relevant) == (q["kind"] != "not_kb")
            evidence, traces = [], []
            for doc_id, grade in zip(top, grades, strict=True):
                if grade == 0:
                    continue
                v, t = visible_evidence(docs[doc_id], row_labels[doc_id], rec["context"], version, q["entry"])
                if v:
                    evidence.append(doc_id)
                if t:
                    traces.append(doc_id)
            all_anchors = set(q["source_anchors"])
            measurements[version][qid] = {
                "pool_recall_at5": sum(g > 0 for g in grades) / len(relevant) if relevant else None,
                "pool_mrr": next((1 / (i + 1) for i, g in enumerate(grades) if g), 0.) if relevant else None,
                "pool_ndcg_at5": dcg(grades) / dcg(ideal) if relevant else None,
                "top1_grade": grades[0] if top else None,
                "direct_hit_at5": 2 in grades if relevant else None,
                "context_available": bool(rec["context"]),
                "not_kb_explicit_tool_warning": ("不是行情或事实核验结果" in rec["context"]) if not relevant else None,
                "ranked": [{"block": doc_id, "grade": grade} for doc_id, grade in zip(top, grades, strict=True)],
                "witness_visible": evidence,
                "witness_with_exact_block_and_source": traces,
                "all_prefrozen_anchors_visible": all_anchors <= set(evidence) if all_anchors else None,
                "out_of_layer": [k for k in top if (
                    {"chat":"Chat","event":"Decision","modifier":"AI_Modifier"}[q["entry"]] not in row_labels[k]["applicable_layers"]
                )],
            }

    summary = {}
    for version, rows in measurements.items():
        pos = [rows[q["id"]] for q in questions if q["kind"] != "not_kb"]
        pos_chat = [rows[q["id"]] for q in questions if q["kind"] != "not_kb" and q["entry"] == "chat"]
        multi = [rows[q["id"]] for q in questions if q["kind"] == "multi"]
        neg = [rows[q["id"]] for q in questions if q["kind"] == "not_kb"]
        summary[version] = {
            **{metric: avg([x[metric] for x in pos]) for metric in ("pool_recall_at5","pool_mrr","pool_ndcg_at5")},
            "answerable_questions": len(pos),
            "top1_direct": sum(x["top1_grade"] == 2 for x in pos),
            "any_direct_at5": sum(x["direct_hit_at5"] for x in pos),
            "positive_ranked_pairs": sum(c["grade"] > 0 for x in pos for c in x["ranked"]),
            "positive_witnesses_visible": sum(len(x["witness_visible"]) for x in pos),
            "questions_with_witness_visible": sum(bool(x["witness_visible"]) for x in pos),
            "chat_positive_ranked_pairs": sum(c["grade"] > 0 for x in pos_chat for c in x["ranked"]),
            "chat_positive_witness_with_exact_origin": sum(len(x["witness_with_exact_block_and_source"]) for x in pos_chat),
            "multi_questions": len(multi), "multi_all_anchors_visible": sum(x["all_prefrozen_anchors_visible"] for x in multi),
            "not_kb_questions": len(neg), "not_kb_tool_returned_context": sum(x["context_available"] for x in neg),
            "not_kb_tool_explicit_warning": sum(x["not_kb_explicit_tool_warning"] for x in neg),
            "out_of_layer_block_count": sum(len(x["out_of_layer"]) for x in rows.values()),
        }
    payload = {"scope":"independently AI-blind-graded pooled retrieval; tool evidence before final generation",
               "labels_sha256":FROZEN_LABEL_SHA,"questions_sha256":qrels["questions_sha256"],
               "corpus_sha256":FROZEN_CORPUS_SHA, "pair_count":len(qrels["labels"]),
               "runs": {"old":"9fc66375ddb9628418bf865032bed0e48272f8db",
                        "new":"3d4ad40afcfece93d68f9b8fd75ff48d16758375"},
               "summary":summary,"questions":measurements}
    args.output.write_text(json.dumps(payload,ensure_ascii=False,indent=2)+"\n")
    print(json.dumps(summary, ensure_ascii=False,indent=2))


if __name__=="__main__":
    main()
