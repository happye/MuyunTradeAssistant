"""RAG 评估器纯计算函数测试（C4，v0.8.17）。

tests/rag_eval/evaluator.py 的指标函数是纯计算（无网络无模型）——在此纳入
离线回归；真实检索评估（需 RAG 服务+知识库）仍为手动跑（见 tests/README.md）。
锁死：series_breakdown 的前缀分组与排序（C4 引用归属分组视图）+ 既有 IR 指标。
"""

import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "rag_eval")))

import evaluator


def test_series_breakdown_groups_by_doc_id_prefix():
    results = [
        {"top_docs": ["rz_001", "rz_002", "bz_010", "jrz_005", "ot_009"]},
        {"top_docs": ["rz_003", "bz_011"]},
    ]
    bd = evaluator.series_breakdown(results, top_k=5)
    assert bd == {"rz": 3, "bz": 2, "jrz": 1, "ot": 1}   # 降序


def test_series_breakdown_caps_at_top_k_and_handles_empty():
    results = [{"top_docs": ["a_1"] * 8}]   # top_k=5 截断
    bd = evaluator.series_breakdown(results, top_k=5)
    assert sum(bd.values()) == 5
    assert evaluator.series_breakdown([], top_k=5) == {}
    assert evaluator.series_breakdown([{"top_docs": []}]) == {}


def test_series_breakdown_unparseable_prefix_goes_to_other():
    results = [{"top_docs": ["weird", "_lead", "ok_1"]}]
    bd = evaluator.series_breakdown(results, top_k=5)
    assert bd.get("other") == 2 and bd.get("ok") == 1


def test_existing_ir_metrics_known_values():
    """既有 IR 指标的已知输入输出锁（防改动漂移）。"""
    # recall = 命中的相关文档数 / 总相关文档数（与位置无关，只看 top-k 内命中比例）
    assert evaluator.recall_at_k([1, 1, 0, 0, 0], 5) == 1.0
    assert evaluator.recall_at_k([1, 0, 0, 0, 0], 5) == 1.0   # 1 个相关命中 1 个 = 1.0
    assert evaluator.recall_at_k([1, 0, 0, 0, 0], 5) != 0.5
    assert evaluator.recall_at_k([0, 1, 0, 0, 0], 5) == 1.0   # 命中在 top-k 内即可
    assert evaluator.recall_at_k([0, 0, 0, 0, 0], 5) == 0.0   # 无相关文档=0（分母保护）
    assert evaluator.mrr([0, 1, 0, 0, 0]) == 0.5
    assert evaluator.mrr([0, 0, 0, 0, 0]) == 0.0
    assert evaluator.dcg_at_k([3, 2, 0], 3) > evaluator.dcg_at_k([0, 2, 3], 3)


def _fixed_retrieval(doc_ids):
    from types import SimpleNamespace

    class FixedRetrieval:
        def retrieve(self, query, top_k):
            return SimpleNamespace(
                documents=[SimpleNamespace(id=doc_id) for doc_id in doc_ids[:top_k]],
                scores=[0.9] * len(doc_ids[:top_k]),
            )

    return FixedRetrieval()


_Q = {"id": "q", "query": "test query", "category": "test"}


def test_evaluate_counts_unretrieved_labeled_relevant_documents():
    labels = {"q": {"hit": 1, "missed": 2, "wrong": 0}}
    result = evaluator.evaluate(_fixed_retrieval(["hit", "wrong", "unknown"]), [_Q], labels)[0]
    assert result["recall@5"] == 0.5
    assert result["ndcg@5"] == 0.38   # ideal ranking includes missed grade-2 judgment
    assert result["mrr"] == 1.0
    assert result["num_relevant"] == 1
    assert result["num_labeled_relevant"] == 2
    assert result["num_judged_top_k"] == 2
    assert result["metric_scope"] == "labeled_pool_only"


def test_repeated_document_id_does_not_create_a_second_hit():
    labels = {"q": {"hit": 1, "missed": 1}}
    result = evaluator.evaluate(_fixed_retrieval(["hit", "hit"]), [_Q], labels)[0]
    assert result["recall@5"] == 0.5
    assert result["num_relevant"] == 1
    assert result["num_judged_top_k"] == 1


def test_no_returned_known_relevant_is_zero_when_labeled_positives_exist():
    labels = {"q": {"missed": 2, "wrong": 0}}
    result = evaluator.evaluate(_fixed_retrieval(["wrong", "unknown"]), [_Q], labels)[0]
    assert result["recall@5"] == result["mrr"] == result["ndcg@5"] == 0.0


def test_no_known_relevant_is_unassessed_not_zero_quality():
    for labels in ({}, {"q": {"wrong": 0}}):
        result = evaluator.evaluate(_fixed_retrieval(["unknown"]), [_Q], labels)[0]
        assert result["num_labeled_relevant"] == 0
        assert result["recall@5"] is None
        assert result["mrr"] is None
        assert result["ndcg@5"] is None


def test_report_marks_labeled_pool_comparison_and_unassessed_counts(capsys):
    queries = [_Q, dict(_Q, id="q2"), dict(_Q, id="q3")]
    labels = {"q": {"hit": 1, "missed": 1}, "q3": {"hit": 1}}
    results = evaluator.evaluate(_fixed_retrieval(["hit"]), queries, labels)
    report = evaluator.print_report(results)
    assert report["metric_scope"] == "labeled_pool_only"
    assert report["absolute_quality"] == "UNVERIFIED"
    assert report["num_evaluable_queries"] == 2
    assert report["num_queries"] == 3
    assert report["avg_recall@5"] == 0.75
    visible = capsys.readouterr().out
    assert "N/A" in visible
    assert "PASS" not in visible


def test_report_with_no_evaluable_queries_has_no_numeric_quality(capsys):
    result = evaluator.evaluate(_fixed_retrieval(["unknown"]), [_Q], {})
    report = evaluator.print_report(result)
    assert report["num_evaluable_queries"] == 0
    assert report["avg_recall@5"] is None
    assert report["avg_mrr"] is None
    assert report["avg_ndcg@5"] is None
