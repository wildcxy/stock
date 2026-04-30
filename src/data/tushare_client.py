from __future__ import annotations

import os
from datetime import date

import pandas as pd

from src.config import INDEX_CACHE_DIR, META_DIR, STOCK_CACHE_DIR
from src.data.cache import ensure_data_dirs, read_parquet_if_exists, write_parquet


def has_tushare_token() -> bool:
    """判断当前环境是否已经配置 Tushare Token。"""
    return bool(os.getenv("TUSHARE_TOKEN"))


def _today_yyyymmdd() -> str:
    return date.today().strftime("%Y%m%d")


def _get_tushare():
    """延迟导入 Tushare，避免未安装时影响 AKShare 备用链路。"""
    import tushare as ts

    token = os.getenv("TUSHARE_TOKEN")
    if not token:
        raise RuntimeError("未配置 TUSHARE_TOKEN 环境变量")
    return ts, ts.pro_api(token)


def _to_ts_code(code: str) -> str:
    """把 6 位 A 股代码转为 Tushare ts_code。"""
    code = str(code).zfill(6)
    if code.startswith(("600", "601", "603", "605")):
        return f"{code}.SH"
    return f"{code}.SZ"


def _normalize_stock_daily(df: pd.DataFrame, code: str) -> pd.DataFrame:
    """把 Tushare 日线字段统一为系统内部字段。"""
    if df is None or df.empty:
        raise ValueError(f"Tushare 未返回 {code} 的日线数据")

    out = df.rename(columns={"trade_date": "date", "vol": "volume"}).copy()
    required = ["date", "open", "high", "low", "close", "volume", "amount"]
    missing = [col for col in required if col not in out.columns]
    if missing:
        raise ValueError(f"Tushare 日线缺少字段: {missing}")

    out["date"] = pd.to_datetime(out["date"], format="%Y%m%d")
    for col in ["open", "high", "low", "close", "volume", "amount"]:
        out[col] = pd.to_numeric(out[col], errors="coerce")

    # Tushare amount 单位通常为千元；系统内部统一用元。
    out["amount"] = out["amount"] * 1000
    out["code"] = code
    return out[["date", "code", "open", "high", "low", "close", "volume", "amount"]].sort_values("date").reset_index(drop=True)


def _normalize_index_daily(df: pd.DataFrame) -> pd.DataFrame:
    """把 Tushare 指数日线字段统一为系统内部字段。"""
    if df is None or df.empty:
        raise ValueError("Tushare 未返回沪深300指数数据")

    out = df.rename(columns={"trade_date": "date", "vol": "volume"}).copy()
    out["date"] = pd.to_datetime(out["date"], format="%Y%m%d")
    for col in ["open", "high", "low", "close", "volume", "amount"]:
        if col in out.columns:
            out[col] = pd.to_numeric(out[col], errors="coerce")
    return out.sort_values("date").drop_duplicates("date").reset_index(drop=True)


def fetch_spot_universe(force: bool = False) -> pd.DataFrame:
    """使用 Tushare 拉取 A 股上市股票基础信息。"""
    ensure_data_dirs()
    cache_path = META_DIR / "a_share_spot.parquet"
    cached = read_parquet_if_exists(cache_path)
    if cached is not None and not force:
        return cached

    _, pro = _get_tushare()
    raw = pro.stock_basic(
        exchange="",
        list_status="L",
        fields="ts_code,symbol,name,area,industry,market,list_date",
    )
    out = raw.rename(columns={"symbol": "code"}).copy()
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
    """使用 Tushare 获取单只股票日线前复权数据。"""
    ensure_data_dirs()
    end_date = end_date or _today_yyyymmdd()
    code = str(code).zfill(6)
    cache_path = STOCK_CACHE_DIR / f"{code}.parquet"
    cached = read_parquet_if_exists(cache_path)
    if cached is not None and not force:
        return cached

    ts, pro = _get_tushare()
    raw = ts.pro_bar(
        ts_code=_to_ts_code(code),
        api=pro,
        adj="qfq",
        freq="D",
        start_date=start_date,
        end_date=end_date,
    )
    out = _normalize_stock_daily(raw, code)
    write_parquet(out, cache_path)
    return out


def get_hs300_daily(
    start_date: str = "20150101",
    end_date: str | None = None,
    force: bool = False,
) -> pd.DataFrame:
    """使用 Tushare 获取沪深300指数日线。"""
    ensure_data_dirs()
    end_date = end_date or _today_yyyymmdd()
    cache_path = INDEX_CACHE_DIR / "hs300.parquet"
    cached = read_parquet_if_exists(cache_path)
    if cached is not None and not force:
        return cached

    _, pro = _get_tushare()
    raw = pro.index_daily(
        ts_code="000300.SH",
        start_date=start_date,
        end_date=end_date,
        fields="ts_code,trade_date,open,high,low,close,vol,amount",
    )
    out = _normalize_index_daily(raw)
    write_parquet(out, cache_path)
    return out
