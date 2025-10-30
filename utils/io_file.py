# utils/io.py
from pathlib import Path
import pandas as pd
import csv

#link to download the dataset
#https://www.data.gouv.fr/datasets/effectifs-deleves-par-niveau-sexe-langues-vivantes-1-et-2-les-plus-frequentes-par-college-date-dobservation-au-debut-du-mois-doctobre-chaque-annee/


def detect_delimiter(path, nbytes=8192):
    #Separator detection 
    sample = Path(path).read_text(encoding='utf-8', errors='ignore')[:nbytes]
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=';,|\t')
        return dialect.delimiter
    except Exception:
        if ';' in sample:
            return ';'
        if '\t' in sample:
            return '\t'
        return ','

def read_raw_csv(path: str):
    #Read the initial csv, with separator detection 
    sep = detect_delimiter(path)
    df = pd.read_csv(path, sep=sep, encoding='utf-8', low_memory=False)
    return df
