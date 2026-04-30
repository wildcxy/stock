import argparse

from src.data.pipeline import run_screen


def main() -> None:
    parser = argparse.ArgumentParser(description="运行 A 股盘后趋势选股 MVP")
    parser.add_argument("--start-date", default="20150101", help="开始日期，格式 YYYYMMDD")
    parser.add_argument("--end-date", default=None, help="结束日期，格式 YYYYMMDD，默认今天")
    parser.add_argument("--limit", type=int, default=None, help="调试用：限制处理股票数量")
    parser.add_argument("--force", action="store_true", help="忽略缓存，强制重新拉取")
    args = parser.parse_args()

    try:
        result, errors = run_screen(
            start_date=args.start_date,
            end_date=args.end_date,
            limit=args.limit,
            force=args.force,
        )
    except Exception as exc:  # noqa: BLE001 - 命令行入口需要给出可读错误
        print(f"运行失败: {exc}")
        print("请检查网络、代理、Tushare Token 或 AKShare 数据源是否可用；已存在的本地缓存仍可复用。")
        raise SystemExit(1) from exc

    if result.empty:
        print("没有符合条件的候选股。")
    else:
        print(result.head(20).to_string(index=False))

    if errors:
        print(f"\n拉取失败股票数量: {len(errors)}")
        for item in errors[:10]:
            print(f"- {item['code']}: {item['message']}")


if __name__ == "__main__":
    main()
