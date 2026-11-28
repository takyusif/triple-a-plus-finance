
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

from services.forecast_service import (
    MODELS,
    SMOOTHING_MODELS,
    forecast_series
)

from services.trading_calendar import (
    FORECAST_UNITS,
    HORIZON_LIMITS,
    build_forecast_calendar
)

from services.evaluation import (
    validate_history,
    build_evaluation_plan,
    evaluate_model
)


# 1. Cau hinh giao dien
MODEL_COLORS = [
    "#2563EB",
    "#EA580C"
]

UNIT_LABELS = {
    "Day": "Ngày (phiên giao dịch)",
    "Week": "Tuần",
    "Month": "Tháng"
}


# 2. Tao ten cau hinh mo hinh
def model_label(model, optimized):

    if model not in SMOOTHING_MODELS:
        return model

    mode = (
        "Optimized"
        if optimized
        else "Fixed 0.1"
    )

    return f"{model} ({mode})"


# 3. Lua chon he so san bang
def select_smoothing(model, key):

    if model not in SMOOTHING_MODELS:

        st.caption(
            "Mô hình không sử dụng "
            "hệ số san bằng."
        )

        return True

    mode = st.selectbox(
        "Hệ số san bằng",
        ["Tối ưu", "Cố định 0.1"],
        key=key
    )

    return mode == "Tối ưu"


# 4. Xu ly toan bo quy trinh du bao
def run_forecasting(
    ticker,
    start_date,
    end_date,
    unit,
    periods,
    configurations
):

    data = get_stock_data(
        ticker=ticker,
        period="Custom",
        start_date=start_date,
        end_date=end_date
    )

    history = validate_history(data)

    if len(history) < 30:

        raise ValueError(
            "Cần ít nhất 30 phiên giao dịch "
            "để thực hiện dự báo."
        )

    last_date = history["Date"].iloc[-1]

    last_price = float(
        history["Adj Close"].iloc[-1]
    )

    calendar = build_forecast_calendar(
        last_date=last_date,
        unit=unit,
        periods=periods
    )

    targets = calendar[
        "Target Dates"
    ].copy()

    # Tao bang du bao theo ngay
    daily = pd.DataFrame({
        "Date": calendar["Daily Dates"],
        "Step": range(
            1,
            calendar["Total Steps"] + 1
        )
    })

    results = {}

    # Tao ke hoach danh gia chung
    evaluation_plan = None
    evaluation_error = None

    try:

        evaluation_plan = build_evaluation_plan(
            data=history,
            unit=unit,
            periods=periods,
            train_ratio=0.8,
            max_origins=20
        )

    except Exception as error:

        evaluation_error = str(error)

    # Chay tung cau hinh mo hinh
    for model, optimized in configurations:

        label = model_label(
            model,
            optimized
        )

        # Du bao tu toan bo du lieu da chon
        forecast = forecast_series(
            series=history["Adj Close"],
            model_name=model,
            steps=calendar["Total Steps"],
            optimized=optimized,
            seasonal_period=5
        )

        predictions = forecast["Forecast"]

        daily[label] = predictions

        target_predictions = predictions[
            targets["Step"].to_numpy(dtype=int) - 1
        ]

        targets[label] = target_predictions

        targets[f"{label} Change (%)"] = (
            (target_predictions / last_price - 1)
            * 100
        )

        evaluation = None
        model_error = None

        # Danh gia tren du lieu lich su
        if evaluation_plan is not None:

            try:

                evaluation = evaluate_model(
                    data=history,
                    model_name=model,
                    optimized=optimized,
                    unit=unit,
                    periods=periods,
                    seasonal_period=5,
                    evaluation_plan=evaluation_plan
                )

            except Exception as error:

                model_error = str(error)

        results[label] = {
            "Forecast": forecast,
            "Evaluation": evaluation,
            "Evaluation Error": model_error
        }

    return {
        "Ticker": ticker,
        "History": history,
        "Last Date": last_date,
        "Last Price": last_price,
        "Calendar": calendar,
        "Targets": targets,
        "Daily": daily,
        "Models": results,
        "Evaluation Error": evaluation_error
    }


