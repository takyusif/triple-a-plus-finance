
import numpy as np
import pandas as pd
import warnings

from statsmodels.tsa.holtwinters import (
    SimpleExpSmoothing,
    Holt,
    ExponentialSmoothing
)

from statsmodels.tools.sm_exceptions import (
    ConvergenceWarning
)


# 1. Danh sách mô hình được hỗ trợ
MODELS = [
    "Naive",
    "MA(3)",
    "MA(6)",
    "SES",
    "Holt",
    "Holt-Winters"
]

SMOOTHING_MODELS = [
    "SES",
    "Holt",
    "Holt-Winters"
]

DEFAULT_MODEL = "Holt"
FIXED_ALPHA = 0.1
FIXED_BETA = 0.1
FIXED_GAMMA = 0.1
SEASONAL_PERIOD = 5


# 2. Kiểm tra dữ liệu đầu vào
def prepare_series(series):

    values = pd.to_numeric(
        pd.Series(series),
        errors="coerce"
    )

    if values.empty:
        raise ValueError(
            "Chuỗi dữ liệu đang trống."
        )

    values = values.to_numpy(dtype=float)

    if not np.isfinite(values).all():
        raise ValueError(
            "Chuỗi dữ liệu chứa giá trị không hợp lệ."
        )

    if (values <= 0).any():
        raise ValueError(
            "Giá cổ phiếu phải lớn hơn 0."
        )

    return values


# 3. Mô hình Naive
def forecast_naive(values, steps):

    last_value = values[-1]

    return np.repeat(
        last_value,
        steps
    )


# 4. Mô hình Moving Average
def forecast_moving_average(
    values,
    steps,
    window
):

    if len(values) < window:
        raise ValueError(
            f"MA({window}) cần ít nhất "
            f"{window} quan sát."
        )

    history = values.tolist()
    predictions = []

    for _ in range(steps):

        prediction = np.mean(
            history[-window:]
        )

        predictions.append(prediction)

        # Dự báo đệ quy cho các kỳ tiếp theo
        history.append(prediction)

    return np.array(predictions)


# 5. Mô hình Simple Exponential Smoothing
def fit_ses(values, optimized):

    if len(values) < 2:
        raise ValueError(
            "SES cần ít nhất 2 quan sát."
        )

    model = SimpleExpSmoothing(
        values,
        initialization_method=(
            "estimated"
            if optimized
            else "heuristic"
        )
        if len(values) >= 10
        else "estimated"
    )

    if optimized:

        fitted = model.fit(
            optimized=True
        )

    else:

        fitted = model.fit(
            smoothing_level=FIXED_ALPHA,
            optimized=False
        )

    return fitted


# 6. Mô hình Holt
def fit_holt(values, optimized):

    if len(values) < 3:
        raise ValueError(
            "Holt cần ít nhất 3 quan sát."
        )

    model = Holt(
        values,
        exponential=False,
        damped_trend=False,
        initialization_method=(
            "heuristic"
            if not optimized and len(values) >= 10
            else "estimated"
        )
    )

    if optimized:

        fitted = model.fit(
            optimized=True
        )

    else:

        fitted = model.fit(
            smoothing_level=FIXED_ALPHA,
            smoothing_trend=FIXED_BETA,
            optimized=False
        )

    return fitted


# 7. Mô hình Holt-Winters
def fit_holt_winters(
    values,
    optimized,
    seasonal_period=SEASONAL_PERIOD
):

    min_observations = max(
        2 * seasonal_period,
        10 + 2 * (seasonal_period // 2)
    )

    if len(values) < min_observations:

        raise ValueError(
            f"Holt-Winters cần ít nhất "
            f"{min_observations} quan sát "
            f"với m = {seasonal_period}."
        )

    model = ExponentialSmoothing(
        values,
        trend="add",
        seasonal="mul",
        seasonal_periods=seasonal_period,
        damped_trend=False,
        initialization_method=(
            "estimated"
            if optimized
            else "heuristic"
        )
    )

    if optimized:

        fitted = model.fit(
            optimized=True
        )

    else:

        fitted = model.fit(
            smoothing_level=FIXED_ALPHA,
            smoothing_trend=FIXED_BETA,
            smoothing_seasonal=FIXED_GAMMA,
            optimized=False
        )

    return fitted


# 8. Hàm dự báo dùng chung
def forecast_series(
    series,
    model_name=DEFAULT_MODEL,
    steps=5,
    optimized=True,
    seasonal_period=SEASONAL_PERIOD
):

    if model_name not in MODELS:

        raise ValueError(
            "Mô hình dự báo không được hỗ trợ."
        )

    if not isinstance(
        steps,
        (int, np.integer)
    ) or steps < 1:

        raise ValueError(
            "Số kỳ dự báo phải là số nguyên dương."
        )

    values = prepare_series(series)

    parameters = {}
    model_warnings = []

    # Naive
    if model_name == "Naive":

        predictions = forecast_naive(
            values,
            steps
        )

    # Moving Average 3 kỳ
    elif model_name == "MA(3)":

        predictions = forecast_moving_average(
            values,
            steps,
            window=3
        )

        parameters["Window"] = 3

    # Moving Average 6 kỳ
    elif model_name == "MA(6)":

        predictions = forecast_moving_average(
            values,
            steps,
            window=6
        )

        parameters["Window"] = 6

    # Các mô hình san bằng mũ
    else:

        with warnings.catch_warnings(
            record=True
        ) as captured:

            warnings.simplefilter(
                "always",
                ConvergenceWarning
            )

            if model_name == "SES":

                fitted = fit_ses(
                    values,
                    optimized
                )

            elif model_name == "Holt":

                fitted = fit_holt(
                    values,
                    optimized
                )

            else:

                fitted = fit_holt_winters(
                    values,
                    optimized,
                    seasonal_period
                )

            predictions = np.asarray(
                fitted.forecast(steps),
                dtype=float
            )

            for warning in captured:

                if issubclass(
                    warning.category,
                    ConvergenceWarning
                ):

                    model_warnings.append(
                        str(warning.message)
                    )

        params = fitted.params

        parameter_mapping = {
            "smoothing_level": "Alpha",
            "smoothing_trend": "Beta",
            "smoothing_seasonal": "Gamma"
        }

        for original, display in (
            parameter_mapping.items()
        ):

            value = params.get(original)

            if value is not None and pd.notna(value):

                parameters[display] = float(value)

        if model_name == "Holt-Winters":

            parameters["Seasonal Period"] = (
                seasonal_period
            )

    # 9. Kiểm tra kết quả dự báo
    predictions = np.asarray(
        predictions,
        dtype=float
    )

    if not np.isfinite(predictions).all():

        raise ValueError(
            "Mô hình tạo ra kết quả không hợp lệ."
        )

    if (predictions <= 0).any():

        model_warnings.append(
            "Mô hình dự báo giá bằng hoặc nhỏ hơn 0. "
            "Kết quả không phù hợp về mặt kinh tế."
        )

    # 10. Trả kết quả
    return {
        "Model": model_name,
        "Forecast": predictions,
        "Steps": steps,
        "Parameters": parameters,
        "Optimized": (
            optimized
            if model_name in SMOOTHING_MODELS
            else None
        ),
        "Warnings": model_warnings
    }
