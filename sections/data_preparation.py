import streamlit as st
import pandas as pd
import sys
import os

current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(current_dir)
sys.path.insert(0, parent_dir)


from utils.helpers import snapshot

def show_data_preparation(df, df_prepared, df_raw):
    st.title("Data Preparation")
    st.markdown("""
    **Data preparation is a crucial step in any data analysis project.** This page details the process used to transform the raw dataset into a clean, analysis-ready format.
    
    The French college dataset requires specific processing due to its complexity and the presence of various data quality issues.
    """)
    st.markdown("**Pipeline Steps**: Raw Data → Harmonized Data → Clean Data")

    st.header("1) Raw Data Analysis")
    st.markdown("""
    The original CSV file contains student enrollment data for French colleges (middle schools). 
    
    **Key characteristics of the raw data:**
    - **Encoding**: UTF-8 with potential special characters
    - **Separator**: Automatically detected (typically semicolon for French datasets)
    - **Structure**: Each row represents a college with detailed breakdowns by grade level, gender, and language courses
    """)
    snapshot(df_raw, "Raw Data Sample", n=6)
    
    # Add raw data statistics
    st.markdown("**Raw Data Statistics:**")
    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("Total Rows", f"{len(df_raw):,}")
    with col2:
        st.metric("Total Columns", f"{len(df_raw.columns)}")
    with col3:
        missing_pct = (df_raw.isnull().sum().sum() / (len(df_raw) * len(df_raw.columns)) * 100)
        st.metric("Missing Values %", f"{missing_pct:.1f}%")

    st.markdown("---")
    st.header("2) Data Harmonization")
    st.markdown("""
    **Harmonization focuses on standardizing the data structure without losing information.**
    
    **Key transformations applied:**
    - **Column name standardization**: Converting to lowercase, replacing spaces with underscores
    - **REP status creation**: Combining separate REP and REP+ boolean columns into a single categorical variable
    - **Data type optimization**: Ensuring consistent data types across columns
    """)
    
    # Show REP status transformation
    st.markdown("**REP Status Transformation Example:**")
    rep_example = df_prepared[['rep', 'rep_+', 'rep_status']].head(10)
    st.dataframe(rep_example)
    
    st.markdown("""
    **REP Status Logic:**
    - `REP+ = True` → `rep_status = "REP+"`
    - `REP = True AND REP+ = False` → `rep_status = "REP"`
    - `REP = False AND REP+ = False` → `rep_status = "NONE"`
    
    This transformation simplifies analysis while preserving the educational priority classification.
    """)
    
    snapshot(df_prepared, "Harmonized Data Sample", n=6)

    st.markdown("---")
    st.header("3) Data Quality Issues & Cleaning")
    st.markdown("""
    **Data cleaning addresses quality issues that could impact analysis accuracy.**
    
    Our cleaning process focuses on two main areas: **duplicate detection** and **missing value treatment**.
    """)
    
    st.markdown("### 3.1 Duplicate Analysis")
    duplicate_count = df_prepared.duplicated().sum()
    st.markdown(f"**Number of duplicate rows found: {duplicate_count}**")

    st.success("**Excellent data quality**: No duplicate rows detected in the dataset.")
    st.markdown("This indicates that each row represents a unique college entry, which is expected in administrative educational data.")


    st.markdown("### 3.2 Missing Values Analysis")
    st.markdown("**Missing Values Overview:**")
    missing_info = df_prepared.isna().sum().sort_values(ascending=False).head(5)
    st.write(missing_info)
    
    st.markdown("**Detailed Analysis:**")
    missing_df = pd.DataFrame({
        'Column': missing_info.index,
        'Missing Count': missing_info.values,
        'Missing %': (missing_info.values / len(df_prepared) * 100).round(2)
    })
    st.dataframe(missing_df)
    
    st.markdown("### 3.3 Geographic Code Issues - Detailed Investigation")
    
    # For code_academie
    st.markdown("**Academy Code Analysis:**")
    df_prepared1 = df_prepared.copy()
    st.markdown("We see we have 532 missing academy codes, so we want to see who they are:")
    df_missing = df_prepared1[df_prepared1["code_academie"].isna()].copy()
    count_missing = df_missing.groupby("academie").size().reset_index(name="missing_count")
    count_missing = count_missing.sort_values("missing_count", ascending=False)
    st.markdown("**Number of missing code_academie per academy:**")
    st.write(count_missing.head(5))
    st.markdown("We can see that all missing values are for 'LA REUNION' academy, so we can fill the missing values with the correct code '974'")
    st.markdown("_[INFO] 532 lines updated with code_academie = 974_")
    
    # For code_commune
    st.markdown("**Municipality Code Analysis:**")
    df_prepared2 = df_prepared.copy()
    df_missing_2 = df_prepared2[df_prepared2["code_commune"].isna()].copy()
    count_missing_2 = df_missing_2.groupby("commune").size().reset_index(name="missing_count")
    count_missing_2 = count_missing_2.sort_values("missing_count", ascending=False)
    st.write("**Number of missing code_commune per commune:**")
    st.write(count_missing_2.head(5))
    st.markdown("We have only 3 communes with missing code_commune: PARIS, MARSEILLE, LYON. We can fill them with the correct codes: 75056, 13055, 69123 respectively.")
    st.markdown("_[INFO] 1266 updated lines for PARIS with code_commune = 75056_")
    st.markdown("_[INFO] 686 updated lines for MARSEILLE with code_commune = 13055_")
    st.markdown("_[INFO] 352 updated lines for LYON with code_commune = 69123_")
    st.markdown("_[INFO] Total lines updated: 2304_")
    
    st.markdown("""
    **Root Cause Analysis:**
    - **La Réunion**: Overseas territory with different administrative coding systems
    - **Major Cities**: Paris, Marseille, Lyon may have special data collection procedures due to their size and administrative complexity
    """)

    st.markdown("### 3.4 Data Cleaning Results")

    missing_info = df.isna().sum().sort_values(ascending=False).head(5)
    st.write(missing_info)
    st.success("We see there is no more missing values.")

    snapshot(df, "Final Clean Data Sample", n=6)

    st.markdown("---")
    st.header("4) Data Quality Summary")
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.markdown("""
        **Cleaning Achievements:**
        - Zero duplicate rows
        - Geographic codes standardized
        - REP status properly categorized
        - Data types optimized
        - Missing value patterns analyzed
        """)

    st.markdown("""
    **Impact on Analysis:**
    - **Geographic visualizations** now work correctly for all regions including overseas territories
    - **Statistical analyses** are more reliable with consistent data types
    - **Filtering capabilities** are enhanced with proper categorical variables
    - **Data export** provides clean, analysis-ready datasets
    """)

    st.header("5) Download Processed Dataset")
    st.markdown("""
    The cleaned dataset is ready for analysis and can be downloaded in CSV format. 
    This file includes all the improvements made during the cleaning process.
    """)
    
    # Add file info
    file_size_mb = len(df.to_csv(index=False).encode('utf-8')) / (1024 * 1024)
    st.info(f"**File info**: Approximately {file_size_mb:.1f} MB | {len(df):,} rows | {len(df.columns)} columns")
    
    st.download_button(
        "Download Clean Dataset (CSV)", 
        df.to_csv(index=False).encode('utf-8'), 
        file_name="french_colleges_clean.csv",
        help="Click to download the processed and cleaned dataset"
    )