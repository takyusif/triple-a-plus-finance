
import streamlit as st
import pandas as pd
import plotly.graph_objects as go

from io import BytesIO
from services.data_service import (
    STOCKS,
    get_stock_data,
    get_last_completed_session
)


# Cấu hình tải ảnh biểu đồ
def chart_config(filename):
    return {
        "displaylogo": False,
        "toImageButtonOptions": {
            "format": "png",
            "filename": filename,
            "scale": 2
        }
    }


# Chuyển dữ liệu thành file Excel
def convert_to_excel(data):

    output = BytesIO()

    with pd.ExcelWriter(
        output,
        engine="openpyxl"
    ) as writer:

        data.to_excel(
            writer,
            index=False,
            sheet_name="Historical Data"
        )

    return output.getvalue()


# Giao diện Historical Data
def render_historical_data():

    st.header("Historical Data")

    st.caption(
        "Tra cứu và phân tích dữ liệu "
        "giao dịch lịch sử của từng cổ phiếu."
    )

    # 1. Lựa chọn mã cổ phiếu
    if "historical_stock" not in st.session_state:
        st.session_state.historical_stock = "AAPL"

    columns = st.columns(5)

    for col, ticker in zip(columns, STOCKS):

        with col:

            with st.container(border=True):

                st.caption(STOCKS[ticker])

                selected = (
                    st.session_state.historical_stock
                    == ticker
                )

                if st.button(
                    ticker,
                    key=f"historical_{ticker}",
                    type=(
                        "primary"
                        if selected
                        else "secondary"
                    ),
                    use_container_width=True
                ):

                    st.session_state.historical_stock = ticker
                    st.rerun()

    ticker = st.session_state.historical_stock

    st.subheader(
        f"{ticker} — {STOCKS[ticker]}"
    )

    # 2. Bộ lọc thời gian
    period = st.radio(
        "Khoảng thời gian",
        [
            "1M", "3M", "6M", "1Y",
            "3Y", "5Y", "MAX", "Custom"
        ],
        index=3,
        horizontal=True,
        key="historical_period"
    )

    start_date = None
    end_date = None

    if period == "Custom":

        last_session = get_last_completed_session()

        col_start, col_end = st.columns(2)

        with col_start:

            start_date = st.date_input(
                "Từ ngày",
                value=pd.Timestamp("2021-01-01").date(),
                max_value=last_session,
                key="historical_start"
            )

        with col_end:

            end_date = st.date_input(
                "Đến ngày",
                value=last_session,
                max_value=last_session,
                key="historical_end"
            )

        if start_date > end_date:

            st.error(
                "Ngày bắt đầu không được "
                "sau ngày kết thúc."
            )

            return

    # 3. Lấy dữ liệu
    try:

        with st.spinner("Đang tải dữ liệu..."):

            data = get_stock_data(
                ticker=ticker,
                period=period,
                start_date=start_date,
                end_date=end_date
            )

    except Exception as error:

        st.error(f"Không tải được dữ liệu: {error}")
        return

    st.caption(
        f"Nguồn: Yahoo Finance | "
        f"{data['Date'].min():%d/%m/%Y} - "
        f"{data['Date'].max():%d/%m/%Y} | "
        f"{len(data):,} phiên giao dịch"
    )

    # 4. Chỉ số tổng quan trong kỳ
    latest = data.iloc[-1]

    c1, c2, c3, c4 = st.columns(4)

    with c1:

        st.metric(
            "Latest Close",
            f"${latest['Close']:,.2f}",
            delta=(
                f"{latest['Price Change (%)']:+.2f}%"
                if pd.notna(
                    latest["Price Change (%)"]
                )
                else None
            )
        )

    with c2:

        st.metric(
            "Highest High",
            f"${data['High'].max():,.2f}"
        )

    with c3:

        st.metric(
            "Lowest Low",
            f"${data['Low'].min():,.2f}"
        )

    with c4:

        st.metric(
            "Average Volume",
            f"{data['Volume'].mean():,.0f}"
        )

    st.caption(
        "Các chỉ số được tính trong "
        "khoảng thời gian đang chọn."
    )

    st.divider()

    # 5. Lựa chọn loại biểu đồ
    st.subheader("Historical Price Chart")

    col_type, col_price = st.columns(2)

    with col_type:

        chart_type = st.selectbox(
            "Loại biểu đồ",
            ["Line", "Candlestick", "Area", "Bar"],
            key="historical_chart_type"
        )

    with col_price:

        price_column = st.selectbox(
            "Biến giá",
            ["Adj Close", "Close", "Open", "High", "Low"],
            disabled=(chart_type == "Candlestick"),
            key="historical_price_column"
        )

    # 6. Xây dựng biểu đồ giá
    fig = go.Figure()

    if chart_type == "Candlestick":

        fig.add_trace(
            go.Candlestick(
                x=data["Date"],
                open=data["Open"],
                high=data["High"],
                low=data["Low"],
                close=data["Close"],
                name=ticker,
                increasing_line_color="#16A34A",
                decreasing_line_color="#DC2626"
            )
        )

        st.caption(
            "Biểu đồ nến sử dụng dữ liệu OHLC: "
            "Open, High, Low và Close."
        )

    elif chart_type == "Bar":

        fig.add_trace(
            go.Bar(
                x=data["Date"],
                y=data[price_column],
                name=price_column,
                marker_color="#2563EB"
            )
        )

    else:

        fig.add_trace(
            go.Scatter(
                x=data["Date"],
                y=data[price_column],
                mode="lines",
                name=price_column,
                line=dict(
                    color="#2563EB",
                    width=2
                ),
                fill=(
                    "tozeroy"
                    if chart_type == "Area"
                    else None
                )
            )
        )

    fig.update_layout(
        height=500,
        template="plotly_white",
        xaxis_title="Trading Date",
        yaxis_title="Price (USD)",
        hovermode="x unified",
        xaxis_rangeslider_visible=False,
        margin=dict(l=20, r=20, t=20, b=20)
    )

    st.plotly_chart(
        fig,
        use_container_width=True,
        config=chart_config(
            f"{ticker}_historical_price"
        )
    )

    # 7. Biểu đồ khối lượng giao dịch
    st.subheader("Trading Volume")

    volume_colors = [
        "#16A34A" if close >= open_price
        else "#DC2626"

        for close, open_price in zip(
            data["Close"],
            data["Open"]
        )
    ]

    volume_fig = go.Figure(
        go.Bar(
            x=data["Date"],
            y=data["Volume"],
            marker_color=volume_colors,
            name="Volume"
        )
    )

    volume_fig.update_layout(
        height=280,
        template="plotly_white",
        xaxis_title="Trading Date",
        yaxis_title="Volume (Shares)",
        margin=dict(l=20, r=20, t=20, b=20)
    )

    st.plotly_chart(
        volume_fig,
        use_container_width=True,
        config=chart_config(
            f"{ticker}_trading_volume"
        )
    )

    st.caption(
        "Màu xanh: Close ≥ Open. "
        "Màu đỏ: Close < Open. "
        "Tải ảnh PNG bằng biểu tượng máy ảnh "
        "trên mỗi biểu đồ."
    )

    st.divider()

    # 8. Bảng dữ liệu lịch sử
    st.subheader("Historical Data Table")

    table_data = data[[
        "Date",
        "Open",
        "High",
        "Low",
        "Close",
        "Adj Close",
        "Volume"
    ]].copy()

    col_sort, col_order, col_rows = st.columns(3)

    with col_sort:

        sort_column = st.selectbox(
            "Sắp xếp theo",
            table_data.columns.tolist(),
            key="historical_sort"
        )

    with col_order:

        sort_order = st.selectbox(
            "Thứ tự",
            ["Giảm dần", "Tăng dần"],
            key="historical_order"
        )

    with col_rows:

        rows_per_page = st.selectbox(
            "Số dòng mỗi trang",
            [10, 20, 50, 100],
            index=1,
            key="historical_rows"
        )

    table_data = table_data.sort_values(
        by=sort_column,
        ascending=(sort_order == "Tăng dần")
    ).reset_index(drop=True)

    # 9. Phân trang
    total_rows = len(table_data)

    total_pages = max(
        1,
        (total_rows + rows_per_page - 1)
        // rows_per_page
    )

    page = st.selectbox(
        "Trang",
        options=range(1, total_pages + 1),
        key=(
            f"historical_page_{ticker}_"
            f"{period}_{start_date}_{end_date}_"
            f"{rows_per_page}_{total_pages}"
        )
    )

    start_row = (page - 1) * rows_per_page

    end_row = min(
        start_row + rows_per_page,
        total_rows
    )

    page_data = table_data.iloc[
        start_row:end_row
    ].copy()

    # Định dạng ngày để hiển thị
    page_data["Date"] = (
        page_data["Date"].dt.date
    )

    st.dataframe(
        page_data,
        hide_index=True,
        use_container_width=True,
        column_config={
            "Date": st.column_config.DateColumn(
                "Date",
                format="DD/MM/YYYY"
            ),
            "Open": st.column_config.NumberColumn(
                "Open", format="%.2f"
            ),
            "High": st.column_config.NumberColumn(
                "High", format="%.2f"
            ),
            "Low": st.column_config.NumberColumn(
                "Low", format="%.2f"
            ),
            "Close": st.column_config.NumberColumn(
                "Close", format="%.2f"
            ),
            "Adj Close": st.column_config.NumberColumn(
                "Adj Close", format="%.2f"
            ),
            "Volume": st.column_config.NumberColumn(
                "Volume", format="%d"
            )
        }
    )

    st.caption(
        f"Hiển thị dòng {start_row + 1:,} "
        f"đến {end_row:,} / {total_rows:,} | "
        f"Trang {page}/{total_pages}"
    )

    # 10. Chuẩn bị dữ liệu tải xuống
    export_data = table_data.copy()

    export_data["Date"] = (
        export_data["Date"].dt.date
    )

    export_data.insert(
        1,
        "Ticker",
        ticker
    )

    first_date = data["Date"].min()
    last_date = data["Date"].max()

    filename = (
        f"{ticker}_historical_"
        f"{first_date:%Y%m%d}_"
        f"{last_date:%Y%m%d}"
    )

    col_csv, col_excel = st.columns(2)

    with col_csv:

        st.download_button(
            label="⬇ Tải dữ liệu CSV",
            data=export_data.to_csv(
                index=False
            ).encode("utf-8-sig"),
            file_name=f"{filename}.csv",
            mime="text/csv",
            key="historical_csv",
            use_container_width=True
        )

    with col_excel:

        st.download_button(
            label="⬇ Tải dữ liệu Excel",
            data=convert_to_excel(export_data),
            file_name=f"{filename}.xlsx",
            mime=(
                "application/vnd.openxmlformats-"
                "officedocument.spreadsheetml.sheet"
            ),
            key="historical_excel",
            use_container_width=True
        )

    st.caption(
        "File tải xuống chứa toàn bộ dữ liệu "
        "trong khoảng thời gian đã chọn, "
        "không chỉ các dòng của trang hiện tại."
    )
