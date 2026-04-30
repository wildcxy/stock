from __future__ import annotations

from datetime import datetime
from pathlib import Path

import pandas as pd

from src.config import DB_PATH, LEGACY_SQLITE_DB_PATH
from src.data.cache import ensure_data_dirs


def _import_duckdb():
    """延迟导入 DuckDB，给出清晰安装提示。"""
    try:
        import duckdb
    except ModuleNotFoundError as exc:
        raise RuntimeError("未安装 duckdb，请先执行: python -m pip install duckdb") from exc
    return duckdb


def get_connection(db_path: Path = DB_PATH):
    """创建 DuckDB 连接。"""
    ensure_data_dirs()
    duckdb = _import_duckdb()
    return duckdb.connect(str(db_path))


def init_database() -> None:
    """初始化本地 DuckDB 数据库表结构。"""
    with get_connection() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS stock_basic (
                code VARCHAR PRIMARY KEY,
                ts_code VARCHAR,
                name VARCHAR NOT NULL,
                market VARCHAR,
                list_date VARCHAR,
                updated_at VARCHAR NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS stock_daily_qfq (
                code VARCHAR NOT NULL,
                trade_date DATE NOT NULL,
                open DOUBLE,
                high DOUBLE,
                low DOUBLE,
                close DOUBLE,
                volume DOUBLE,
                amount DOUBLE,
                source VARCHAR,
                updated_at VARCHAR NOT NULL,
                PRIMARY KEY (code, trade_date)
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS index_daily (
                index_code VARCHAR NOT NULL,
                trade_date DATE NOT NULL,
                open DOUBLE,
                high DOUBLE,
                low DOUBLE,
                close DOUBLE,
                volume DOUBLE,
                amount DOUBLE,
                source VARCHAR,
                updated_at VARCHAR NOT NULL,
                PRIMARY KEY (index_code, trade_date)
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS screen_results (
                run_date DATE NOT NULL,
                rank INTEGER NOT NULL,
                code VARCHAR NOT NULL,
                name VARCHAR,
                close DOUBLE,
                ma20 DOUBLE,
                ma60 DOUBLE,
                atr14 DOUBLE,
                relative_strength_60 DOUBLE,
                score DOUBLE,
                defense_price DOUBLE,
                suggested_shares INTEGER,
                updated_at VARCHAR NOT NULL,
                PRIMARY KEY (run_date, rank, code)
            )
            """
        )
        conn.execute("CREATE INDEX IF NOT EXISTS idx_stock_daily_code_date ON stock_daily_qfq (code, trade_date)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_index_daily_code_date ON index_daily (index_code, trade_date)")
        _migrate_legacy_sqlite_if_needed(conn)


def _now_text() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _date_text(value: str | pd.Timestamp) -> str:
    return pd.to_datetime(value).strftime("%Y-%m-%d")


def _insert_dataframe(conn, table: str, df: pd.DataFrame) -> None:
    """通过临时视图把 DataFrame 写入 DuckDB。"""
    conn.register("_df_to_insert", df)
    try:
        conn.execute(f"INSERT INTO {table} SELECT * FROM _df_to_insert")
    finally:
        conn.unregister("_df_to_insert")


def _table_count(conn, table: str) -> int:
    """读取 DuckDB 表行数。"""
    return int(conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0])


def _migrate_legacy_sqlite_if_needed(conn) -> None:
    """如果存在旧 SQLite 数据库且 DuckDB 为空，则自动迁移。"""
    if not LEGACY_SQLITE_DB_PATH.exists():
        return
    if any(_table_count(conn, table) > 0 for table in ["stock_basic", "stock_daily_qfq", "index_daily", "screen_results"]):
        return

    import sqlite3

    table_columns = {
        "stock_basic": ["code", "ts_code", "name", "market", "list_date", "updated_at"],
        "stock_daily_qfq": [
            "code",
            "trade_date",
            "open",
            "high",
            "low",
            "close",
            "volume",
            "amount",
            "source",
            "updated_at",
        ],
        "index_daily": [
            "index_code",
            "trade_date",
            "open",
            "high",
            "low",
            "close",
            "volume",
            "amount",
            "source",
            "updated_at",
        ],
        "screen_results": [
            "run_date",
            "rank",
            "code",
            "name",
            "close",
            "ma20",
            "ma60",
            "atr14",
            "relative_strength_60",
            "score",
            "defense_price",
            "suggested_shares",
            "updated_at",
        ],
    }

    with sqlite3.connect(LEGACY_SQLITE_DB_PATH) as sqlite_conn:
        for table, columns in table_columns.items():
            try:
                df = pd.read_sql_query(f"SELECT {', '.join(columns)} FROM {table}", sqlite_conn)
            except Exception:
                continue
            if df.empty:
                continue
            if "trade_date" in df.columns:
                df["trade_date"] = pd.to_datetime(df["trade_date"]).dt.date
            if "run_date" in df.columns:
                df["run_date"] = pd.to_datetime(df["run_date"]).dt.date
            _insert_dataframe(conn, table, df)


def write_stock_basic(df: pd.DataFrame) -> None:
    """覆盖写入股票基础信息。"""
    init_database()
    out = df.copy()
    for col in ["ts_code", "market", "list_date"]:
        if col not in out.columns:
            out[col] = None
    out = out[["code", "ts_code", "name", "market", "list_date"]].copy()
    out["code"] = out["code"].astype(str).str.zfill(6)
    out["updated_at"] = _now_text()

    with get_connection() as conn:
        conn.execute("DELETE FROM stock_basic")
        _insert_dataframe(conn, "stock_basic", out)


def read_stock_basic() -> pd.DataFrame:
    """读取股票基础信息。"""
    init_database()
    with get_connection() as conn:
        return conn.execute("SELECT * FROM stock_basic ORDER BY code").fetchdf()


def stock_basic_count() -> int:
    """返回股票基础信息条数。"""
    init_database()
    with get_connection() as conn:
        return int(conn.execute("SELECT COUNT(*) FROM stock_basic").fetchone()[0])


def get_stock_daily_range(code: str) -> tuple[pd.Timestamp | None, pd.Timestamp | None]:
    """查询单只股票已入库日线日期范围。"""
    init_database()
    with get_connection() as conn:
        row = conn.execute(
            "SELECT MIN(trade_date), MAX(trade_date) FROM stock_daily_qfq WHERE code = ?",
            [str(code).zfill(6)],
        ).fetchone()
    if not row or row[0] is None:
        return None, None
    return pd.to_datetime(row[0]), pd.to_datetime(row[1])


def get_index_daily_range(index_code: str = "000300.SH") -> tuple[pd.Timestamp | None, pd.Timestamp | None]:
    """查询指数已入库日线日期范围。"""
    init_database()
    with get_connection() as conn:
        row = conn.execute(
            "SELECT MIN(trade_date), MAX(trade_date) FROM index_daily WHERE index_code = ?",
            [index_code],
        ).fetchone()
    if not row or row[0] is None:
        return None, None
    return pd.to_datetime(row[0]), pd.to_datetime(row[1])


def upsert_stock_daily(code: str, df: pd.DataFrame, source: str) -> None:
    """按 code + trade_date 覆盖写入股票日线前复权数据。"""
    if df.empty:
        return
    init_database()
    out = df.copy()
    out["code"] = str(code).zfill(6)
    out["trade_date"] = pd.to_datetime(out["date"]).dt.date
    out["source"] = source
    out["updated_at"] = _now_text()
    out = out[["code", "trade_date", "open", "high", "low", "close", "volume", "amount", "source", "updated_at"]]

    start = out["trade_date"].min().strftime("%Y-%m-%d")
    end = out["trade_date"].max().strftime("%Y-%m-%d")
    with get_connection() as conn:
        conn.execute(
            "DELETE FROM stock_daily_qfq WHERE code = ? AND trade_date BETWEEN ? AND ?",
            [str(code).zfill(6), start, end],
        )
        _insert_dataframe(conn, "stock_daily_qfq", out)


def read_stock_daily(code: str, start_date: str, end_date: str) -> pd.DataFrame:
    """从数据库读取单只股票日线。"""
    init_database()
    with get_connection() as conn:
        df = conn.execute(
            """
            SELECT code, trade_date AS date, open, high, low, close, volume, amount
            FROM stock_daily_qfq
            WHERE code = ? AND trade_date BETWEEN ? AND ?
            ORDER BY trade_date
            """,
            [str(code).zfill(6), _date_text(start_date), _date_text(end_date)],
        ).fetchdf()
    if not df.empty:
        df["date"] = pd.to_datetime(df["date"])
    return df


def upsert_index_daily(index_code: str, df: pd.DataFrame, source: str) -> None:
    """按 index_code + trade_date 覆盖写入指数日线数据。"""
    if df.empty:
        return
    init_database()
    out = df.copy()
    out["index_code"] = index_code
    out["trade_date"] = pd.to_datetime(out["date"]).dt.date
    out["source"] = source
    out["updated_at"] = _now_text()
    for col in ["volume", "amount"]:
        if col not in out.columns:
            out[col] = None
    out = out[["index_code", "trade_date", "open", "high", "low", "close", "volume", "amount", "source", "updated_at"]]

    start = out["trade_date"].min().strftime("%Y-%m-%d")
    end = out["trade_date"].max().strftime("%Y-%m-%d")
    with get_connection() as conn:
        conn.execute(
            "DELETE FROM index_daily WHERE index_code = ? AND trade_date BETWEEN ? AND ?",
            [index_code, start, end],
        )
        _insert_dataframe(conn, "index_daily", out)


def read_index_daily(index_code: str, start_date: str, end_date: str) -> pd.DataFrame:
    """从数据库读取指数日线。"""
    init_database()
    with get_connection() as conn:
        df = conn.execute(
            """
            SELECT trade_date AS date, open, high, low, close, volume, amount
            FROM index_daily
            WHERE index_code = ? AND trade_date BETWEEN ? AND ?
            ORDER BY trade_date
            """,
            [index_code, _date_text(start_date), _date_text(end_date)],
        ).fetchdf()
    if not df.empty:
        df["date"] = pd.to_datetime(df["date"])
    return df


def write_screen_results(result: pd.DataFrame, run_date: str) -> None:
    """保存每日筛选结果。"""
    if result.empty:
        return
    init_database()
    out = result.copy()
    out["run_date"] = pd.to_datetime(run_date).date()
    out["updated_at"] = _now_text()
    cols = [
        "run_date",
        "rank",
        "code",
        "name",
        "close",
        "ma20",
        "ma60",
        "atr14",
        "relative_strength_60",
        "score",
        "defense_price",
        "suggested_shares",
        "updated_at",
    ]
    out = out[cols]
    with get_connection() as conn:
        conn.execute("DELETE FROM screen_results WHERE run_date = ?", [_date_text(run_date)])
        _insert_dataframe(conn, "screen_results", out)
