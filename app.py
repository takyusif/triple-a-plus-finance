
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
    .stTabs [data-baseweb="tab-list"] {
        display: flex;
        width: 100%;
        gap: 0;
    }

    /* Chia đều chiều rộng cho 4 chức năng */
    .stTabs [data-baseweb="tab"] {
        flex: 1;
        justify-content: center;
        text-align: center;
        height: 50px;
        padding: 10px 8px;
    }

    /* Điều chỉnh kích thước chữ */
    .stTabs [data-baseweb="tab"] p {
        font-size: 16px;
        font-weight: 500;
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
