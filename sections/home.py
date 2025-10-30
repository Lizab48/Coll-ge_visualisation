import streamlit as st
import pandas as pd

def show_page(df):
    st.title("Exploration and Analysis of French Colleges")
    st.caption("Source: Student numbers by establishment — data.gouv.fr — Open License 2.0 - https://www.data.gouv.fr/datasets/effectifs-deleves-par-niveau-sexe-langues-vivantes-1-et-2-les-plus-frequentes-par-college-date-dobservation-au-debut-du-mois-doctobre-chaque-annee/")

    st.markdown("""
    **This site allows you to find colleges that best match your criteria.**

    - You will discover a global analysis with charts.
                
    - You can filter institutions by location, type of education, size, status and other characteristics. Easily compare results through interactive charts according to different geographic levels.

    - Export the list of institutions with all their information to retrieve those that meet your filters.
                
    **Explore, compare and identify colleges according to your needs in just a few clicks.**

    ---

    ### Questions you can explore

    **Geography**: Find the number of establishments by sector, academy or region.
                
    **Specialty**: Public/private distribution, location of REP and REP+ establishments, and SEGPA and ULIS programs.
                
    **Diversity**: Variations in language learning across territories.
                
    **Demographics**: Proportion of establishments, number of students, differences between girls/boys by level and geographic area.
                
    **Geographic levels**: Analyze all this information according to different levels: region, academy, department.
                
    **Tip**: Use the filters in the side panel to refine your search and explore the visualizations to identify the institutions that interest you.
    """)

    st.markdown("---")
    # Quick statistics on the home page
    st.subheader("Data Overview ")
    col1, col2, col3, col4, col5 = st.columns(5)
    
    with col1:
        total_students = int(df["nombre_eleves_total"].sum()) if "nombre_eleves_total" in df.columns else 0
        st.metric("Total Students", f"{total_students:,}")
    
    with col2:
        total_colleges = len(df)
        st.metric("Number of Colleges", f"{total_colleges:,}")
    
    with col3:
        total_academies = int(df["academie"].nunique()) if "academie" in df.columns else 0
        st.metric("Academies", f"{total_academies}")
    
    with col4:
        total_departments = int(df["departement"].nunique()) if "departement" in df.columns else 0
        st.metric("Departments", f"{total_departments}")
    
    with col5:
        # Calculate private colleges proportion
        if "secteur" in df.columns:
            s = df["secteur"].astype(str).str.strip().str.lower()
            is_private = s.str.contains("priv", na=False)
        else:
            s = df.get("denomination_principale", pd.Series([""] * len(df), index=df.index)).astype(str).str.lower()
            is_private = s.str.contains("priv", na=False)
        
        private_count = int(is_private.sum())
        total_entries = len(df)
        private_pct = (private_count / total_entries * 100) if total_entries > 0 else 0
        
        st.metric("Private Colleges", f"{private_pct:.1f}%")

    st.markdown("---")
    # Navigation buttons to other pages
    st.subheader("Start Your Exploration")
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.markdown("""
        ### Interactive Dashboard
        Explore data with interactive charts, maps and advanced filters.
        
        **Features:**
        - Interactive geographic maps
        - Filters by academy, department, municipality
        - Comparative charts
        - Detailed analysis by geographic levels
        - Filtered data export
                    
        **Use the navigation in the sidebar to access the Dashboard!**
        """)
    
    with col2:
        st.markdown("""
        ### Data Preparation
        Discover how the data was cleaned and prepared for analysis.
        
        **Content:**
        - Raw data vs cleaned data
        - Missing values processing
        - Column harmonization
        - Data quality validation
                    
        **Use the navigation in the sidebar to access Data Preparation!**
        """)
