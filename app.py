
import streamlit as st

from views.overview import render_overview
from views.historical_data import render_historical_data
from views.descriptive_statistics import render_descriptive_statistics
from views.forecasting import render_forecasting


# 1. Cấu hình website
st.set_page_config(
    page_title="Triple A Plus Finance",
    page_icon="📈",
    layout="wide"
)


# 2. Tùy chỉnh thanh điều hướng
st.markdown("""
<style>

    /* Thanh điều hướng chiếm toàn bộ chiều rộng */
    .stTabs [role="tablist"] {
        display: flex !important;
        width: 100% !important;
        gap: 0 !important;
    }

    /* Chia đều chiều rộng cho 4 tab */
    .stTabs [role="tab"] {
        flex: 1 1 0 !important;
        min-width: 0 !important;
        display: flex !important;
        justify-content: center !important;
        align-items: center !important;
        text-align: center !important;
        height: 55px !important;
        padding: 12px 8px !important;
        box-sizing: border-box !important;
    }

    /* Điều chỉnh kích thước chữ */
    .stTabs [role="tab"] p {
        font-size: 16px !important;
        font-weight: 600 !important;
        text-align: center !important;
    }

</style>
""", unsafe_allow_html=True)


# 3. Tiêu đề website
st.title("Triple A Plus Finance")
st.caption("Stock Analysis & Forecasting")


# 4. Thanh điều hướng
tab1, tab2, tab3, tab4 = st.tabs([
    "Overview",
    "Historical Data",
    "Descriptive Statistics",
    "Forecast"
])


# 5. Trang tổng quan
with tab1:
    render_overview()


# 6. Trang dữ liệu lịch sử
with tab2:
    render_historical_data()


# 7. Trang thống kê mô tả
with tab3:
    render_descriptive_statistics()


# 8. Trang dự báo
with tab4:
    render_forecasting()
