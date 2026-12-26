"""AKShare数据获取模块 - Phase 2

支持多数据源：
1. AKShare (东方财富/新浪) - 实时行情
2. Baostock - 历史K线备用
"""

import json
import pandas as pd
import akshare as ak
import baostock as bs
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional
import logging
import time
import random
import tempfile
import threading
import os

from src.data.models import StockData
from src.data.net_guard import circuit_breaker, rate_limiter
from src.data.timeout_call import call_with_timeout
from src.data import baostock_session, tencent_history

logger = logging.getLogger(__name__)
# 仅K线同目录临时文件的最终发布；数据转换/序列化与超时等待不持锁。
_KLINE_PUBLISH_LOCK = threading.Lock()

# 模块初始化时登录baostock
_bs_login_status = None

# v0.8.6.4：baostock socket 读取可能卡住，统一用线程级超时保护
# T05-B：TimeoutError 仍是内建别名，供既有 except FuturesTimeout 站点继续使用
from concurrent.futures import TimeoutError as FuturesTimeout

DEFAULT_TIMEOUT = 30.0


def _call_with_timeout(fn, *args, timeout: float = DEFAULT_TIMEOUT, **kwargs):
    """线程级硬超时包装：fn 卡住超过 timeout 秒则放弃，抛 TimeoutError。
    akshare/baostock 底层无 timeout，靠这个防 WinError 10060 冻结。

    T05-B：改为独立 daemon 线程 + 单槽队列，不再使用 ThreadPoolExecutor。
    调用方按时返回且超时后不 join worker；worker 不能被强杀，底层请求可能仍在
    运行，迟到结果只进本次调用的队列并被丢弃，不跨调用复用。本函数只负责
    "调用方等待上限"，不承诺底层 fn 无晚到副作用。
    """
    return call_with_timeout(fn, *args, timeout=timeout, **kwargs)


def _ensure_baostock_login():
    """Ensure the process-wide leased Baostock session is logged in.

    Login, heartbeat, reconnect and the later query share one daemon worker and
    one absolute deadline.  A busy lease returns False immediately; an in-worker
    timeout propagates so the caller cannot continue to a supplier operation
    after the deadline.
    """
    global _bs_login_status
    try:
        ok = baostock_session.ensure_login()
    except baostock_session.BaostockBusy:
        ok = False
    _bs_login_status = ok
    return ok


def _baostock_ping() -> bool:
    """Same-worker heartbeat; the compatibility entry itself takes the lease."""
    def _ping():
        baostock_session.check()
        rs = bs.query_stock_basic(code="sh.600000")
        baostock_session.check()
        return rs is not None and baostock_session.result_is_healthy(rs)

    try:
        if baostock_session.current() is not None:
            return _ping()
        return bool(baostock_session.run(_ping, timeout=8, label="baostock-ping"))
    except Exception:
        return False


def _baostock_logout():
    """Explicit logout through the session lease; busy/timeout never touches the supplier."""
    global _bs_login_status
    try:
        baostock_session.logout(timeout=baostock_session.LOGOUT_TIMEOUT)
    except Exception:
        pass
    # A late/busy logout must not rewrite the compatibility login flag.
    if not baostock_session.is_logged_in():
        _bs_login_status = False