# 5. Tao bieu do du bao
def create_forecast_chart(
    result,
    chart_type,
    history_length,
    display_mode
):

    history = result["History"].tail(
        history_length
    )

    last_date = result["Last Date"]
    last_price = result["Last Price"]

    daily = result["Daily"]
    targets = result["Targets"]

    labels = list(
        result["Models"].keys()
    )

    fig = go.Figure()

    # Du lieu lich su
    if chart_type == "Bar":

        fig.add_trace(
            go.Bar(
                x=history["Date"],
                y=history["Adj Close"],
                name="Historical Adj Close",
                marker_color="#94A3B8"
            )
        )

    else:

        fig.add_trace(
            go.Scatter(
                x=history["Date"],
                y=history["Adj Close"],
                name="Historical Adj Close",
                mode="lines",
                line=dict(
                    color="#64748B",
                    width=2
                )
            )
        )

    # Chon hien thi moi phien
    # hoac chi hien thi gia cuoi ky
    if display_mode == "Mọi phiên dự báo":

        future = daily

    else:

        future = targets

    # Ket qua cua tung mo hinh
    for i, label in enumerate(labels):

        if chart_type == "Bar":

            fig.add_trace(
                go.Bar(
                    x=future["Date"],
                    y=future[label],
                    name=label,
                    marker_color=MODEL_COLORS[i]
                )
            )

        else:

            forecast_x = [
                last_date
            ] + future["Date"].tolist()

            forecast_y = [
                last_price
            ] + future[label].tolist()

            fig.add_trace(
                go.Scatter(
                    x=forecast_x,
                    y=forecast_y,
                    name=label,
                    mode="lines+markers",
                    line=dict(
                        color=MODEL_COLORS[i],
                        width=2.5,
                        dash="dash"
                    ),
                    marker=dict(size=5)
                )
            )

    # Danh dau ranh gioi du bao
    fig.add_shape(
        type="line",
        x0=last_date,
        x1=last_date,
        y0=0,
        y1=1,
        yref="paper",
        line=dict(
            color="gray",
            width=1,
            dash="dot"
        )
    )

    # To mau vung tuong lai
    fig.add_vrect(
        x0=last_date,
        x1=daily["Date"].iloc[-1],
        fillcolor="#2563EB",
        opacity=0.06,
        line_width=0,
        layer="below"
    )

    fig.update_layout(
        title=(
            f"{result['Ticker']} — "
            "Historical & Forecast Price"
        ),
        height=520,
        template="plotly_white",
        hovermode="x unified",
        barmode="group",
        xaxis_title="Trading Date",
        yaxis_title="Adj Close (USD)",
        legend=dict(
            orientation="h",
            y=-0.2
        ),
        margin=dict(
            l=20,
            r=20,
            t=50,
            b=30
        )
    )

    return fig


# 6. Xuat ket qua thanh Excel
def export_forecast_excel(
    result,
    summary,
    parameter_table
):

    output = BytesIO()

    metadata = pd.DataFrame({
        "Setting": [
            "Ticker",
            "Variable",
            "Source",
            "Training Start",
            "Training End",
            "Forecast Unit",
            "Forecast Periods",
            "Total Trading Steps",
            "Evaluation Method",
            "Train Ratio",
            "Maximum Evaluation Origins",
            "Seasonal Period"
        ],
        "Value": [
            result["Ticker"],
            "Adj Close",
            "Yahoo Finance",
            str(
                result["History"]["Date"]
                .iloc[0].date()
            ),
            str(result["Last Date"].date()),
            result["Calendar"]["Unit"],
            result["Calendar"]["Periods"],
            result["Calendar"]["Total Steps"],
            "Rolling-origin / Expanding window",
            0.8,
            20,
            5
        ]
    })

    with pd.ExcelWriter(
        output,
        engine="openpyxl"
    ) as writer:

        metadata.to_excel(
            writer,
            sheet_name="Settings",
            index=False
        )

        result["History"].to_excel(
            writer,
            sheet_name="Historical Data",
            index=False
        )

        result["Targets"].to_excel(
            writer,
            sheet_name="Forecast Targets",
            index=False
        )

        result["Daily"].to_excel(
            writer,
            sheet_name="Daily Forecast",
            index=False
        )

        summary.to_excel(
            writer,
            sheet_name="Model Evaluation",
            index=False
        )

        parameter_table.to_excel(
            writer,
            sheet_name="Model Parameters",
            index=False
        )

        for i, (label, model_result) in enumerate(
            result["Models"].items(),
            start=1
        ):

            evaluation = model_result[
                "Evaluation"
            ]

            if evaluation is not None:

                evaluation["Horizon Metrics"].to_excel(
                    writer,
                    sheet_name=f"Horizon Model {i}",
                    index=False
                )

                evaluation["Details"].to_excel(
                    writer,
                    sheet_name=f"Backtest Model {i}",
                    index=False
                )

    return output.getvalue()


