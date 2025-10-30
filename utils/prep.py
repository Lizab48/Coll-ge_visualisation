# utils/prep.py
import pandas as pd
import unicodedata
import re

# Clean column names in lowercase and dellete accents and special characters except +, because we have "rep+" different than "rep"
def slugify_colname(s: str) -> str:
    s = str(s)
    s = unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode('ascii')
    s = s.lower()
    s = re.sub(r"[^a-z0-9+]+", "_", s)
    s = re.sub(r"_+", "_", s).strip("_")
    return s

#Minimal preparation fro dataset
# -  Normaization column names
# -  Create rep_status fusion of REP+ and REP with [REP+, REP, NONE]
# - Chnage the type of certain colonnes to category
def prepare_df(df: pd.DataFrame) -> pd.DataFrame:
    # Normaization column names
    df = df.copy()
    df.columns = [slugify_colname(c) for c in df.columns]

    # Create rep_status
    df["rep_status"] = "NONE"
    if "rep_+" in df.columns:
        df.loc[df["rep_+"].fillna(0) > 0, "rep_status"] = "REP+"
    if "rep" in df.columns:
        df.loc[(df["rep_status"] == "NONE") & (df["rep"].fillna(0) > 0), "rep_status"] = "REP"
    
    # Chnage the type of certain colonnes to category
    for c in ["academie", "departement", "rep_status", "secteur"]:
        if c in df.columns:
            df[c] = df[c].astype("category")

    return df

# Fill missing codes
# - Fill missing code_academie from La Réunion with 974
# - Fill missing code_commune from departement code for PARIS, MARSEILLE, LYON
def fill_missing_codes(df: pd.DataFrame, use_departement_for_commune: bool = True) -> pd.DataFrame:
    df = df.copy()
    # Fill missing code_academie from La Réunion
    
    df['code_academie'] = df['code_academie'].astype(object)
    mask = (df['academie'] == "LA REUNION") & df['code_academie'].isna()
    df.loc[mask, 'code_academie'] = '974'
    print(f"[INFO] {mask.sum()} lignes mises à jour avec code_academie = 974")
    
    # Fill missing code_commune from departement code
    commune_codes = {
        'PARIS': '75056',
        'MARSEILLE': '13055',
        'LYON': '69123'
    }
    
    filled_total = 0
    for commune, code in commune_codes.items():
        mask = (df['commune'] == commune) & df['code_commune'].isna()
        n_filled = mask.sum()
        df.loc[mask, 'code_commune'] = code
        filled_total += n_filled
        print(f"[INFO] {n_filled} updated lines for {commune} with code_commune = {code}")
    
    print(f"[INFO] Total lines updated : {filled_total}")
    
    return df




#Clean the dataset
# -  Fill rows with missing code_commune or code_academie
# -  Remove exact duplicate rows and save first occurence
def clean_df(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    # Fill missing codes
    df = fill_missing_codes(df, use_departement_for_commune=True)
    # Remove exact duplicate rows 
    df = df.drop_duplicates()
    return df