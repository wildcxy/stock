from pathlib import Path


# 项目根目录：src/config.py 的上一级的上一级
PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "data"
CACHE_DIR = DATA_DIR / "cache"
STOCK_CACHE_DIR = CACHE_DIR / "stocks"
INDEX_CACHE_DIR = CACHE_DIR / "index"
META_DIR = DATA_DIR / "meta"
RESULT_DIR = DATA_DIR / "results"
DB_PATH = DATA_DIR / "stock_screen.duckdb"
LEGACY_SQLITE_DB_PATH = DATA_DIR / "stock_screen.sqlite"

# 沪深主板代码前缀。第一版明确排除创业板、科创板、北交所等。
MAIN_BOARD_PREFIXES = ("600", "601", "603", "605", "000", "001", "002", "003")

# 第一版策略参数集中管理，方便后续在页面或配置文件中调参。
MIN_PRICE = 5.0
MIN_AMOUNT_MA60 = 500_000_000.0
MIN_HISTORY_DAYS = 250
MAX_DISTANCE_TO_MA20 = 0.12
MAX_ATR_RATIO = 0.08
RISK_PER_TRADE = 500.0
