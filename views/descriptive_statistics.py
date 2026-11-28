
import streamlit as st
import pandas as pd
import numpy as np
import plotly.graph_objects as go

from io import BytesIO

from services.data_service import (
    STOCKS,
    get_stock_data,
    get_last_completed_session
)

from services.statistics_service import (
    calculate_statistics,
    create_statistics_table,
    compare_statistics,
    calculate_correlation
)


COLORS = {
    "AAPL": "#3B82F6",
    "MSFT": "#8B5CF6",
    "GOOGL": "#EAB308",
    "AMZN": "#F97316",
    "NVDA": "#16A34A"
}


# Cấu hình và hiển thị biểu đồ
def show_chart(fig, filename):

    fig.update_layout(
        template="plotly_white",
        margin=dict(l=20, r=20, t=30, b=20)
    )

    st.plotly_chart(
        fig,
        use_container_width=True,
        key=f"stats_chart_{filename}",
        config={
            "displaylogo": False,
            "toImageButtonOptions": {
                "format": "png",
                "filename": filename,
                "scale": 2
            }
        }
    )


# Định dạng các chỉ số
def format_value(value, unit=""):

    if pd.isna(value):
        return "N/A"

    if unit == "Shares":
        return f"{value:,.0f}"

    if unit == "USD":
        return f"${value:,.2f}"

    if unit == "%":
        return f"{value:,.2f}%"

    return f"{value:,.4f}"


# Xuất kết quả thống kê thành Excel
def export_statistics(
    detailed,
    comparison,
    correlation,
    metadata
):

    output = BytesIO()

    with pd.ExcelWriter(
        output,
        engine="openpyxl"
    ) as writer:

        metadata.to_excel(
            writer,
            sheet_name="Settings",
            index=False
        )

        detailed.to_excel(
            writer,
            sheet_name="Statistics",
            index=False
        )

        if comparison is not None:

            comparison.to_excel(
                writer,
                sheet_name="Comparison",
                index=False
            )

        if correlation is not None:

            correlation.to_excel(
                writer,
                sheet_name="Correlation"
            )

    return output.getvalue()


