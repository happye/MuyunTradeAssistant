"""Web 快讯展示：数据源不可用不是无事件；沿真实 NewsClient 路径测试。"""

import time

import pandas as pd
import pytest

from src.data.news_client import NewsClient
from src.data import news_client, source_check
from src.web import app as web


_OLD = {"title": "过期新闻", "summary": "旧摘要", "time": "2026-07-17"}
_CURRENT = pd.DataFrame([{"标题": "最新快讯", "摘要": "最新摘要", "发布时间": "2026-07-18"}])


@pytest.fixture
def news_web(monkeypatch):
    # 这里只验证快讯用户入口及数据来源契约，不重新测试独立引擎初始化。
    monkeypatch.setattr(web, "_scanner", object())
    monkeypatch.setattr(NewsClient, "_macro_news_cache", (0.0, []))
    monkeypatch.setattr(NewsClient, "_debug", False)
    monkeypatch.setattr(source_check, "fix_curl_ssl_paths", lambda: None)
    with web.app.test_client() as client:
        yield client


def _network_error():
    raise ConnectionError("模拟数据源断连")


def _content(news_web):
    response = news_web.get("/events")
    assert response.status_code == 200
    return response.get_data(as_text=True)


def test_macro_fetch_error_does_not_claim_no_events(news_web, monkeypatch):
    monkeypatch.setattr(news_client.ak, "stock_info_global_em", _network_error)
    body = _content(news_web)
    assert "宏观快讯获取失败" in body
    assert "当前事件情况未知" in body
    assert "无事件" not in body
    # 保留既有策略层/分析新闻消费接口，不因网页展示契约引入异常。
    assert NewsClient.get_macro_news() == []


def test_macro_empty_source_does_not_claim_no_events(news_web, monkeypatch):
    monkeypatch.setattr(news_client.ak, "stock_info_global_em", lambda: _CURRENT.iloc[:0])
    body = _content(news_web)
    assert "宏观快讯源本次返回空数据" in body
    assert "当前事件情况未知" in body
    assert "无事件" not in body


@pytest.mark.parametrize("fetch", [_network_error, lambda: _CURRENT.iloc[:0]])
def test_stale_macro_cache_is_visible_but_labelled(news_web, monkeypatch, fetch):
    monkeypatch.setattr(NewsClient, "_macro_news_cache",
                        (time.time() - NewsClient._cache_ttl - 1, [_OLD]))
    monkeypatch.setattr(news_client.ak, "stock_info_global_em", fetch)
    body = _content(news_web)
    assert "过期缓存" in body
    assert "当前事件情况未知" in body
    assert _OLD["title"] in body
    assert NewsClient.get_macro_news() == [_OLD]


def test_recent_macro_feed_still_displays_and_caches(news_web, monkeypatch):
    calls = []

    def fetch():
        calls.append(True)
        return _CURRENT.copy()

    monkeypatch.setattr(news_client.ak, "stock_info_global_em", fetch)
    body = _content(news_web)
    assert "最新快讯" in body
    assert "获取失败" not in body
    assert "最新快讯" in _content(news_web)
    assert calls == [True]
