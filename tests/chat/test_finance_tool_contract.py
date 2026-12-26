"""The declared Chat tools must match their existing native output."""
from types import SimpleNamespace
import pandas as pd

from src.chat.prompts import CHAT_SYSTEM_PROMPT, TOOL_DEFINITIONS
from src.chat import tools
from src.scanner.scanner_engine import ScannerEngine


def _description(name):
    return next(t["function"]["description"] for t in TOOL_DEFINITIONS
                if t["function"]["name"] == name)


def test_sector_schema_does_not_promise_stock_list():
    desc = _description("search_stocks_by_sector")
    assert "板块汇总" in desc and "不返回成分股名单" in desc
    assert "板块汇总" in CHAT_SYSTEM_PROMPT
    assert "theme_members" in CHAT_SYSTEM_PROMPT


def test_native_sector_output_names_summary_not_member_rows(monkeypatch):
    # Fixed input checks the actual ScannerEngine -> formatter -> Chat tool chain,
    # not provider availability or the LLM's choice of tool.
    boards = pd.DataFrame([{"板块名称": "光伏设备", "涨跌幅": 1.25,
                           "上涨家数": 12, "下跌家数": 3, "领涨股票": "示例领涨股"}])
    scanner = ScannerEngine.__new__(ScannerEngine)
    scanner.market_cache = SimpleNamespace(get_industry_boards=lambda: boards)
    monkeypatch.setattr(tools, "_scanner_engine", scanner)
    out = tools.search_stocks_by_sector("光伏")
    assert "板块汇总" in out and "不含成分股明细" in out
    assert "光伏设备" in out and "1.25%" in out and "涨12/跌3" in out
    assert "领涨:示例领涨股" in out


def test_knowledge_schema_describes_full_evidence_not_current_market_fact():
    desc = _description("search_knowledge")
    assert "完整参考片段" in desc and "块ID" in desc
    assert "不提供实时行情" in desc
