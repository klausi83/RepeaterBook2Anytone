import argparse
import glob
import math
import os
import sys
import pandas as pd

# Pandas Warning unterdrücken
pd.set_option('future.no_silent_downcasting', True)

CITY_TO_STATE = {
    "München": "Bayern", "Nürnberg": "Bayern", "Augsburg": "Bayern",
    "Köln": "Nordrhein-Westfalen", "Düsseldorf": "Nordrhein-Westfalen", "Dortmund": "Nordrhein-Westfalen",
    "Aachen": "Nordrhein-Westfalen", "Essen": "Nordrhein-Westfalen", "Münster": "Nordrhein-Westfalen",
    "Frankfurt": "Hessen", "Kassel": "Hessen", "Wiesbaden": "Hessen",
    "Stuttgart": "Baden-Württemberg", "Karlsruhe": "Baden-Württemberg",
    "Hannover": "Niedersachsen", "Braunschweig": "Niedersachsen",
    "Dresden": "Sachsen", "Leipzig": "Sachsen",
    "Kiel": "Schleswig-Holstein", "Lübeck": "Schleswig-Holstein",
    "Erfurt": "Thüringen", "Magdeburg": "Sachsen-Anhalt",
    "Berlin": "Berlin", "Hamburg": "Hamburg", "Bremen": "Bremen",
    "Saarbrücken": "Saarland", "Mainz": "Rheinland-Pfalz"
}

STATE_TO_REGION = {
    "Nordrhein-Westfalen": "W", "Rheinland-Pfalz": "W", "Hessen": "W", "Saarland": "W",
    "Bayern": "S", "Baden-Württemberg": "S",
    "Niedersachsen": "N", "Schleswig-Holstein": "N", "Hamburg": "N", "Bremen": "N",
    "Sachsen": "O", "Sachsen-Anhalt": "O", "Thüringen": "O", "Brandenburg": "O", "Berlin": "O", "Mecklenburg-Vorpommern": "O"
}

def get_next_50_block(current_max):
    """Berechnet die nächste freie ID auf gerader 50er-Grenze (mindestens ab ID 100)."""
    if current_max < 100:
        return 100
    return int(math.ceil((current_max + 1) / 50.0) * 50)

def categorize_band(freq):
    try:
        f = float(freq)
        if 144.0 <= f <= 146.0:
            return "2m"
        elif 430.0 <= f <= 440.0:
            return "70cm"
    except (ValueError, TypeError):
        pass
    return None

def detect_country_from_call_or_filename(call, filename):
    call = str(call).strip().upper()

    if call.startswith(('DB0', 'DF0', 'DK0', 'DL0', 'DO0', 'DM0', 'DA', 'DC', 'DD', 'DG', 'DH', 'DJ', 'DK')):
        return "DE"
    elif call.startswith(('HB9', 'HB0', 'HE')):
        return "CH"
    elif call.startswith(('PA', 'PB', 'PD', 'PE', 'PF', 'PG', 'PH', 'PI')):
        return "NL"
    elif call.startswith(('OE')):
        return "OE"
    elif call.startswith(('F', 'TM')):
        return "FR"
    elif call.startswith(('ON', 'OO', 'OP', 'OQ', 'OR', 'OS', 'OT')):
        return "BE"

    fn = os.path.basename(filename).lower()
    if 'germany' in fn: return "DE"
    if 'switzerland' in fn: return "CH"
    if 'netherlands' in fn: return "NL"
    if 'austria' in fn: return "OE"
    if 'france' in fn: return "FR"
    if 'belgium' in fn: return "BE"

    return "OTHER"

def parse_tone_val(tone_val, dcs_val):
    """Formatiert CTCSS oder DCS Werte und filtert 1750 Hz Tonruf aus."""
    # 1. Prüfe auf expliziten DCS-Wert
    if pd.notna(dcs_val):
        d_str = str(dcs_val).strip().upper()
        if d_str and d_str not in ['OFF', 'NONE', '0', '0.0', 'NAN', '-']:
            return d_str if d_str.startswith('D') else f"D{d_str}"

    # 2. Prüfe auf Tone-Spalte (CTCSS oder gemischtes DCS)
    if pd.notna(tone_val):
        t_str = str(tone_val).strip().replace(',', '.')
        t_upper = t_str.upper()

        if t_str and t_upper not in ['OFF', 'NONE', 'CSQ', '0', '0.0', 'NAN', '-']:
            # DCS im Tone-Feld (z.B. D074)
            if t_upper.startswith('D'):
                return t_upper

            # CTCSS-Frequenz parsen
            try:
                f = float(t_str)
                # Gültige CTCSS-Töne liegen zwischen 60.0 Hz und 300.0 Hz (schließt 1750 Hz aus)
                if 60.0 <= f <= 300.0:
                    return f"{f:.1f}"
            except ValueError:
                pass

    return 'Off'

def read_csv_flexible(filepath):
    df = pd.read_csv(filepath, sep=';', encoding='utf-8')
    if len(df.columns) <= 1:
        df = pd.read_csv(filepath, sep=',', encoding='utf-8')
    return df

