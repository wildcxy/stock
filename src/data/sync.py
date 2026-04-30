from __future__ import annotations

from datetime import timedelta

import pandas as pd

from src.data import database, market_data, tushare_client


def _source_name() -> str:
    """记录本次优先使用的数据源名称。"""
    return "tushare" if tushare_client.has_tushare_token() else "akshare"


def _is_range_covered(min_date: pd.Timestamp | None, max_date: pd.Timestamp | None, start_date: str, end_date: str) -> bool:
    """判断数据库已有数据是否覆盖请求区间。"""
    if min_date is None or max_date is None:
        return False
    return min_date <= pd.to_datetime(start_date) and max_date >= pd.to_datetime(end_date)


def sync_universe(force: bool = False) -> pd.DataFrame:
    """同步股票基础信息到数据库，并从数据库返回。"""
    database.init_database()
    if force or database.stock_basic_count() == 0:
        spot = market_data.fetch_spot_universe(force=force)
        database.write_stock_basic(spot)
    return database.read_stock_basic()


def sync_hs300_daily(start_date: str, end_date: str, force: bool = False) -> pd.DataFrame:
    """同步沪深300指数日线到数据库，并从数据库返回。"""
    database.init_database()
    min_date, max_date = database.get_index_daily_range("000300.SH")
    if force or not _is_range_covered(min_date, max_date, start_date, end_date):
        index_df = market_data.get_hs300_daily(start_date=start_date, end_date=end_date, force=force)
        database.upsert_index_daily("000300.SH", index_df, source=_source_name())
    return database.read_index_daily("000300.SH", start_date=start_date, end_date=end_date)


def sync_stock_daily(code: str, start_date: str, end_date: str, force: bool = False) -> pd.DataFrame:
    """同步单只股票日线到数据库，并从数据库返回。"""
    database.init_database()
    min_date, max_date = database.get_stock_daily_range(code)

    if force or not _is_range_covered(min_date, max_date, start_date, end_date):
        # 前复权数据可能因分红送转整体变化，增量时回补最近 300 个自然日，兼顾稳定与速度。
        fetch_start = start_date
        if not force and max_date is not None:
            fetch_start = (max_date - timedelta(days=300)).strftime("%Y%m%d")
        daily = market_data.get_stock_daily(code, start_date=fetch_start, end_date=end_date, force=force)
        database.upsert_stock_daily(code, daily, source=_source_name())

    return database.read_stock_daily(code, start_date=start_date, end_date=end_date)


def sync_many_stock_daily(
    codes: list[str],
    start_date: str,
    end_date: str,
    force: bool = False,
) -> tuple[dict[str, pd.DataFrame], list[dict]]:
    """批量同步股票日线到数据库，失败不中断全局任务。"""
    data: dict[str, pd.DataFrame] = {}
    errors: list[dict] = []
    for code in codes:
        normalized_code = str(code).zfill(6)
        try:
            data[normalized_code] = sync_stock_daily(
                normalized_code,
                start_date=start_date,
                end_date=end_date,
                force=force,
            )
        except Exception as exc:  # noqa: BLE001 - 数据源异常需不中断批任务
            errors.append({"code": normalized_code, "message": str(exc)})
    return data, errors
