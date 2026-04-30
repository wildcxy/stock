# A 股盘后趋势选股 MVP

这是一个只做沪深主板趋势选股的盘后系统 MVP，不接实盘交易、不使用机器学习。

## 功能

- 优先使用 Tushare 拉取 A 股日线前复权数据，失败时回退 AKShare
- 本地 DuckDB 数据库存储股票池、日线、指数和筛选结果
- 保留 Parquet 缓存作为数据源备用缓存，减少重复请求
- 过滤沪深主板、ST、低价、低成交额、历史不足股票
- 计算 MA20、MA60、ATR14、20 日突破、60 日涨幅、相对沪深 300 强度
- 输出每日候选股排名、建议防守位和按单笔最大亏损 500 元计算的建议股数
- Streamlit 页面查看结果和个股趋势图

## 安装

```bash
pip install -r requirements.txt
```

## 配置 Tushare

项目会优先读取环境变量 `TUSHARE_TOKEN`。不要把 Token 写进代码或提交到 Git。

当前 PowerShell 窗口临时生效：

```powershell
$env:TUSHARE_TOKEN="你的TushareToken"
```

长期生效：

```powershell
setx TUSHARE_TOKEN "你的TushareToken"
```

长期生效后需要重新打开终端或重启 Streamlit。

## 命令行运行

```bash
python run_screen.py
```

调试时可限制股票数量：

```bash
python run_screen.py --limit 50
```

## Streamlit 运行

```bash
streamlit run app.py
```

## 目录

- `data/`: 本地数据库、缓存和筛选结果
- `data/stock_screen.duckdb`: 本地 DuckDB 数据库，自动生成，不提交到 Git
- `src/data/`: 拉取、同步和缓存数据
- `src/data/database.py`: 本地数据库读写
- `src/data/sync.py`: 首次入库和后续同步
- `src/indicators/`: 技术指标
- `src/strategy/`: 股票池过滤和评分
- `src/risk/`: 仓位计算
- `app.py`: Streamlit 页面

## 免责声明

本项目仅用于研究和辅助复盘，不构成投资建议，不接入任何实盘交易。
