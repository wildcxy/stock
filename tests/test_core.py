import unittest

import numpy as np
import pandas as pd

from src.indicators.technical import add_indicators, add_relative_strength
from src.risk.position import suggest_position_size
from src.strategy.scoring import evaluate_stock
from src.strategy.universe import filter_main_board_universe


class CoreLogicTest(unittest.TestCase):
    def test_filter_main_board_universe(self) -> None:
        spot = pd.DataFrame(
            {
                "code": ["600000", "300001", "002001", "688001", "000001", "603000"],
                "name": ["浦发银行", "创业样本", "新和成", "科创样本", "ST样本", "*ST样本"],
            }
        )
        result = filter_main_board_universe(spot)
        self.assertEqual(result["code"].tolist(), ["600000", "002001"])

    def test_evaluate_stock_and_position_size(self) -> None:
        dates = pd.bdate_range("2024-01-01", periods=320)
        close = np.linspace(8, 20, len(dates))
        stock = pd.DataFrame(
            {
                "date": dates,
                "open": close * 0.99,
                "high": close * 1.02,
                "low": close * 0.98,
                "close": close,
                "volume": 100_000_000,
                "amount": 900_000_000,
            }
        )
        index_close = np.linspace(3000, 3300, len(dates))
        index = pd.DataFrame({"date": dates, "close": index_close})

        enriched = add_relative_strength(add_indicators(stock), index)
        row = evaluate_stock("600000", "测试银行", enriched)

        self.assertIsNotNone(row)
        assert row is not None
        self.assertGreater(row["score"], 0)
        self.assertGreater(row["relative_strength_60"], 0)
        self.assertGreaterEqual(row["suggested_shares"] if "suggested_shares" in row else 0, 0)

        shares = suggest_position_size(close=row["close"], defense_price=row["defense_price"], risk_per_trade=500)
        self.assertEqual(shares % 100, 0)


if __name__ == "__main__":
    unittest.main()
