# app.py
import streamlit as st
from sections import home, dashboard, data_preparation

from utils.data_loader import load_data

st.set_page_config(page_title="French Colleges Data Explorer", layout="wide")

# ---------- Load and prepare data ----------
df_raw, df_prepared, df = load_data()

# ---------- UI Navigation ----------
page = st.sidebar.selectbox("Navigation", ["Home", "Dashboard", "Data Preparation"])

# ---------------- PAGE: Home ----------------
if page == "Home":
    home.show_page(df)

# ---------------- PAGE: Data Preparation ----------------
elif page == "Data Preparation":
    data_preparation.show_data_preparation(df, df_prepared, df_raw)
    
# ---------------- PAGE: Dashboard ----------------
else:  # page == "Dashboard"
    dashboard.show_dashboard(df)