def process_file(input_file):
    if os.path.basename(input_file).startswith("export_"):
        return

    if not os.path.exists(input_file):
        print(f"Warnung: Datei '{input_file}' nicht gefunden, wird übersprungen.")
        return

    print(f"\nVerarbeite Eingabedatei: {input_file}")
    df_raw = read_csv_flexible(input_file)

    column_mapping = {
        'Output Freq': 'RX_Freq',
        'Input Freq': 'TX_Freq',
        'County': 'State_CSV',
        'State': 'Country_CSV',
        'Call': 'Callsign',
        'Location': 'City'
    }
    df = df_raw.rename(columns=column_mapping)

    if 'RX_Freq' not in df.columns:
        print(f"Fehler: Keine Frequenz-Spalte in '{input_file}' gefunden.")
        return

    # Sichere Fallback-Series mit identischem Index erzeugen
    empty_series = pd.Series(index=df.index, dtype=object)

    raw_enc_tone = df['Uplink Tone'] if 'Uplink Tone' in df.columns else df.get('PL', empty_series)
    raw_enc_dcs = df['Uplink DCS'] if 'Uplink DCS' in df.columns else empty_series
    raw_dec_tone = df['Downlink Tone'] if 'Downlink Tone' in df.columns else df.get('TSQ', empty_series)
    raw_dec_dcs = df['Downlink DCS'] if 'Downlink DCS' in df.columns else empty_series

    df['CTCSS_Encode'] = [parse_tone_val(t, d) for t, d in zip(raw_enc_tone, raw_enc_dcs)]
    df['CTCSS_Decode'] = [parse_tone_val(t, d) for t, d in zip(raw_dec_tone, raw_dec_dcs)]

    df['Band'] = df['RX_Freq'].apply(categorize_band)
    df = df[df['Band'].notna()].copy()

    state_csv = df['State_CSV'] if 'State_CSV' in df.columns else df.get('State', empty_series)
    city = df['City'] if 'City' in df.columns else empty_series
    df['State'] = state_csv.fillna(city.map(CITY_TO_STATE)).fillna('Unbekannt').infer_objects()

    call_col = df['Callsign'] if 'Callsign' in df.columns else df.get('Call', empty_series)
    df['Base_Country'] = call_col.apply(lambda c: detect_country_from_call_or_filename(c, input_file))

    def assign_region(row):
        country = row['Base_Country']
        if country == "DE":
            state = str(row['State']).strip()
            region = STATE_TO_REGION.get(state, "Unbekannt")
            return f"DE-{region}" if region != "Unbekannt" else "DE-W"
        return country

    df['Region'] = df.apply(assign_region, axis=1)

    if 'Digital Access' in df.columns:
        df['Color_Code'] = df['Digital Access'].apply(lambda v: int(float(v)) if pd.notna(v) and str(v).replace('.','').isdigit() else 1)
    elif 'Color_Code' not in df.columns:
        df['Color_Code'] = 1

    modes_col = df['Modes'] if 'Modes' in df.columns else pd.Series('', index=df.index)
    has_fm = modes_col.str.contains('FM', case=False, na=False)
    has_dmr = modes_col.str.contains('DMR', case=False, na=False)

    modes_to_process = []
    if has_fm.any(): modes_to_process.append(('FM', has_fm))
    if has_dmr.any(): modes_to_process.append(('DMR', has_dmr))

    for mode_name, mode_mask in modes_to_process:
        df_mode = df[mode_mask].copy()

        df_mode['Modes'] = mode_name

        # DMR unterstützt kein CTCSS/DCS
        if mode_name == 'DMR':
            df_mode['CTCSS_Encode'] = 'Off'
            df_mode['CTCSS_Decode'] = 'Off'

        for reg in df_mode['Region'].unique():
            df_reg = df_mode[df_mode['Region'] == reg].copy()

            for band in ['2m', '70cm']:
                df_band = df_reg[df_reg['Band'] == band].copy()
                if df_band.empty:
                    continue

                out_filename = f"export_{reg}_{mode_name}_{band}.csv"

                if os.path.exists(out_filename):
                    df_existing = read_csv_flexible(out_filename)

                    df_combined = pd.concat([df_existing, df_band], ignore_index=True)
                    df_combined.drop_duplicates(subset=['Callsign', 'RX_Freq', 'Modes'], keep='first', inplace=True)

                    if df_combined['Import_ID'].isna().any():
                        current_max = df_existing['Import_ID'].max()
                        start_id = get_next_50_block(current_max)
                        new_mask = df_combined['Import_ID'].isna()
                        df_combined.loc[new_mask, 'Import_ID'] = range(start_id, start_id + new_mask.sum())
                else:
                    df_combined = df_band

                    existing_exports = glob.glob("export_*.csv")
                    global_max = 0
                    for exp_f in existing_exports:
                        try:
                            tmp = read_csv_flexible(exp_f)
                            if 'Import_ID' in tmp.columns and not tmp.empty:
                                global_max = max(global_max, tmp['Import_ID'].max())
                        except Exception:
                            pass

                    start_id = get_next_50_block(global_max)
                    df_combined['Import_ID'] = range(start_id, start_id + len(df_combined))

                df_combined['Import_ID'] = df_combined['Import_ID'].astype(int)
                df_combined.to_csv(out_filename, index=False, encoding='utf-8', sep=';')
                print(f" -> Erstellt/Aktualisiert: {out_filename} ({len(df_combined)} Relais, IDs: {df_combined['Import_ID'].min()}-{df_combined['Import_ID'].max()})")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Bereitet RepeaterBook-CSVs für Codeplugs auf.")
    parser.add_argument("files", nargs="+", help="Pfad oder Wildcard zu den Quell-CSV-Dateien (z.B. RB_*.csv)")

    args = parser.parse_args()

    file_list = []
    for pattern in args.files:
        expanded = glob.glob(pattern)
        if expanded:
            file_list.extend(expanded)
        else:
            file_list.append(pattern)

    file_list = sorted(list(set(file_list)))

    for file_path in file_list:
        process_file(file_path)
