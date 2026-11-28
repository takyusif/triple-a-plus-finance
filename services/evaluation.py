
import numpy as np
import pandas as pd
import exchange_calendars as xcals

from services.forecast_service import (
    forecast_series
)

from services.trading_calendar import (
    build_forecast_calendar
)


# 1. Tính các chỉ số sai số
def calculate_errors(actual, predicted):

    actual = np.asarray(
        actual,
        dtype=float
    )

    predicted = np.asarray(
        predicted,
        dtype=float
    )

    if (
        actual.ndim != 1
        or predicted.ndim != 1
        or actual.shape != predicted.shape
    ):

        raise ValueError(
            "Kích thước dữ liệu không khớp."
        )

    if len(actual) == 0:

        raise ValueError(
            "Không có dữ liệu đánh giá."
        )

    if not (
        np.isfinite(actual).all()
        and np.isfinite(predicted).all()
    ):

        raise ValueError(
            "Dữ liệu đánh giá không hợp lệ."
        )

    errors = actual - predicted

    mae = np.mean(
        np.abs(errors)
    )

    rmse = np.sqrt(
        np.mean(errors ** 2)
    )

    nonzero = actual != 0

    if nonzero.any():

        mape = np.mean(
            np.abs(
                errors[nonzero]
                / actual[nonzero]
            )
        ) * 100

    else:

        mape = np.nan

    return {
        "MAE": float(mae),
        "RMSE": float(rmse),
        "MAPE": float(mape),
        "Observations": len(actual)
    }


# 2. Kiểm tra chuỗi dữ liệu theo phiên
def validate_history(data):

    required = ["Date", "Adj Close"]

    for col in required:

        if col not in data.columns:

            raise ValueError(
                f"Thiếu cột {col}."
            )

    history = data[required].copy()

    history["Date"] = pd.to_datetime(
        history["Date"]
    ).dt.tz_localize(None).dt.normalize()

    history = history.sort_values(
        "Date"
    ).reset_index(drop=True)

    if history.empty:

        raise ValueError(
            "Không có dữ liệu lịch sử."
        )

    if history["Date"].isna().any():

        raise ValueError(
            "Dữ liệu ngày không hợp lệ."
        )

    if history["Date"].duplicated().any():

        raise ValueError(
            "Dữ liệu chứa ngày trùng lặp."
        )

    history["Adj Close"] = pd.to_numeric(
        history["Adj Close"],
        errors="coerce"
    )

    values = history["Adj Close"].to_numpy()

    if (
        not np.isfinite(values).all()
        or (values <= 0).any()
    ):

        raise ValueError(
            "Chuỗi giá chứa dữ liệu không hợp lệ."
        )

    # Kiểm tra các phiên bị thiếu
    start = history["Date"].iloc[0]
    end = history["Date"].iloc[-1]

    calendar = xcals.get_calendar(
        "XNYS",
        start=start - pd.Timedelta(days=30),
        end=end + pd.Timedelta(days=30)
    )

    expected = calendar.sessions_in_range(
        start,
        end
    )

    expected = pd.DatetimeIndex(
        expected
    ).tz_localize(None)

    observed = pd.DatetimeIndex(
        history["Date"]
    )

    missing = expected.difference(observed)
    unexpected = observed.difference(expected)

    if len(missing) > 0:

        raise ValueError(
            f"Chuỗi dữ liệu thiếu "
            f"{len(missing)} phiên giao dịch."
        )

    if len(unexpected) > 0:

        raise ValueError(
            "Dữ liệu chứa ngày ngoài "
            "lịch giao dịch."
        )

    return history