# 7. Giao dien Forecast
def render_forecasting():

    st.header("Stock Forecast")

    st.caption(
        "Ứng dụng mô hình chuỗi thời gian "
        "để dự báo giá đóng cửa điều chỉnh."
    )

    # 7.1. Lua chon co phieu
    if "forecast_stock" not in st.session_state:

        st.session_state.forecast_stock = "AAPL"

    columns = st.columns(5)

    for col, ticker in zip(columns, STOCKS):

        with col:

            with st.container(border=True):

                st.caption(STOCKS[ticker])

                selected = (
                    st.session_state.forecast_stock
                    == ticker
                )

                if st.button(
                    ticker,
                    key=f"forecast_stock_{ticker}",
                    type=(
                        "primary"
                        if selected
                        else "secondary"
                    ),
                    use_container_width=True
                ):

                    st.session_state.forecast_stock = ticker
                    st.rerun()

    ticker = st.session_state.forecast_stock

    st.subheader(
        f"{ticker} — {STOCKS[ticker]}"
    )

    # 7.2. Thiet lap du lieu huan luyen
    st.subheader("Forecast Settings")

    last_session = (
        get_last_completed_session()
    )

    col_start, col_end = st.columns(2)

    with col_start:

        start_date = st.date_input(
            "Ngày bắt đầu dữ liệu",
            value=pd.Timestamp(
                "2021-01-01"
            ).date(),
            min_value=pd.Timestamp(
                "1980-01-01"
            ).date(),
            max_value=last_session,
            key="forecast_start"
        )

    with col_end:

        end_date = st.date_input(
            "Ngày kết thúc dữ liệu",
            value=last_session,
            min_value=pd.Timestamp(
                "1980-01-01"
            ).date(),
            max_value=last_session,
            key="forecast_end"
        )

    st.caption(
        "Mô hình sử dụng Adj Close "
        "làm biến dự báo."
    )

    if start_date >= end_date:

        st.error(
            "Ngày bắt đầu phải trước "
            "ngày kết thúc."
        )

        return

    # 7.3. Lua chon mo hinh
    col_model, col_smoothing = st.columns(2)

    with col_model:

        model = st.selectbox(
            "Kỹ thuật dự báo",
            MODELS,
            index=MODELS.index("Holt"),
            key="forecast_model"
        )

    with col_smoothing:

        optimized = select_smoothing(
            model,
            "forecast_smoothing"
        )

    configurations = [
        (model, optimized)
    ]

    if model == "Holt-Winters":

        st.caption(
            "Holt-Winters: xu hướng cộng, "
            "mùa vụ nhân, chu kỳ 5 phiên."
        )

    # 7.4. Lua chon ky han
    col_unit, col_periods = st.columns(2)

    with col_unit:

        unit = st.selectbox(
            "Đơn vị dự báo",
            FORECAST_UNITS,
            format_func=lambda x: UNIT_LABELS[x],
            key="forecast_unit"
        )

    with col_periods:

        periods = st.number_input(
            "Số kỳ dự báo",
            min_value=1,
            max_value=HORIZON_LIMITS[unit],
            value=min(
                5,
                HORIZON_LIMITS[unit]
            ),
            step=1,
            key=f"forecast_periods_{unit}"
        )

    periods = int(periods)

    if unit == "Day":

        st.caption(
            "Mỗi kỳ tương ứng với "
            "một phiên giao dịch tiếp theo."
        )

    elif unit == "Week":

        st.caption(
            "Kết quả là giá dự báo tại phiên "
            "cuối cùng của mỗi tuần kế tiếp."
        )

    else:

        st.caption(
            "Kết quả là giá dự báo tại phiên "
            "cuối cùng của mỗi tháng kế tiếp."
        )

    # 7.5. So sanh hai mo hinh
    compare = st.checkbox(
        "So sánh với mô hình thứ hai",
        key="forecast_compare"
    )

    if compare:

        col_second, col_mode = st.columns(2)

        with col_second:

            second_model = st.selectbox(
                "Mô hình thứ hai",
                MODELS,
                key="forecast_second_model"
            )

        with col_mode:

            second_optimized = select_smoothing(
                second_model,
                "forecast_second_smoothing"
            )

        configurations.append(
            (
                second_model,
                second_optimized
            )
        )

        if model_label(
            model,
            optimized
        ) == model_label(
            second_model,
            second_optimized
        ):

            st.warning(
                "Hai cấu hình đang giống nhau. "
                "Hãy chọn cấu hình khác."
            )

            return

    # Tao dau nhan cua cac thiet lap
    signature = (
        ticker,
        start_date,
        end_date,
        unit,
        periods,
        tuple(configurations)
    )

    # 7.6. Nut chay du bao
    if st.button(
        "Run Forecast",
        type="primary",
        use_container_width=True,
        key="forecast_run"
    ):

        # Xoa ket qua cu truoc khi chay
        st.session_state.pop(
            "forecast_result",
            None
        )

        st.session_state.pop(
            "forecast_signature",
            None
        )

        try:

            with st.spinner(
                "Đang huấn luyện, đánh giá "
                "và dự báo..."
            ):

                result = run_forecasting(
                    ticker=ticker,
                    start_date=start_date,
                    end_date=end_date,
                    unit=unit,
                    periods=periods,
                    configurations=configurations
                )

            st.session_state.forecast_result = result

            st.session_state.forecast_signature = (
                signature
            )

        except Exception as error:

            st.error(
                f"Không thể dự báo: {error}"
            )

            return

    # Kiem tra ket qua da ton tai
    if "forecast_result" not in st.session_state:

        st.info(
            "Thiết lập thông số và chọn "
            "Run Forecast để xem kết quả."
        )

        return

    # Khong hien thi ket qua cu khi doi cau hinh
    if (
        st.session_state.get(
            "forecast_signature"
        ) != signature
    ):

        st.info(
            "Thông số đã thay đổi. "
            "Hãy chọn Run Forecast để cập nhật."
        )

        return

    result = st.session_state.forecast_result

    history = result["History"]
    targets = result["Targets"]

    last_price = result["Last Price"]
    last_date = result["Last Date"]

    labels = list(
        result["Models"].keys()
    )

    st.divider()

    # 7.7. Tom tat ket qua
    st.subheader("Forecast Results")

    st.caption(
        f"Nguồn: Yahoo Finance | "
        f"Dữ liệu: "
        f"{history['Date'].iloc[0]:%d/%m/%Y} - "
        f"{last_date:%d/%m/%Y} | "
        f"{len(history):,} phiên lịch sử | "
        f"{result['Calendar']['Total Steps']} "
        f"phiên dự báo"
    )

    if last_date.date() < last_session:

        st.warning(
            "Ngày cuối dữ liệu sớm hơn phiên "
            "đã hoàn tất gần nhất. Kết quả là "
            "dự báo từ mốc lịch sử đã chọn, "
            "có thể bao gồm những ngày đã qua."
        )

    st.metric(
        "Last Historical Adj Close",
        f"${last_price:,.2f}"
    )

    for label in labels:

        with st.container(border=True):

            st.markdown(f"**{label}**")

            final_price = float(
                targets[label].iloc[-1]
            )

            change = (
                final_price / last_price - 1
            ) * 100

            c1, c2, c3 = st.columns(3)

            c1.metric(
                "Forecast End Price",
                f"${final_price:,.2f}"
            )

            c2.metric(
                "Forecast Change",
                f"{change:+.2f}%"
            )

            c3.metric(
                "Target Date",
                targets["Date"].iloc[-1]
                .strftime("%d/%m/%Y")
            )

            for warning in result[
                "Models"
            ][label]["Forecast"]["Warnings"]:

                st.warning(warning)

    st.caption(
        "Mức thay đổi được tính so với "
        "Adj Close cuối cùng của dữ liệu lịch sử."
    )

    # 7.8. Bieu do du bao
    st.subheader("Forecast Chart")

    col_chart, col_history, col_display = (
        st.columns(3)
    )

    with col_chart:

        chart_type = st.selectbox(
            "Loại biểu đồ",
            ["Line", "Bar"],
            key="forecast_chart_type"
        )

    with col_history:

        history_length = st.selectbox(
            "Số phiên lịch sử hiển thị",
            [30, 60, 120, 252, len(history)],
            index=1,
            format_func=lambda x: (
                "Toàn bộ"
                if x == len(history)
                else str(x)
            ),
            key="forecast_history_length"
        )

    with col_display:

        display_mode = st.selectbox(
            "Hiển thị dự báo",
            [
                "Giá cuối kỳ",
                "Mọi phiên dự báo"
            ],
            key="forecast_display_mode"
        )

    fig = create_forecast_chart(
        result=result,
        chart_type=chart_type,
        history_length=history_length,
        display_mode=display_mode
    )

    st.plotly_chart(
        fig,
        use_container_width=True,
        key="forecast_main_chart",
        config={
            "displaylogo": False,
            "toImageButtonOptions": {
                "format": "png",
                "filename": f"{ticker}_forecast",
                "scale": 2
            }
        }
    )

    st.caption(
        "Vùng màu nhạt là khoảng thời gian "
        "dự báo, không phải khoảng tin cậy."
    )

    # 7.9. Bang ket qua du bao
    st.subheader("Forecast Data Table")

    table = targets.copy()

    table["Date"] = (
        table["Date"].dt.date
    )

    st.dataframe(
        table.round(4),
        hide_index=True,
        use_container_width=True
    )

    st.caption(
        "Step là số phiên giao dịch tính từ "
        "mốc cuối dữ liệu lịch sử."
    )

    # 7.10. Tham so mo hinh
    st.subheader("Model Parameters")

    parameter_records = []

    for label, item in result[
        "Models"
    ].items():

        parameters = item[
            "Forecast"
        ]["Parameters"]

        if parameters:

            for name, value in parameters.items():

                parameter_records.append({
                    "Model": label,
                    "Parameter": name,
                    "Value": value
                })

        else:

            parameter_records.append({
                "Model": label,
                "Parameter": "Not applicable",
                "Value": None
            })

    parameter_table = pd.DataFrame(
        parameter_records
    )

    st.dataframe(
        parameter_table,
        hide_index=True,
        use_container_width=True
    )

    st.divider()

    # 7.11. Danh gia sai so
    st.subheader("Model Evaluation")

    st.caption(
        "Đánh giá trên dữ liệu lịch sử bằng "
        "Rolling-origin, tỷ lệ chia ban đầu "
        "80/20 và tối đa 20 mốc đánh giá."
    )

    summary_records = []

    if result["Evaluation Error"]:

        st.warning(
            "Chưa thể đánh giá sai số: "
            + result["Evaluation Error"]
        )

    for label, item in result[
        "Models"
    ].items():

        evaluation = item["Evaluation"]

        with st.container(border=True):

            st.markdown(f"**{label}**")

            if evaluation is None:

                st.warning(
                    item["Evaluation Error"]
                    or "Không đủ điều kiện đánh giá."
                )

                summary_records.append({
                    "Model": label,
                    "MAE": np.nan,
                    "RMSE": np.nan,
                    "MAPE": np.nan,
                    "Status": "Not evaluated"
                })

                continue

            metrics = evaluation["Metrics"]

            c1, c2, c3 = st.columns(3)

            c1.metric(
                "MAE",
                f"{metrics['MAE']:,.4f} USD"
            )

            c2.metric(
                "RMSE",
                f"{metrics['RMSE']:,.4f} USD"
            )

            c3.metric(
                "MAPE",
                f"{metrics['MAPE']:.2f}%"
            )

            st.caption(
                f"Tập train ban đầu: "
                f"{evaluation['Train Size']} phiên | "
                f"Tập test: "
                f"{evaluation['Test Size']} phiên | "
                f"Số mốc: "
                f"{evaluation['Origins']}/"
                f"{evaluation['Eligible Origins']} | "
                f"Số cặp đánh giá: "
                f"{metrics['Observations']}"
            )

            st.caption(
                f"Giai đoạn kiểm tra: "
                f"{evaluation['Test Start']:%d/%m/%Y} - "
                f"{evaluation['Test End']:%d/%m/%Y}"
            )

            summary_records.append({
                "Model": label,
                **metrics,
                "Origins": evaluation["Origins"],
                "Status": (
                    "Warning"
                    if evaluation["Warnings"]
                    else "Evaluated"
                )
            })

            with st.expander(
                f"Sai số theo từng kỳ — {label}"
            ):

                st.dataframe(
                    evaluation[
                        "Horizon Metrics"
                    ].round(4),
                    hide_index=True,
                    use_container_width=True
                )

                st.dataframe(
                    evaluation[
                        "Details"
                    ].round(4),
                    hide_index=True,
                    use_container_width=True
                )

            if evaluation["Warnings"]:

                with st.expander(
                    f"Cảnh báo đánh giá — {label}"
                ):

                    for warning in evaluation[
                        "Warnings"
                    ]:

                        st.warning(warning)

    summary = pd.DataFrame(
        summary_records
    )

    # 7.12. So sanh ket qua hai mo hinh
    if len(labels) == 2:

        st.subheader("Model Comparison")

        st.dataframe(
            summary.round(4),
            hide_index=True,
            use_container_width=True
        )

        valid = summary.dropna(
            subset=["MAE", "RMSE", "MAPE"]
        )

        if len(valid) == 2:

            compare_metric = st.selectbox(
                "Chỉ số so sánh",
                ["MAE", "RMSE", "MAPE"],
                key="forecast_compare_metric"
            )

            compare_fig = go.Figure(
                go.Bar(
                    x=valid["Model"],
                    y=valid[compare_metric],
                    marker_color=MODEL_COLORS
                )
            )

            compare_fig.update_layout(
                template="plotly_white",
                height=350,
                yaxis_title=(
                    f"{compare_metric} "
                    f"({'%' if compare_metric == 'MAPE' else 'USD'})"
                )
            )

            st.plotly_chart(
                compare_fig,
                use_container_width=True,
                key="forecast_comparison_chart"
            )

            if (
                valid["Status"] == "Warning"
            ).any():

                st.warning(
                    "Có cảnh báo trong quá trình "
                    "đánh giá. Cần kiểm tra trước "
                    "khi so sánh mô hình."
                )

            elif np.isclose(
                valid[compare_metric].iloc[0],
                valid[compare_metric].iloc[1]
            ):

                st.info(
                    f"Hai cấu hình có "
                    f"{compare_metric} gần bằng nhau."
                )

            else:

                best = valid.loc[
                    valid[compare_metric].idxmin()
                ]

                st.info(
                    f"{best['Model']} có "
                    f"{compare_metric} thấp hơn "
                    f"trên tập đánh giá hiện tại."
                )

    # 7.13. Xuat ket qua
    st.divider()

    st.subheader("Export Forecast")

    export_table = targets.copy()

    export_table.insert(
        0,
        "Ticker",
        ticker
    )

    export_table["Date"] = (
        export_table["Date"].dt.date
    )

    col_csv, col_excel = st.columns(2)

    with col_csv:

        st.download_button(
            "Tải dự báo CSV",
            data=export_table.to_csv(
                index=False
            ).encode("utf-8-sig"),
            file_name=f"{ticker}_forecast.csv",
            mime="text/csv",
            use_container_width=True,
            key="forecast_csv"
        )

    with col_excel:

        st.download_button(
            "Tải báo cáo Excel",
            data=export_forecast_excel(
                result,
                summary,
                parameter_table
            ),
            file_name=f"{ticker}_forecast.xlsx",
            mime=(
                "application/vnd.openxmlformats-"
                "officedocument.spreadsheetml.sheet"
            ),
            use_container_width=True,
            key="forecast_excel"
        )

    st.caption(
        "Tải ảnh PNG bằng biểu tượng máy ảnh "
        "trên thanh công cụ biểu đồ."
    )

    st.warning(
        "Kết quả chỉ phục vụ học tập và "
        "phân tích thống kê. Sai số lịch sử "
        "không bảo đảm độ chính xác tương lai. "
        "Không sử dụng kết quả như khuyến nghị "
        "mua hoặc bán cổ phiếu."
    )
