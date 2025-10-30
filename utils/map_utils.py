# utils/map_utils.py
import json
from pathlib import Path
import pydeck as pdk
import unicodedata
import re
import pandas as pd

def load_geojson(path_geojson):
    path = Path(path_geojson)
    if not path.exists():
        raise FileNotFoundError(f"GeoJSON non trouvé: {path_geojson}")
    with open(path, "r", encoding="utf-8") as f:
        gj = json.load(f)
    return gj

def inspect_geojson(path_geojson, n=1):
    gj = load_geojson(path_geojson)
    feats = gj.get("features", [])
    info = []
    for i, feat in enumerate(feats[:n]):
        props = feat.get('properties', {})
        info.append({'index': i, 'keys': list(props.keys()), 'example': props})
    return info

def normalize_name(s: str) -> str:
    """Normalise une chaine pour appariement: minuscules, sans accents, sans ponctuation, supprime 'academie de'"""
    if s is None:
        return ""
    s = str(s)
    s = s.replace("\u00a0", " ").strip().lower()
    s = re.sub(r"^acad[eé]mie\s+de\s+", "", s)
    s = unicodedata.normalize('NFKD', s)
    s = "".join([c for c in s if not unicodedata.combining(c)])
    s = re.sub(r"[^a-z0-9\s-]", "", s)
    s = re.sub(r"\s+", "_", s)
    s = s.strip("_")
    return s

def compute_counts(df, level="departement"):
    if level == "departement":
        return df["code_departement"].astype(str).value_counts().to_dict()
    elif level == "region":
        return df["code_region_insee"].astype(str).value_counts().to_dict()
    elif level == "academie":
        return df["academie"].astype(str).fillna("").map(normalize_name).value_counts().to_dict()
    elif level == "commune":
        return df["code_commune"].astype(str).value_counts().to_dict()
    else:
        raise ValueError("level must be departement/region/academie/commune")

def _detect_geo_key_for_codes(props):
    """
    Tentatives courantes pour trouver la clé contenant le code/insee:
    """
    candidates = ["code", "insee", "code_insee", "codgeo", "code_dep", "code_dept", "dep"]
    for k in candidates:
        if k in props:
            return k
    # fallback: try any numeric-like key
    for k, v in props.items():
        if isinstance(v, (int, float)) or (isinstance(v, str) and v.isdigit()):
            return k
    # else None
    return None

def add_counts_to_geojson_by_key(geojson, counts_map, geo_key):
    """
    Ajoute properties['count'] et properties['fill'] selon counts_map (clé = string).
    geo_key : cle dans feature['properties'] a utiliser pour la jointure (ex: 'code' ou 'nom_norm').
    """
    max_count = max(counts_map.values()) if counts_map else 1
    denom = max(1, max_count)
    for feat in geojson.get("features", []):
        props = feat.get("properties", {})
        raw = props.get(geo_key, None)
        key = str(raw).strip() if raw is not None else ""
        cnt = counts_map.get(key, 0)
        props["count"] = int(cnt)
        ratio = cnt / denom
        r = int(30 + 225 * ratio)
        g = max(40, int(220 - 200 * ratio))
        b = 120
        props["fill"] = [r, g, b, 180]
        feat["properties"] = props
    return geojson

def build_pydeck_geojson_layer(geojson, latitude=46.6, longitude=2.5, zoom=5.2, tooltip=None):
    layer = pdk.Layer(
        "GeoJsonLayer",
        geojson,
        pickable=True,
        stroked=True,
        filled=True,
        extruded=False,
        get_fill_color="properties.fill",
        get_line_color=[255, 255, 255],
        line_width_min_pixels=1
    )
    view = pdk.ViewState(latitude=latitude, longitude=longitude, zoom=zoom, pitch=0)
    tooltip = tooltip or {"text": "{nom_norm}\nÉtablissements: {count}"}
    deck = pdk.Deck(layers=[layer], initial_view_state=view, tooltip=tooltip)
    return deck

