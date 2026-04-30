from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Iterable

import akshare as ak
import pandas as pd

from src.config import INDEX_CACHE_DIR, META_DIR, STOCK_CACHE_DIR
from src.data.cache import ensure_data_dirs, read_parquet_if_exists, write_parquet


@dataclass(frozen=True)
class FetchError:
    """记录单只股票拉取失败的信息，避免一个错误中断全市场任务。"""

    code: str
    message: str


def _today_yyyymmdd() -> str:
    return date.today().strftime("%Y%m%d")


def _normalize_stock_hist(df: pd.DataFrame) -> pd.DataFrame:
    """把 AKShare 中文列名统一为英文列名，便于指标模块复用。"""
    column_map = {
        "日期": "date",
        "股票代码": "code",
        "开盘": "open",
        "收盘": "close",
        "最高": "high",
        "最低": "low",
        "成交量": "volume",
        "成交额": "amount",
        "振幅": "amplitude",
        "涨跌幅": "pct_chg",
        "涨跌额": "change",
        "换手率": "turnover",
    }
    out = df.rename(columns=column_map).copy()
    required = ["date", "open", "close", "high", "low", "volume", "amount"]
    missing = [col for col in required if col not in out.columns]
    if missing:
        raise ValueError(f"历史行情缺少字段: {missing}")

    out["date"] = pd.to_datetime(out["date"])
    numeric_cols = ["open", "close", "high", "low", "volume", "amount"]
    for col in numeric_cols:
        out[col] = pd.to_numeric(out[col], errors="coerce")
    if "code" in out.columns:
        out["code"] = out["code"].astype(str).str.zfill(6)
    return out.sort_values("date").drop_duplicates("date").reset_index(drop=True)


def _to_sina_symbol(code: str) -> str:
    """把 6 位代码转成新浪接口需要的 sh/sz 前缀。"""
    code = str(code).zfill(6)
    if code.startswith(("600", "601", "603", "605")):
        return f"sh{code}"
    return f"sz{code}"


def _normalize_index_hist(df: pd.DataFrame) -> pd.DataFrame:
    """统一沪深 300 指数日线字段。"""
    column_map = {
        "日期": "date",
        "开盘": "open",
        "收盘": "close",
        "最高": "high",
        "最低": "low",
        "成交量": "volume",
        "成交额": "amount",
    }
    out = df.rename(columns=column_map).copy()
    if "date" not in out.columns:
        raise ValueError("指数行情缺少 date/日期 字段")
    out["date"] = pd.to_datetime(out["date"])
    for col in ["open", "close", "high", "low", "volume", "amount"]:
        if col in out.columns:
            out[col] = pd.to_numeric(out[col], errors="coerce")
    return out.sort_values("date").drop_duplicates("date").reset_index(drop=True)


def fetch_spot_universe(force: bool = False) -> pd.DataFrame:
    """拉取 A 股代码和名称列表，用于构建股票池。"""
    ensure_data_dirs()
    cache_path = META_DIR / "a_share_spot.parquet"
    cached = read_parquet_if_exists(cache_path)
    if cached is not None and not force:
        return cached

    try:
        # 优先使用东方财富实时列表；这个接口字段更丰富，但网络环境下偶尔会断连。
        df = ak.stock_zh_a_spot_em()
        out = df.rename(columns={"代码": "code", "名称": "name"}).copy()
    except Exception:
        # 备用接口只提供代码和名称，但足够完成主板/ST 股票池过滤。
        out = ak.stock_info_a_code_name().copy()

    out["code"] = out["code"].astype(str).str.zfill(6)
    out["name"] = out["name"].astype(str)
    out = out.drop_duplicates("code").reset_index(drop=True)
    write_parquet(out, cache_path)
    return out


def get_stock_daily(
    code: str,
    start_date: str = "20150101",
    end_date: str | None = None,
    force: bool = False,
) -> pd.DataFrame:
    """获取单只股票日线前复权数据，优先读取本地缓存。"""
    ensure_data_dirs()
    end_date = end_date or _today_yyyymmdd()
    code = str(code).zfill(6)
    cache_path = STOCK_CACHE_DIR / f"{code}.parquet"
    cached = read_parquet_if_exists(cache_path)
    if cached is not None and not force:
        return cached

    try:
        # 东方财富接口字段完整，优先使用。
        raw = ak.stock_zh_a_hist(
            symbol=code,
            period="daily",
            start_date=start_date,
            end_date=end_date,
            adjust="qfq",
        )
    except Exception:
        # 备用新浪接口同样支持前复权，可在东方财富接口不稳定时保证 MVP 跑通。
        raw = ak.stock_zh_a_daily(
            symbol=_to_sina_symbol(code),
            start_date=start_date,
            end_date=end_date,
            adjust="qfq",
        )
    out = _normalize_stock_hist(raw)
    out["code"] = code
    write_parquet(out, cache_path)
    return out


def get_hs300_daily(
    start_date: str = "20150101",
    end_date: str | None = None,
    force: bool = False,
) -> pd.DataFrame:
    """获取沪深 300 指数日线数据，用作相对强度基准。"""
    ensure_data_dirs()
    end_date = end_date or _today_yyyymmdd()
    cache_path = INDEX_CACHE_DIR / "hs300.parquet"
    cached = read_parquet_if_exists(cache_path)
    if cached is not None and not force:
        return cached

    # AKShare 官方文档中，沪深 300 可通过 stock_zh_index_daily(symbol="sh000300") 获取。
    raw = ak.stock_zh_index_daily(symbol="sh000300")
    out = _normalize_index_hist(raw)
    out = out[(out["date"] >= pd.to_datetime(start_date)) & (out["date"] <= pd.to_datetime(end_date))]
    write_parquet(out, cache_path)
    return out


def fetch_many_stock_daily(
    codes: Iterable[str],
    start_date: str = "20150101",
    end_date: str | None = None,
    force: bool = False,
) -> tuple[dict[str, pd.DataFrame], list[FetchError]]:
    """批量获取股票日线，失败的股票记录下来并继续处理。"""
    data: dict[str, pd.DataFrame] = {}
    errors: list[FetchError] = []
    for code in codes:
        try:
            data[str(code).zfill(6)] = get_stock_daily(code, start_date=start_date, end_date=end_date, force=force)
        except Exception as exc:  # noqa: BLE001 - 数据源异常需不中断批任务
            errors.append(FetchError(code=str(code).zfill(6), message=str(exc)))
    return data, errors
