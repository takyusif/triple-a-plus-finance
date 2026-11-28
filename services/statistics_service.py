
import pandas as pd
import numpy as np


# Tính các chỉ số thống kê mô tả
def calculate_statistics(series):

    values = pd.to_numeric(
        series,
        errors="coerce"
    )

    values = values.replace(
        [np.inf, -np.inf],
        np.nan
    ).dropna()

    if values.empty:
        raise ValueError(
            "Không có dữ liệu hợp lệ để tính thống kê."
        )

    count = len(values)
    mean = values.mean()
    std = values.std(ddof=1)

    # CV chỉ có ý nghĩa phù hợp với
    # dữ liệu dương có thang đo tỷ lệ
    if mean > 0 and (values >= 0).all():

        cv = (std / mean) * 100

    else:

        cv = np.nan

    statistics = {
        "Observations": count,
        "Mean": mean,
        "Median": values.median(),
        "Minimum": values.min(),
        "Maximum": values.max(),
        "Range": values.max() - values.min(),
        "Variance": values.var(ddof=1),
        "Standard Deviation": std,
        "Coefficient of Variation (%)": cv,
        "Q1": values.quantile(0.25),
        "Q3": values.quantile(0.75),
        "IQR": (
            values.quantile(0.75)
            - values.quantile(0.25)
        ),
        "Skewness": values.skew(),
        "Kurtosis": values.kurt()
    }

    return statistics


# Tạo bảng thống kê chi tiết
def create_statistics_table(statistics):

    return pd.DataFrame({
        "Statistic": list(statistics.keys()),
        "Value": list(statistics.values())
    })


# So sánh thống kê giữa các cổ phiếu
def compare_statistics(stock_data, variable):

    results = []

    for ticker, data in stock_data.items():

        if variable not in data.columns:
            continue

        stats = calculate_statistics(
            data[variable]
        )

        if variable == "Daily Return (%)":
            stats["Coefficient of Variation (%)"] = np.nan

        results.append({
            "Ticker": ticker,
            **stats
        })

    return pd.DataFrame(results)


# Tính ma trận tương quan lợi suất
def calculate_correlation(stock_data):

    return_series = []

    for ticker, data in stock_data.items():

        series = (
            data.set_index("Date")["Daily Return (%)"]
            .rename(ticker)
        )

        return_series.append(series)

    if len(return_series) < 2:

        raise ValueError(
            "Cần ít nhất 2 mã cổ phiếu để tính tương quan."
        )

    returns = pd.concat(
        return_series,
        axis=1,
        join="inner"
    ).dropna().sort_index()

    if len(returns) < 2:

        raise ValueError(
            "Không đủ dữ liệu lợi suất chung."
        )

    correlation = returns.corr(
        method="pearson"
    )

    return correlation, returns
