import streamlit as st
import pandas as pd
import altair as alt
import sys
import os
current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(current_dir)
sys.path.insert(0, parent_dir)

from utils.helpers import snapshot, _safe_slider, _chart_h, normalize_acad
from utils.map_utils import (
    load_geojson,
    compute_counts,
    add_counts_to_geojson_by_key,
    build_pydeck_geojson_layer,
    normalize_name
)


def show_dashboard(df):
    st.title("Interactive Dashboard")
    
    # Introduction narrative
    st.markdown("""
    ### Welcome to the French College Data Explorer
    
    This interactive dashboard tells the **French middle schools (collèges)** through comprehensive data analysis. 
    Each visualization reveals different aspects of the educational landscape, from geographic distribution to student demographics 
    and educational priorities.
    
    **How to use:** Adjust the filters in the sidebar to explore different scenarios and discover insights specific to your interests.
    """)
    
    # -----------------------
    # 1) SIDEBAR FILTERS
    # -----------------------
    st.sidebar.header("Filters")
    years = sorted(df["rentree_scolaire"].unique().tolist())
    sel_year = st.sidebar.selectbox("School Year", years, index=len(years)-1)
    
    niveaux = st.sidebar.multiselect("Grades", ["6eme","5eme","4eme","3eme"], default=["6eme","5eme","4eme","3eme"])
    sel_rep = st.sidebar.selectbox("REP Status", ["ALL","REP","REP+"], index=0)
    sel_type_etab = st.sidebar.selectbox("School Type", ["All", "COLLEGE", "COLLEGE PRIVE"], index=0)

    # Geography section
    st.sidebar.header("Geography")
    academies = ["All"] + sorted(df["academie"].cat.categories.tolist()) if "academie" in df.columns else ["All"]
    sel_acad = st.sidebar.multiselect("Academy(ies)", academies, default=["All"])

    # Region selector (dependent on academy)
    region_base = df[df["academie"].isin(sel_acad)] if sel_acad and "All" not in sel_acad and "academie" in df.columns else df
    region_opts = ["All"] + sorted(region_base["region_academique"].dropna().astype(str).unique().tolist()) if "region_academique" in region_base.columns else ["All"]
    sel_region = st.sidebar.multiselect("Region(s)", region_opts, default=["All"])

    # Department selector (dependent on region/academy)
    dept_base = df
    if sel_region and "All" not in sel_region and "region_academique" in df.columns:
        dept_base = df[df["region_academique"].astype(str).isin(sel_region)]
    elif sel_acad and "All" not in sel_acad and "academie" in df.columns:
        dept_base = df[df["academie"].isin(sel_acad)]
    
    dept_opts = ["All"] + sorted(dept_base["departement"].dropna().astype(str).unique().tolist()) if "departement" in dept_base.columns else ["All"]
    sel_dept = st.sidebar.multiselect("Department(s)", dept_opts, default=["All"])

    # -----------------------
    # 2) APPLY FILTERS -> dff
    # -----------------------
    dff = df[df["rentree_scolaire"] == sel_year].copy()
    
    # Apply filters
    if sel_acad and "All" not in sel_acad:
        dff = dff[dff["academie"].isin(sel_acad)]
    if sel_region and "All" not in sel_region and "region_academique" in dff.columns:
        dff = dff[dff["region_academique"].astype(str).isin(sel_region)]
    if sel_dept and "All" not in sel_dept and "departement" in dff.columns:
        dff = dff[dff["departement"].astype(str).isin(sel_dept)]
    
    if "REP" in sel_rep and "REP+" not in sel_rep:
        dff = dff[dff["rep_status"] == "REP"]
    elif "REP+" in sel_rep and "REP" not in sel_rep:
        dff = dff[dff["rep_status"] == "REP+"]

    if sel_type_etab != "All" and "denomination_principale" in dff.columns:
        if sel_type_etab == "COLLEGE PRIVE":
            dff = dff[dff["denomination_principale"].str.contains("COLLEGE PRIVE", case=False, na=False)]
        else:
            mask_college = dff["denomination_principale"].str.contains("COLLEGE", case=False, na=False)
            mask_prive = dff["denomination_principale"].str.contains("PRIVE", case=False, na=False)
            dff = dff[mask_college & ~mask_prive]

    # Ensure region_academique exists for filtered df
    try:
        if "academie" in dff.columns:
            if "academie_norm_for_map" not in dff.columns:
                dff["academie_norm_for_map"] = dff["academie"].astype(str).fillna("").map(
                    lambda v: normalize_name(v) if callable(normalize_name) else v.strip().upper()
                )
            dff["region_academique"] = dff.get("region_academique", pd.Series([""] * len(dff), index=dff.index))
            dff["region_academique"] = dff["region_academique"].replace("", pd.NA)
            dff["region_academique"] = dff["region_academique"].fillna(dff["academie_norm_for_map"].map(acad_to_region))
            dff["region_academique"] = dff["region_academique"].fillna("").astype(str)
    except NameError:
        pass

    # -----------------------
    # 3) KPIs
    # -----------------------
    st.subheader("Key Performance Indicators")
    
    st.markdown("""
    **Starting with the big picture:** These key metrics give us an immediate overview of the scope and scale of our filtered data. 
    They provide essential context for interpreting all subsequent visualizations.
    """)
    
    total_eleves_filtre = int(dff["nombre_eleves_total"].sum()) if "nombre_eleves_total" in dff.columns else 0
    n_colleges_filtre = len(dff)
    
    # Calculate average students per college
    avg_students_per_college = (total_eleves_filtre / n_colleges_filtre) if n_colleges_filtre > 0 else 0
    
    c1, c2, c3 = st.columns(3)
    c1.metric("Students", f"{total_eleves_filtre:,}")
    c2.metric("Colleges", f"{n_colleges_filtre:,}")
    c3.metric("Avg Students/College", f"{avg_students_per_college:.0f}")

    st.markdown("""
    **What these numbers tell us:**
    - **Scale of Education**: The total number of students shows the magnitude of France's middle school system
    - **Infrastructure**: The number of colleges indicates the educational infrastructure density
    - **Efficiency**: Average students per college helps assess resource allocation and school sizes
    
    *These metrics change dynamically with your filters, allowing you to compare different regions, sectors, or time periods.*
    """)

    st.markdown("---")

    # -----------------------
    # 4) MAP + GEOGRAPHIC BAR CHART
    # -----------------------
    st.header("Geographic Distribution, Where Are the Schools?")
    
    st.markdown("""
    **The geography of education matters.** This interactive map reveals how educational institutions are distributed across France, 
    highlighting regional disparities and concentration patterns.
    
    **Why this matters:**
    - **Educational Access**: Dense areas indicate better accessibility for students
    - **Regional Planning**: Sparse areas might need additional infrastructure
    - **Urban vs Rural**: Reveals the urban-rural educational divide
                
    You can view variations in concentration using colours. 
    By hovering your mouse over the map, you will obtain additional information such as the name of the area and the exact number of establishments.   
    It is also possible to modify the areas on the map by region, department or academy for a more accurate analysis.
    """)
    
    level = st.selectbox("Geographic level for the map", ["department", "region", "academy"], index=1)

    source_df = dff.copy()

    # Prepare data based on level
    if level == "department":
        if "code_departement" in source_df.columns:
            source_df["code_departement"] = source_df["code_departement"].astype(str).str.zfill(2)
        counts = compute_counts(source_df, level="departement")
        geo_path, geo_key = "data/geo/departements.geojson", "code"
        name_col = "departement" if "departement" in source_df.columns else "code_departement"
    elif level == "region":
        if "code_region_insee" in source_df.columns:
            source_df["code_region_insee"] = source_df["code_region_insee"].astype(str).str.zfill(2)
        counts = compute_counts(source_df, level="region")
        geo_path, geo_key = "data/geo/regions.geojson", "code"
        name_col = next((c for c in ["region_academique", "region", "code_region_insee"] if c in source_df.columns), None)
    else:  # academy
        source_df["academie_norm"] = source_df["academie"].astype(str).fillna("").apply(normalize_acad)
        counts = source_df["academie_norm"].value_counts().to_dict()
        geo_path, geo_key = "data/geo/academies.geojson", "nom_norm"
        name_col = "academie"

    # Load and process geojson
    try:
        gj = load_geojson(geo_path)
        if level == "academy":
            for fe in gj.get("features", []):
                props = fe.get("properties", {}) or {}
                rawname = props.get("name", "") or props.get("nom", "") or props.get("libelle", "")
                props["nom"] = rawname
                props["nom_norm"] = normalize_acad(rawname)
                fe["properties"] = props

        gj2 = add_counts_to_geojson_by_key(gj, counts, geo_key=geo_key)
        tooltip = {"html": "<b>{nom}</b><br/>Establishments: {count}", "style": {"backgroundColor": "white", "color": "black"}}
        deck = build_pydeck_geojson_layer(gj2, zoom=5.2, tooltip=tooltip)
        st.pydeck_chart(deck)
    except FileNotFoundError as e:
        st.error(str(e))
        gj2 = None

    # Bar chart
    topn = st.slider(f"Top N {level}", 5, 30, 10)
    
    if name_col and name_col in source_df.columns:
        tmp = source_df[[name_col]].dropna().copy()
        tmp[name_col] = tmp[name_col].astype(str).str.strip()
        counts_df = tmp.groupby(name_col, observed=False).size().reset_index(name="count")
        counts_df = counts_df.sort_values("count", ascending=False).head(topn)
        counts_df.columns = ["label", "count"]
    else:
        counts_df = pd.Series(counts).sort_values(ascending=False).head(topn).reset_index()
        counts_df.columns = [level, "count"]
        counts_df[level] = counts_df[level].astype(str)
        
        # Try to build mapping from geojson
        code_to_label = {}
        if gj2 is not None:
            for fe in gj2.get("features", []):
                props = fe.get("properties", {}) or {}
                key_val = props.get(geo_key) or props.get("code") or props.get("id")
                if key_val:
                    k = str(key_val).strip()
                    label = props.get("nom") or props.get("name") or props.get("libelle") or k
                    code_to_label[k] = label
        counts_df["label"] = counts_df[level].map(lambda v: code_to_label.get(str(v), str(v)))

    counts_df = counts_df.dropna(subset=["label"]).copy()
    counts_df["count"] = counts_df["count"].astype(int)
    counts_df = counts_df.sort_values("count", ascending=False).head(topn)

    bar = alt.Chart(counts_df).mark_bar().encode(
        x=alt.X("count:Q", title="Number of establishments"),
        y=alt.Y("label:N", sort="-x", title=level.capitalize()),
        tooltip=[alt.Tooltip("label:N", title=level.capitalize()), "count"]
    ).properties(height=350)
    st.altair_chart(bar, use_container_width=True)

    st.markdown("""
    **Geographic Insights:**


    The different levels of view reveal distinct trends:

    **Regions:** Île-de-France has the highest number of establishments due to its high population density. The second most densely populated region is Auvergne-Rhône-Alpes.

    **Departments:** At this level, it is not the departments of Île-de-France that dominate. The Nord department has the highest number of establishments, as the other Hauts-de-France departments have fewer schools, which reduces the regional total.

    **Academies:** The distribution is much more heterogeneous, with less marked differences. However, the Limoges academy stands out with a very low number of establishments, illustrating a veritable educational desert.
    """)

    st.markdown("---")

    # -----------------------
    # 5) TOP 10 ACADEMIES
    # -----------------------
    st.subheader("🏆 Educational Powerhouses - Top Academies by Student Population")
    
    st.markdown("""
    **Academic regions form the basis of French education.** This ranking reveals which academies serve the most students, 
    often correlating with population density and economic activity.
    
    **Factors that may determine this ranking:**
    - **Demographics**: Large urban areas naturally have more students
    - **Migration patterns**: Growing regions attract families and students
    - **Economic zones**: Business centers often have larger educational needs
    """)

    if "academie" in dff.columns:
        by_ac = (dff.groupby("academie", observed=False)["nombre_eleves_total"].sum()
                .reset_index().sort_values("nombre_eleves_total", ascending=False))
        
        # Only keep academies with students (avoid empty rows)
        by_ac = by_ac[by_ac["nombre_eleves_total"] > 0]
        
        # Limit to available academies (max 10)
        n_academies = min(10, len(by_ac))
        by_ac = by_ac.head(n_academies)
        
        if by_ac.empty:
            st.info("No academy data available for the current filters.")
        else:
            st.markdown(f"**Showing top {n_academies} academies by student count**")
            chart_ac = alt.Chart(by_ac).mark_bar().encode(
                x="nombre_eleves_total:Q", 
                y=alt.Y("academie:N", sort="-x"), 
                tooltip=["academie","nombre_eleves_total"]
            ).properties(height=max(250, n_academies * 25))  # Adjust height based on number of academies
            st.altair_chart(chart_ac, use_container_width=True)
    else:
        st.info("No 'academy' column for this chart.")

    st.markdown("""
    It is worth noting that the Versailles and Créteil education authorities have the highest number of pupils. However, they do not have a particularly large number of schools. This is due to the high population density in these areas, meaning that secondary schools are larger in order to meet educational needs.

    **Key points:**

    - Highly populated academies have to manage overcrowded schools, increased competition for resources and a very diverse student population.

    - Smaller academies sometimes offer more personalised support, but have fewer specialised programmes.

    - Regional specialisation may arise depending on local industries and cultural factors.""")

    st.markdown("---")

    # -----------------------
    # 6) DISTRIBUTIONS & SMALL STRUCTURES
    # -----------------------
    st.subheader("School Sizes: The Diversity of Educational Structures")
    
    st.markdown("""
    **Not all schools are created equal.**  As we have seen above, a large population has a significant impact on the size of a school and therefore has a considerable impact on the educational experience, whether in terms of teacher/pupil ratios, the programmes offered or social dynamics.
    
    **Why is size important?**
    - **Small schools (< 200 students)**: Often offer personalized attention but fewer specialized courses
    - **Medium schools (200-600 students)**: Usually provide balanced resources and community feel
    - **Large schools (> 600 students)**: Can offer diverse programs but may face overcrowding challenges
    """)

    max_size = 1100
    small = dff[dff["nombre_eleves_total"].notna() & (dff["nombre_eleves_total"] <= max_size)].copy()
    
    if small.empty:
        st.info(f"No establishment with ≤ {max_size} students for the current filters.")
    else:
        hist = alt.Chart(small).mark_bar().encode(
            x=alt.X("nombre_eleves_total:Q", bin=alt.Bin(extent=[0, max_size], step=25), 
                   title=f"Size (students) — 0 to {max_size}"),
            y=alt.Y("count()", title="Number of establishments"),
            tooltip=[alt.Tooltip("count()", title="Establishments")]
        ).properties(height=250)
        st.altair_chart(hist, use_container_width=True)
    st.markdown("""We note that the distribution of the number of students follows a Gaussian curve with an average of 450 students. However, we note a peak in establishments with between 0 and 50 students, which seems strange. """)
    st.markdown("Very Small Schools (< 50 students)")
    if "nombre_eleves_total" in dff.columns:
        small_estab = dff[dff["nombre_eleves_total"].fillna(0) < 50].copy()
        if small_estab.empty:
            st.info("No establishment with less than 50 students for current filters.")
        else:
            display_cols = ["denomination_principale", "academie", "departement", "commune", "nombre_eleves_total", "rep_status"]
            display_cols = [c for c in display_cols if c in small_estab.columns]
            st.dataframe(small_estab[display_cols].sort_values("nombre_eleves_total").reset_index(drop=True))

    st.markdown("""
    **These establishments are mainly located in remote areas such as islands, or are private or professional establishments.
    This may be due to an error in the data, but also to very specific classes that are only open to certain students, such as highly specialised courses, which would explain the low number of students.
    """)

    st.markdown("---")

    # -----------------------
    # 7) PUBLIC / PRIVATE
    # -----------------------
    st.subheader("Public vs Private:  The Two Pillars of French Education")
    
    st.markdown("""
    France has a dual education system in which public and private institutions coexist, each responding to different educational philosophies and family preferences.

    **Public schools:** state-funded, secular, free for families
    **Private schools:** often religious, fee-paying, may offer alternative teaching methods
    It should be noted that, in general, there are more public than private institutions, with a ratio of almost 3 to 4.
    
    However, there are regional variations, with some regions having a stronger tradition of private schools.           
                """)

    # Determine public/private status
    if "secteur" in dff.columns:
        s = dff["secteur"].astype(str).str.strip().str.lower()
        label_series = s.map(lambda v: "Private" if "priv" in v else "Public")
    else:
        s = dff.get("denomination_principale", pd.Series([""] * len(dff), index=dff.index)).astype(str).str.lower()
        label_series = s.map(lambda v: "Private" if "priv" in v else "Public")

    counts = label_series.value_counts().reindex(["Public", "Private"], fill_value=0)
    pie_df = pd.DataFrame({"status": counts.index, "count": counts.values})
    total = int(pie_df["count"].sum())
    pie_df["pct"] = (pie_df["count"] / total * 100).round(1) if total > 0 else 0

    c1, c2 = st.columns(2)
    c1.metric("Total Establishments", total)
    c2.metric("Private (%)", f"{int(counts.get('Private', 0))} ({counts.get('Private', 0) / total * 100:.1f}%)" if total>0 else "0")
    
    pie_chart = alt.Chart(pie_df).mark_arc().encode(
        theta=alt.Theta("count:Q"),
        color=alt.Color("status:N", scale=alt.Scale(domain=["Public", "Private"], range=["#1f77b4", "#ff7f0e"])),
        tooltip=[alt.Tooltip("status:N", title="Status"), alt.Tooltip("count:Q", title="Establishments"), alt.Tooltip("pct:Q", title="%")]
    ).properties(height=300)
    st.altair_chart(pie_chart, use_container_width=True)

    # Public/Private by geographic level
    st.markdown("**Public / Private proportion by geographic level**")
    geo_level_pub = st.selectbox(
        "Choose geographic level for Public/Private",
        ["region_academique", "academie", "departement"],
        index=1,
        key="geo_level_pub"
    )

    # Find effective column
    geo_col_map = {
        "region_academique": ["region_academique", "region", "code_region_insee"],
        "academie": ["academie", "academie_norm"],
        "departement": ["departement", "code_departement"],
        "commune": ["commune", "code_commune"]
    }
    geo_col = next((c for c in geo_col_map[geo_level_pub] if c in dff.columns), None)

    if geo_col is None:
        st.info(f"No geographic column available for '{geo_level_pub}'.")
    else:
        tmp = dff[[geo_col]].copy()
        tmp[geo_col] = tmp[geo_col].astype(str).fillna("").str.strip()
        tmp["sector_norm"] = label_series.values

        pivot = tmp.groupby([geo_col, "sector_norm"], observed=False).size().unstack(fill_value=0)
        for c in ["Public", "Private"]:
            if c not in pivot.columns:
                pivot[c] = 0
        pivot["total"] = pivot["Public"] + pivot["Private"]
        pivot = pivot[pivot["total"] > 0].copy()
        
        if pivot.empty:
            st.info(f"No data for {geo_level_pub}.")
        else:
            max_z = max(1, pivot.shape[0])
            topn_geo_pub = _safe_slider(
                f"Number of {geo_level_pub}s to display (Public/Private)",
                1, min(50, max_z), min(10, max_z), key="pub_topn"
            )
            sel = pivot.sort_values("total", ascending=False).head(topn_geo_pub).reset_index()
            sel["private_pct"] = (sel["Private"] / sel["total"]).fillna(0)
            order_by_private = sel.sort_values("private_pct", ascending=False)[geo_level_pub].astype(str).tolist()

            long = sel.melt(id_vars=[geo_col, "total", "private_pct"], value_vars=["Public", "Private"], 
                          var_name="status", value_name="count")
            long["pct"] = (long["count"] / long["total"] * 100).round(1)

            h = _chart_h(len(order_by_private))
            chart_pub = alt.Chart(long).mark_bar().encode(
                y=alt.Y(f"{geo_col}:N", sort=order_by_private, title=geo_level_pub.replace("_", " ").capitalize()),
                x=alt.X("count:Q", stack="normalize", title="Proportion"),
                color=alt.Color("status:N", scale=alt.Scale(domain=["Public", "Private"], range=["#1f77b4", "#ff7f0e"])),
                tooltip=[
                    alt.Tooltip(f"{geo_col}:N", title=geo_level_pub.replace("_", " ").capitalize()),
                    alt.Tooltip("status:N", title="Status"),
                    alt.Tooltip("count:Q", title="Establishments"),
                    alt.Tooltip("pct:Q", title="%"),
                    alt.Tooltip("private_pct:Q", title="% Private (zone)")
                ]
            ).properties(height=h)
            st.altair_chart(chart_pub, use_container_width=True)

    st.markdown("""
    It is noticeable that it is mainly in the regions of Brittany and the Pays de la Loire that the highest number of private schools are found.
    **Regional patterns tell stories:**
    - **High private percentages** often indicate historical religious influence or parental choice availability
    - **Predominantly public areas** may reflect economic factors or strong secular traditions
    - **Mixed regions** show healthy educational competition and diversity
    """)

    st.markdown("---")

    # -----------------------
    # 8) REP / REP+ / NON-REP
    # -----------------------
    if "rep_status" in dff.columns:
        st.subheader("Educational Priority Networks - Addressing Inequality")
        
        st.markdown("""
        **France's answer to educational inequality.** REP (Réseau d'Éducation Prioritaire) and REP+ programs provide 
        additional resources to schools serving disadvantaged communities.
        
        - **REP+**: Highest priority schools in the most challenging socio-economic contexts
        - **REP**: Medium priority schools needing additional support
        - **NON-REP**: Standard schools without special priority status
        
        In practical terms, this means that priority schools receive additional funding, smaller class sizes and specialised support programmes. This can be beneficial if your child is struggling. However, these establishments are few and far between, with only 9% of REP and 4.5% of REP+ schools in the whole of France. It is therefore important to be able to identify them. If you are interested, you can use the filter provided.""")

        rep_series = dff["rep_status"]
        if isinstance(rep_series.dtype, pd.CategoricalDtype):
            rep_series = rep_series.astype(object)
        rep_group = rep_series.fillna("").astype(str).map(
            lambda s: "REP+" if s == "REP+" else ("REP" if s == "REP" else "NON-REP")
        )
        order = ["REP+", "REP", "NON-REP"]
        global_counts = rep_group.value_counts().reindex(order, fill_value=0)
        glob_df = pd.DataFrame({"status": global_counts.index, "count": global_counts.values})
        total_glob = int(glob_df["count"].sum())
        glob_df["pct"] = (glob_df["count"] / total_glob * 100).round(1) if total_glob > 0 else 0
        
        donut = alt.Chart(glob_df).mark_arc().encode(
            theta=alt.Theta("count:Q"),
            color=alt.Color("status:N", scale=alt.Scale(domain=order, range=["#d62728", "#ff7f0e", "#7f7f7f"])),
            tooltip=[alt.Tooltip("status:N", title="Status"), alt.Tooltip("count:Q", title="Establishments"), alt.Tooltip("pct:Q", title="%")]
        ).properties(width=300, height=300)
        
        c1, c2 = st.columns([1, 2])
        c1.altair_chart(donut, use_container_width=True)
        c2.markdown(f"**Total establishments (filtered)**: {total_glob:,}")
        for _, r in glob_df.iterrows():
            cnt = int(r["count"]) if pd.notnull(r["count"]) else 0
            pct = r["pct"] if pd.notnull(r["pct"]) else 0
            c2.markdown(f"- **{r['status']}**: {cnt:,} ({pct}%)")

        # By geographic level
        geo_level_rep = st.selectbox(
            "Choose geographic level",
            ["region_academique", "academie", "departement"],
            index=0, key="geo_level_rep"
        )

        if geo_level_rep in dff.columns:
            df_rep = dff.assign(rep_group=rep_group)
            pivot = df_rep.groupby([geo_level_rep, "rep_group"], observed=False).size().unstack(fill_value=0)
            
            for col in order:
                if col not in pivot.columns:
                    pivot[col] = 0

            pivot["total"] = pivot[order].sum(axis=1)
            pivot = pivot[pivot["total"] > 0].copy()
            pivot["rep_sum"] = pivot["REP+"] + pivot["REP"]
            pivot["rep_pct"] = (pivot["rep_sum"] / pivot["total"] * 100).round(2)
            pivot["nonrep_pct"] = (pivot["NON-REP"] / pivot["total"] * 100).round(2)
            pivot["diff_pct"] = (pivot["rep_pct"] - pivot["nonrep_pct"]).abs().round(2)
            
            max_z = max(1, pivot.shape[0])
            topn_geo = _safe_slider(f"Number of {geo_level_rep}s to display (REP)", 1, min(100, max_z), min(10, max_z), key="rep_topn")
            
            sel = pivot.sort_values("rep_pct", ascending=False).head(topn_geo).reset_index()
            order_by_nonrep = sel.sort_values("nonrep_pct", ascending=True)[geo_level_rep].astype(str).tolist()

            long = sel.melt(id_vars=[geo_level_rep, "total", "rep_pct", "nonrep_pct", "diff_pct"], 
                          value_vars=order, var_name="status", value_name="count")
            long["pct"] = (long["count"] / long["total"] * 100).round(1)
            
            h_rep = _chart_h(min(sel.shape[0], topn_geo))
            chart_geo_rep = alt.Chart(long).mark_bar().encode(
                y=alt.Y(f"{geo_level_rep}:N", sort=order_by_nonrep, title=geo_level_rep.capitalize()),
                x=alt.X("count:Q", stack="normalize", title="Proportion"),
                color=alt.Color("status:N", scale=alt.Scale(domain=order, range=["#d62728", "#ff7f0e", "#7f7f7f"]), title="Status"),
                tooltip=[
                    alt.Tooltip(f"{geo_level_rep}:N", title=geo_level_rep.capitalize()),
                    alt.Tooltip("status:N", title="Status"),
                    alt.Tooltip("count:Q", title="Establishments"),
                    alt.Tooltip("pct:Q", title="%"),
                    alt.Tooltip("rep_pct:Q", title="% REP+REP"),
                    alt.Tooltip("nonrep_pct:Q", title="% NON-REP"),
                    alt.Tooltip("diff_pct:Q", title="Difference (% REP vs NON-REP)")
                ]
            ).properties(height=h_rep)
            st.subheader(f"REP / REP+ / NON-REP proportion by {geo_level_rep}")
            st.altair_chart(chart_geo_rep, use_container_width=True)

    st.markdown("""
    **Geographical patterns reveal social geography:**

    We can see that the five areas with the most of these establishments are the French islands: Mayotte with 95%, French Guiana with 80%, Réunion, Martinique and Corsica. These areas are different from those in mainland France; they have fewer pupils and living conditions are different, which explains this distribution. In the regions of France, the figure is closer to 10%. We also note that in French Guiana, these establishments are exclusively REP+, there are no REP establishments, and they represent 80%.
    **More generally: **
    REP+ concentrations often mark urban areas facing socio-economic challenges.
    The distribution of REPs shows that larger areas need assistance.
    Regional disparities reflect the diversity of the French economic and social landscape.

    This can also be explained by political implications: these patterns guide the allocation of public resources and government intervention strategies.""")

    st.markdown("---")

    # -----------------------
    # 9) GENDER
    # -----------------------
    st.subheader("Gender Balance : Boys and Girls in French Education")
    
    st.markdown("""
    **Educational equality starts with balanced representation.** The gender distribution in schools reflects broader 
    demographic patterns and can indicate potential educational disparities.
    
    - **Balanced distribution** (close to 50/50) suggests healthy demographic patterns
    - **Significant imbalances** might indicate regional demographic shifts or selective migration
    - **Geographic variations** can reveal local population dynamics

    In general, there is a balanced distribution with 49% girls and 51% boys.
    """)

    gender_cols = {
        "6eme": ("6eme_filles", "6emes_garcons"),
        "5eme": ("5eme_filles", "5emes_garcons"),
        "4eme": ("4eme_filles", "4emes_garcons"),
        "3eme": ("3eme_filles", "3emes_garcons"),
    }

    sum_filles = sum(int(dff[c].sum()) for lvl in niveaux 
                    for c in ([gender_cols[lvl][0]] if lvl in gender_cols and gender_cols[lvl][0] in dff.columns else []))
    sum_garcons = sum(int(dff[c].sum()) for lvl in niveaux 
                     for c in ([gender_cols[lvl][1]] if lvl in gender_cols and gender_cols[lvl][1] in dff.columns else []))
    total_gender = sum_filles + sum_garcons

    if total_gender == 0:
        st.info("No girls/boys data available for the selected grades.")
    else:
        gender_df = pd.DataFrame([{"gender": "Girls", "count": sum_filles}, {"gender": "Boys", "count": sum_garcons}])
        gender_df["pct"] = (gender_df["count"] / gender_df["count"].sum() * 100).round(1)
        
        pie = alt.Chart(gender_df).mark_arc().encode(
            theta=alt.Theta("count:Q"),
            color=alt.Color("gender:N", scale=alt.Scale(domain=["Girls", "Boys"], range=["#ff69b4", "#1f77b4"])),
            tooltip=[alt.Tooltip("gender:N"), alt.Tooltip("count:Q", title="Counts"), alt.Tooltip("pct:Q", title="%")]
        ).properties(width=300, height=300)
        
        col_l, col_r = st.columns([1, 2])
        col_l.altair_chart(pie, use_container_width=True)
        col_r.markdown(f"**Total students (selected grades)**: {total_gender:,}")
        col_r.markdown(f"- **Girls**: {sum_filles:,} ({gender_df.loc[gender_df.gender == 'Girls', 'pct'].values[0]}%)")
        col_r.markdown(f"- **Boys**: {sum_garcons:,} ({gender_df.loc[gender_df.gender == 'Boys', 'pct'].values[0]}%)")

    # By geographic level
    geo_level_gender = st.selectbox(
        "Choose geographic level",
        ["region_academique", "academie", "departement"],
        index=0, key="geo_level_gender"
    )
    
    if geo_level_gender in dff.columns:
        rows = []
        for geo, grp in dff.groupby(geo_level_gender, observed=False):
            sum_f = sum(int(grp[c].sum()) for lvl in niveaux 
                       for c in ([gender_cols[lvl][0]] if lvl in gender_cols and gender_cols[lvl][0] in grp.columns else []))
            sum_m = sum(int(grp[c].sum()) for lvl in niveaux 
                       for c in ([gender_cols[lvl][1]] if lvl in gender_cols and gender_cols[lvl][1] in grp.columns else []))
            total = sum_f + sum_m
            rows.append({geo_level_gender: str(geo), "girls": sum_f, "boys": sum_m, "total": total})
        
        reg_df = pd.DataFrame(rows)
        reg_df = reg_df[reg_df["total"] > 0]
        
        if not reg_df.empty:
            reg_df["diff_abs"] = (reg_df["girls"] - reg_df["boys"]).abs()
            reg_df["diff_pct"] = ((reg_df["diff_abs"] / reg_df["total"]) * 100).round(2)
            
            max_z = max(1, reg_df.shape[0])
            topn_regions = _safe_slider(f"Number of {geo_level_gender}s to display (gender)", 1, min(50, max_z), min(10, max_z), key="gender_topn")
            reg_df = reg_df.sort_values("diff_pct", ascending=False).head(topn_regions)
            
            long = reg_df.melt(id_vars=[geo_level_gender, "total", "diff_abs", "diff_pct"], 
                             value_vars=["girls", "boys"], var_name="gender", value_name="count")
            long["pct"] = (long["count"] / long["total"] * 100).round(1)

            h_gender = _chart_h(min(len(reg_df), topn_regions))
            chart_reg = alt.Chart(long).mark_bar().encode(
                y=alt.Y(f"{geo_level_gender}:N", sort=alt.EncodingSortField(field="diff_pct", order="descending"), title=geo_level_gender.capitalize()),
                x=alt.X("count:Q", stack="normalize", title="Proportion"),
                color=alt.Color("gender:N", scale=alt.Scale(domain=["girls", "boys"], range=["#ff69b4", "#1f77b4"])),
                tooltip=[alt.Tooltip(f"{geo_level_gender}:N"), alt.Tooltip("gender:N"), alt.Tooltip("count:Q"), alt.Tooltip("pct:Q"), alt.Tooltip("diff_pct:Q")]
            ).properties(height=h_gender)
            st.altair_chart(chart_reg, use_container_width=True)

    st.markdown("""
    **Interpreting gender patterns:**
    Generally speaking, whether by region, school district, or department, the proportion remains balanced.
    This is consistent given that the French population is balanced, so it is normal that this should also be the case.""")

    st.markdown("---")

    # -----------------------
    # 10) SEGPA / ULIS / Normal
    # -----------------------
    st.subheader("Specialized Education : Meeting Diverse Learning Needs")
    
    st.markdown("""
    **Every student deserves appropriate support.** French education includes specialized programs for students 
    with different learning needs and challenges.
    
    - **SEGPA**: Adapted programs for students with learning difficulties
    - **ULIS**: Specialized units for students with disabilities
    - **Normal**: Standard curriculum for typical academic progression
    
    These programs aim to integrate all students while providing them with the necessary support. However, like REPs, they are still few in number, accounting for only 4% of all schools in France.
    """)

    segpa_col = "nombre_d_eleves_total_segpa"
    ulis_col = "nombre_d_eleves_total_ulis"
    normal_col = "nombre_d_eleves_total_hors_segpa_hors_ulis"

    if not all(col in dff.columns for col in [segpa_col, ulis_col, normal_col]):
        st.warning("SEGPA/ULIS/Normal columns not found in the dataset.")
    else:
        total_segpa = int(dff[segpa_col].sum())
        total_ulis = int(dff[ulis_col].sum())
        total_normal = int(dff[normal_col].sum())
        total_all = total_segpa + total_ulis + total_normal

        if total_all == 0:
            st.info("No data available for SEGPA / ULIS / Normal in the current filter.")
        else:
            df_types = pd.DataFrame([
                {"type": "SEGPA", "count": total_segpa},
                {"type": "ULIS", "count": total_ulis},
                {"type": "Normal", "count": total_normal},
            ])
            df_types["pct"] = (df_types["count"] / total_all * 100).round(1)

            pie_segpa = alt.Chart(df_types).mark_arc().encode(
                theta=alt.Theta("count:Q"),
                color=alt.Color("type:N", scale=alt.Scale(domain=["SEGPA", "ULIS", "Normal"], range=["#f94144", "#f8961e", "#43aa8b"])),
                tooltip=[alt.Tooltip("type:N", title="Type"), alt.Tooltip("count:Q", title="Counts"), alt.Tooltip("pct:Q", title="%")]
            ).properties(width=300, height=300)

            col_l, col_r = st.columns([1, 2])
            col_l.altair_chart(pie_segpa, use_container_width=True)
            col_r.markdown(f"**Total students (filtered)**: {total_all:,}")
            col_r.markdown(f"- **SEGPA**: {total_segpa:,} ({df_types.loc[df_types['type']=='SEGPA','pct'].values[0]}%)")
            col_r.markdown(f"- **ULIS**: {total_ulis:,} ({df_types.loc[df_types['type']=='ULIS','pct'].values[0]}%)")
            col_r.markdown(f"- **Normal**: {total_normal:,} ({df_types.loc[df_types['type']=='Normal','pct'].values[0]}%)")

        geo_level_segpa = st.selectbox(
            "Choose geographic level for the chart below",
            ["region_academique", "academie", "departement"],
            index=0, key="geo_level_segpa"
        )
        
        if geo_level_segpa in dff.columns:
            agg = dff.groupby(geo_level_segpa, observed=False).agg({
                segpa_col: "sum", ulis_col: "sum", normal_col: "sum"
            }).fillna(0)
            agg["total"] = agg[segpa_col] + agg[ulis_col] + agg[normal_col]
            agg = agg[agg["total"] > 0].copy()
            
            if agg.empty:
                st.info(f"No aggregated data by {geo_level_segpa}.")
            else:
                agg = agg.sort_values("total", ascending=False)
                max_z = max(1, agg.shape[0])
                topn_geo = _safe_slider(
                    f"Number of {geo_level_segpa}s to display (SEGPA/ULIS)",
                    1, min(100, max_z), min(10, max_z), key="segpa_topn"
                )
                sel = agg.head(topn_geo).reset_index()

                sel["normal_pct"] = (sel[normal_col] / sel["total"]).fillna(0)
                order_by_normal = sel.sort_values("normal_pct", ascending=True)[geo_level_segpa].astype(str).tolist()

                long = sel.melt(id_vars=[geo_level_segpa, "total", "normal_pct"], 
                              value_vars=[segpa_col, ulis_col, normal_col], var_name="type_raw", value_name="count")
                mapping = {segpa_col: "SEGPA", ulis_col: "ULIS", normal_col: "Normal"}
                long["type"] = long["type_raw"].map(mapping)
                long["pct"] = (long["count"] / long["total"] * 100).round(1)

                h_seg = _chart_h(min(len(order_by_normal), topn_geo))
                chart_geo_seg = alt.Chart(long).mark_bar().encode(
                    y=alt.Y(f"{geo_level_segpa}:N", sort=order_by_normal, title=geo_level_segpa.capitalize()),
                    x=alt.X("count:Q", stack="normalize", title="Proportion"),
                    color=alt.Color("type:N", scale=alt.Scale(domain=["SEGPA", "ULIS", "Normal"], range=["#f94144", "#f8961e", "#43aa8b"])),
                    tooltip=[alt.Tooltip(f"{geo_level_segpa}:N", title=geo_level_segpa.capitalize()), 
                           alt.Tooltip("type:N"), alt.Tooltip("count:Q"), alt.Tooltip("pct:Q"), 
                           alt.Tooltip("normal_pct:Q", title="% Normal (zone)")]
                ).properties(height=h_seg)

                st.subheader(f"SEGPA / ULIS / Normal proportion by {geo_level_segpa} (sorted: least Normal on top)")
                st.altair_chart(chart_geo_seg, use_container_width=True)

    st.markdown("""
    In our general case, the proportion of specialized institutions is fairly well distributed.

    A higher proportion of specialized programs does not necessarily indicate problems, but rather reflects the system's ability to respond to the diverse needs of students.
    """)

    st.markdown("---")

    # -----------------------
    # 11) LANGUAGES LV1 / LV2
    # -----------------------
    st.subheader("Language Learning : France's Window to the World")
    
    st.markdown("""
    Language teaching is another important point. The choice of first and second foreign languages reveals cultural preferences, economic priorities, and educational strategies across France.
    
    - **LV1**: Usually English, establishing global communication skills
    - **LV2**: More diverse, reflecting regional preferences and cultural ties
    - **Geographic patterns**: Border regions often show influence from neighboring countries
    It is noticeable that across France, English is the most popular LV1 choice at over 95%. However, for LV2, Spanish is only chosen by 75%, followed by German and Italian. 
                """)

    lv_choice = st.selectbox("Which LV to display", ["LV1","LV2"], index=0)
    topn_langs = _safe_slider("Top N languages to display", 1, 50, 8, key="langs_topn")
    lv_key = "lv1" if lv_choice=="LV1" else "lv2"
    lvl_prefixes = [f"{lvl}s_{lv_key}_" for lvl in niveaux]
    lv_cols = [c for c in dff.columns if any(c.startswith(p) for p in lvl_prefixes)]
    
    if not lv_cols:
        st.info(f"No columns detected for {lv_choice}.")
    else:
        def extract_lang(col):
            for p in lvl_prefixes:
                if col.startswith(p):
                    return col[len(p):].replace("_"," ").title()
            return col.split("_")[-1].title()
        
        lang_counts = dff[lv_cols].sum(axis=0)
        lang_counts.index = [extract_lang(c) for c in lang_counts.index]
        lang_counts = lang_counts.groupby(lang_counts.index).sum().sort_values(ascending=False)
        top_langs = lang_counts.head(topn_langs)
        others_count = int(lang_counts.iloc[topn_langs:].sum()) if len(lang_counts)>topn_langs else 0
        
        global_rows = [{"language":lang,"count":int(cnt)} for lang,cnt in top_langs.items()]
        if others_count>0: 
            global_rows.append({"language":"Others","count":others_count})
        global_df = pd.DataFrame(global_rows)
        
        if global_df["count"].sum()>0:
            global_df["pct"] = (global_df["count"]/global_df["count"].sum()*100).round(1)
            st.markdown(f"**Language distribution — {lv_choice} (global)**")
            
            bar_h = _chart_h(min(len(global_df), topn_langs+1))
            bar_global = alt.Chart(global_df).mark_bar().encode(
                x=alt.X("pct:Q", title="Percentage (%)"),
                y=alt.Y("language:N", sort="-x", title="Language"),
                tooltip=[alt.Tooltip("language:N"), alt.Tooltip("count:Q"), alt.Tooltip("pct:Q")]
            ).properties(height=bar_h)
            st.altair_chart(bar_global, use_container_width=True)

        # By geographic level
        geo_level_lang = st.selectbox(
            "Choose geographic level for languages",
            ["region_academique", "academie", "departement"],
            index=0, key="geo_level_lang"
        )

        if geo_level_lang in dff.columns:
            agg = dff.groupby(geo_level_lang, observed=False)[lv_cols].sum()
            agg.columns = [extract_lang(c) for c in agg.columns]
            agg = agg.T.groupby(level=0).sum().T
            chosen_langs = [l for l in list(top_langs.index[:topn_langs]) if l in agg.columns]
            
            rows = []
            for geo, row in agg.iterrows():
                total = int(row.sum())
                if total == 0:
                    continue
                top_sum = 0
                for lang in chosen_langs:
                    cnt = int(row.get(lang, 0))
                    rows.append({geo_level_lang: str(geo), "language": lang, "count": cnt, "total": total})
                    top_sum += cnt
                other = total - top_sum
                if other > 0:
                    rows.append({geo_level_lang: str(geo), "language": "Others", "count": other, "total": total})
            
            reg_lang_df = pd.DataFrame(rows)
            if not reg_lang_df.empty:
                reg_lang_df["pct"] = (reg_lang_df["count"] / reg_lang_df["total"] * 100).round(1)

                max_zones = max(1, reg_lang_df[geo_level_lang].nunique())
                topn_regions_lang = _safe_slider(
                    f"Number of {geo_level_lang}s to display (languages)",
                    1, min(50, max_zones), min(12, max_zones), key="langs_regions_lang"
                )

                region_totals = reg_lang_df.groupby(geo_level_lang, observed=False)["total"].first()
                sel_regions = region_totals.sort_values(ascending=False).head(topn_regions_lang).index.tolist()
                plot_df = reg_lang_df[reg_lang_df[geo_level_lang].isin(sel_regions)].copy()
                plot_df[geo_level_lang] = plot_df[geo_level_lang].astype(str)

                # Ordering logic
                totals_sel = plot_df.groupby(geo_level_lang)["total"].first()
                if lv_choice == "LV1":
                    english_candidates = ["Anglais", "English"]
                    eng_counts = plot_df[plot_df["language"].str.lower().isin([e.lower() for e in english_candidates])].groupby(geo_level_lang)["count"].sum()
                    eng_pct = (eng_counts / totals_sel).fillna(0)
                    order_by = eng_pct.sort_values(ascending=True).index.astype(str).tolist()
                    if len(order_by) == 0:
                        order_by = totals_sel.sort_values(ascending=False).index.astype(str).tolist()
                elif lv_choice == "LV2":
                    spanish_candidates = ["Espagnol", "Espagnole", "Spanish", "Español"]
                    esp_counts = plot_df[plot_df["language"].str.lower().isin([s.lower() for s in spanish_candidates])].groupby(geo_level_lang)["count"].sum()
                    esp_pct = (esp_counts / totals_sel).fillna(0)
                    order_by = esp_pct.sort_values(ascending=True).index.astype(str).tolist()
                    if len(order_by) == 0:
                        order_by = totals_sel.sort_values(ascending=False).index.astype(str).tolist()
                else:
                    order_by = totals_sel.sort_values(ascending=False).index.astype(str).tolist()

                chart_h = _chart_h(len(order_by))
                chart_reg_lang = alt.Chart(plot_df).mark_bar().encode(
                    y=alt.Y(f"{geo_level_lang}:N", sort=order_by, title=geo_level_lang.replace("_", " ").capitalize()),
                    x=alt.X("count:Q", stack="normalize", title="Proportion"),
                    color=alt.Color("language:N", title="Language"),
                    tooltip=[alt.Tooltip(f"{geo_level_lang}:N"), alt.Tooltip("language:N"), alt.Tooltip("count:Q"), alt.Tooltip("pct:Q")]
                ).properties(height=chart_h)
                st.altair_chart(chart_reg_lang, use_container_width=True)

    st.markdown("""
    **Cultural and economic insights:**
    - **English dominance** in LV1 reflects globalization and economic necessities
    - **LV2 diversity** shows cultural richness and regional historical connections
    - **German strength** near German borders border and and in the Grand Est region, **Spanish popularity** in southern regions
    - **Regional specializations** may indicate tourism, business, or cultural exchange patterns
    """)

    st.markdown("---")

    # -----------------------
    # 12) TABLE & EXPORT
    # -----------------------
    st.subheader("Detailed Data : Your Personalized College Directory")
    
    st.markdown("""    
    **How to use this data:**
    - **School selection**: Find colleges matching your criteria
    - **Research**: Detailed information for academic or policy research
    - **Comparison**: Side-by-side analysis of different institutions
    - **Planning**: Support for educational planning and decision-making
    """)

    # Define comprehensive columns to show
    cols_show = [
        "denomination_principale",
        "academie", 
        "region_academique",
        "departement", 
        "commune",
        "nombre_eleves_total",
        "rep_status",
        "secteur"
    ]

    # Display with better sorting and more rows
    display_df = dff[cols_show]
    st.dataframe(display_df, use_container_width=True, height=400)
    
    # Add summary statistics
    st.markdown("### Table Summary")
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.metric("Total Colleges", len(dff))
    with col2:
        st.metric("Total Columns", len(dff))
    with col3:
        avg_size = display_df["nombre_eleves_total"].mean() if "nombre_eleves_total" in display_df.columns else 0
        st.metric("Avg College Size", f"{avg_size:.0f}")
    with col4:
        rep_count = (display_df["rep_status"].isin(["REP", "REP+"])).sum() if "rep_status" in display_df.columns else 0
        st.metric("REP/REP+ Count", rep_count)
    
    st.markdown("### Export Options")

    st.download_button(
        "Download Filtered Data (CSV)", 
        dff.to_csv(index=False).encode("utf-8"), 
        file_name=f"colleges_filtered_{sel_year}.csv",
        help="Download the complete filtered dataset with all columns"
    )
