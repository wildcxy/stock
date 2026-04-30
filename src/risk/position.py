import math


def suggest_position_size(close: float, defense_price: float, risk_per_trade: float = 500.0) -> int:
    """按单笔最大亏损计算建议买入股数，并向下取整到 100 股。"""
    per_share_risk = max(close - defense_price, 0)
    if per_share_risk <= 0:
        return 0
    raw_shares = math.floor(risk_per_trade / per_share_risk)
    return max((raw_shares // 100) * 100, 0)

