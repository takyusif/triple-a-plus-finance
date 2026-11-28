
import streamlit as st

from views.overview import render_overview

from views.historical_data import (
    render_historical_data
)

from views.descriptive_statistics import (
    render_descriptive_statistics
)

from views.forecasting import (
    render_forecasting
)


# 1. Cau hinh website
st.set_page_config(
    page_title="Triple A Plus Finance",
    page_icon="📈",
    layout="wide"
)

# 2. Tieu de website
st.title("Triple A Plus Finance")
st.caption("Stock Analysis & Forecasting")

# 3. Thanh dieu huong
tab1, tab2, tab3, tab4 = st.tabs([
    "Overview",
    "Historical Data",
    "Descriptive Statistics",
    "Forecast"
])

# 4. Trang tong quan
with tab1:
    render_overview()

# 5. Trang du lieu lich su
with tab2:
    render_historical_data()

# 6. Trang thong ke mo ta
with tab3:
    render_descriptive_statistics()

# 7. Trang du bao
with tab4:
    render_forecasting()
