import pandas as pd

from src.config import MAIN_BOARD_PREFIXES


def filter_main_board_universe(spot_df: pd.DataFrame) -> pd.DataFrame:
    """过滤沪深主板并排除 ST、*ST。"""
    out = spot_df.copy()
    out["code"] = out["code"].astype(str).str.zfill(6)
    out["name"] = out["name"].astype(str)

    is_main_board = out["code"].str.startswith(MAIN_BOARD_PREFIXES)
    is_st = out["name"].str.upper().str.contains("ST", regex=False)
    return out[is_main_board & ~is_st].reset_index(drop=True)

