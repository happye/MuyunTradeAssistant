"""Phase B 端到端测试：技术面背景感知AI分析

验证：纯技术面摘要正确区分上升/下跌环境；显式授权时，
使用同一组新闻测试 TechContextBuilder → AIModifier 真实模型链路。
情绪和置信度的差异仅作观察，不规定模型必须给出不同情绪。

Usage:
    python tests/core/test_tech_context_e2e.py --skip-ai
    MUYUN_E2E_AI=1 python tests/core/test_tech_context_e2e.py --debug
    MUYUN_E2E_AI=1 python -m pytest tests/core/test_tech_context_e2e.py -q

真实模型调用可能产生费用；默认不调用。新闻和行情是测试样本。
"""

import sys
import os
import argparse
from unittest.mock import patch

# 确保项目根目录在 path 中
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

import pytest

from src.data.models import StockData, AIModifierResult
from src.core.tech_context import TechContextBuilder


def build_bullish_stock() -> StockData:
    """构建多头排列的股票数据（上升趋势）"""
    return StockData(
        stock_code="600519",
        stock_name="贵州茅台",
        price=1850.0,
        open=1830.0,
        high=1860.0,
        low=1825.0,
        change_pct=1.5,
        # 多头排列: price > ma5 > ma10 > ma20 > ma60
        ma5=1830.0,
        ma10=1810.0,
        ma20=1780.0,
        ma60=1720.0,
        ma120=1650.0,
        # 放量
        volume=15_000_000,
        avg_volume_20=9_000_000,  # vol_ratio = 1.67 → 放量
        # MACD 金叉向上
        macd_dif=12.5,
        macd_dea=8.3,
        # RSI 偏强
        rsi_12=62.0,
        # 布林带中轨上方
        boll_upper=1920.0,
        boll_mid=1800.0,
        boll_lower=1680.0,
        # KDJ
        kdj_k=72.0,
        kdj_d=65.0,
        kdj_j=86.0,
        # 接近120日高点
        high_120d=1900.0,
        low_120d=1500.0,
        # 大盘环境：牛市
        index_trend="BULLISH",
        index_close=4200.0,
        index_ma20=4150.0,
        index_ma60=4000.0,
        index_ma250=3800.0,
        index_change_pct=0.8,
        # 多时间框架
        weekly={"trend": "上升"},
        monthly={"trend": "上升"},
    )


def build_bearish_stock() -> StockData:
    """构建空头排列的股票数据（下跌趋势）"""
    return StockData(
        stock_code="600519",
        stock_name="贵州茅台",
        price=1580.0,
        open=1595.0,
        high=1605.0,
        low=1570.0,
        change_pct=-2.8,
        # 空头排列: price < ma5 < ma10 < ma20 < ma60
        ma5=1610.0,
        ma10=1630.0,
        ma20=1660.0,
        ma60=1720.0,
        ma120=1780.0,
        # 缩量
        volume=4_000_000,
        avg_volume_20=9_000_000,  # vol_ratio = 0.44 → 缩量
        # MACD 死叉向下
        macd_dif=-8.2,
        macd_dea=-3.5,
        # RSI 超卖
        rsi_12=25.0,
        # 布林带下轨附近
        boll_upper=1750.0,
        boll_mid=1680.0,
        boll_lower=1550.0,
        # KDJ
        kdj_k=18.0,
        kdj_d=22.0,
        kdj_j=10.0,
        # 接近120日低点
        high_120d=1900.0,
        low_120d=1550.0,
        # 大盘环境：熊市
        index_trend="BEARISH",
        index_close=3600.0,
        index_ma20=3680.0,
        index_ma60=3800.0,
        index_ma250=4000.0,
        index_change_pct=-1.2,
        # 多时间框架
        weekly={"trend": "下降"},
        monthly={"trend": "盘整"},
    )