class AKShareClient:
    """AKShare金融数据客户端"""

    # 大盘指数趋势缓存（v0.8.7.2 审查修复，见 _get_index_trend）
    _index_trend_cache: dict = {}

    # 个股全量数据（K线+指标+实时价）短TTL缓存（v0.8.8.1，见 calculate_indicators 包装器）。
    # chat 对话场景 AI 短时间内反复分析同一只股票（追问/失败重试轮）会每次现爬
    # 1次实时行情+3次K线，高频易触发反爬；REPL 的 l 同股连跑同样受益。
    _stock_data_cache: dict = {}   # code -> (timestamp, StockData)
    _STOCK_DATA_TTL = 120          # 秒；口径参考 market_cache 盘中快照 TTL=300s，个股取更保守值

    # 批量行情预取映射（v0.8.9.1 ISS-088）：get_realtime_quotes 批量拉取后填充，
    # 之后的单只 get_realtime_quote 先查这里（命中即零请求）。批量入口（l 多代码）
    # 开头预取一次，把逐只循环的 N 次行情请求压成 1 次批量请求。
    _QUOTE_PREFETCH: dict = {}     # code -> (timestamp, quote dict)
    _QUOTE_PREFETCH_TTL = 120      # 秒，与 _STOCK_DATA_TTL 同口径

    # 历史K线当日磁盘缓存（v0.8.9.1 ISS-088）：~/.muyun/kline_cache/
    # {code}_{period}_{adjust}_{fetch_day}.json。同一天内重复拉同窗口 K 线
    # （REPL 重启后连跑 l/多代码批量）零 baostock 请求。新鲜度语义：
    # 当天 17:30 前的缓存全天有效（baostock 日线盘中不更新当日bar）；
    # 17:30 后只认 18:00 后拉的缓存（盘后 baostock 更新当日bar，晚间的首次
    # 调用会重拉一次，之后的当晚调用再走缓存）。仅 live 路径（calculate_indicators
    # →get_historical_kline）使用；回测走 DataFeeder 独立路径不经过此处。
    _KLINE_CACHE_DIR: Optional[str] = None

    @staticmethod
    def _get_random_ua():
        """生成随机User-Agent降低被识别风险"""
        user_agents = [
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36",
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0",
        ]
        return random.choice(user_agents)

    @staticmethod
    def _retry_with_backoff(func, *args, max_retries=3, base_delay=2, timeout=30.0, **kwargs):
        """带指数退避的重试装饰器 + 线程级硬超时。

        遇到网络不可恢复错误（ProxyError/RemoteDisconnected/ConnectionError）时
        直接跳过不重试，避免浪费时间等待注定失败的请求。

        v0.8.6.4（ISS-047）：加 timeout 线程级硬超时。akshare 底层 requests 默认
        无 timeout，接口卡住会挂起到 OS 报 WinError 10060/10054 冻结整个命令。
        用共享超时包装器包住单次调用，超时放弃走重试/降级。

        Args:
            func: 要重试的函数
            *args: 函数参数
            max_retries: 最大重试次数
            base_delay: 基础延迟秒数
            timeout: 单次调用硬超时秒数（默认 30s）
            **kwargs: 函数关键字参数

        Returns:
            函数返回值或None
        """
        from concurrent.futures import TimeoutError as FuturesTimeout
        # 不可恢复的错误关键词，遇到直接放弃
        SKIP_RETRY_KEYWORDS = ['ProxyError', 'RemoteDisconnected', 'ConnectionReset',
                                'ConnectTimeout', 'Max retries exceeded']

        for attempt in range(max_retries):
            try:
                return _call_with_timeout(func, *args, timeout=timeout, **kwargs)
            except FuturesTimeout:
                if attempt < max_retries - 1:
                    delay = base_delay * (2 ** attempt) + random.uniform(0.5, 1.5)
                    logger.warning(f"{func.__name__} 超时(>{timeout:.0f}s) (尝试 {attempt + 1}/{max_retries}), {delay:.1f}秒后重试...")
                    time.sleep(delay)
                else:
                    logger.error(f"{func.__name__} 超时最终失败(>{timeout:.0f}s)")
                    return None
            except Exception as e:
                error_str = str(e)
                # 不可恢复错误，直接放弃
                if any(kw in error_str for kw in SKIP_RETRY_KEYWORDS):
                    logger.warning(f"{func.__name__} 网络不可恢复错误，跳过重试: {type(e).__name__}")
                    return None

                if attempt < max_retries - 1:
                    # 指数退避 + 随机抖动
                    delay = base_delay * (2 ** attempt) + random.uniform(0.5, 1.5)
                    logger.warning(f"{func.__name__} 失败 (尝试 {attempt + 1}/{max_retries}): {e}, {delay:.1f}秒后重试...")
                    time.sleep(delay)
                else:
                    logger.error(f"{func.__name__} 最终失败: {e}")
                    return None
        return None

    @staticmethod
    def _extract_pure_code(code: str) -> str:
        """从混合格式代码中提取 6 位纯数字代码。

        支持：600519 / 000001.SZ / SH.600519 / sz000001 等带前缀或后缀格式。
        取点号分隔段中第一个纯数字段（v0.8.9.5：原 zfill 直拼对 "000001.SZ"
        会产出 "000001.SZ" 本身并误判市场前缀，行情/K线全链路查不到）。
        """
        code = str(code or "").strip()
        if "." in code:
            for part in code.split("."):
                part = part.strip()
                if part.isdigit():
                    code = part
                    break
        # sz000001 / sh600519 式交易所前缀（非点号分隔）
        if len(code) > 6 and code[:2].lower() in ("sh", "sz", "bj") and code[2:].isdigit():
            code = code[2:]
        return code.zfill(6) if code.isdigit() else code

    @classmethod
    def _normalize_stock_code(cls, code: str) -> tuple[str, str]:
        """标准化股票代码，返回(市场前缀, 纯代码)

        例如:
        - 600519 -> (sh, 600519)
        - 000001 -> (sz, 000001)
        - 300750 -> (sz, 300750)
        - 159201 -> (sz, 159201)  深圳ETF
        - 510300 -> (sh, 510300)  上海ETF
        - 560100 -> (sh, 560100)  上海ETF
        - 920001 -> (bj, 920001)  北交所
        - 830001 -> (bj, 830001)  北交所
        - 000001.SZ / SH.600519 -> 剥离后缀/前缀后同上（v0.8.9.5）
        """
        code = cls._extract_pure_code(code)
        if code.startswith(('920', '8', '4')):
            # 北交所/股转：920xxx（新代码段）、8xxxxx/4xxxxx（老代码段，含430xxx）
            # v0.8.7.5 审计修复 A26：原漏 430xxx → 被判 sh 查询失败
            return "bj", code
        elif code.startswith('6'):
            return "sh", code
        elif code.startswith('9'):
            # 900xxx 上海B股（非北交所的9开头代码）
            return "sh", code
        elif code.startswith(('0', '3')):
            return "sz", code
        elif code.startswith(('15', '16')):
            # 159xxx/150xxx 深圳ETF/LOF；16xxxx 深市LOF（A27 修复：161725 此前落入兜底被判 sh）
            return "sz", code
        elif code.startswith(('51', '52', '56', '58')):
            # 510xxx/511xxx/512xxx/513xxx/515xxx/516xxx/518xxx 上海ETF
            # 520xxx/560xxx/580xxx 上海ETF/LOF
            return "sh", code
        else:
            return "sh", code

    @classmethod
    def get_realtime_quote(cls, stock_code: str, retry: int = 1) -> Optional[dict]:
        """获取实时行情（单只股票）- 使用多级备用策略

        优先级：Baostock（已确认可用）> 东方财富/新浪（可能被封）

        Args:
            stock_code: 股票代码
            retry: 每个数据源的重试次数（默认1次，快速失败）

        Returns:
            dict: 实时行情数据，包含价格、涨跌、成交量等
        """
        prefix, code = cls._normalize_stock_code(stock_code)

        # ISS-088：批量预取映射优先——批量入口（l 多代码/后续批量场景）预先
        # 用一次批量请求填充本映射，逐只循环里的单只调用直接命中，零请求。
        # v0.8.9.5：预取键是纯 6 位码，查询侧先规范化——"000001.SZ"式带后缀
        # 输入此前查不到预取（静默退化为逐只请求）。
        pre = AKShareClient._QUOTE_PREFETCH.get(cls._extract_pure_code(stock_code))
        if pre is not None and (time.time() - pre[0]) < AKShareClient._QUOTE_PREFETCH_TTL:
            logger.debug(f"实时行情命中批量预取 {stock_code}")
            return pre[1]

        # ETF/指数代码检测：AKShare的stock_zh_a_spot_em()只覆盖A股股票，
        # 不包含ETF(15xx/51xx)和指数(000xxx)，跳过避免浪费时间
        is_etf_or_index = code.startswith(('15', '51', '56'))

        # --- 策略0：新浪实时（v0.8.9.2 ISS-089）——真实盘中价 ---
        # 此前 baostock 优先，但其日线盘中给的是"最近已完成交易日"的收盘价——
        # 盘中跑 l 看到的"现价"实为昨收，技术面/AI 情绪全基于过期价格计算。
        # 新浪 list 接口（ISS-088 已封装 _fetch_sina_batch，单只=批量大小1）
        # 给真实盘中价；失败自动落回下方 baostock/EM 既有降级链。
        sina_quote = cls._fetch_sina_batch([stock_code]).get(code)
        if sina_quote:
            logger.info(f"新浪实时行情成功 {stock_code}")
            return sina_quote

        # --- 策略1：Baostock（新浪失败后的降级，注意盘中给的是昨收）---
        try:
            bs_quote = cls._fetch_baostock_realtime(stock_code)
            if bs_quote:
                logger.info(f"Baostock实时行情成功 {stock_code}")
                return bs_quote
        except Exception as e:
            logger.warning(f"Baostock实时行情失败 {stock_code}: {e}")

        # --- 策略2：ETF专用API（东方财富基金ETF接口）---
        if is_etf_or_index:
            logger.info(f"{stock_code} 是ETF代码，尝试AKShare ETF专用接口")
            try:
                etf_df = cls._retry_with_backoff(ak.fund_etf_spot_em, max_retries=retry, base_delay=3)
                if etf_df is not None and not etf_df.empty:
                    code_col = None
                    for col in ['代码', 'code', 'symbol']:
                        if col in etf_df.columns:
                            code_col = col
                            break
                    if code_col:
                        row = etf_df[etf_df[code_col] == code]
                        if not row.empty:
                            data = row.iloc[0].to_dict()
                            name_col = next((c for c in ['名称', 'name'] if c in data), None)
                            price_col = next((c for c in ['最新价', 'price'] if c in data), None)
                            change_col = next((c for c in ['涨跌幅', 'change'] if c in data), None)
                            volume_col = next((c for c in ['成交量', 'volume'] if c in data), None)
                            return {
                                "stock_code": code,
                                "stock_name": data.get(name_col, code) if name_col else code,
                                "price": float(data.get(price_col, 0)) if price_col else 0,
                                "change_pct": float(data.get(change_col, 0)) if change_col else 0,
                                # 东财 ETF 接口成交量单位是手，×100 归一到股（P1-1）
                                "volume": cls._em_volume_to_shares(data.get(volume_col, 0)),
                                "open": float(data.get('今开', 0)),
                                "high": float(data.get('最高', 0)),
                                "low": float(data.get('最低', 0)),
                                "close_yesterday": float(data.get('昨收', 0)),
                                "source": "etf_all",
                                "fetched_at": datetime.now().astimezone().isoformat(timespec="seconds"),
                            }
                    logger.info(f"ETF接口未找到 {stock_code} 的行情数据")
                else:
                    logger.warning(f"ETF实时行情接口返回空数据")
            except Exception as e:
                logger.warning(f"ETF专用接口失败 {stock_code}: {e}")
            return None

        # --- 策略3：A股股票接口（东方财富全市场）---
        # 注意：stock_zh_a_spot()（新浪分页爬虫）已移除，69页×1秒=太慢
        fetchers = []

        # 东方财富全市场（单次API调用覆盖全市场，失败快）
        def _fetch_em_all():
            # 禁用AKShare内部的tqdm进度条，避免在CLI中产生混淆
            import os
            os.environ["TQDM_DISABLE"] = "1"
            try:
                return ak.stock_zh_a_spot_em()
            finally:
                os.environ.pop("TQDM_DISABLE", None)
        fetchers.append(("东方财富全市场", _fetch_em_all))

        last_error = None
        for name, fetcher in fetchers:
            try:
                df = cls._retry_with_backoff(fetcher, max_retries=retry, base_delay=3)
                if df is None or df.empty:
                    continue

                # 在结果中查找目标股票
                # 注意：不同接口的代码列名可能不同
                code_col = None
                for col in ['代码', 'code', 'symbol', '代码']:
                    if col in df.columns:
                        code_col = col
                        break

                if code_col is None:
                    continue

                row = df[df[code_col] == code]
                if row.empty:
                    continue

                data = row.iloc[0].to_dict()

                # 尝试找到正确的列名（不同接口返回的列名不同）
                name_col = None
                for col in ['名称', 'name', '股票名称']:
                    if col in data:
                        name_col = col
                        break

                price_col = None
                for col in ['最新价', 'price', '当前价']:
                    if col in data:
                        price_col = col
                        break

                change_col = None
                for col in ['涨跌幅', '涨跌额', 'change']:
                    if col in data:
                        change_col = col
                        break

                volume_col = None
                for col in ['成交量', 'volume']:
                    if col in data:
                        volume_col = col
                        break

                return {
                    "stock_code": code,
                    "stock_name": data.get(name_col, code) if name_col else code,
                    "price": float(data.get(price_col, 0)) if price_col else 0,
                    "change_pct": float(data.get(change_col, 0)) if change_col else 0,
                    # 东财全市场接口成交量单位是手，×100 归一到股（P1-1）
                    "volume": cls._em_volume_to_shares(data.get(volume_col, 0)),
                    "open": float(data.get('今开', data.get('开盘', 0))),
                    "high": float(data.get('最高', data.get('high', 0))),
                    "low": float(data.get('最低', data.get('low', 0))),
                    "close_yesterday": float(data.get('昨收', data.get('close', 0))),
                    "source": "em_all",
                    "fetched_at": datetime.now().astimezone().isoformat(timespec="seconds"),
                }
            except Exception as e:
                last_error = e
                logger.warning(f"数据源 [{name}] 获取失败: {e}")
                continue

        # E1-B5：所有源都失败时，根据错误类型给出可操作建议
        err_str = str(last_error) if last_error else ""
        hint = ""
        if "ProxyError" in err_str or "10057" in err_str or "代理" in err_str:
            hint = " | 提示：可能是系统代理(127.0.0.1:7890)干扰金融 API，可临时关闭代理或重试"
        elif "Timeout" in err_str or "timeout" in err_str:
            hint = " | 提示：网络超时，可稍后重试或检查网络稳定性"
        elif "登录失败" in err_str or "login" in err_str.lower():
            hint = " | 提示：BaoStock 登录失败，可能是其服务端临时故障，等几分钟重试"
        elif last_error is None:
            hint = " | 提示：所有数据源静默返回失败，可能是非交易时段或股票代码无效"
        logger.error(f"所有实时行情接口均失败 {stock_code}, 最后错误: {last_error}{hint}")
        return None

    # ── 批量实时行情（v0.8.9.1 ISS-088）─────────────────────────────
    # 背景：第三方数据封装均为单代码形态，批量场景（l 多代码）逐只请求是
    # 反爬的主要诱因。新浪 list 接口原生支持一次传多只，东财全市场接口一次
    # 调用覆盖全部 A 股——批量链路按"支持批量的源优先"组织：
    #   新浪批量(1请求) → 东财全市场(1请求) → ETF专用(1请求) → 逐只旧链路兜底
    # 每个源套熔断（连续3次失败熔断120s直接换源）+ 节流（同源最小间隔+抖动）。
    # 部分失败合并结果：拿到的先返回，缺失的走下一层。
    # ─────────────────────────────────────────────────────────────

    _SINA_BATCH_SIZE = 60   # 新浪单次 list 上限（保守取 60 只/请求）

    # v0.8.9.5（彻查批 P1-1）成交量单位归一：东财系接口（stock_zh_a_spot_em /
    # fund_etf_spot_em，字段 f5）成交量单位是**手**，而新浪 list（fields[8]）与
    # baostock K线均是**股**。降级链混源时若不换算，EM 源的 volume 比
    # avg_volume_20（股）小 100 倍——量比类技能条件失效、执行层流动性过滤把
    # 所有交易误判为"流动性不足"。所有 EM 分支的成交量统一 ×100 回股口径。
    @staticmethod
    def _em_volume_to_shares(raw) -> int:
        """东财系接口成交量（手）→ 股（×100）。脏值（None/负/非数字/NaN）归 0。"""
        try:
            v = float(raw)
        except (TypeError, ValueError):
            return 0
        if v <= 0 or v != v:  # v != v 判 NaN（float("nan") 可解析但不可 int）
            return 0
        return int(v * 100)

    @classmethod
    def _fetch_sina_batch(cls, codes: list) -> dict:
        """新浪 list 批量行情：一次 HTTP 请求拉多只（原生多参接口）。

        Args:
            codes: 6位纯代码列表（不含市场前缀）

        Returns:
            {code: quote_dict}；请求失败/解析失败返回 {}（调用方走下一源）
        """
        if not codes:
            return {}
        rate_limiter.wait("sina")
        if not circuit_breaker.allow("sina_batch"):
            logger.debug("新浪批量行情熔断中，跳过该源")
            return {}
        try:
            import requests as _requests
            # 按 _normalize_stock_code 的市场前缀规则拼 list 参数
            symbols = []
            for c in codes:
                prefix, code = cls._normalize_stock_code(c)
                symbols.append(f"{prefix}{code}")
            url = "https://hq.sinajs.cn/list=" + ",".join(symbols)
            headers = {
                "Referer": "https://finance.sina.com.cn",
                "User-Agent": cls._get_random_ua(),
            }
            resp = _call_with_timeout(
                lambda: _requests.get(url, headers=headers, timeout=10), timeout=15
            )
            if resp is None or resp.status_code != 200 or not resp.text:
                circuit_breaker.record_failure("sina_batch")
                return {}
            circuit_breaker.record_success("sina_batch")
            return cls._parse_sina_batch(resp.text)
        except Exception as e:
            circuit_breaker.record_failure("sina_batch")
            logger.warning(f"新浪批量行情失败({len(codes)}只): {type(e).__name__}: {e}")
            return {}

    @staticmethod
    def _parse_sina_batch(text: str) -> dict:
        """解析新浪 list 响应。格式：var hq_str_sh600519="名称,今开,昨收,现价,最高,最低,...成交量(股),...";"""
        out = {}
        for line in text.splitlines():
            line = line.strip()
            if not line or "=" not in line or '"' not in line:
                continue
            try:
                head, payload = line.split("=", 1)
                symbol = head.replace("var hq_str_", "").strip()
                fields = payload.strip().strip(";").strip('"').split(",")
                if len(fields) < 32:   # A股标准字段数，不足视为空数据/无效
                    continue
                name, open_, preclose, price, high, low = fields[0], fields[1], fields[2], fields[3], fields[4], fields[5]
                volume = fields[8]     # 成交量（股）
                if not price or float(price) <= 0:
                    continue
                code = symbol[2:]      # 去掉 sh/sz/bj 前缀
                preclose_f = float(preclose) if preclose else 0.0
                price_f = float(price)
                change_pct = round((price_f - preclose_f) / preclose_f * 100, 2) if preclose_f else 0.0
                # M1（R12 W2）：新浪源时间（fields[30]=日期、[31]=时间，交易所本地墙钟）
                # 解析为 effective_at——有源时间才带，坏值/缺失明确未知（不拿抓取墙钟补）
                effective_at = None
                if len(fields) >= 32:
                    d, t = fields[30].strip(), fields[31].strip()
                    if (len(d) == 10 and d[4] == "-" and d[7] == "-"
                            and len(t) == 8 and t[2] == ":" and t[5] == ":"):
                        effective_at = f"{d}T{t}"
                out[code] = {
                    "stock_code": code,
                    "stock_name": name,
                    "price": price_f,
                    "open": float(open_) if open_ else 0.0,
                    "high": float(high) if high else 0.0,
                    "low": float(low) if low else 0.0,
                    "close_yesterday": preclose_f,
                    "volume": int(float(volume)) if volume else 0,
                    "change_pct": change_pct,
                    "source": "sina_batch",
                    # N2：原抓取时刻随行记录（预取复用不打新时点）
                    "fetched_at": datetime.now().astimezone().isoformat(timespec="seconds"),
                }
                if effective_at:
                    out[code]["effective_at"] = effective_at
            except (ValueError, IndexError):
                continue
        return out

    @classmethod
    def get_realtime_quotes(cls, codes: list, retry: int = 1) -> dict:
        """批量实时行情（v0.8.9.1 ISS-088）：多源降级，支持批量的源一次请求拉全部。

        降级链（每层套节流+熔断，部分失败合并结果）：
          1. 新浪 list 批量（1 请求，最多 60 只/请求）
          2. 东财全市场 stock_zh_a_spot_em（1 请求覆盖全部 A 股）
          3. ETF 专用 fund_etf_spot_em（ETF 代码走这里，1 请求）
          4. 逐只旧链路 get_realtime_quote（baostock 优先，仅兜底缺失的）
        单只调用请继续用 get_realtime_quote（保持 baostock 优先的既有语义）。

        Returns:
            {code: quote_dict}——拿不到的 code 不在字典里（调用方自行判缺失）
        """
        # 规范化去重保序
        norm = []
        for c in codes or []:
            _, code = cls._normalize_stock_code(str(c).strip())
            if code and code not in norm:
                norm.append(code)
        if not norm:
            return {}

        results: dict = {}
        a_stocks = [c for c in norm if not c.startswith(('15', '16', '51', '52', '56', '58'))]
        etfs = [c for c in norm if c.startswith(('15', '16', '51', '52', '56', '58'))]

        # 1. 新浪批量（A股；ETF 的 sina 前缀规则也适用，一起拉，缺失再分层补）
        for i in range(0, len(norm), cls._SINA_BATCH_SIZE):
            results.update(cls._fetch_sina_batch(norm[i:i + cls._SINA_BATCH_SIZE]))
        if len(results) >= len(norm):
            logger.info(f"批量行情(新浪): {len(results)}/{len(norm)} 只命中")
            return results

        # 2. 东财全市场（1 请求覆盖全部 A 股）
        missing = [c for c in norm if c not in results]
        if missing:
            rate_limiter.wait("eastmoney")
            if circuit_breaker.allow("em_all"):
                try:
                    import os as _os
                    _os.environ["TQDM_DISABLE"] = "1"
                    try:
                        df = cls._retry_with_backoff(ak.stock_zh_a_spot_em, max_retries=retry, base_delay=3)
                    finally:
                        _os.environ.pop("TQDM_DISABLE", None)
                    if df is not None and not df.empty:
                        circuit_breaker.record_success("em_all")
                        code_col = next((c for c in ['代码', 'code', 'symbol'] if c in df.columns), None)
                        if code_col:
                            sub = df[df[code_col].isin(missing)]
                            for _, row in sub.iterrows():
                                d = row.to_dict()
                                results[str(d.get(code_col))] = {
                                    "stock_code": str(d.get(code_col)),
                                    "stock_name": str(d.get('名称', d.get(code_col))),
                                    "price": float(d.get('最新价', 0) or 0),
                                    "change_pct": float(d.get('涨跌幅', 0) or 0),
                                    # 东财全市场接口成交量单位是手，×100 归一到股（P1-1）
                                    "volume": cls._em_volume_to_shares(d.get('成交量', 0)),
                                    "open": float(d.get('今开', 0) or 0),
                                    "high": float(d.get('最高', 0) or 0),
                                    "low": float(d.get('最低', 0) or 0),
                                    "close_yesterday": float(d.get('昨收', 0) or 0),
                                    "source": "em_all",
                                    "fetched_at": datetime.now().astimezone().isoformat(timespec="seconds"),
                                }
                    else:
                        circuit_breaker.record_failure("em_all")
                except Exception as e:
                    circuit_breaker.record_failure("em_all")
                    logger.warning(f"东财全市场批量行情失败: {type(e).__name__}: {e}")
            else:
                logger.debug("东财全市场熔断中，跳过该源")

        # 3. ETF 专用（1 请求）
        missing_etf = [c for c in etfs if c not in results]
        if missing_etf and circuit_breaker.allow("etf_all"):
            rate_limiter.wait("eastmoney")
            try:
                etf_df = cls._retry_with_backoff(ak.fund_etf_spot_em, max_retries=retry, base_delay=3)
                if etf_df is not None and not etf_df.empty:
                    circuit_breaker.record_success("etf_all")
                    code_col = next((c for c in ['代码', 'code', 'symbol'] if c in etf_df.columns), None)
                    if code_col:
                        sub = etf_df[etf_df[code_col].isin(missing_etf)]
                        for _, row in sub.iterrows():
                            d = row.to_dict()
                            results[str(d.get(code_col))] = {
                                "stock_code": str(d.get(code_col)),
                                "stock_name": str(d.get('名称', d.get(code_col))),
                                "price": float(d.get('最新价', 0) or 0),
                                "change_pct": float(d.get('涨跌幅', 0) or 0),
                                # 东财基金接口成交量单位是手，×100 归一到股（P1-1）
                                "volume": cls._em_volume_to_shares(d.get('成交量', 0)),
                                "open": float(d.get('今开', 0) or 0),
                                "high": float(d.get('最高', 0) or 0),
                                "low": float(d.get('最低', 0) or 0),
                                "close_yesterday": float(d.get('昨收', 0) or 0),
                                "source": "etf_all",
                                "fetched_at": datetime.now().astimezone().isoformat(timespec="seconds"),
                            }
                else:
                    circuit_breaker.record_failure("etf_all")
            except Exception as e:
                circuit_breaker.record_failure("etf_all")
                logger.warning(f"ETF 批量行情失败: {type(e).__name__}: {e}")

        # 4. 逐只旧链路兜底（baostock 优先；熔断不挡兜底——最后一道总是尝试）
        missing = [c for c in norm if c not in results]
        for c in missing:
            try:
                q = cls.get_realtime_quote(c, retry=retry)
                if q:
                    results[c] = q
            except Exception as e:
                logger.warning(f"逐只兜底行情失败 {c}: {e}")

        logger.info(
            f"批量行情完成: {len(results)}/{len(norm)} 只命中"
            + (f"（缺失: {', '.join(missing)}）" if missing else "")
        )
        return results

    @classmethod
    def prefetch_realtime_quotes(cls, codes: list) -> int:
        """批量拉取并填充预取映射（供批量入口开头调用）。

        之后的单只 get_realtime_quote 在 TTL 内直接命中预取（零请求）。

        Returns:
            成功预取的只数
        """
        try:
            got = cls.get_realtime_quotes(codes)
        except Exception as e:
            logger.warning(f"行情预取失败（不影响主流程，逐只回退）: {type(e).__name__}: {e}")
            return 0
        now_ts = time.time()
        for code, quote in got.items():
            AKShareClient._QUOTE_PREFETCH[str(code)] = (now_ts, quote)
        return len(got)

    @classmethod
    def get_historical_kline(
        cls,
        stock_code: str,
        period: str = "daily",
        adjust: str = "qfq",
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        retry: int = 3,
        *,
        _request_daily: Optional[dict] = None,
    ):
        """获取历史K线数据（多数据源备用）——v0.8.9.1 起带当日磁盘缓存包装。

        缓存语义（ISS-088）：同代码同周期同窗口在**同一天**内重复拉取直接读
        ~/.muyun/kline_cache/ 磁盘缓存（零请求，跨 REPL 重启有效）。新鲜度：
        17:30 前的缓存全天有效（baostock 日线盘中不更新当日 bar）；17:30 后
        baostock 陆续更新当日 bar，故 17:30-18:00 灰区与"晚间拿白天缓存"一律
        重拉一次，18:00 后拉的缓存当晚持续有效。仅 live 路径使用；回测走
        DataFeeder 独立路径不经过本函数，行为零影响。
        """
        prefix, code = cls._normalize_stock_code(stock_code)
        eff_end = end_date or datetime.now().strftime("%Y%m%d")
        eff_start = start_date or (datetime.now() - timedelta(days=180)).strftime("%Y%m%d")
        if tencent_history.enabled():
            try:
                symbol = f"{prefix}{code}"
                tx_adjust = adjust or ""
                tencent_history._volume_scale(symbol, tx_adjust)
                if tx_adjust not in ("", "qfq", "hfq") or period not in ("daily", "weekly", "monthly"):
                    raise ValueError("腾讯历史复权或周期不合法")
                tx_start = tencent_history.window_start(eff_start)
                tx_end = cls._format_date_for_baostock(eff_end)
                tx_key = f"tx{symbol}_daily_{tx_adjust or 'none'}_{tx_start}_{tx_end}"
                daily = _request_daily.get(tx_key) if _request_daily is not None else None
                if daily is None:
                    daily = cls._kline_disk_load(tx_key)
                needs_fetch = daily is None or daily.empty
                if needs_fetch:
                    daily = tencent_history.fetch_daily(symbol, tx_adjust, tx_start, tx_end)
                result = tencent_history.select_period(daily, period, eff_start, eff_end)
                if _request_daily is not None:
                    _request_daily[tx_key] = daily
                if needs_fetch:
                    cls._kline_disk_save(tx_key, daily)
                logger.info(f"腾讯历史K线 {symbol} {period} {tx_adjust or '不复权'} {len(result)}根，"
                            f"末日 {result.attrs['history_last_date']}，日历 {result.attrs['history_freshness']}")
                return result
            except Exception as e:
                logger.warning(f"腾讯历史K线失败 {stock_code}: {type(e).__name__}: {e}")
                return None
        cache_key = f"{code}_{period}_{adjust}_{eff_start}_{eff_end}"

        cached_df = cls._kline_disk_load(cache_key)
        if cached_df is not None:
            logger.info(f"历史K线当日缓存命中 {stock_code} {period}（{len(cached_df)}行，零请求）")
            return cached_df

        df = cls._get_historical_kline_uncached(
            stock_code, period, adjust, start_date, end_date, retry
        )
        if df is not None and not df.empty:
            cls._kline_disk_save(cache_key, df)
        return df

    @classmethod
    def _kline_cache_dir(cls) -> Path:
        home = Path.home()
        d = home / ".muyun" / "kline_cache"
        try:
            d.mkdir(parents=True, exist_ok=True)
            return d
        except (OSError, PermissionError):
            d = Path(__file__).resolve().parents[2] / ".cache" / "kline"
            d.mkdir(parents=True, exist_ok=True)
            return d

    @classmethod
    def _kline_disk_load(cls, cache_key: str) -> Optional[pd.DataFrame]:
        """读当日 K 线磁盘缓存。过期/损坏/灰区一律当未命中（返回 None）。"""
        path = cls._kline_cache_dir() / f"{cache_key}.json"
        if not path.exists():
            return None
        try:
            with path.open(encoding="utf-8") as f:
                entry = json.load(f)
            now = datetime.now()
            if entry.get("date") != now.strftime("%Y-%m-%d"):
                return None
            fetched_at = datetime.fromisoformat(entry["fetched_at"])
            now_min = now.hour * 60 + now.minute
            fetch_min = fetched_at.hour * 60 + fetched_at.minute
            if fetch_min < 18 * 60 and now_min >= 17 * 60 + 30:
                return None   # 缓存是 18:00 前拉的，而现在已进入盘后更新窗
            df = pd.DataFrame(entry["data"], columns=entry["columns"])
            for col, dtype in entry.get("dtypes", {}).items():
                if col in df.columns:
                    df[col] = df[col].astype(dtype)
            return df
        except Exception as e:
            logger.warning(f"K线磁盘缓存读取失败，当未命中 {path.name}: {type(e).__name__}: {e}")
            return None

    @classmethod
    def _kline_disk_save(cls, cache_key: str, df: pd.DataFrame) -> None:
        """写当日 K 线磁盘缓存（tmp+原子替换；顺带清理同键旧日期文件）。

        T05-E：超时放弃的 worker 内跳过写入，避免迟到 K 线污染当日缓存
        （ISS-120 保留限制之晚到写抑制）。
        """
        from src.data.timeout_call import is_call_abandoned
        if is_call_abandoned():
            logger.debug(f"K线磁盘缓存：调用已放弃，跳过写入 {cache_key}")
            return
        temporary = None
        try:
            cache_dir = cls._kline_cache_dir()
            path = cache_dir / f"{cache_key}.json"
            entry = {
                "date": datetime.now().strftime("%Y-%m-%d"),
                "fetched_at": datetime.now().isoformat(),
                "columns": list(df.columns),
                "dtypes": {c: str(t) for c, t in df.dtypes.items()},
                "data": df.values.tolist(),
            }
            # 每次写入拥有自己的同目录文件，旧线程不得继续写入新线程已发布的 inode。
            with tempfile.NamedTemporaryFile(dir=cache_dir, prefix=path.name + ".", suffix=".tmp",
                                             mode="w", encoding="utf-8", delete=False) as f:
                temporary = Path(f.name)
                json.dump(entry, f, ensure_ascii=False)
            with _KLINE_PUBLISH_LOCK:
                if is_call_abandoned():
                    return
                os.replace(temporary, path)
            # 卫生：清掉同键前缀（code_period_adjust_*）的过期日期文件
            stem_prefix = "_".join(cache_key.split("_")[:3])
            for old in cache_dir.glob(f"{stem_prefix}_*.json"):
                if old != path and entry["date"] not in old.name:
                    with _KLINE_PUBLISH_LOCK:
                        if is_call_abandoned():
                            return  # 已放弃的旧日期任务不得删除更新后的缓存
                        try:
                            old.unlink()
                        except OSError:
                            pass
        except Exception as e:
            logger.warning(f"K线磁盘缓存写入失败（不影响主流程）: {type(e).__name__}: {e}")
        finally:
            if temporary is not None:
                try:
                    temporary.unlink(missing_ok=True)
                except OSError as exc:
                    logger.debug(f"K线临时缓存清理失败: {exc}")

    @classmethod
    def _get_historical_kline_uncached(
        cls,
        stock_code: str,
        period: str = "daily",
        adjust: str = "qfq",
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        retry: int = 3
    ):
        """获取历史K线数据（多数据源备用）——v0.8.9.1 起由 get_historical_kline 缓存包装。

        优先使用AKShare，失败后自动切换到Baostock

        Args:
            stock_code: 股票代码（如 600519）
            period: K线周期 daily/weekly/monthly
            adjust: 复权类型 qfq(前复权)/hfq(后复权)/None
            start_date: 开始日期 YYYYMMDD
            end_date: 结束日期 YYYYMMDD
            retry: 最大重试次数

        Returns:
            DataFrame: K线数据或None
        """
        prefix, code = cls._normalize_stock_code(stock_code)

        # 默认获取最近120个交易日的数据
        if end_date is None:
            end_date = datetime.now().strftime("%Y%m%d")
        if start_date is None:
            start_date = (datetime.now() - timedelta(days=180)).strftime("%Y%m%d")

        period_map = {
            "daily": "daily",
            "weekly": "weekly",
            "monthly": "monthly"
        }
        period_value = period_map.get(period, "daily")

        # 尝试Baostock（已验证可用，优先）
        # 转换日期格式：AKShare用YYYYMMDD，Baostock用YYYY-MM-DD
        bs_start = cls._format_date_for_baostock(start_date)
        bs_end = cls._format_date_for_baostock(end_date)
        df = cls._fetch_baostock_kline(stock_code, period, bs_start, bs_end, adjust=adjust)

        if df is not None and not df.empty:
            logger.info(f"Baostock历史K线成功 {stock_code}，获取 {len(df)} 行")
            return df

        # 如果Baostock失败，尝试AKShare
        # ETF/LOF用专用基金接口，A股用stock_zh_a_hist
        # v0.8.7.5 审计修复 A27：补 16(深市LOF)/52/58(沪市ETF/LOF)——原 ('15','51','56')
        # 漏 588xxx 科创ETF（不走基金接口必失败）且与 _normalize_stock_code 前缀表不一致
        is_etf_or_index = code.startswith(('15', '16', '51', '52', '56', '58'))

        if is_etf_or_index:
            # 基金专用历史K线接口（深市LOF 16xxxx 走 fund_lof_hist_em，其余走 fund_etf_hist_em）
            logger.info(f"{stock_code} 是基金代码，尝试AKShare 基金历史K线接口")
            try:
                if code.startswith('16'):
                    def _fetch_etf_hist():
                        return ak.fund_lof_hist_em(
                            symbol=code,
                            period=period_value,
                            start_date=start_date,
                            end_date=end_date,
                            adjust=adjust
                        )
                else:
                    def _fetch_etf_hist():
                        return ak.fund_etf_hist_em(
                            symbol=code,
                            period=period_value,
                            start_date=start_date,
                            end_date=end_date,
                            adjust=adjust
                        )
                etf_df = cls._retry_with_backoff(_fetch_etf_hist, max_retries=1, base_delay=3)
                if etf_df is not None and not etf_df.empty:
                    logger.info(f"AKShare 基金历史K线成功 {stock_code}，获取 {len(etf_df)} 行")
                    return etf_df
            except Exception as e:
                logger.warning(f"基金历史K线接口失败 {stock_code}: {e}")
            return df  # 返回Baostock的结果（可能为None）

        # A股股票：用stock_zh_a_hist

        def _fetch_hist():
            return ak.stock_zh_a_hist(
                symbol=code,
                period=period_value,
                start_date=start_date,
                end_date=end_date,
                adjust=adjust
            )

        df = cls._retry_with_backoff(_fetch_hist, max_retries=1, base_delay=3)
        if df is None:
            logger.warning(f"AKShare获取失败，尝试Baostock备用 {stock_code}")
            # 转换日期格式：AKShare用YYYYMMDD，Baostock用YYYY-MM-DD
            bs_start = cls._format_date_for_baostock(start_date)
            bs_end = cls._format_date_for_baostock(end_date)
            df = cls._fetch_baostock_kline(stock_code, period, bs_start, bs_end, adjust=adjust)

        return df

    @classmethod
    def get_stock_basic_name(cls, code: str) -> Optional[str]:
        """baostock query_stock_basic 取 code_name（含 ST/*ST 前缀）。ISS-053 基本面恶化判定用。

        返回**当前** code_name（非历史日期），回测历史有前瞻偏差（见 ISS-053 gap）。
        数据源实测：sz.000005 -> "ST星源"，sh.600519 -> "贵州茅台"。
        失败/超时返回 None（fail-open，不假退出）。
        """
        try:
            prefix, _code = cls._normalize_stock_code(code)
            bs_code = f"{prefix}.{_code}"

            def _read():
                try:
                    if not _ensure_baostock_login():
                        return None
                    baostock_session.check()
                    rs = bs.query_stock_basic(code=bs_code)
                    baostock_session.check()
                    if rs is None:
                        return None
                    error = rs.error_code
                    baostock_session.check()
                    if error != '0':
                        return None
                    fields = list(rs.fields)
                    baostock_session.check()
                    name = None
                    while True:
                        baostock_session.check()
                        if not rs.next():
                            break
                        baostock_session.check()
                        row = rs.get_row_data()
                        baostock_session.check()
                        if 'code_name' in fields:
                            name = row[fields.index('code_name')]
                        baostock_session.check()
                    return name
                except Exception as e:
                    if not isinstance(e, TimeoutError) and ('socket' in str(e).lower() or '10038' in str(e)):
                        try:
                            baostock_session.reset_connection()
                        except Exception:
                            pass
                    raise
            try:
                return baostock_session.run(_read, timeout=15, label="bs-stock-basic")
            except (baostock_session.BaostockTimeout, baostock_session.BaostockBusy):
                logger.warning(f"query_stock_basic 超时或共享会话忙 {code}")
                return None
        except Exception as e:
            logger.warning(f"get_stock_basic_name 异常 {code}: {e}")
            return None

    @classmethod
    def get_latest_forecast(cls, code: str, *, since_date: Optional[str] = None) -> Optional[dict]:
        """baostock query_forecast_report 取最近一条业绩预告。ISS-053 预亏/预减判定用。

        取近 540 天预告，按 profitForcastExpPubDate 倒序取最新；since_date (YYYY-MM-DD)
        给定时滤 pub_date >= since_date（只取建仓后发布的新预告，避假退出，审视点3）。
        全部预告都在 since_date 之前发布时返回 None。
        返回 {type, abstract, pub_date, stat_date} 或 None。fail-open：异常返回 None。
        """
        try:
            prefix, _code = cls._normalize_stock_code(code)
            bs_code = f"{prefix}.{_code}"
            end = datetime.now().strftime("%Y-%m-%d")
            start = (datetime.now() - timedelta(days=540)).strftime("%Y-%m-%d")

            def _read():
                try:
                    if not _ensure_baostock_login():
                        return []
                    baostock_session.check()
                    rs = bs.query_forecast_report(code=bs_code, start_date=start, end_date=end)
                    baostock_session.check()
                    if rs is None:
                        return []
                    error = rs.error_code
                    baostock_session.check()
                    if error != '0':
                        return []
                    fields = list(rs.fields)
                    baostock_session.check()
                    idx_pub = fields.index('profitForcastExpPubDate')
                    idx_stat = fields.index('profitForcastExpStatDate')
                    idx_type = fields.index('profitForcastType')
                    idx_abs = fields.index('profitForcastAbstract')
                    baostock_session.check()
                    parsed = []
                    while True:
                        baostock_session.check()
                        if not rs.next():
                            break
                        baostock_session.check()
                        row = rs.get_row_data()
                        baostock_session.check()
                        parsed.append({
                            "type": row[idx_type],
                            "abstract": row[idx_abs],
                            "pub_date": row[idx_pub],
                            "stat_date": row[idx_stat],
                        })
                        baostock_session.check()
                    return parsed
                except Exception as e:
                    if not isinstance(e, TimeoutError) and ('socket' in str(e).lower() or '10038' in str(e)):
                        try:
                            baostock_session.reset_connection()
                        except Exception:
                            pass
                    raise
            try:
                parsed = baostock_session.run(_read, timeout=30, label="bs-forecast")
            except (baostock_session.BaostockTimeout, baostock_session.BaostockBusy):
                logger.warning(f"query_forecast_report 超时或共享会话忙 {code}")
                return None
            if not parsed:
                return None
            # 按 pub_date 倒序取最新；since_date 给定时跳过建仓前发布（已定价，避假退出）。
            # ISS-117 A05（S1）：公开日期缺失/非法/未来的预告不具备「建仓后新增利空」
            # 资格——一律跳过，不再因 pub='' 绕过建仓前后过滤；同日公开与建仓时序不明
            # 由消费方标注（日精度无法证明晚于建仓）。
            today_str = datetime.now().strftime("%Y-%m-%d")
            for fc in sorted(parsed, key=lambda d: d.get("pub_date") or "", reverse=True):
                pub = str(fc.get("pub_date") or "")
                if len(pub) < 10:
                    continue  # 缺失/非法格式 → 无资格
                try:
                    datetime.strptime(pub[:10], "%Y-%m-%d")
                except ValueError:
                    continue  # 非法日期 → 无资格
                if pub[:10] > today_str:
                    continue  # 未来日期 → 无资格（数据异常）
                if since_date and pub[:10] < since_date:
                    continue  # 建仓前发布（已定价）
                if since_date and pub[:10] == since_date:
                    fc["_pub_order_ambiguous"] = True  # 同日：时序不明，消费方降资格
                return fc
            return None  # 全部预告无资格或在建仓前发布
        except Exception as e:
            logger.warning(f"get_latest_forecast 异常 {code}: {e}")
            return None

    @classmethod
    def _fetch_baostock_realtime(cls, stock_code: str) -> Optional[dict]:
        """使用Baostock获取最新行情（当日最近交易日的收盘/最高/最低/成交量）

        注意：Baostock不是真正的实时行情，但能获取最近交易日的K线数据，
        包含开盘、收盘、最高、最低、成交量，比完全无数据好。

        M1（R12 W2）：原行 date 保留为 effective_at（日精度）——上层不得拿
        抓取墙钟冒充行情时点。提取逻辑纯函数化（_baostock_quote_from_row），
        可离线接供应商行复验。

        Args:
            stock_code: 股票代码

        Returns:
            dict: 简化版实时行情数据
        """
        prefix, code = cls._normalize_stock_code(stock_code)
        bs_code = f"{prefix}.{code}"

        try:
            # 获取最近5天的日K线，取最后一天作为"实时"数据
            end_date = datetime.now().strftime("%Y-%m-%d")
            start_date = (datetime.now() - timedelta(days=10)).strftime("%Y-%m-%d")

            # Login, query creation, fields and pagination share one daemon
            # worker and one 30-second absolute deadline.
            def _read_all():
                try:
                    if not _ensure_baostock_login():
                        return {"login": False}
                    baostock_session.check()
                    rs = bs.query_history_k_data_plus(
                        bs_code,
                        "date,code,open,high,low,close,preclose,volume,amount",
                        start_date=start_date,
                        end_date=end_date,
                        frequency="d"
                    )
                    baostock_session.check()
                    if rs.error_code != '0':
                        return {"query_error": rs.error_msg}
                except Exception as e:
                    if not isinstance(e, TimeoutError) and ('socket' in str(e).lower() or '10038' in str(e)):
                        try:
                            baostock_session.reset_connection()
                        except Exception:
                            pass
                    return {"exception": e}
                data_list = []
                while True:
                    baostock_session.check()
                    if not rs.next():
                        break
                    baostock_session.check()
                    data_list.append(rs.get_row_data())
                    baostock_session.check()
                baostock_session.check()
                try:
                    fields = list(rs.fields) if data_list else []
                except Exception as e:
                    return {"exception": e}
                return {"data": data_list, "fields": fields}

            try:
                result = baostock_session.run(_read_all, timeout=30, label="bs-realtime")
            except (baostock_session.BaostockTimeout, baostock_session.BaostockBusy):
                logger.warning(f"Baostock 读取实时行情超时或共享会话忙 {stock_code}，走降级")
                return None

            if result.get("login") is False:
                return None
            if "exception" in result:
                raise result["exception"]
            if "query_error" in result:
                logger.warning(f"Baostock实时行情查询失败 {stock_code}: {result['query_error']}")
                return None
            data_list = result["data"]
            if not data_list:
                return None

            # 取最近一条（最后一行）
            latest = data_list[-1]
            return cls._baostock_quote_from_row(result["fields"], latest, code)

        except Exception as e:
            logger.warning(f"_fetch_baostock_realtime异常 {stock_code}: {e}")
            return None

    @staticmethod
    def _baostock_quote_from_row(fields, row, code: str) -> Optional[dict]:
        """Baostock 日线行 → 行情 dict（M1/W2 纯函数化提取）。

        原行 date 保留为 effective_at（日精度）——降级旧日收盘的**有效时点**；
        上层据此与 NAV 时点比对，不再被抓取墙钟顶替。缺 date 字段的脏行
        如实不带 effective_at（明确未知，不编造）。"""
        close_val = float(row[fields.index('close')])
        preclose_val = float(row[fields.index('preclose')])
        change_pct_val = 0.0
        if preclose_val != 0:
            change_pct_val = round((close_val - preclose_val) / preclose_val * 100, 2)
        effective_at = None
        if 'date' in fields:
            raw = str(row[fields.index('date')] or "").strip()
            effective_at = raw[:10] if len(raw) >= 10 else None
        quote = {
            "stock_code": code,
            "stock_name": code,  # Baostock日K线不含名称，由上层用候选股数据补充
            "price": close_val,
            "open": float(row[fields.index('open')]),
            "high": float(row[fields.index('high')]),
            "low": float(row[fields.index('low')]),
            "close_yesterday": preclose_val,
            "volume": int(float(row[fields.index('volume')])),
            "change_pct": change_pct_val,
            "source": "baostock",
            # N2：原抓取时刻随行记录（预取复用不打新时点）
            "fetched_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        }
        if effective_at:
            quote["effective_at"] = effective_at
        return quote

    # ISS-117 A03/E4（S1）：baostock adjustflag 映射——备用源此前恒为不复权，
    # 与主源 qfq 口径不一致（除权跳空被误读为价格行为）
    _BAOSTOCK_ADJUST_FLAG = {"qfq": "2", "hfq": "1"}

    @classmethod
    def _fetch_baostock_kline(
        cls,
        stock_code: str,
        period: str = "daily",
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        adjust: Optional[str] = None
    ) -> Optional[pd.DataFrame]:
        """使用Baostock获取历史K线（备用数据源）

        Args:
            stock_code: 股票代码
            period: K线周期
            start_date: 开始日期
            end_date: 结束日期
            adjust: 复权口径 qfq/hfq/None（None=不复权）。ISS-117 A03 起透传，
                修复备用源丢失 adjust 与主源口径不一致的问题

        Returns:
            DataFrame: 标准化格式的K线数据
        """
        try:
            prefix, code = cls._normalize_stock_code(stock_code)
            bs_code = f"{prefix}.{code}"

            # Baostock周期映射
            freq_map = {
                "daily": "d",
                "weekly": "w",
                "monthly": "m"
            }
            freq = freq_map.get(period, "d")

            # preclose仅日线支持，周线/月线使用原字段
            if freq == "d":
                fields = "date,code,open,high,low,close,preclose,volume,amount"
            else:
                fields = "date,code,open,high,low,close,volume,amount"
            # Login, query creation, field reads and pagination share the lease
            # and one 30-second absolute deadline on the same daemon worker.
            def _read_all():
                try:
                    if not _ensure_baostock_login():
                        return {"login": False}
                    baostock_session.check()
                    rs = bs.query_history_k_data_plus(
                        bs_code,
                        fields,
                        start_date=start_date,
                        end_date=end_date,
                        frequency=freq,
                        adjustflag=cls._BAOSTOCK_ADJUST_FLAG.get(adjust, "3")
                    )
                    baostock_session.check()
                    error = rs.error_code
                    baostock_session.check()
                    if error != '0':
                        return {"query_error": rs.error_msg}
                except Exception as e:
                    if not isinstance(e, TimeoutError) and ('socket' in str(e).lower() or '10038' in str(e)):
                        try:
                            baostock_session.reset_connection()
                        except Exception:
                            pass
                    return {"exception": e}
                data = []
                while True:
                    baostock_session.check()
                    error = rs.error_code
                    baostock_session.check()
                    if error != '0':
                        break
                    if not rs.next():
                        break
                    baostock_session.check()
                    data.append(rs.get_row_data())
                    baostock_session.check()
                baostock_session.check()
                try:
                    result_fields = list(rs.fields) if data else []
                except Exception as e:
                    return {"exception": e}
                return {"data": data, "fields": result_fields}
            try:
                result = baostock_session.run(_read_all, timeout=30, label="bs-kline")
            except (baostock_session.BaostockTimeout, baostock_session.BaostockBusy):
                logger.warning(f"Baostock 读取K线超时或共享会话忙 {stock_code}，走降级")
                return None

            if result.get("login") is False:
                return None
            if "exception" in result:
                raise result["exception"]
            if "query_error" in result:
                logger.error(f"Baostock查询失败: {result['query_error']}")
                return None
            data_list = result["data"]
            if not data_list:
                return None

            df = pd.DataFrame(data_list, columns=result["fields"])

            # 标准化列名
            df = df.rename(columns={
                'date': '日期',
                'code': '代码',
                'open': '开盘',
                'high': '最高',
                'low': '最低',
                'close': '收盘',
                'volume': '成交量',
                'amount': '成交额'
            })

            # 转换数据类型（preclose仅日线有，保持英文列名供下游使用）
            for col_name in ['preclose']:
                if col_name in df.columns:
                    df[col_name] = pd.to_numeric(df[col_name], errors='coerce')
            for col in ['开盘', '最高', '最低', '收盘', '成交量', '成交额']:
                if col in df.columns:
                    df[col] = pd.to_numeric(df[col], errors='coerce')

            return df

        except Exception as e:
            logger.error(f"Baostock获取K线异常 {stock_code}: {e}")
            return None

    @staticmethod
    def _baostock_adjust_code(bs_code: str) -> str:
        """Baostock复权代码转换"""
        # Baostock: 3表示后复权，2表示前复权，1表示不复权
        return "3"  # 默认后复权

    @staticmethod
    def _format_date_for_baostock(date_str: Optional[str]) -> Optional[str]:
        """将YYYYMMDD格式转换为YYYY-MM-DD格式供Baostock使用

        Args:
            date_str: YYYYMMDD格式日期字符串

        Returns:
            YYYY-MM-DD格式日期字符串
        """
        if date_str is None:
            return None
        if len(date_str) == 8 and date_str.isdigit():
            return f"{date_str[:4]}-{date_str[4:6]}-{date_str[6:8]}"
        return date_str  # 已经是正确格式或非日期字符串

    @classmethod
    def _calculate_indicators_uncached(cls, stock_code: str, require_historical: bool = False) -> Optional[StockData]:
        """计算完整的技术指标数据（降级模式支持）。v0.8.8.1 起经 calculate_indicators
        包装器带短TTL缓存调用，新代码请勿直调本函数。

        Args:
            stock_code: 股票代码
            require_historical: 是否强制要求历史K线（True时失败返回None，False时仅降级）

        Returns:
            StockData: 包含所有技术指标的股票数据，可能部分指标为None
        """
        # 禁用AKShare内部的tqdm进度条，避免在CLI中产生混淆
        # v0.8.9.5：只在网络获取窗口内禁用，finally 恢复（原设置后不清理=进程级泄漏）
        import os as _os
        _os.environ["TQDM_DISABLE"] = "1"
        try:
            # 首先尝试获取实时行情
            quote = cls.get_realtime_quote(stock_code)
            # M1（R12 W2）：三个时点分离——
            #   quote_as_of      = 价格**有效时点**（来源行自带：新浪 fields[30]/31、
            #                      Baostock 原行 date、无实时价时最近 K 线日期）；
            #                      无可靠源时点 → 明确 None，**抓取墙钟永不做行情时点**
            #   quote_fetched_at = 抓取时刻（诊断留痕——只解释数据新鲜度，不取得
            #                      估值/有效比较资格）；N2：优先消费 quote 携带的
            #                      原抓取时刻（预取复用不打新时点）
            #   price_source     = 来源（预取/缓存随 dict/对象携带原元数据）
            _quote_fetched_at = (str((quote or {}).get("fetched_at") or "").strip()
                                 or datetime.now().astimezone().isoformat(timespec="seconds"))
            _quote_effective_at = (quote or {}).get("effective_at")
            _quote_source = (quote or {}).get("source")

            # 尝试获取历史K线计算技术指标
            df = None
            weekly_df = None
            monthly_df = None
            # 三周期同一日线，跨周期复用不依赖磁盘写入/更新灰区。
            history_kwargs = {"_request_daily": {}} if tencent_history.enabled() else {}
            try:
                df = cls.get_historical_kline(stock_code, period="daily", adjust="qfq", **history_kwargs)
            except Exception as e:
                logger.warning(f"获取历史K线异常 {stock_code}: {e}")
            # 腾讯三周期共享日线；日线失败时不重复请求同一源。
            if not tencent_history.enabled() or (df is not None and not df.empty):
                try:
                    weekly_df = cls.get_historical_kline(stock_code, period="weekly", adjust="qfq", **history_kwargs)
                except Exception as e:
                    logger.warning(f"获取周线K线异常 {stock_code}: {e}")
                try:
                    monthly_df = cls.get_historical_kline(stock_code, period="monthly", adjust="qfq", **history_kwargs)
                except Exception as e:
                    logger.warning(f"获取月线K线异常 {stock_code}: {e}")
        finally:
            _os.environ.pop("TQDM_DISABLE", None)

        # 如果历史K线获取失败
        if df is None or df.empty:
            if not quote:
                # 实时行情也失败了，完全无法获取数据
                logger.error(f"实时行情和历史K线均获取失败 {stock_code}")
                return None
            else:
                # 有实时行情但没有历史K线，降级返回实时数据
                logger.warning(f"历史K线获取失败 {stock_code}，降级返回实时数据（无技术指标）")
                return StockData(
                    stock_code=quote["stock_code"],
                    stock_name=quote["stock_name"],
                    price=quote["price"],
                    open=quote.get("open"),
                    high=quote.get("high"),
                    low=quote.get("low"),
                    change_pct=quote.get("change_pct"),
                    volume=quote.get("volume"),
                    # M1：行情时点=来源有效时点（无源时点如实 None——不拿抓取墙钟）
                    quote_as_of=_quote_effective_at,
                    quote_fetched_at=_quote_fetched_at,
                    price_source=_quote_source,
                    ma5=None, ma10=None, ma20=None, ma60=None,
                    avg_volume_20=None, high_60d=None, low_60d=None,
                    macd_dif=None, macd_dea=None, macd_hist=None,
                    rsi_6=None, rsi_12=None, rsi_24=None,
                    boll_upper=None, boll_mid=None, boll_lower=None,
                    kdj_k=None, kdj_d=None, kdj_j=None,
                )

        # 有历史K线数据，继续计算技术指标
        try:
            # 确保数据按日期排序
            df = df.sort_values('日期').reset_index(drop=True)

            # 计算均线（AKShare的K线数据不包含均线）
            close = df['收盘'].astype(float)
            df['MA5'] = close.rolling(window=5).mean()
            df['MA10'] = close.rolling(window=10).mean()
            df['MA20'] = close.rolling(window=20).mean()
            df['MA60'] = close.rolling(window=60).mean()
            df['MA120'] = close.rolling(window=120).mean()

            # 取最近60天的数据
            recent = df.tail(60).copy()
            latest = df.iloc[-1]

            # 使用实时行情数据填充价格信息（更准确），否则使用历史K线数据
            if quote:
                stock_code_val = quote["stock_code"]
                stock_name_val = quote["stock_name"]
                price_val = quote["price"]
                open_val = quote.get("open")
                high_val = quote.get("high")
                low_val = quote.get("low")
                change_pct_val = quote.get("change_pct")
                volume_val = quote.get("volume")
            else:
                # 使用历史K线最后一天的数据
                stock_code_val = stock_code
                stock_name_val = stock_code  # 没有名称
                price_val = float(latest['收盘']) if '收盘' in latest else 0
                open_val = float(latest['开盘']) if '开盘' in latest else None
                high_val = float(latest['最高']) if '最高' in latest else None
                low_val = float(latest['最低']) if '最低' in latest else None
                # 优先使用preclose计算涨跌幅，备选使用涨跌幅字段
                if 'preclose' in latest and pd.notna(latest['preclose']) and float(latest['preclose']) != 0:
                    change_pct_val = round((price_val - float(latest['preclose'])) / float(latest['preclose']) * 100, 2)
                else:
                    change_pct_val = float(latest.get('涨跌幅', 0)) if latest.get('涨跌幅') else 0
                volume_val = int(float(latest['成交量'])) if '成交量' in latest else 0

            stock_data = StockData(
                stock_code=stock_code_val,
                stock_name=stock_name_val,
                price=price_val,
                open=open_val,
                high=high_val,
                low=low_val,
                change_pct=change_pct_val,
                volume=volume_val,
                # M1：行情时点——实时价用来源有效时点（无源时点如实 None）；
                # 无实时价（用K线收盘）用最近K线日期（来源行自带日期）
                quote_as_of=(_quote_effective_at if quote
                             else str(latest['日期'])[:10] if '日期' in latest else None),
                quote_fetched_at=_quote_fetched_at,
                # N2：纯 K 线回退说明已知来源形态（K 线行日期，非实时）——不冒充实时
                price_source=(_quote_source if quote else "kline_only"),
                # 均线计算
                ma5=round(float(latest['MA5']), 2) if pd.notna(latest['MA5']) else None,
                ma10=round(float(latest['MA10']), 2) if pd.notna(latest['MA10']) else None,
                ma20=round(float(latest['MA20']), 2) if pd.notna(latest['MA20']) else None,
                ma60=round(float(latest['MA60']), 2) if pd.notna(latest['MA60']) else None,
                # v0.8.7.5 审计修复 A42：live 路径此前不填 ma120（回测有/live 无），补齐对齐
                ma120=round(float(latest['MA120']), 2) if pd.notna(latest['MA120']) else None,
                # 成交量
                avg_volume_20=int(recent['成交量'].tail(20).mean()) if len(recent) >= 20 else None,
                # 位置信息（v0.8.7.7 C07 修复：守卫 >=20 → >=60 与字段名一致，与回测同步；
                # 原 20-59 根K线时给的是伪"60日高点"）
                high_60d=float(recent['最高'].max()) if len(recent) >= 60 else None,
                low_60d=float(recent['最低'].min()) if len(recent) >= 60 else None,
            )

            if tencent_history.enabled():
                stock_data.technical_history_source = "tencent"
                stock_data.technical_history_as_of = df.attrs.get("history_last_date")
                stock_data.technical_history_freshness = df.attrs.get("history_freshness", "UNKNOWN")

            # MACD计算 (如果数据足够)
            if len(df) >= 26:
                stock_data.macd_dif, stock_data.macd_dea, stock_data.macd_hist = cls._calculate_macd(df)

            # RSI计算
            if len(df) >= 24:
                stock_data.rsi_6, stock_data.rsi_12, stock_data.rsi_24 = cls._calculate_rsi(df)

            # 布林带计算
            if len(df) >= 20:
                stock_data.boll_upper, stock_data.boll_mid, stock_data.boll_lower = cls._calculate_boll(df)

            # KDJ计算
            if len(df) >= 9:
                stock_data.kdj_k, stock_data.kdj_d, stock_data.kdj_j = cls._calculate_kdj(df)

            # ATR(14)（v0.8.7.5 审计修复 A02：live 路径此前恒 None → Chandelier Exit 止损、
            # 2×ATR 移动止损、建仓 ATR 止损在实盘全部静默失效，只有回测生效）
            if len(df) >= 15:
                stock_data.atr_14 = cls._calculate_atr(df)

            # 大盘环境数据（沪深300趋势）
            try:
                index_info = cls._get_index_trend()
                if index_info:
                    stock_data.index_trend = index_info["trend"]
                    stock_data.index_ma20 = index_info["ma20"]
                    stock_data.index_ma60 = index_info["ma60"]
                    stock_data.index_ma250 = index_info.get("ma250")
                    stock_data.index_close = index_info["close"]
                    stock_data.index_change_pct = index_info.get("change_pct")
                    stock_data.index_high_250d = index_info.get("high_250d")
                    stock_data.index_change_20d = index_info.get("change_20d")
                    if tencent_history.enabled():
                        stock_data.index_history_as_of = index_info.get("history_last_date")
                        stock_data.index_history_freshness = index_info.get("history_freshness", "UNKNOWN")
                    ma250_str = f", MA250={index_info['ma250']:.0f}" if index_info.get('ma250') else ""
                    logger.info(f"大盘趋势: {index_info['trend']} (MA20={index_info['ma20']:.0f}, MA60={index_info['ma60']:.0f}{ma250_str})")
            except Exception as e:
                logger.warning(f"大盘数据获取失败（不影响个股分析）: {e}")

            stock_data.weekly = cls._build_timeframe_snapshot(weekly_df)
            stock_data.monthly = cls._build_timeframe_snapshot(monthly_df)

            # ===== 超跌分析扩展字段（oversold_confirm skill 用）=====
            # 多周期跌幅（个股绝对跌幅）
            if len(df) >= 6:
                stock_data.change_5d = round((close.iloc[-1] - close.iloc[-6]) / close.iloc[-6] * 100, 2)
            if len(df) >= 21:
                stock_data.change_20d = round((close.iloc[-1] - close.iloc[-21]) / close.iloc[-21] * 100, 2)
            if len(df) >= 121:
                stock_data.change_120d = round((close.iloc[-1] - close.iloc[-121]) / close.iloc[-121] * 100, 2)
            # 120日高低点（补死字段，声明未填充）
            if len(df) >= 120:
                recent_120 = df.tail(120)
                stock_data.high_120d = float(recent_120['最高'].max())
                stock_data.low_120d = float(recent_120['最低'].min())
            # 近20日收盘序列（企稳/底背离用）
            stock_data.close_series = [round(float(x), 2) for x in close.tail(20).tolist() if pd.notna(x)]
            # 近5日成交量序列（连续日企稳用）
            stock_data.volume_series = [int(float(x)) for x in df['成交量'].tail(5).tolist() if pd.notna(x)]
            # 近20日RSI-6序列（底背离用，单独算避免改_calculate_rsi签名）
            if len(df) >= 24:
                _delta = close.diff()
                import os as _os
                if _os.environ.get("MUYUN_INDICATOR_LEGACY", "") == "1":
                    _gain = _delta.clip(lower=0).rolling(window=6, min_periods=6).mean()
                    _loss = (-_delta.clip(upper=0)).rolling(window=6, min_periods=6).mean()
                else:
                    # v0.8.7.7 C01 同类点：与 _calculate_rsi 同步切 Wilder（第三处 RSI 实现）
                    _gain = _delta.clip(lower=0).ewm(alpha=1.0 / 6, adjust=False).mean()
                    _loss = (-_delta.clip(upper=0)).ewm(alpha=1.0 / 6, adjust=False).mean()
                _rs = _gain / _loss.replace(0, float('nan'))
                _rsi_series = (100 - (100 / (1 + _rs))).astype(float).round(2)
                stock_data.rsi_6_series = [float(x) for x in _rsi_series.tail(20).dropna().tolist()]

            # 实控人减持公告（ISS-052 激活 top_signal 数据源）-- live 路径填充。
            # 回测路径 DataFeeder._build_stock_data 不走此函数 -> recent_announcements 缺省 None -> 跳过减持子信号
            # （回测公告非 point-in-time，不可回测，诚实声明）。
            try:
                from src.core.benzong.data_provider import get_recent_announcements
                stock_data.recent_announcements = get_recent_announcements(stock_code_val)
            except Exception as e:
                logger.warning(f"公告获取失败 {stock_code_val}（top_signal 减持子信号降级跳过）: {e}")
                stock_data.recent_announcements = None

            return stock_data

        except Exception as e:
            logger.error(f"计算技术指标失败 {stock_code}: {e}")
            import traceback
            traceback.print_exc()
            # 降级：返回只有实时数据的StockData
            if quote:
                return StockData(
                    stock_code=quote["stock_code"],
                    stock_name=quote["stock_name"],
                    price=quote["price"],
                    open=quote.get("open"),
                    high=quote.get("high"),
                    low=quote.get("low"),
                    change_pct=quote.get("change_pct"),
                    volume=quote.get("volume"),
                    # M1：行情时点=来源有效时点（无源时点如实 None——不拿抓取墙钟）
                    quote_as_of=_quote_effective_at,
                    quote_fetched_at=_quote_fetched_at,
                    price_source=_quote_source,
                    ma5=None, ma10=None, ma20=None, ma60=None,
                    avg_volume_20=None, high_60d=None, low_60d=None,
                    macd_dif=None, macd_dea=None, macd_hist=None,
                    rsi_6=None, rsi_12=None, rsi_24=None,
                    boll_upper=None, boll_mid=None, boll_lower=None,
                    kdj_k=None, kdj_d=None, kdj_j=None,
                )
            else:
                # 完全没有数据
                return None

    @staticmethod
    def _build_timeframe_snapshot(df: Optional[pd.DataFrame]) -> Optional[dict]:
        """将周线/月线K线转换为统一摘要。"""
        if df is None or df.empty:
            return None

        frame = df.copy()
        date_col = '日期' if '日期' in frame.columns else 'date' if 'date' in frame.columns else None
        close_col = '收盘' if '收盘' in frame.columns else 'close' if 'close' in frame.columns else None
        if close_col is None:
            return None
        if date_col is not None:
            frame = frame.sort_values(date_col).reset_index(drop=True)

        close = frame[close_col].astype(float)
        frame['MA5_TF'] = close.rolling(window=5).mean()
        frame['MA10_TF'] = close.rolling(window=10).mean()
        frame['MA20_TF'] = close.rolling(window=20).mean()

        latest = frame.iloc[-1]
        close_val = float(latest[close_col])
        ma5 = round(float(latest['MA5_TF']), 2) if pd.notna(latest['MA5_TF']) else None
        ma10 = round(float(latest['MA10_TF']), 2) if pd.notna(latest['MA10_TF']) else None
        ma20 = round(float(latest['MA20_TF']), 2) if pd.notna(latest['MA20_TF']) else None

        trend = 'NEUTRAL'
        if ma20 is not None:
            if close_val > ma20 and (ma5 is None or ma10 is None or ma5 >= ma10):
                trend = 'BULLISH'
            elif close_val < ma20 and (ma5 is None or ma10 is None or ma5 <= ma10):
                trend = 'BEARISH'

        return {
            'close': round(close_val, 2),
            'ma5': ma5,
            'ma10': ma10,
            'ma20': ma20,
            'trend': trend,
        }

    @staticmethod
    def _calculate_macd(df: pd.DataFrame, fast: int = 12, slow: int = 26, signal: int = 9):
        """计算MACD指标

        Args:
            df: 包含收盘价数据的DataFrame
            fast: 快线周期
            slow: 慢线周期
            signal: 信号线周期

        Returns:
            (dif, dea, hist): MACD差值线、信号线、柱状图
        """
        import pandas as pd

        close = df['收盘'].astype(float)

        # 计算EMA
        ema_fast = close.ewm(span=fast, adjust=False).mean()
        ema_slow = close.ewm(span=slow, adjust=False).mean()

        dif = ema_fast - ema_slow
        dea = dif.ewm(span=signal, adjust=False).mean()
        hist = (dif - dea) * 2

        # v0.8.7.7 C03 同步补 notna 防护（脏数据时不裸返回 nan）
        dv = float(dif.iloc[-1])
        ev = float(dea.iloc[-1])
        hv = float(hist.iloc[-1])
        return (round(dv, 3) if pd.notna(dv) else None,
                round(ev, 3) if pd.notna(ev) else None,
                round(hv, 3) if pd.notna(hv) else None)

    @staticmethod
    def _calculate_atr(df: pd.DataFrame, period: int = 14) -> Optional[float]:
        """计算ATR(14)平均真实波幅（与回测 data_feeder._calc_atr 同公式，保证口径一致）"""
        try:
            high = df['最高'].astype(float)
            low = df['最低'].astype(float)
            close = df['收盘'].astype(float)
            prev_close = close.shift(1)
            tr = pd.concat(
                [high - low, (high - prev_close).abs(), (low - prev_close).abs()],
                axis=1,
            ).max(axis=1)
            import os as _os
            if _os.environ.get("MUYUN_INDICATOR_LEGACY", "") == "1":
                atr = tr.rolling(window=period).mean().iloc[-1]
            else:
                # v0.8.7.7 C02 修复：通达信 EXPMEMA（Wilder）口径，原 SMA(TR) 偏差 10.1%
                atr = tr.ewm(alpha=1.0 / period, adjust=False).mean().iloc[-1]
            return round(float(atr), 2) if pd.notna(atr) else None
        except Exception as e:
            logger.warning(f"ATR计算失败: {e}")
            return None

    @staticmethod
    def _calculate_rsi(df: pd.DataFrame, n: list = [6, 12, 24]):
        """计算RSI指标

        Args:
            df: 包含收盘价数据的DataFrame
            n: RSI周期列表

        Returns:
            (rsi_6, rsi_12, rsi_24): 各周期RSI值
        """
        import pandas as pd

        close = df['收盘'].astype(float)
        results = []

        for period in n:
            if len(close) < period:
                results.append(None)
                continue

            delta = close.diff()
            gain = delta.where(delta > 0, 0.0)
            loss = -delta.where(delta < 0, 0.0)

            import os as _os
            if _os.environ.get("MUYUN_INDICATOR_LEGACY", "") == "1":
                avg_gain = gain.rolling(window=period).mean()
                avg_loss = loss.rolling(window=period).mean()
            else:
                # v0.8.7.7 C01 修复：Wilder RMA（通达信 SMA(X,N,1) = ewm alpha=1/N），
                # 与通达信/同花顺/TradingView 对齐；原 rolling().mean() 判反率最高 14%
                avg_gain = gain.ewm(alpha=1.0 / period, adjust=False).mean()
                avg_loss = loss.ewm(alpha=1.0 / period, adjust=False).mean()

            rs = avg_gain / avg_loss
            rsi = 100 - (100 / (1 + rs))
            # v0.8.7.7 C03 修复：补 notna 防护（连续停牌/全天横盘 gain=loss=0 → 0/0 → nan，
            # 原裸返回 nan 被 skill_engine 的 `is not None` 守卫放行 → 信号静默蒸发，
            # live 独有、测试抓不到；回测路径本就有此防护）
            val = float(rsi.iloc[-1])
            results.append(round(val, 2) if pd.notna(val) else None)

        return tuple(results) if len(results) == 3 else (None, None, None)

    @staticmethod
    def _calculate_boll(df: pd.DataFrame, period: int = 20, std_dev: int = 2):
        """计算布林带指标

        Args:
            df: 包含收盘价数据的DataFrame
            period: 周期
            std_dev: 标准差倍数

        Returns:
            (upper, mid, lower): 上轨、中轨、下轨
        """
        close = df['收盘'].astype(float)

        mid = close.rolling(window=period).mean()
        # v0.8.7.7 C05 修复：显式 ddof=1 对齐通达信 STD（估算标准差）——原依赖 pandas 默认值
        std = close.rolling(window=period).std(ddof=1)

        upper = mid + std_dev * std
        lower = mid - std_dev * std

        # v0.8.7.7 C03 同步补 notna 防护（数据不足/脏数据时不裸返回 nan）
        u = float(upper.iloc[-1])
        m = float(mid.iloc[-1])
        l = float(lower.iloc[-1])
        return (round(u, 2) if pd.notna(u) else None,
                round(m, 2) if pd.notna(m) else None,
                round(l, 2) if pd.notna(l) else None)

    @staticmethod
    def _get_index_trend_uncached(index_code: str = "sh.000300") -> Optional[dict]:
        """获取大盘指数趋势（基于沪深300）

        通过Baostock获取沪深300历史K线，计算MA20/MA60/MA250(年线)，
        判断大盘处于牛市(BULLISH)、熊市(BEARISH)还是中性(NEUTRAL)。

        年线（250日均线）是A股公认的"牛熊分界线"。

        容错机制：
        - 获取失败返回None，不影响个股分析
        - 数据不足250日时，用MA20/MA60降级判断
        - MA20和MA60都无效时返回NEUTRAL

        Args:
            index_code: 指数代码，默认沪深300

        Returns:
            dict: {trend, ma20, ma60, ma250, close, change_pct, high_250d} 或 None
        """
        try:
            # 计算日期范围（最近400个自然日，确保250个交易日用于年线计算）
            end_date = datetime.now().strftime("%Y-%m-%d")
            start_date = (datetime.now() - timedelta(days=400)).strftime("%Y-%m-%d")

            def _read_index_rows():
                try:
                    if not _ensure_baostock_login():
                        return {"login": False}
                    baostock_session.check()
                    rs = bs.query_history_k_data_plus(
                        index_code,
                        "date,close,high,preclose",
                        start_date=start_date,
                        end_date=end_date,
                        frequency="d",
                    )
                    baostock_session.check()
                    error = rs.error_code
                    baostock_session.check()
                    if error != '0':
                        return {"data": [], "fields": []}
                except Exception as e:
                    if not isinstance(e, TimeoutError) and ('socket' in str(e).lower() or '10038' in str(e)):
                        try:
                            baostock_session.reset_connection()
                        except Exception:
                            pass
                    return {"exception": e}
                rows = []
                while True:
                    baostock_session.check()
                    error = rs.error_code
                    baostock_session.check()
                    if error != '0':
                        break
                    if not rs.next():
                        break
                    baostock_session.check()
                    rows.append(rs.get_row_data())
                    baostock_session.check()
                baostock_session.check()
                try:
                    fields = list(rs.fields) if len(rows) >= 20 else []
                except Exception as e:
                    return {"exception": e}
                return {"data": rows, "fields": fields}
            if tencent_history.enabled():
                symbol = index_code.replace(".", "").lower()
                daily = tencent_history.fetch_daily(symbol, "", start_date, end_date)
                frame = tencent_history.select_period(daily, "daily", start_date, end_date)
                result = {"data": frame[["日期", "收盘", "最高", "preclose"]].values.tolist(),
                          "fields": ["date", "close", "high", "preclose"],
                          "history_last_date": frame.attrs["history_last_date"],
                          "history_freshness": frame.attrs["history_freshness"]}
            else:
                try:
                    result = baostock_session.run(_read_index_rows, timeout=30, label="bs-index")
                except (baostock_session.BaostockTimeout, baostock_session.BaostockBusy):
                    logger.warning(f"Baostock 读取大盘数据超时或共享会话忙 {index_code}，走降级")
                    return None

            if result.get("login") is False:
                logger.warning("Baostock未登录，跳过大盘数据获取")
                return None
            if "exception" in result:
                raise result["exception"]
            rows = result["data"]
            if not rows or len(rows) < 20:
                logger.warning(f"大盘数据不足（{len(rows)}行），无法判断趋势")
                return None

            df = pd.DataFrame(rows, columns=result["fields"])
            df['close'] = pd.to_numeric(df['close'], errors='coerce')
            df['preclose'] = pd.to_numeric(df['preclose'], errors='coerce')
            if 'high' in df.columns:
                df['high'] = pd.to_numeric(df['high'], errors='coerce')

            # 计算均线
            ma20 = df['close'].rolling(20).mean().iloc[-1]
            ma60 = df['close'].rolling(60).mean().iloc[-1] if len(df) >= 60 else None
            ma250 = df['close'].rolling(250).mean().iloc[-1] if len(df) >= 250 else None
            latest_close = df['close'].iloc[-1]

            # 近250日最高价（用于计算回撤幅度）
            high_250d = None
            # v0.8.7.8 审计修复 D02（第四轮审查 ISS-072）：守卫 60 → 250，与字段名一致。
            # 与 data_feeder.py:356 同步（两侧原本都是 60，属"两侧共同错"而非不对称）。
            if 'high' in df.columns and len(df) >= 250:
                high_250d = float(df['high'].tail(250).max())

            # 计算涨跌幅
            change_pct = None
            if pd.notna(df['preclose'].iloc[-1]) and df['preclose'].iloc[-1] > 0:
                change_pct = round((df['close'].iloc[-1] - df['preclose'].iloc[-1]) / df['preclose'].iloc[-1] * 100, 2)

            # 近20日涨跌幅（超跌相对跌幅用，oversold_confirm）
            change_20d = None
            if len(df) >= 21:
                change_20d = round((df['close'].iloc[-1] - df['close'].iloc[-21]) / df['close'].iloc[-21] * 100, 2)

            # 判断趋势（基于年线的牛熊判断优先）
            trend = "NEUTRAL"
            if pd.notna(ma250):
                # 有年线数据时：年线上方=BULLISH，下方=BEARISH
                if latest_close > ma250:
                    trend = "BULLISH"
                else:
                    trend = "BEARISH"
            elif pd.notna(ma60):
                # 无年线时降级用MA20/MA60
                if ma20 > ma60 and latest_close > ma20:
                    trend = "BULLISH"
                elif ma20 < ma60 and latest_close < ma20:
                    trend = "BEARISH"
                else:
                    trend = "NEUTRAL"
            elif pd.notna(ma20):
                if latest_close > ma20:
                    trend = "BULLISH"
                else:
                    trend = "BEARISH"

            return {
                "trend": trend,
                "ma20": round(float(ma20), 2) if pd.notna(ma20) else None,
                "ma60": round(float(ma60), 2) if pd.notna(ma60) else None,
                "ma250": round(float(ma250), 2) if pd.notna(ma250) else None,
                "close": round(float(latest_close), 2),
                "change_pct": change_pct,
                "high_250d": high_250d,
                "change_20d": change_20d,
                **({"history_last_date": result["history_last_date"],
                    "history_freshness": result["history_freshness"]}
                   if tencent_history.enabled() else {}),
            }

        except Exception as e:
            logger.warning(f"大盘趋势获取异常: {e}")
            return None

    _INDEX_TREND_TTL = 600  # 秒。指数趋势/MA是慢变量，10分钟内共享一份400日K线拉取

    @staticmethod
    def _get_index_trend(index_code: str = "sh.000300", use_cache: bool = True):
        """大盘指数趋势（带类级TTL缓存的包装器）。

        v0.8.7.2 审查修复：calculate_indicators 每股都调本函数，la 批量 N 只持仓
        = N 次 baostock 400日K线全量拉取；指数趋势是慢变量，TTL 内共享即可。
        实现在 _get_index_trend_uncached。
        """
        now_ts = time.time()
        cache_key = ("tencent", index_code) if tencent_history.enabled() else index_code
        if use_cache:
            cached = AKShareClient._index_trend_cache.get(cache_key)
            if cached is not None and (now_ts - cached[0]) < AKShareClient._INDEX_TREND_TTL:
                return cached[1]
        result = AKShareClient._get_index_trend_uncached(index_code)
        if result is not None:
            AKShareClient._index_trend_cache[cache_key] = (now_ts, result)
        return result

    @staticmethod
    def _calculate_kdj(df: pd.DataFrame, n: int = 9, m1: int = 3, m2: int = 3):
        """计算KDJ指标

        Args:
            df: 包含High/Low/Close数据的DataFrame
            n: RSV周期
            m1: K值平滑
            m2: D值平滑

        Returns:
            (k, d, j): KDJ三个值
        """
        low_list = df['最低'].rolling(window=n, min_periods=1).min()
        high_list = df['最高'].rolling(window=n, min_periods=1).max()

        close = df['收盘'].astype(float)

        rsv = (close - low_list) / (high_list - low_list) * 100
        # 第三轮审查 C06 复核结论（与回测 _calc_kdj 同步，2026-08-29 实测）：
        # 单日一字板 RSV 自然=100/0（实测 K=94.85/4.73），NaN->50 只在窗口全平时
        # 出现，50=中性正确。fillna(50) 保留不动。
        rsv = rsv.fillna(50)

        k = rsv.ewm(com=m1 - 1, adjust=False).mean()
        d = k.ewm(com=m2 - 1, adjust=False).mean()
        j = 3 * k - 2 * d

        # v0.8.7.7 C03 同步补 notna 防护
        kv = float(k.iloc[-1])
        dv = float(d.iloc[-1])
        jv = float(j.iloc[-1])
        return (round(kv, 2) if pd.notna(kv) else None,
                round(dv, 2) if pd.notna(dv) else None,
                round(jv, 2) if pd.notna(jv) else None)

    @classmethod
    def calculate_indicators(cls, stock_code: str, require_historical: bool = False) -> Optional[StockData]:
        """带类级短TTL缓存的包装器（v0.8.8.1，模式同 _get_index_trend）。

        chat 对话里 AI 反复分析同一只股票（追问、失败重试轮）、REPL 同股连跑，
        此前每次都现爬 1次实时行情+3次K线——高频打接口易被反爬限流。
        120 秒内同 code 直接复用；只缓存"完整"结果（有技术指标），降级/失败
        结果不缓存，让"重跑一次就好"的恢复机会保持原样。
        回测不受影响：回测走 DataFeeder._build_stock_data 独立路径，不经本函数。
        线程安全：读写均为单条 dict 原子操作，最坏并发重复计算一次，无害。
        """
        key = str(stock_code).strip()
        if tencent_history.enabled():
            key = f"tencent:{key}"
        now_ts = time.time()
        cached = AKShareClient._stock_data_cache.get(key)
        if cached is not None and (now_ts - cached[0]) < AKShareClient._STOCK_DATA_TTL:
            return cached[1]
        result = AKShareClient._calculate_indicators_uncached(stock_code, require_historical)
        # ISS-078：ma5 之外还要求 weekly/monthly 齐——此前周/月线拉取失败的"半降级"
        # 结果（ma5 在）也会占住缓存 120s，与 docstring「只缓存完整结果」的承诺不符
        if (result is not None and getattr(result, "ma5", None)
                and getattr(result, "weekly", None) and getattr(result, "monthly", None)):
            AKShareClient._stock_data_cache[key] = (now_ts, result)
        return result


# 导出便捷函数
get_stock_data = AKShareClient.calculate_indicators
get_realtime_quote = AKShareClient.get_realtime_quote
