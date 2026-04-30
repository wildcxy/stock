import numpy as np
import pandas as pd


def add_indicators(df: pd.DataFrame) -> pd.DataFrame:
    """计算 MVP 所需的全部技术指标。"""
    out = df.sort_values("date").copy()

    # 均线：趋势结构的核心指标。
    out["ma20"] = out["close"].rolling(20).mean()
    out["ma60"] = out["close"].rolling(60).mean()

    # ATR14：使用真实波幅的 14 日简单均值。
    prev_close = out["close"].shift(1)
    tr_components = pd.concat(
        [
            out["high"] - out["low"],
            (out["high"] - prev_close).abs(),
            (out["low"] - prev_close).abs(),
        ],
        axis=1,
    )
    out["tr"] = tr_components.max(axis=1)
    out["atr14"] = out["tr"].rolling(14).mean()
    out["atr_ratio"] = out["atr14"] / out["close"]

    # 20 日突破使用“上一交易日前的 20 日最高价”，避免把当天最高价算进突破门槛。
    out["high_20_prev"] = out["high"].shift(1).rolling(20).max()
    out["is_20d_breakout"] = out["close"] > out["high_20_prev"]

    out["return_60"] = out["close"] / out["close"].shift(60) - 1
    out["ma20_slope_5"] = out["ma20"] - out["ma20"].shift(5)
    out["distance_to_ma20"] = out["close"] / out["ma20"] - 1

    # 清理极端无效值，避免页面展示 inf。
    return out.replace([np.inf, -np.inf], np.nan)


def add_relative_strength(stock_df: pd.DataFrame, index_df: pd.DataFrame) -> pd.DataFrame:
    """把沪深 300 的 60 日收益对齐到个股日期，并计算相对强度。"""
    out = stock_df.copy()
    index = index_df[["date", "close"]].sort_values("date").copy()
    index["index_return_60"] = index["close"] / index["close"].shift(60) - 1
    out = out.merge(index[["date", "index_return_60"]], on="date", how="left")
    out["relative_strength_60"] = out["return_60"] - out["index_return_60"]
    return out