def test_tech_context_builder():
    """测试 TechContextBuilder 构建不同技术环境摘要"""
    print("=" * 60)
    print("测试1: TechContextBuilder 摘要生成")
    print("=" * 60)

    builder = TechContextBuilder()

    bullish = build_bullish_stock()
    bearish = build_bearish_stock()

    bull_ctx = builder.build(bullish)
    bear_ctx = builder.build(bearish)

    print("\n📈 多头环境摘要:")
    print(TechContextBuilder.to_text(bull_ctx))
    print(f"\n  trend={bull_ctx['trend']}")
    print(f"  vol={bull_ctx['volume']['vol_trend']}, "
          f"ratio={bull_ctx['volume'].get('vol_ratio_vs_20d')}")
    print(f"  momentum={bull_ctx['momentum'].get('macd_signal')}, "
          f"RSI={bull_ctx['momentum'].get('rsi')}({bull_ctx['momentum'].get('rsi_zone')})")

    print("\n📉 空头环境摘要:")
    print(TechContextBuilder.to_text(bear_ctx))
    print(f"\n  trend={bear_ctx['trend']}")
    print(f"  vol={bear_ctx['volume']['vol_trend']}, "
          f"ratio={bear_ctx['volume'].get('vol_ratio_vs_20d')}")
    print(f"  momentum={bear_ctx['momentum'].get('macd_signal')}, "
          f"RSI={bear_ctx['momentum'].get('rsi')}({bear_ctx['momentum'].get('rsi_zone')})")

    # 断言：趋势方向不同
    assert bull_ctx["trend"]["direction"] == "上升", \
        f"多头应判定为上升，实际: {bull_ctx['trend']['direction']}"
    assert bear_ctx["trend"]["direction"] == "下降", \
        f"空头应判定为下降，实际: {bear_ctx['trend']['direction']}"
    assert bull_ctx["trend"]["ma_arrangement"] == "多头排列"
    assert bear_ctx["trend"]["ma_arrangement"] == "空头排列"

    # 断言：量能不同
    assert bull_ctx["volume"]["vol_trend"] == "放量"
    assert bear_ctx["volume"]["vol_trend"] == "缩量"

    # 断言：动量不同
    assert bull_ctx["momentum"]["macd_signal"] == "金叉向上"
    assert bear_ctx["momentum"]["macd_signal"] == "死叉向下"

    # 断言：指数环境不同
    assert bull_ctx["index_context"]["index_trend"] == "BULLISH"
    assert bear_ctx["index_context"]["index_trend"] == "BEARISH"

    print("\n✅ 测试1通过: TechContextBuilder 正确区分牛熊技术环境")


@pytest.mark.ai
def test_ai_modifier_with_context():
    """显式授权时，用真实模型验证技术面感知链路。"""
    _run_ai_modifier_with_context()


