from __future__ import annotations

from datetime import date

import pandas as pd

from src.config import RESULT_DIR, RISK_PER_TRADE
from src.data.cache import ensure_data_dirs, write_parquet
from src.data.database import write_screen_results
from src.data.sync import sync_hs300_daily, sync_many_stock_daily, sync_universe
from src.indicators.technical import add_indicators, add_relative_strength
from src.risk.position import suggest_position_size
from src.strategy.scoring import evaluate_stock
from src.strategy.universe import filter_main_board_universe


def run_screen(
    start_date: str = "20150101",
    end_date: str | None = None,
    limit: int | None = None,
    force: bool = False,
) -> tuple[pd.DataFrame, list[dict]]:
    """运行完整盘后选股流程，返回候选结果和错误列表。"""
    ensure_data_dirs()
    end_date = end_date or date.today().strftime("%Y%m%d")

    spot = sync_universe(force=force)
    universe = filter_main_board_universe(spot)
    if limit:
        universe = universe.head(limit)

    index_df = add_indicators(sync_hs300_daily(start_date=start_date, end_date=end_date, force=force))
    stock_data, errors = sync_many_stock_daily(
        universe["code"].tolist(),
        start_date=start_date,
        end_date=end_date,
        force=force,
    )

    name_map = dict(zip(universe["code"], universe["name"], strict=False))
    rows: list[dict] = []
    for code, daily in stock_data.items():
        if daily.empty:
            continue
        enriched = add_relative_strength(add_indicators(daily), index_df)
        row = evaluate_stock(code=code, name=name_map.get(code, ""), df=enriched)
        if row is None:
            continue
        row["suggested_shares"] = suggest_position_size(
            close=row["close"],
            defense_price=row["defense_price"],
            risk_per_trade=RISK_PER_TRADE,
        )
        rows.append(row)

    result = pd.DataFrame(rows)
    if not result.empty:
        result = result.sort_values(["score", "relative_strength_60"], ascending=False).reset_index(drop=True)
        result.insert(0, "rank", result.index + 1)

    result_path = RESULT_DIR / f"candidates_{end_date}.parquet"
    write_parquet(result, result_path)
    write_screen_results(result, run_date=end_date)
    return result, errors
