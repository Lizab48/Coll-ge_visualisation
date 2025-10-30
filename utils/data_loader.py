import streamlit as st
import os
import sys

# Add current directory to path to ensure local imports work
current_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, current_dir)

# Import specific functions from local files
from prep import prepare_df, clean_df
from io_file import read_raw_csv


@st.cache_data(show_spinner=True)
def load_data(path="data/fr-en-college-effectifs-niveau-sexe-lv.csv"):
    """Load and prepare all datasets"""
    df_raw = read_raw_csv(path)
    df_prepared = prepare_df(df_raw)
    df_clean = clean_df(df_prepared)
    
    # Fix types for PyArrow/Streamlit compatibility
    geo_cols = ["code_academie", "code_commune", "code_departement", "code_region_insee"]
    for _col in geo_cols:
        if _col in df_clean.columns:
            df_clean[_col] = df_clean[_col].fillna("").astype(str)
    
    return df_raw, df_prepared, df_clean