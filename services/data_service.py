
import yfinance as yf
import pandas as pd
import streamlit as st
import exchange_calendars as xcals

# 1. Danh sách 5 mã cổ phiếu được hỗ trợ
STOCKS = {
    "AAPL": "Apple",
    "MSFT": "Microsoft",
    "GOOGL": "Alphabet",
    "AMZN": "Amazon",
    "NVDA": "NVIDIA"
}

# 2. Các khoảng thời gian được hỗ trợ
PERIODS = {
    "1M": 1,
    "3M": 3,
    "6M": 6,
    "1Y": 12,
    "3Y": 36,
    "5Y": 60
}


# 3. Xác định phiên giao dịch đã hoàn tất gần nhất
def get_last_completed_session():
    calendar = xcals.get_calendar("XNYS")

    now = pd.Timestamp.now(tz="UTC")
    today = now.tz_convert("America/New_York").date()

    session = calendar.date_to_session(
        today,
        direction="previous"
    )

    if now < calendar.session_close(session):
        session = calendar.previous_session(session)

    return pd.Timestamp(session).date()


# 4. Hàm lấy và xử lý dữ liệu cổ phiếu
@st.cache_data(ttl=900, show_spinner=False)
def get_stock_data(
    ticker,
    period="1Y",
    start_date=None,
    end_date=None
):

    # Kiểm tra mã cổ phiếu
    if ticker not in STOCKS:
        raise ValueError("Mã cổ phiếu không được hỗ trợ.")

    # Xác định ngày kết thúc dữ liệu
    last_session = get_last_completed_session()

    if end_date is None:
        end = pd.Timestamp(last_session)
    else:
        end = min(
            pd.Timestamp(end_date),
            pd.Timestamp(last_session)
        )

    # Xác định khoảng thời gian cần truy xuất
    if start_date is not None:
        start = pd.Timestamp(start_date)

    elif period in PERIODS:
        start = end - pd.DateOffset(
            months=PERIODS[period]
        )

    elif period == "MAX":
        start = None

    else:
        raise ValueError("Khoảng thời gian không hợp lệ.")

    # Kiểm tra khoảng thời gian
    if start is not None and start > end:
        raise ValueError(
            "Ngày bắt đầu phải trước hoặc bằng ngày kết thúc."
        )

    # Thiết lập thông số truy xuất
    options = {
        "tickers": ticker,
        "interval": "1d",
        "auto_adjust": False,
        "multi_level_index": False,
        "progress": False
    }

    if start is None:
        options["period"] = "max"
    else:
        options["start"] = start.strftime("%Y-%m-%d")
        options["end"] = (
            end + pd.Timedelta(days=1)
        ).strftime("%Y-%m-%d")

    # Lấy dữ liệu từ Yahoo Finance
    data = yf.download(**options)

    # Kiểm tra dữ liệu rỗng
    if data.empty:
        raise ValueError(
            f"Không lấy được dữ liệu của {ticker}."
        )

    # Chuyển Date từ index thành cột
    data = data.reset_index()

    # Chuẩn hóa ngày giao dịch
    data["Date"] = pd.to_datetime(
        data["Date"]
    ).dt.tz_localize(None).dt.normalize()

    # Kiểm tra các thuộc tính cần thiết
    required_columns = [
        "Date", "Open", "High", "Low",
        "Close", "Adj Close", "Volume"
    ]

    missing_columns = [
        col for col in required_columns
        if col not in data.columns
    ]

    if missing_columns:
        raise ValueError(
            f"Thiếu cột dữ liệu: {missing_columns}"
        )

    # Chỉ giữ các phiên đã hoàn tất
    data = data[data["Date"] <= end].copy()

    # Loại bỏ bản ghi trùng lặp
    data = data.drop_duplicates(subset=["Date"])

    # Sắp xếp dữ liệu theo thời gian
    data = data.sort_values("Date")

    # Kiểm tra dữ liệu bị thiếu
    if data[required_columns].isna().any().any():
        raise ValueError(
            f"Dữ liệu {ticker} có giá trị bị thiếu."
        )

    if data.empty:
        raise ValueError("Không có dữ liệu hợp lệ.")

    # Thêm mã cổ phiếu
    data["Ticker"] = ticker

    # Sắp xếp lại thứ tự các cột
    data = data[[
        "Date",
        "Ticker",
        "Open",
        "High",
        "Low",
        "Close",
        "Adj Close",
        "Volume"
    ]]

    # Tính mức thay đổi giá đóng cửa
    data["Price Change"] = data["Close"].diff()

    data["Price Change (%)"] = (
        data["Close"].pct_change() * 100
    )

    # Tính lợi suất từ giá đóng cửa điều chỉnh
    data["Daily Return (%)"] = (
        data["Adj Close"].pct_change() * 100
    )

    # Chuẩn hóa giá với mốc đầu kỳ = 100
    data["Normalized Price"] = (
        data["Adj Close"] /
        data["Adj Close"].iloc[0] * 100
    )

    return data.reset_index(drop=True)


# 5. Hàm lấy thông tin phiên gần nhất
def get_latest_price(ticker):

    data = get_stock_data(
        ticker,
        period="1M"
    )

    latest = data.iloc[-1]

    return {
        "Ticker": ticker,
        "Company": STOCKS[ticker],
        "Date": latest["Date"],
        "Price": latest["Close"],
        "Change": latest["Price Change"],
        "Change (%)": latest["Price Change (%)"]
    }


# 6. Hàm xóa bộ nhớ tạm để cập nhật dữ liệu
def refresh_data():
    get_stock_data.clear()