def prepare_geo_and_deck(df, level="departement", geo_path=None):
    """
    Fonction principale simple à appeler depuis l'app:
    - df : dataframe nettoyé
    - level : 'departement' | 'region' | 'academie'
    - geo_path : chemin vers le geojson correspondant (si None -> default expected path)
    Retourne (deck, counts_df)
    """
    if level == "departement":
        if geo_path is None:
            geo_path = "data/geo/departements.geojson"
        # normalisation codes dept en string zfill(2/3)
        df_loc = df.copy()
        df_loc["code_departement"] = df_loc["code_departement"].astype(str).str.zfill(2)
        counts = compute_counts(df_loc, "departement")
        gj = load_geojson(geo_path)
        # detect geo key
        props0 = gj["features"][0]["properties"] if gj["features"] else {}
        geo_key = _detect_geo_key_for_codes(props0) or "code"
        # coerce keys in counts and properties to string (strip)
        counts = {str(k).strip(): v for k, v in counts.items()}
        gj2 = add_counts_to_geojson_by_key(gj, counts, geo_key)
        deck = build_pydeck_geojson_layer(gj2, zoom=5.3)
        counts_df = pd.Series(counts).sort_values(ascending=False).reset_index().rename(columns={"index": "code_departement", 0: "count"})
        return deck, counts_df

    elif level == "region":
        if geo_path is None:
            geo_path = "data/geo/regions.geojson"
        df_loc = df.copy()
        df_loc["code_region_insee"] = df_loc["code_region_insee"].astype(str).str.zfill(2)
        counts = compute_counts(df_loc, "region")
        gj = load_geojson(geo_path)
        props0 = gj["features"][0]["properties"] if gj["features"] else {}
        geo_key = _detect_geo_key_for_codes(props0) or "code"
        counts = {str(k).strip(): v for k, v in counts.items()}
        gj2 = add_counts_to_geojson_by_key(gj, counts, geo_key)
        deck = build_pydeck_geojson_layer(gj2, zoom=5.2)
        counts_df = pd.Series(counts).sort_values(ascending=False).reset_index().rename(columns={"index": "code_region_insee", 0: "count"})
        return deck, counts_df

    elif level == "academie":
        if geo_path is None:
            geo_path = "data/geo/academies.geojson"
        df_loc = df.copy()
        df_loc["academie_norm"] = df_loc["academie"].astype(str).fillna("").map(normalize_name)
        counts = compute_counts(df_loc, "academie")  # keys are normalized names
        counts = {str(k).strip(): v for k, v in counts.items()}
        gj = load_geojson(geo_path)
        # detect candidate name key
        props0 = gj["features"][0]["properties"] if gj["features"] else {}
        # try common name keys
        name_candidates = ["nom", "libelle", "academie", "nom_academie", "label"]
        found_key = None
        for k in name_candidates:
            if k in props0:
                found_key = k
                break
        if found_key is None:
            # fallback: pick a key containing 'nom' or 'libell' or 'academ'
            for k in props0.keys():
                if "nom" in k or "libell" in k or "academ" in k:
                    found_key = k
                    break
        if found_key is None:
            # if still None, create nom_norm from first available string property
            found_key = list(props0.keys())[0] if props0 else None

        # add nom_norm to geojson features
        for fe in gj.get("features", []):
            props = fe.get("properties", {})
            raw = props.get(found_key, "") if found_key else ""
            props["nom_norm"] = normalize_name(raw)
            fe["properties"] = props

        # now add counts using geo_key = 'nom_norm'
        gj2 = add_counts_to_geojson_by_key(gj, counts, geo_key="nom_norm")
        deck = build_pydeck_geojson_layer(gj2, zoom=5.1)
        counts_df = pd.Series(counts).sort_values(ascending=False).reset_index().rename(columns={"index": "academie_norm", 0: "count"})
        return deck, counts_df

    else:
        raise ValueError("level must be departement/region/academie")
