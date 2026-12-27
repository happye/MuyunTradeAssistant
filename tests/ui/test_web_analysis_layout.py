"""Decision card display tests; no live market, AI, or account writes."""
from types import SimpleNamespace as NS

import pytest

from src.web import app as web


@pytest.fixture
def result():
    return {
        "stock_data": NS(stock_name="贵州茅台", stock_code="600519", price=1512.30,
                         quote_as_of="2026-12-25", change_pct=2.5, ma5=1510, ma20=None, ma60=None),
        "packet_lines": [
            "继续持有，当前没有增减仓建议。",
            "终态: HOLD ｜ 成交资格: NOT_NEEDED",
            "决策ID: layout-check ｜ 周期/策略: MID/test",
            "采用依据：测试依据",
            "风险提醒：测试风险",
            "待核事项：测试缺口",
            "反证：测试反证",
        ],
        "account_context": None,
        "account_warnings": ["账户清单可能不全"],
        "dr": NS(state=NS(value="TRANSITION"), decision=NS(value="BUY"), score=.3, signals=[]),
        "sd": NS(position_action=NS(value="HOLD_POSITION")),
        "ai": None,
    }


def render(result, **context):
    with web.app.test_request_context():
        return web.render_template("fragments/analysis_panel.html", **result, **context)


@pytest.mark.parametrize(("change", "css", "label"), [
    (2.5, "up", "上涨 +2.50%"),
    (-2.5, "down", "下跌 -2.50%"),
    (0, "flat", "持平 0.00%"),
    (None, "unknown", "涨跌幅缺失"),
    (float("nan"), "unknown", "涨跌幅缺失"),
])
def test_quote_has_both_direction_text_and_color(result, change, css, label):
    result["stock_data"].change_pct = change
    html = render(result)
    assert f'quote-move--{css}"' in html
    assert label in html
    assert "2026-12-25" in html
    assert "1512.30" in html
    assert "None%" not in html


def test_terminal_projection_stays_verbatim_above_diagnostics(result):
    html = render(result)
    positions = [html.index(line) for line in result["packet_lines"]]
    assert positions == sorted(positions)
    assert positions[-1] < html.index("技术诊断（不作为行动建议）")
    assert 'class="packet-line packet-line--attention">风险提醒：测试风险' in html
    assert 'class="packet-line packet-line--attention">待核事项：测试缺口' in html
    assert "MA20=—" in html and "MA60=—" in html
    assert "账户清单可能不全" in html


def test_no_packet_still_identifies_diagnostics_and_cached_view_is_read_only(result):
    result["packet_lines"] = []
    html = render(result)
    cached = render(result, analysis_cached=True)
    assert "统一决策包未生成" in html
    assert "手工持仓登记" in html and "手工持仓登记" not in cached
    assert "回测" in cached
    result["stock_data"].quote_as_of = None
    assert "行情源时点：未记录" in render(result)


def test_workbench_stylesheet_served():
    client = web.app.test_client()
    assert "/static/workbench.css" in client.get("/").get_data(as_text=True)
    css = client.get("/static/workbench.css")
    assert css.status_code == 200
    assert css.mimetype == "text/css"
