
import streamlit as st
import pandas as pd
import plotly.graph_objects as go

from services.data_service import (
    STOCKS,
    get_stock_data,
    get_latest_price,
    get_last_completed_session,
    refresh_data
)

# Màu sắc của 5 mã cổ phiếu
COLORS = {
    "AAPL": "#3B82F6",
    "MSFT": "#8B5CF6",
    "GOOGL": "#EAB308",
    "AMZN": "#F97316",
    "NVDA": "#16A34A"
}


def render_overview():

    # 1. Tiêu đề và nút cập nhật dữ liệu
    col_title, col_refresh = st.columns([5, 1])

    with col_title:
        st.header("Market Overview")
        st.caption("Tổng quan 5 cổ phiếu công nghệ Mỹ")

    with col_refresh:
        if st.button(
            "🔄 Cập nhật",
            key="overview_refresh"
        ):
            refresh_data()
            st.rerun()

    st.caption(
        f"Nguồn: Yahoo Finance | "
        f"Phiên đã kết thúc gần nhất: "
        f"{get_last_completed_session()}"
    )

    # 2. Lưu mã cổ phiếu đang được chọn
    if "selected_stock" not in st.session_state:
        st.session_state.selected_stock = "AAPL"

    # 3. Hiển thị 5 thẻ cổ phiếu
    columns = st.columns(5)

    for col, ticker in zip(columns, STOCKS):

        with col:

            with st.container(border=True):

                try:
                    latest = get_latest_price(ticker)

                    st.metric(
                        label=STOCKS[ticker],
                        value=f"${latest['Price']:,.2f}",
                        delta=(
                            f"{latest['Change (%)']:+.2f}%"
                        )
                    )

                    st.caption(
                        latest["Date"].strftime("%d/%m/%Y")
                    )

                except Exception:
                    st.caption(STOCKS[ticker])
                    st.warning("Chưa có dữ liệu")

                is_selected = (
                    st.session_state.selected_stock == ticker
                )

                if st.button(
                    ticker,
                    key=f"overview_{ticker}",
                    type=(
                        "primary"
                        if is_selected
                        else "secondary"
                    ),
                    use_container_width=True
                ):
                    st.session_state.selected_stock = ticker
                    st.rerun()

    selected = st.session_state.selected_stock

    st.caption(
        f"Mã đang chọn: {selected} — {STOCKS[selected]}"
    )

    st.divider()

    # 4. Thiết lập biểu đồ
    st.subheader("Stock Performance Comparison")

    st.caption(
        "So sánh xu hướng giá đóng cửa điều chỉnh "
        "của các cổ phiếu với mốc đầu kỳ = 100."
    )

    col_period, col_type = st.columns([3, 1])

    with col_period:

        period = st.radio(
            "Khoảng thời gian",
            [
                "1M", "3M", "6M", "1Y",
                "3Y", "5Y", "MAX", "Custom"
            ],
            index=3,
            horizontal=True,
            key="overview_period"
        )

    with col_type:

        chart_type = st.selectbox(
            "Loại biểu đồ",
            ["Line", "Area"],
            key="overview_chart_type"
        )

    start_date = None
    end_date = None

    # 5. Khoảng thời gian tùy chỉnh
    if period == "Custom":

        col_start, col_end = st.columns(2)

        last_session = get_last_completed_session()

        with col_start:
            start_date = st.date_input(
                "Từ ngày",
                value=pd.Timestamp("2021-01-01").date(),
                max_value=last_session,
                key="overview_start"
            )

        with col_end:
            end_date = st.date_input(
                "Đến ngày",
                value=last_session,
                max_value=last_session,
                key="overview_end"
            )

        if start_date > end_date:
            st.error(
                "Ngày bắt đầu không được sau ngày kết thúc."
            )
            return

    # 6. Thu thập dữ liệu của 5 mã
    price_series = []

    with st.spinner("Đang tải dữ liệu cổ phiếu..."):

        for ticker in STOCKS:

            try:

                data = get_stock_data(
                    ticker=ticker,
                    period=period,
                    start_date=start_date,
                    end_date=end_date
                )

                series = (
                    data.set_index("Date")["Adj Close"]
                    .rename(ticker)
                )

                price_series.append(series)

            except Exception as error:

                st.warning(
                    f"Không tải được {ticker}: {error}"
                )

    if not price_series:
        st.error("Không có dữ liệu để vẽ biểu đồ.")
        return

    # 7. Đồng bộ ngày giao dịch giữa các mã
    comparison = pd.concat(
        price_series,
        axis=1,
        join="inner"
    ).dropna().sort_index()

    if len(comparison) < 2:
        st.warning(
            "Không đủ phiên giao dịch chung để so sánh."
        )
        return

    if (comparison.iloc[0] <= 0).any():
        st.error("Giá đầu kỳ không hợp lệ.")
        return

    # Chuẩn hóa tại cùng một ngày bắt đầu
    normalized = (
        comparison / comparison.iloc[0] * 100
    )

    # 8. Vẽ biểu đồ tương tác
    fig = go.Figure()

    for ticker in normalized.columns:

        fig.add_trace(
            go.Scatter(
                x=normalized.index,
                y=normalized[ticker],
                name=ticker,
                mode="lines",
                line=dict(
                    color=COLORS[ticker],
                    width=3 if ticker == selected else 1.5
                ),
                opacity=(
                    1 if ticker == selected else 0.75
                ),
                fill=(
                    "tozeroy"
                    if chart_type == "Area"
                    else None
                ),
                hovertemplate=(
                    "%{x|%d/%m/%Y}<br>"
                    + ticker
                    + ": %{y:.2f}<extra></extra>"
                )
            )
        )

    fig.add_hline(
        y=100,
        line_dash="dot",
        line_color="gray"
    )

    fig.update_layout(
        height=500,
        hovermode="x unified",
        xaxis_title="Trading Date",
        yaxis_title="Normalized Price (Base 100)",
        legend=dict(
            orientation="h",
            y=-0.25
        ),
        margin=dict(l=20, r=20, t=20, b=20),
        template="plotly_white"
    )

    st.plotly_chart(
        fig,
        use_container_width=True,
        config={
            "displaylogo": False,
            "toImageButtonOptions": {
                "format": "png",
                "filename": "stock_comparison",
                "scale": 2
            }
        }
    )

    # 9. Hiển thị khoảng thời gian thực tế
    st.caption(
        f"Khoảng so sánh chung: "
        f"{normalized.index.min():%d/%m/%Y} - "
        f"{normalized.index.max():%d/%m/%Y} | "
        f"{len(normalized)} phiên giao dịch"
    )

    # 10. Tải biểu đồ tương tác
    st.download_button(
        label="⬇ Tải biểu đồ (HTML)",
        data=fig.to_html(
            full_html=True,
            include_plotlyjs=True
        ),
        file_name="stock_comparison.html",
        mime="text/html",
        key="overview_download"
    )

    st.caption(
        "Có thể tải ảnh PNG bằng biểu tượng "
        "máy ảnh trên thanh công cụ biểu đồ."
    )
