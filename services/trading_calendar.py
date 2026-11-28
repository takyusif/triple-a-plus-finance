
import pandas as pd
import exchange_calendars as xcals


# Các đơn vị dự báo được hỗ trợ
FORECAST_UNITS = [
    "Day",
    "Week",
    "Month"
]

# Giới hạn kỳ hạn dự báo
HORIZON_LIMITS = {
    "Day": 60,
    "Week": 12,
    "Month": 6
}


# Xây dựng lịch dự báo
def build_forecast_calendar(
    last_date,
    unit="Day",
    periods=5
):

    if unit not in FORECAST_UNITS:

        raise ValueError(
            "Đơn vị thời gian không hợp lệ."
        )

    if not isinstance(periods, int):

        raise ValueError(
            "Số kỳ phải là số nguyên."
        )

    if not 1 <= periods <= HORIZON_LIMITS[unit]:

        raise ValueError(
            f"Số kỳ phải từ 1 đến "
            f"{HORIZON_LIMITS[unit]}."
        )

    last_date = pd.Timestamp(
        last_date
    ).normalize().tz_localize(None)

    # Xác định khoảng thời gian cần lấy lịch
    if unit == "Day":

        end_date = last_date + pd.Timedelta(
            days=periods * 3 + 30
        )

    elif unit == "Week":

        end_date = last_date + pd.Timedelta(
            weeks=periods + 2
        )

    else:

        end_date = last_date + pd.DateOffset(
            months=periods + 2
        )

    # Lấy lịch giao dịch chứng khoán Mỹ
    calendar = xcals.get_calendar(
        "XNYS",
        start=last_date - pd.Timedelta(days=30),
        end=end_date + pd.Timedelta(days=30)
    )

    sessions = calendar.sessions_in_range(
        last_date + pd.Timedelta(days=1),
        end_date
    )

    sessions = pd.DatetimeIndex(
        sessions
    ).tz_localize(None)

    if len(sessions) == 0:

        raise ValueError(
            "Không tìm được phiên giao dịch tương lai."
        )

    schedule = pd.DataFrame({
        "Date": sessions,
        "Step": range(1, len(sessions) + 1)
    })

    # Dự báo theo phiên giao dịch
    if unit == "Day":

        targets = schedule.head(periods).copy()

    # Dự báo theo cuối tuần tương lai
    elif unit == "Week":

        current_week = last_date.to_period("W-FRI")

        schedule["Period"] = (
            schedule["Date"]
            .dt.to_period("W-FRI")
        )

        targets = (
            schedule[
                schedule["Period"] > current_week
            ]
            .groupby("Period", sort=True)
            .tail(1)
            .head(periods)
            .copy()
        )

    # Dự báo theo cuối tháng tương lai
    else:

        current_month = last_date.to_period("M")

        schedule["Period"] = (
            schedule["Date"]
            .dt.to_period("M")
        )

        targets = (
            schedule[
                schedule["Period"] > current_month
            ]
            .groupby("Period", sort=True)
            .tail(1)
            .head(periods)
            .copy()
        )

    if len(targets) < periods:

        raise ValueError(
            "Không đủ phiên giao dịch để dự báo."
        )

    targets = targets[[
        "Date",
        "Step"
    ]].reset_index(drop=True)

    targets.insert(
        0,
        "Period",
        range(1, len(targets) + 1)
    )

    # Tổng số phiên cần chạy mô hình
    total_steps = int(
        targets["Step"].iloc[-1]
    )

    # Lịch đầy đủ của các phiên tương lai
    daily_dates = sessions[:total_steps]

    return {
        "Unit": unit,
        "Periods": periods,
        "Total Steps": total_steps,
        "Daily Dates": daily_dates,
        "Target Dates": targets
    }
