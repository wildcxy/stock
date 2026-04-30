from datetime import date

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src.data.sync import sync_stock_daily
from src.data.pipeline import run_screen
from src.indicators.technical import add_indicators


st.set_page_config(page_title="A 股盘后趋势选股", layout="wide")

st.title("A 股盘后趋势选股 MVP")
st.caption("仅用于盘后研究和人工复盘，不接实盘交易，不构成投资建议。")

with st.sidebar:
    st.header("运行参数")
    start_date = st.text_input("历史开始日期", value="20150101")
    end_date = st.text_input("结束日期", value=date.today().strftime("%Y%m%d"))
    limit = st.number_input("调试限制股票数（0 表示全量）", min_value=0, value=50, step=10)
    force = st.checkbox("强制重新拉取数据", value=False)
    run_button = st.button("运行盘后筛选", type="primary")

if run_button:
    with st.spinner("正在拉取数据、计算指标和生成排名..."):
        try:
            result, errors = run_screen(
                start_date=start_date,
                end_date=end_date,
                limit=None if limit == 0 else int(limit),
                force=force,
            )
        except Exception as exc:  # noqa: BLE001 - 页面层展示友好错误
            st.error(f"运行失败：{exc}")
            st.info("请检查网络、代理、Tushare Token 或 AKShare 数据源是否可用；首次运行必须能访问数据源。")
        else:
            st.session_state["result"] = result
            st.session_state["errors"] = errors

result_df: pd.DataFrame | None = st.session_state.get("result")
errors = st.session_state.get("errors", [])

if result_df is None:
    st.info("点击左侧按钮运行筛选。首次全量拉取会比较慢，建议先用调试限制股票数跑通。")
else:
    if result_df.empty:
        st.warning("本次没有符合条件的候选股。")
    else:
        top20 = result_df.head(20)
        st.subheader("每日排名 Top 20")
        display_cols = [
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
        ]
        st.dataframe(top20[display_cols], use_container_width=True, hide_index=True)

        selected_code = st.selectbox(
            "查看趋势图",
            top20["code"].tolist(),
            format_func=lambda code: f"{code} {top20.loc[top20['code'] == code, 'name'].iloc[0]}",
        )
        daily = add_indicators(sync_stock_daily(selected_code, start_date=start_date, end_date=end_date))
        chart_df = daily.tail(180)

        fig = go.Figure()
        fig.add_trace(
            go.Candlestick(
                x=chart_df["date"],
                open=chart_df["open"],
                high=chart_df["high"],
                low=chart_df["low"],
                close=chart_df["close"],
                name="K线",
            )
        )
        fig.add_trace(go.Scatter(x=chart_df["date"], y=chart_df["ma20"], name="MA20", line=dict(width=1.5)))
        fig.add_trace(go.Scatter(x=chart_df["date"], y=chart_df["ma60"], name="MA60", line=dict(width=1.5)))
        fig.update_layout(height=560, xaxis_rangeslider_visible=False, margin=dict(l=20, r=20, t=40, b=20))
        st.plotly_chart(fig, use_container_width=True)

    if errors:
        with st.expander(f"数据拉取失败 {len(errors)} 只"):
            st.dataframe(pd.DataFrame(errors), use_container_width=True, hide_index=True)
