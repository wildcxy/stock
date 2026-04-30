from pathlib import Path

import pandas as pd

from src.config import CACHE_DIR, INDEX_CACHE_DIR, META_DIR, RESULT_DIR, STOCK_CACHE_DIR


def ensure_data_dirs() -> None:
    """创建所有本地数据目录。"""
    for path in (CACHE_DIR, STOCK_CACHE_DIR, INDEX_CACHE_DIR, META_DIR, RESULT_DIR):
        path.mkdir(parents=True, exist_ok=True)


def read_parquet_if_exists(path: Path) -> pd.DataFrame | None:
    """如果缓存文件存在则读取，否则返回 None。"""
    if path.exists():
        return pd.read_parquet(path)
    return None


def write_parquet(df: pd.DataFrame, path: Path) -> None:
    """写入 Parquet 缓存，父目录不存在时自动创建。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(path, index=False)

