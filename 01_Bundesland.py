import sys
import glob
import os
import re
import time
import pandas as pd
import requests

BUNDESLAENDER = [
    "Baden-Württemberg", "Bayern", "Berlin", "Brandenburg", "Bremen",
    "Hamburg", "Hessen", "Mecklenburg-Vorpommern", "Niedersachsen",
    "Nordrhein-Westfalen", "Rheinland-Pfalz", "Saarland", "Sachsen",
    "Sachsen-Anhalt", "Schleswig-Holstein", "Thüringen"
]

def clean_location(loc_str):
    if not isinstance(loc_str, str):
        return ""
    return re.split(r'[-/,(]', loc_str)[0].strip()

def get_bundesland_from_osm(location_name):
    clean_name = clean_location(location_name)
    if not clean_name:
        return None

    url = "https://nominatim.openstreetmap.org/search"
    params = {
        'q': f"{clean_name}, Germany",
        'format': 'json',
        'addressdetails': 1,
        'limit': 1
    }
    headers = {'User-Agent': 'HamRadioRepeaterLookup/1.0'}

    try:
        response = requests.get(url, params=params, headers=headers, timeout=5)
        if response.status_code == 200:
            data = response.json()
            if data:
                address = data[0].get('address', {})

                # Alle relevanten Orts-/Regionen-Felder der API durchsuchen
                possible_names = [
                    address.get('state'),
                    address.get('state_district'),
                    address.get('city'),
                    address.get('town'),
                    address.get('county')
                ]

                # Prüfen, ob einer der Werten mit einem der 16 Bundesländer übereinstimmt
                for val in possible_names:
                    if val:
                        for b in BUNDESLAENDER:
                            if b.lower() == val.lower() or b.lower() in val.lower():
                                return b
    except Exception as e:
        print(f"  [!] Fehler bei API-Abfrage für '{clean_name}': {e}")

    return None

def get_location_value(df, idx):
    """Sucht den Ort in 'Location', 'City' oder als Fallback in 'Callsign'."""
    for col in ['Location', 'City', 'Callsign', 'Call']:
        if col in df.columns and pd.notna(df.at[idx, col]):
            val = str(df.at[idx, col]).strip()
            if val:
                return val
    return None

def process_file(file_path):
    print(f"\n--- Verarbeite Datei: {file_path} ---")

    # Trennzeichen flexibel ermitteln
    df = pd.read_csv(file_path, sep=';')
    if len(df.columns) <= 1:
        df = pd.read_csv(file_path, sep=',')

    if 'Bundesland' not in df.columns:
        df['Bundesland'] = 'Unbekannt'

    missing_mask = (df['Bundesland'] == 'Unbekannt') | (df['Bundesland'].isna())
    missing_count = missing_mask.sum()

    print(f"Offene Zeilen ohne Bundesland: {missing_count}")

    if missing_count > 0:
        for idx in df[missing_mask].index:
            location = get_location_value(df, idx)

            if not location:
                print(f"Zeile {idx}: Keinen Ortsnamen gefunden -> Überspringe")
                continue

            print(f"Suche '{location}' ...", end=" ", flush=True)

            state = get_bundesland_from_osm(location)
            if state:
                df.at[idx, 'Bundesland'] = state
                print(f"-> {state}")
            else:
                print("-> Nicht gefunden")

            time.sleep(1.2)

    # Überschreibt die Eingabedatei oder speichert sie mit Suffix
    base, ext = os.path.splitext(file_path)
    output_path = f"{base}_geocoded{ext}"
    df.to_csv(output_path, index=False, sep=';')
    print(f"Gespeichert unter: {output_path}")
def main():
    if len(sys.argv) < 2:
        print("Nutzung: python 02_Geocode_Missing.py <dateipfad_oder_pattern>")
        print("Beispiel: python 02_Geocode_Missing.py export_filtered.csv")
        print("Beispiel (Glob): python 02_Geocode_Missing.py *.csv")
        sys.exit(1)

    # Sammle alle Argumente ab sys.argv[1] und löse Glob-Pattern auf
    file_patterns = sys.argv[1:]
    matched_files = []

    for pattern in file_patterns:
        files = glob.glob(pattern)
        if files:
            matched_files.extend(files)
        elif os.path.exists(pattern):
            matched_files.append(pattern)

    # Duplikate entfernen und Reihenfolge beibehalten
    unique_files = list(dict.fromkeys(matched_files))

    if not unique_files:
        print("Keine passenden Dateien gefunden.")
        sys.exit(1)

    for file_path in unique_files:
        if file_path.endswith('.csv'):
            process_file(file_path)

if __name__ == "__main__":
    main()