def render_descriptive_statistics():

    st.header("Descriptive Statistics")

    st.caption(
        "Phân tích đặc điểm phân phối, "
        "xu hướng và mức độ biến động của dữ liệu."
    )

    # 1. Lựa chọn mã cổ phiếu
    if "statistics_stock" not in st.session_state:

        st.session_state.statistics_stock = "AAPL"

    columns = st.columns(5)

    for col, ticker in zip(columns, STOCKS):

        with col:

            with st.container(border=True):

                st.caption(STOCKS[ticker])

                selected = (
                    st.session_state.statistics_stock
                    == ticker
                )

                if st.button(
                    ticker,
                    key=f"statistics_{ticker}",
                    type=(
                        "primary"
                        if selected
                        else "secondary"
                    ),
                    use_container_width=True
                ):

                    st.session_state.statistics_stock = ticker
                    st.rerun()

    ticker = st.session_state.statistics_stock

    st.subheader(
        f"{ticker} — {STOCKS[ticker]}"
    )

    # 2. Thiết lập khoảng thời gian và biến
    col_period, col_variable = st.columns([3, 1])

    with col_period:

        period = st.radio(
            "Khoảng thời gian",
            [
                "1M", "3M", "6M", "1Y",
                "3Y", "5Y", "MAX", "Custom"
            ],
            index=3,
            horizontal=True,
            key="statistics_period"
        )

    with col_variable:

        variable = st.selectbox(
            "Biến phân tích",
            [
                "Adj Close",
                "Close",
                "Open",
                "High",
                "Low",
                "Volume",
                "Daily Return (%)"
            ],
            key="statistics_variable"
        )

    start_date = None
    end_date = None

    if period == "Custom":

        last_session = get_last_completed_session()

        c1, c2 = st.columns(2)

        with c1:

            start_date = st.date_input(
                "Từ ngày",
                value=pd.Timestamp("2021-01-01").date(),
                max_value=last_session,
                key="statistics_start"
            )

        with c2:

            end_date = st.date_input(
                "Đến ngày",
                value=last_session,
                max_value=last_session,
                key="statistics_end"
            )

        if start_date > end_date:

            st.error(
                "Ngày bắt đầu phải trước "
                "hoặc bằng ngày kết thúc."
            )

            return

    # 3. Truy xuất dữ liệu
    try:

        with st.spinner("Đang tải dữ liệu..."):

            data = get_stock_data(
                ticker=ticker,
                period=period,
                start_date=start_date,
                end_date=end_date
            )

            values = data[variable].dropna()

            stats = calculate_statistics(values)

            if variable == "Daily Return (%)":

                stats[
                    "Coefficient of Variation (%)"
                ] = np.nan

    except Exception as error:

        st.error(f"Không thể phân tích: {error}")
        return

    # Xác định đơn vị
    if variable == "Volume":

        unit = "Shares"

    elif variable == "Daily Return (%)":

        unit = "%"

    else:

        unit = "USD"

    st.caption(
        f"Nguồn: Yahoo Finance | "
        f"{data['Date'].min():%d/%m/%Y} - "
        f"{data['Date'].max():%d/%m/%Y} | "
        f"Biến: {variable} | "
        f"{len(values):,} quan sát hợp lệ"
    )

    # 4. Các chỉ số thống kê chính
    main_metrics = [
        "Mean",
        "Median",
        "Minimum",
        "Maximum",
        "Standard Deviation",
        "Range"
    ]

    metric_columns = st.columns(3)

    for i, metric in enumerate(main_metrics):

        with metric_columns[i % 3]:

            with st.container(border=True):

                st.metric(
                    metric,
                    format_value(
                        stats[metric],
                        unit
                    )
                )

    st.divider()

    # 5. Bảng thống kê chi tiết
    st.subheader("Detailed Statistics")

    detailed = create_statistics_table(stats)

    st.dataframe(
        detailed,
        hide_index=True,
        use_container_width=True,
        column_config={
            "Value": st.column_config.NumberColumn(
                "Value",
                format="%.4f"
            )
        }
    )

    st.caption(
        f"Đơn vị của biến: {unit}. "
        "Variance có đơn vị bình phương. "
        "CV có đơn vị %. "
        "Skewness và Kurtosis không có đơn vị."
    )

    st.caption(
        "Sử dụng phương sai và độ lệch chuẩn mẫu. "
        "Kurtosis là độ nhọn dư. "
        "N/A nghĩa là chỉ số không xác định "
        "hoặc không phù hợp với dữ liệu."
    )

    # 6. Phân tích phân phối
    st.subheader("Data Distribution")

    col_hist, col_box = st.columns(2)

    with col_hist:

        bins = st.slider(
            "Số khoảng Histogram",
            min_value=10,
            max_value=100,
            value=30,
            step=5,
            key="statistics_bins"
        )

        hist_fig = go.Figure(
            go.Histogram(
                x=values,
                nbinsx=bins,
                marker_color="#3B82F6",
                name=variable
            )
        )

        hist_fig.update_layout(
            title="Histogram",
            xaxis_title=f"{variable} ({unit})",
            yaxis_title="Frequency",
            height=350,
            bargap=0.05
        )

        show_chart(
            hist_fig,
            f"{ticker}_histogram"
        )

    with col_box:

        box_fig = go.Figure(
            go.Box(
                y=values,
                name=variable,
                marker_color="#8B5CF6",
                boxmean=True,
                boxpoints="outliers"
            )
        )

        box_fig.update_layout(
            title="Boxplot",
            yaxis_title=f"{variable} ({unit})",
            height=410
        )

        show_chart(
            box_fig,
            f"{ticker}_boxplot"
        )

    st.caption(
        "Histogram thể hiện phân bố tần số. "
        "Boxplot thể hiện trung vị, tứ phân vị "
        "và các điểm ngoại lệ tiềm năng."
    )

    st.divider()

    # 7. Phân tích giá trị và đường trung bình
    st.subheader("Value & Mean Analysis")

    mean_chart_type = st.radio(
        "Loại biểu đồ",
        ["Line", "Bar"],
        horizontal=True,
        key="statistics_mean_chart"
    )

    mean_fig = go.Figure()

    if mean_chart_type == "Line":

        mean_fig.add_trace(
            go.Scatter(
                x=data["Date"],
                y=data[variable],
                mode="lines",
                name=variable,
                line=dict(
                    color="#2563EB",
                    width=2
                )
            )
        )

    else:

        mean_fig.add_trace(
            go.Bar(
                x=data["Date"],
                y=data[variable],
                name=variable,
                marker_color="#2563EB"
            )
        )

    mean_fig.add_hline(
        y=stats["Mean"],
        line_dash="dash",
        line_color="#EA580C",
        annotation_text=(
            f"Mean: {stats['Mean']:,.2f}"
        )
    )

    mean_fig.update_layout(
        height=430,
        xaxis_title="Trading Date",
        yaxis_title=f"{variable} ({unit})"
    )

    show_chart(
        mean_fig,
        f"{ticker}_mean_analysis"
    )

    # 8. Phân tích khối lượng giao dịch
    st.subheader("Volume Analysis")

    average_volume = data["Volume"].mean()

    c1, c2, c3 = st.columns(3)

    c1.metric(
        "Average Volume",
        f"{average_volume:,.0f}"
    )

    c2.metric(
        "Maximum Volume",
        f"{data['Volume'].max():,.0f}"
    )

    c3.metric(
        "Minimum Volume",
        f"{data['Volume'].min():,.0f}"
    )

    volume_fig = go.Figure(
        go.Bar(
            x=data["Date"],
            y=data["Volume"],
            marker_color="#64748B",
            name="Volume"
        )
    )

    volume_fig.add_hline(
        y=average_volume,
        line_dash="dash",
        line_color="#EA580C",
        annotation_text="Average Volume"
    )

    volume_fig.update_layout(
        height=300,
        xaxis_title="Trading Date",
        yaxis_title="Volume (Shares)"
    )

    show_chart(
        volume_fig,
        f"{ticker}_volume_statistics"
    )

    st.divider()

    # 9. So sánh thống kê giữa 5 mã cổ phiếu
    st.subheader("Stock Statistics Comparison")

    stock_data = {
        ticker: data
    }

    comparison = None
    correlation = None
    common_returns = None

    with st.spinner(
        "Đang chuẩn bị dữ liệu so sánh..."
    ):

        for stock in STOCKS:

            if stock == ticker:
                continue

            try:

                stock_data[stock] = get_stock_data(
                    ticker=stock,
                    period=period,
                    start_date=start_date,
                    end_date=end_date
                )

            except Exception as error:

                st.warning(
                    f"Không tải được {stock}: {error}"
                )

    # Đồng bộ các ngày giao dịch
    common_dates = None

    for stock, stock_frame in stock_data.items():

        dates = pd.Index(
            stock_frame.loc[
                stock_frame[variable].notna(),
                "Date"
            ]
        )

        if common_dates is None:

            common_dates = dates

        else:

            common_dates = (
                common_dates.intersection(dates)
            )

    if len(common_dates) >= 2:

        aligned_data = {}

        for stock, stock_frame in stock_data.items():

            aligned_data[stock] = stock_frame[
                stock_frame["Date"].isin(common_dates)
            ].copy()

        comparison = compare_statistics(
            aligned_data,
            variable
        )

        # Sắp xếp đúng thứ tự 5 mã
        comparison = (
            comparison
            .set_index("Ticker")
            .reindex([
                stock for stock in STOCKS
                if stock in aligned_data
            ])
            .reset_index()
        )

        st.caption(
            f"So sánh {len(aligned_data)} mã "
            f"trên {len(common_dates):,} "
            f"ngày giao dịch chung: "
            f"{common_dates.min():%d/%m/%Y} - "
            f"{common_dates.max():%d/%m/%Y}."
        )

        available_metrics = [
            "Mean",
            "Median",
            "Minimum",
            "Maximum",
            "Range",
            "Standard Deviation",
            "Variance"
        ]

        if variable != "Daily Return (%)":

            available_metrics.append(
                "Coefficient of Variation (%)"
            )

        comparison_metric = st.selectbox(
            "Chỉ số so sánh",
            available_metrics,
            key="statistics_comparison_metric"
        )

        comparison_fig = go.Figure(
            go.Bar(
                x=comparison["Ticker"],
                y=comparison[comparison_metric],
                marker_color=[
                    COLORS[s]
                    for s in comparison["Ticker"]
                ]
            )
        )

        if comparison_metric == (
            "Coefficient of Variation (%)"
        ):

            comparison_unit = "%"

        elif comparison_metric == "Variance":

            comparison_unit = f"{unit}²"

        else:

            comparison_unit = unit

        comparison_fig.update_layout(
            height=400,
            xaxis_title="Stock",
            yaxis_title=(
                f"{comparison_metric} "
                f"({comparison_unit})"
            )
        )

        show_chart(
            comparison_fig,
            "stock_statistics_comparison"
        )

        st.dataframe(
            comparison,
            hide_index=True,
            use_container_width=True
        )

    else:

        st.warning(
            "Không đủ ngày giao dịch chung "
            "để so sánh các cổ phiếu."
        )

    st.divider()

    # 10. Ma trận tương quan lợi suất
    st.subheader("Correlation Matrix")

    st.caption(
        "Hệ số tương quan Pearson giữa "
        "lợi suất ngày tính từ Adj Close."
    )

    try:

        correlation, common_returns = (
            calculate_correlation(stock_data)
        )

        ordered_stocks = [
            stock for stock in STOCKS
            if stock in correlation.columns
        ]

        correlation = correlation.loc[
            ordered_stocks,
            ordered_stocks
        ]

        correlation_fig = go.Figure(
            go.Heatmap(
                z=correlation.values,
                x=correlation.columns,
                y=correlation.index,
                colorscale="RdBu",
                zmin=-1,
                zmax=1,
                zmid=0,
                text=correlation.round(3).values,
                texttemplate="%{text}",
                colorbar=dict(
                    title="Pearson r"
                )
            )
        )

        correlation_fig.update_layout(
            height=420,
            yaxis_autorange="reversed"
        )

        show_chart(
            correlation_fig,
            "stock_correlation_matrix"
        )

        st.caption(
            f"Số quan sát lợi suất chung: "
            f"{len(common_returns):,} | "
            f"{common_returns.index.min():%d/%m/%Y} - "
            f"{common_returns.index.max():%d/%m/%Y}"
        )

    except Exception as error:

        st.warning(
            f"Không tính được tương quan: {error}"
        )

    # 11. Xuất kết quả phân tích
    st.divider()

    st.subheader("Export Statistics")

    metadata = pd.DataFrame({
        "Setting": [
            "Ticker",
            "Variable",
            "Unit",
            "Start Date",
            "End Date",
            "Observations",
            "Source",
            "Variance Convention"
        ],
        "Value": [
            ticker,
            variable,
            unit,
            str(data["Date"].min().date()),
            str(data["Date"].max().date()),
            str(len(values)),
            "Yahoo Finance",
            "Sample (n-1)"
        ]
    })

    csv_data = detailed.copy()

    csv_data.insert(0, "Ticker", ticker)
    csv_data.insert(1, "Variable", variable)

    csv_data["Start Date"] = (
        data["Date"].min().date()
    )

    csv_data["End Date"] = (
        data["Date"].max().date()
    )

    col_csv, col_excel = st.columns(2)

    with col_csv:

        st.download_button(
            "⬇ Tải thống kê CSV",
            data=csv_data.to_csv(
                index=False
            ).encode("utf-8-sig"),
            file_name=f"{ticker}_statistics.csv",
            mime="text/csv",
            use_container_width=True,
            key="statistics_csv"
        )

    with col_excel:

        st.download_button(
            "⬇ Tải báo cáo Excel",
            data=export_statistics(
                detailed,
                comparison,
                correlation,
                metadata
            ),
            file_name=f"{ticker}_statistics.xlsx",
            mime=(
                "application/vnd.openxmlformats-"
                "officedocument.spreadsheetml.sheet"
            ),
            use_container_width=True,
            key="statistics_excel"
        )

    st.caption(
        "File Excel gồm thông số phân tích, "
        "thống kê chi tiết, bảng so sánh "
        "và ma trận tương quan nếu có dữ liệu. "
        "Tải ảnh PNG bằng biểu tượng máy ảnh "
        "trên từng biểu đồ."
    )
