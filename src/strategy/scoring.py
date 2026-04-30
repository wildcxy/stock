from __future__ import annotations

import numpy as np
import pandas as pd

from src.config import (
    MAX_ATR_RATIO,
    MAX_DISTANCE_TO_MA20,
    MIN_AMOUNT_MA60,
    MIN_HISTORY_DAYS,
    MIN_PRICE,
)


def _clip_score(value: float, low: float = 0.0, high: float = 1.0) -> float:
    """把连续分值限制在 0-1 区间。"""
    if pd.isna(value):
        return 0.0
    return float(np.clip(value, low, high))


def _score_latest(row: pd.Series) -> dict[str, float]:
    """按用户指定的 6 个维度打分，总分 100。"""
    trend_score = 0.0
    trend_score += 10.0 if row["close"] > row["ma60"] else 0.0
    trend_score += 10.0 if row["ma20"] > row["ma60"] else 0.0
    trend_score += 7.5 if row["ma20_slope_5"] > 0 else 0.0
    trend_score += 7.5 if row["close"] > row["ma20"] else 0.0

    # 相对强度越高分越高，20 个百分点及以上给满分。
    relative_strength_score = 20.0 * _clip_score(row["relative_strength_60"] / 0.20)

    breakout_score = 15.0 if bool(row["is_20d_breakout"]) else 0.0

    # 60 日均成交额达到 5 亿是入选门槛，15 亿及以上给满分。
    amount_score = 10.0 * _clip_score((row["amount_ma60"] - MIN_AMOUNT_MA60) / 1_000_000_000.0)

    # ATR 风险越低越好，达到 8% 为 0 分，接近 0 为满分。
    atr_score = 10.0 * _clip_score((MAX_ATR_RATIO - row["atr_ratio"]) / MAX_ATR_RATIO)

    # 距离 MA20 越贴近越好；超过 12% 已被过滤。
    distance_score = 10.0 * _clip_score((MAX_DISTANCE_TO_MA20 - row["distance_to_ma20"]) / MAX_DISTANCE_TO_MA20)

    total = trend_score + relative_strength_score + breakout_score + amount_score + atr_score + distance_score
    return {
        "trend_score": round(trend_score, 2),
        "relative_strength_score": round(relative_strength_score, 2),
        "breakout_score": round(breakout_score, 2),
        "amount_score": round(amount_score, 2),
        "atr_score": round(atr_score, 2),
        "distance_score": round(distance_score, 2),
        "score": round(total, 2),
    }


def evaluate_stock(code: str, name: str, df: pd.DataFrame) -> dict | None:
    """评估单只股票，符合入选条件则返回排名字段，否则返回 None。"""
    if len(df) < MIN_HISTORY_DAYS:
        return None

    work = df.sort_values("date").copy()
    work["amount_ma60"] = work["amount"].rolling(60).mean()
    latest = work.iloc[-1]

    required_cols = [
        "close",
        "ma20",
        "ma60",
        "atr14",
        "atr_ratio",
        "return_60",
        "index_return_60",
        "relative_strength_60",
        "amount_ma60",
        "distance_to_ma20",
        "ma20_slope_5",
    ]
    if latest[required_cols].isna().any():
        return None

    conditions = [
        latest["close"] >= MIN_PRICE,
        latest["amount_ma60"] >= MIN_AMOUNT_MA60,
        latest["close"] > latest["ma60"],
        latest["ma20"] > latest["ma60"],
        latest["ma20_slope_5"] > 0,
        latest["close"] > latest["ma20"],
        latest["return_60"] > latest["index_return_60"],
        latest["distance_to_ma20"] <= MAX_DISTANCE_TO_MA20,
        latest["atr_ratio"] < MAX_ATR_RATIO,
    ]
    if not all(conditions):
        return None

    scores = _score_latest(latest)
    defense_price = latest["close"] - 2 * latest["atr14"]

    return {
        "date": latest["date"],
        "code": code,
        "name": name,
        "close": round(float(latest["close"]), 2),
        "ma20": round(float(latest["ma20"]), 2),
        "ma60": round(float(latest["ma60"]), 2),
        "atr14": round(float(latest["atr14"]), 2),
        "atr_ratio": round(float(latest["atr_ratio"]), 4),
        "return_60": round(float(latest["return_60"]), 4),
        "index_return_60": round(float(latest["index_return_60"]), 4),
        "relative_strength_60": round(float(latest["relative_strength_60"]), 4),
        "is_20d_breakout": bool(latest["is_20d_breakout"]),
        "amount_ma60": round(float(latest["amount_ma60"]), 2),
        "distance_to_ma20": round(float(latest["distance_to_ma20"]), 4),
        "defense_price": round(float(defense_price), 2),
        **scores,
    }