def _run_ai_modifier_with_context(debug=False):
    # pytest 与命令行脚本共用授权门，避免脚本默认消费付费额度。
    if os.environ.get("MUYUN_E2E_AI") != "1":
        pytest.skip("真实AI调用需显式设置 MUYUN_E2E_AI=1")

    print("\n" + "=" * 60)
    print("测试2: AI Modifier 技术面感知分析")
    print("=" * 60)

    from src.config import load_config
    from src.core.ai_modifier import AIModifier

    # 复用项目原生加载器：仓库根路径、本地私有配置深合并、环境变量凭据兜底。
    ai_config = load_config().get("ai", {})
    if not ai_config.get("enabled", True):
        pytest.skip("AI Modifier 已在配置中关闭")
    provider = ai_config.get("provider", "deepseek")
    if not (ai_config.get(provider, {}).get("api_key")
            or os.environ.get(f"{provider.upper()}_API_KEY")):
        pytest.skip("未配置所选 AI Provider 的 API Key")
    if debug:
        ai_config["debug"] = True

    modifier = AIModifier(ai_config)
    assert modifier.enabled and modifier._client is not None, "AI 已配置但客户端初始化失败"
    assert modifier.tech_context_enabled, "AI Modifier 必须启用技术面上下文才能验收"

    bullish_stock = build_bullish_stock()
    bearish_stock = build_bearish_stock()

    # 手动注入新闻（替代 NewsClient 网络抓取）
    # 注意：这里直接调用内部方法进行测试，不依赖网络新闻
    print("\n📊 测试同一新闻在不同技术环境下的AI分析...")
    print(f"   新闻: 降准预期 + 茅台i茅台增长35% + 通胀数据")
    print(f"   Provider: {modifier.provider}, Model: {modifier._model}")

    # 只替换新闻采集叶节点；模型调用、提示词、解析及调节均走实际代码。
    from src.data.news_client import NewsClient
    from datetime import datetime

    def mock_gather(stock_code, max_news=10):
        return {
            "stock_news": [
                {"title": "央行表示将适时降准", "content": "央行表示将适时降准，保持流动性合理充裕", "source": "央行"},
                {"title": "茅台i茅台平台Q1增长35%", "content": "贵州茅台公告：i茅台平台一季度销售额同比增长35%", "source": "公司公告"},
                {"title": "中信：白酒板块具备配置价值", "content": "中信证券：白酒板块估值处于历史中位，具备配置价值", "source": "中信证券"},
            ],
            "macro_news": [
                {"title": "3月CPI同比0.7%", "summary": "3月CPI同比上涨0.7%，PPI同比下降2.5%，通缩压力仍存", "source": "统计局"},
            ],
            "stock_code": stock_code,
            "gathered_at": datetime.now().isoformat(),
        }

    with patch.object(NewsClient, "gather_news_for_analysis", new=staticmethod(mock_gather)):
        # 分析多头环境
        print("\n🔵 多头环境下分析中...")
        bull_result = modifier.analyze(bullish_stock)

        # 分析空头环境
        print("\n🔴 空头环境下分析中...")
        bear_result = modifier.analyze(bearish_stock)

    # 输出对比
    print("\n" + "=" * 60)
    print("📊 分析结果对比")
    print("=" * 60)

    print(f"\n{'指标':<20} {'多头环境(上升趋势)':<30} {'空头环境(下跌趋势)':<30}")
    print("-" * 80)
    print(f"{'sentiment':<20} {bull_result.sentiment:<30} {bear_result.sentiment:<30}")
    print(f"{'confidence':<20} {bull_result.confidence:<30.2f} {bear_result.confidence:<30.2f}")
    print(f"{'risk_level':<20} {bull_result.risk_level:<30} {bear_result.risk_level:<30}")
    print(f"{'event_type':<20} {bull_result.event_type:<30} {bear_result.event_type:<30}")
    print(f"{'score_adjustment':<20} {bull_result.score_adjustment:<30.3f} {bear_result.score_adjustment:<30.3f}")
    print(f"{'adjusted':<20} {str(bull_result.adjusted):<30} {str(bear_result.adjusted):<30}")
    print(f"{'tech_awareness':<20} {str(bull_result.tech_context_awareness):<30} {str(bear_result.tech_context_awareness):<30}")
    print(f"{'tech_used':<20} {str(bull_result.tech_context_used):<30} {str(bear_result.tech_context_used):<30}")
    print(f"\n多头 summary: {bull_result.summary}")
    print(f"空头 summary: {bear_result.summary}")

    # 两种环境都必须真正处理给定新闻、返回有效的技术面感知结果。
    # 不用 adjusted/情绪方向作成败条件：中性、低置信度等是合法模型结果。
    for result in (bull_result, bear_result):
        assert isinstance(result, AIModifierResult)
        assert result.source_count == 4, "未完成测试新闻的AI分析或已退回禁用结果"
        assert result.summary.strip(), "AI摘要缺失"
        assert result.tech_context_awareness, "AI响应未体现技术面感知"
        assert result.tech_context_used, "AI未明确记录使用的技术面要素"

    print("✅ 两种环境均返回技术面感知分析")
    print(f"情绪对比（观察项）: 多头={bull_result.sentiment}, 空头={bear_result.sentiment}")


def main():
    parser = argparse.ArgumentParser(description="Phase B 端到端测试")
    parser.add_argument("--debug", action="store_true", help="启用AI debug模式")
    parser.add_argument("--skip-ai", action="store_true", help="跳过AI API调用（仅测试TechContextBuilder）")
    args = parser.parse_args()

    print("🧪 Phase B 端到端测试: 技术面背景感知AI分析")
    print("   技术面摘要 → AI Modifier Prompt 注入 → 技术面感知输出\n")

    # 测试1: 纯本地测试
    test_tech_context_builder()

    # 测试2: AI API调用测试（可选）
    if args.skip_ai:
        print("\n⏭️  跳过AI API测试")
    else:
        try:
            _run_ai_modifier_with_context(debug=args.debug)
        except pytest.skip.Exception as exc:
            print(f"\n⏭️  跳过AI API测试: {exc}")

    print("\n" + "=" * 60)
    print("🏁 Phase B 端到端测试完成")
    print("=" * 60)


if __name__ == "__main__":
    main()
