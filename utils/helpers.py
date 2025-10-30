import streamlit as st
import pandas as pd
import unicodedata
import re

def snapshot(df, title="Overview", n=5):
    st.subheader(title)
    st.write(f"Shape: {df.shape}")
    st.dataframe(df.head(n))

def _safe_slider(label, min_v, max_v, default, key=None, **kwargs):
    """Safe slider that always shows a control to avoid Streamlit min==max error"""
    min_v, max_v = int(min_v), int(max_v)
    if max_v < 1:
        return 0
    if max_v > min_v:
        default = max(min_v, min(int(default), max_v))
        return st.slider(label, min_v, max_v, default, key=key, **kwargs) if key else st.slider(label, min_v, max_v, default, **kwargs)
    # Single choice -> selectbox
    choice = int(max_v)
    sel_key = (key + "_single") if key else None
    return st.selectbox(label, [choice], index=0, key=sel_key)

def _chart_h(n_rows, min_height=220, row_height=30):
    """Ensure reasonable minimum chart height"""
    n = max(1, int(n_rows) if n_rows is not None else 1)
    return max(min_height, row_height * n)

def normalize_acad(text):
    """Normalize academy names for geojson matching"""
    if not isinstance(text, str):
        return ""
    txt = text.strip().upper()
    txt = ''.join(c for c in unicodedata.normalize('NFD', txt) if unicodedata.category(c) != 'Mn')
    txt = re.sub(r'[^A-Z0-9 ]', '', txt)
    txt = re.sub(r'\bACADEMIE\b', '', txt)
    txt = re.sub(r'\bDE\b', '', txt)
    return txt.strip()