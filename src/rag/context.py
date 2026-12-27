"""RAG上下文构建：按调用方的字符预算提供可归属的策略原文。"""

import re

import jieba

from src.rag.models import RetrievalResult, RAGDocument


_SEPARATOR = "\n\n---\n\n"
_EXCERPT_LABEL = " | 原文节选"


def build_chat_context(retrieval_result: RetrievalResult, max_length: int = 2000) -> str:
    """Chat 继续使用完整块格式。"""
    return retrieval_result.format_context(max_length)


def _reference_label(doc: RAGDocument) -> str:
    # 与 Chat 一样保留文件名/唯一块号，不泄露本地绝对目录或把排序分当置信度。
    origin = doc.source_file.replace("\\", "/").rsplit("/", 1)[-1]
    labels = [doc.chapter or "未知章节", doc.id]
    if origin:
        labels.append(origin)
    if doc.metadata.get("series") == "war":
        labels.append("纪实小说，仅供对话参考")
    return " | ".join(labels)


def _body_budgets(lengths: list[int], room: int) -> list[int]:
    """均分总正文预算；短块用不完的空间留给其它块，不改检索排序。"""
    if sum(lengths) <= room:
        return lengths
    pending = sorted(range(len(lengths)), key=lambda i: lengths[i])
    budgets = [0] * len(lengths)
    for pos, i in enumerate(pending):
        share = room // (len(pending) - pos)
        if lengths[i] > share:
            # 同额余额优先给前排候选（非按内容重新排序）。
            rest = sorted(pending[pos:])
            extra = room % len(rest)
            for j, k in enumerate(rest):
                budgets[k] = share + (j < extra)
            break
        budgets[i] = lengths[i]
        room -= lengths[i]
    return budgets


def _source_excerpt(text: str, limit: int, terms: set[str]) -> str:
    """预算不足时优先选原文连续句段，无完整句适配时才选连续窗口。"""
    if len(text) <= limit:
        return text
    # 原索引块有时已有自然分块边界；优先保留完整句。
    ends = sorted({0, len(text), *(m.end() for m in re.finditer(
        r"[。！？!?；;][”’）】』」]*\s*|\n+", text
    ))})
    def score(candidate):
        return (sum(len(term) for term in terms if term in candidate), len(candidate.strip()))

    best = ""
    best_score = (0, 0)
    for start in ends[:-1]:
        for end in ends:
            if end <= start:
                continue
            if end - start > limit:
                break
            candidate = text[start:end]
            value = score(candidate)
            if value > best_score:
                best, best_score = candidate, value
    if best:
        return best
    # 例如用户新导入的单个长句超过该块预算：不能把已检出的全文丢掉。
    # 按同一检索词准则选连续原文，调用方仍标记「原文节选」。
    return max((text[start:start + limit] for start in range(len(text) - limit + 1)), key=score)


def _build_reference_context(result: RetrievalResult, header: str, max_length: int) -> str:
    if not result.documents:
        return ""
    docs = result.documents
    labels = [_reference_label(d) for d in docs]
    complete = [f"【{label}】\n{d.content}" for label, d in zip(labels, docs)]
    full = header + _SEPARATOR.join(complete)
    if len(full) <= max_length:
        return full
    # 节选也明确来源。将标题、间隔和节选标记计入同一预算。
    # 预算不足以容纳候选头和任何正文时，仅保留较前候选。
    head_sizes = [len(f"【{label}{_EXCERPT_LABEL}】\n") for label in labels]
    count = len(docs)
    while count:
        room = max_length - len(header) - sum(head_sizes[:count]) - len(_SEPARATOR) * (count - 1)
        if room >= count:
            break
        count -= 1
    if not count:
        return ""

    terms = {term for term in jieba.cut(result.query) if len(term) > 1 and term.isalnum()}
    budgets = _body_budgets([len(d.content) for d in docs[:count]], room)
    parts = []
    for d, label, limit in zip(docs[:count], labels[:count], budgets):
        body = _source_excerpt(d.content, limit, terms)
        if body.strip():
            mark = _EXCERPT_LABEL if body != d.content else ""
            parts.append(f"【{label}{mark}】\n{body}")
    return header + _SEPARATOR.join(parts) if parts else ""


def build_event_context(
    retrieval_result: RetrievalResult,
    event_type: str = "",
    max_length: int = 1500,
) -> str:
    """事件策略原文（保留原调用方预算及排序）。"""
    event_cn = {
        "policy": "政策变化", "war": "地缘冲突", "earnings": "财报",
        "macro": "宏观", "black_swan": "黑天鹅", "market_crash": "暴跌",
    }
    event_label = event_cn.get(event_type, event_type) or "当前事件"
    header = f"以下是关于{event_label}的策略知识参考（不是行情或事实核验结果）：\n\n"
    return _build_reference_context(retrieval_result, header, max_length)


def build_modifier_context(
    retrieval_result: RetrievalResult,
    stock_name: str = "",
    max_length: int = 1500,
) -> str:
    """AI 修正/交易计划用策略原文（保留原调用方预算及排序）。"""
    stock_label = f"关于{stock_name}" if stock_name else "关于当前分析"
    header = f"以下是{stock_label}的策略知识参考（不是行情或事实核验结果）：\n\n"
    return _build_reference_context(retrieval_result, header, max_length)