# 3. Xây dựng các mốc đánh giá chung
def build_evaluation_plan(
    data,
    unit="Day",
    periods=5,
    train_ratio=0.8,
    max_origins=20
):

    if not 0 < train_ratio < 1:

        raise ValueError(
            "Tỷ lệ huấn luyện không hợp lệ."
        )

    if max_origins < 1:

        raise ValueError(
            "Số mốc đánh giá không hợp lệ."
        )

    history = validate_history(data)

    n = len(history)

    # Chia dữ liệu theo thời gian
    split = int(n * train_ratio)

    if split < 30:

        raise ValueError(
            "Cần ít nhất 30 quan sát "
            "trong tập huấn luyện."
        )

    actual_by_date = history.set_index(
        "Date"
    )["Adj Close"]

    candidates = []

    # Chỉ lấy mốc có đầy đủ kết quả
    # thực tế trong tập kiểm tra
    for origin in range(split - 1, n - 1):

        last_date = history.iloc[
            origin
        ]["Date"]

        plan = build_forecast_calendar(
            last_date=last_date,
            unit=unit,
            periods=periods
        )

        target_dates = plan[
            "Target Dates"
        ]["Date"]

        if target_dates.isin(
            actual_by_date.index
        ).all():

            candidates.append({
                "Origin": origin,
                "Origin Date": last_date,
                "Calendar": plan
            })

    if not candidates:

        raise ValueError(
            "Tập kiểm tra không đủ dài "
            "cho kỳ hạn dự báo đã chọn. "
            "Hãy tăng dữ liệu lịch sử "
            "hoặc giảm số kỳ dự báo."
        )

    # Chọn tối đa 20 mốc phân bố
    # đều trên tập kiểm tra
    positions = np.linspace(
        0,
        len(candidates) - 1,
        num=min(
            max_origins,
            len(candidates)
        ),
        dtype=int
    )

    selected = [
        candidates[i]
        for i in positions
    ]

    return {
        "History": history,
        "Split": split,
        "Origins": selected,
        "Eligible Origins": len(candidates),
        "Unit": unit,
        "Periods": periods,
        "Train Ratio": train_ratio
    }


# 4. Đánh giá một mô hình
def evaluate_model(
    data,
    model_name="Holt",
    optimized=True,
    unit="Day",
    periods=5,
    seasonal_period=5,
    train_ratio=0.8,
    max_origins=20,
    evaluation_plan=None
):

    if evaluation_plan is None:

        evaluation_plan = build_evaluation_plan(
            data=data,
            unit=unit,
            periods=periods,
            train_ratio=train_ratio,
            max_origins=max_origins
        )

    if (
        evaluation_plan["Unit"] != unit
        or evaluation_plan["Periods"] != periods
    ):

        raise ValueError(
            "Kế hoạch đánh giá không khớp kỳ hạn."
        )

    history = evaluation_plan["History"]
    split = evaluation_plan["Split"]

    actual_by_date = history.set_index(
        "Date"
    )["Adj Close"]

    records = []
    model_warnings = []

    # Đánh giá theo từng mốc dự báo
    for item in evaluation_plan["Origins"]:

        origin = item["Origin"]

        training = history.iloc[
            :origin + 1
        ]["Adj Close"]

        plan = item["Calendar"]

        result = forecast_series(
            series=training,
            model_name=model_name,
            steps=plan["Total Steps"],
            optimized=optimized,
            seasonal_period=seasonal_period
        )

        forecasts = result["Forecast"]

        for warning in result["Warnings"]:

            model_warnings.append(
                f"{item['Origin Date']:%Y-%m-%d}: "
                f"{warning}"
            )

        for row in plan[
            "Target Dates"
        ].to_dict("records"):

            target_date = row["Date"]
            step = int(row["Step"])

            actual = float(
                actual_by_date.loc[target_date]
            )

            prediction = float(
                forecasts[step - 1]
            )

            records.append({
                "Origin Date": item["Origin Date"],
                "Target Date": target_date,
                "Period": row["Period"],
                "Step": step,
                "Actual": actual,
                "Forecast": prediction,
                "Error": actual - prediction,
                "Absolute Error": abs(
                    actual - prediction
                )
            })

    results = pd.DataFrame(records)

    # 5. Sai số tổng hợp
    metrics = calculate_errors(
        results["Actual"],
        results["Forecast"]
    )

    # 6. Sai số theo từng kỳ dự báo
    horizon_records = []

    for period, group in results.groupby(
        "Period"
    ):

        errors = calculate_errors(
            group["Actual"],
            group["Forecast"]
        )

        horizon_records.append({
            "Period": period,
            **errors
        })

    horizon_metrics = pd.DataFrame(
        horizon_records
    )

    # 7. Trả kết quả đánh giá
    return {
        "Model": model_name,
        "Metrics": metrics,
        "Horizon Metrics": horizon_metrics,
        "Details": results,
        "Train Size": split,
        "Test Size": len(history) - split,
        "Train End": history.iloc[
            split - 1
        ]["Date"],
        "Test Start": history.iloc[
            split
        ]["Date"],
        "Test End": history.iloc[-1]["Date"],
        "Origins": len(
            evaluation_plan["Origins"]
        ),
        "Eligible Origins": evaluation_plan[
            "Eligible Origins"
        ],
        "Warnings": list(
            dict.fromkeys(model_warnings)
        )
    }
