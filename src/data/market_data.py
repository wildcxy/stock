from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

import pandas as pd

from src.data import akshare_client, tushare_client


@dataclass(frozen=True)
class FetchError:
    """记录单只股票拉取失败的信息，避免一个错误中断全市场任务。"""

    code: str
    message: str


def _prefer_tushare() -> bool:
    """有 Token 时优先使用 Tushare。"""
    return tushare_client.has_tushare_token()


def fetch_spot_universe(force: bool = False) -> pd.DataFrame:
    """拉取股票池基础信息，Tushare 优先，AKShare 备用。"""
    tushare_error: Exception | None = None
    if _prefer_tushare():
        try:
            return tushare_client.fetch_spot_universe(force=force)
        except Exception as exc:  # noqa: BLE001 - 需要回退备用数据源
            tushare_error = exc
    try:
        return akshare_client.fetch_spot_universe(force=force)
    except Exception as exc:  # noqa: BLE001 - 汇总主备数据源错误
        if tushare_error is not None:
            raise RuntimeError(f"Tushare 股票池失败: {tushare_error}; AKShare 股票池失败: {exc}") from exc
        raise


def get_stock_daily(
    code: str,
    start_date: str = "20150101",
    end_date: str | None = None,
    force: bool = False,
) -> pd.DataFrame:
    """拉取单只股票日线前复权数据，Tushare 优先，AKShare 备用。"""
    tushare_error: Exception | None = None
    if _prefer_tushare():
        try:
            return tushare_client.get_stock_daily(code, start_date=start_date, end_date=end_date, force=force)
        except Exception as exc:  # noqa: BLE001 - 需要回退备用数据源
            tushare_error = exc
    try:
        return akshare_client.get_stock_daily(code, start_date=start_date, end_date=end_date, force=force)
    except Exception as exc:  # noqa: BLE001 - 汇总主备数据源错误
        if tushare_error is not None:
            raise RuntimeError(f"Tushare 日线失败: {tushare_error}; AKShare 日线失败: {exc}") from exc
        raise


def get_hs300_daily(
    start_date: str = "20150101",
    end_date: str | None = None,
    force: bool = False,
) -> pd.DataFrame:
    """拉取沪深300指数日线，Tushare 优先，AKShare 备用。"""
    tushare_error: Exception | None = None
    if _prefer_tushare():
        try:
            return tushare_client.get_hs300_daily(start_date=start_date, end_date=end_date, force=force)
        except Exception as exc:  # noqa: BLE001 - 需要回退备用数据源
            tushare_error = exc
    try:
        return akshare_client.get_hs300_daily(start_date=start_date, end_date=end_date, force=force)
    except Exception as exc:  # noqa: BLE001 - 汇总主备数据源错误
        if tushare_error is not None:
            raise RuntimeError(f"Tushare 指数失败: {tushare_error}; AKShare 指数失败: {exc}") from exc
        raise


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
        normalized_code = str(code).zfill(6)
        try:
            data[normalized_code] = get_stock_daily(
                normalized_code,
                start_date=start_date,
                end_date=end_date,
                force=force,
            )
        except Exception as exc:  # noqa: BLE001 - 数据源异常需不中断批任务
            errors.append(FetchError(code=normalized_code, message=str(exc)))
    return data, errors
