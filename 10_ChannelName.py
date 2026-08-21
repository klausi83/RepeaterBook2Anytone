import pandas as pd
import glob
import re
import math
import os
import csv

CHANNEL_COLUMNS = [
    'No.', 'Channel Name', 'Receive Frequency', 'Transmit Frequency', 'Channel Type',
    'Transmit Power', 'Band Width', 'CTCSS/DCS Decode', 'CTCSS/DCS Encode', 'Contact',
    'Contact Call Type', 'Contact TG/DMR ID', 'Radio ID', 'Busy Lock/TX Permit',
    'Squelch Mode', 'Optional Signal', 'DTMF ID', '2Tone ID', '5Tone ID', 'PTT ID',
    'Color Code', 'Slot', 'Scan List', 'Receive Group List', 'PTT Prohibit',
    'Reverse', 'TDMA', 'TDMA Adaptive', 'AES Digital Encryption', 'Digital Encryption',
    'Call Confirmation', 'Talk Around(Simplex)', 'Work Alone', 'Custom CTCSS',
    '2TONE Decode', 'Ranging', 'Simplex', 'APRS RX', 'Analog APRS PTT Mode',
    'Digital APRS PTT Mode', 'APRS Report Type', 'Digital APRS Report Channel',
    'Correct Frequency[Hz]', 'SMS Confirmation', 'Exclude Channel From Roaming',
    'DMR MODE', 'DataACK Disable', 'R5toneBot', 'R5ToneEot', 'Auto Scan',
    'Send Talker Alias', 'ARC4', 'ex_emg_kind'
]

# Exakte 18 Spalten laut Blaupause (ScanList_export_example.CSV)
SCANLIST_COLUMNS = [
    'No.', 'Scan List Name', 'Scan Channel Member', 'Scan Channel Member RX Frequency',
    'Scan Channel Member TX Frequency', 'Scan Mode', 'Priority Channel Select',
    'Priority Channel 1', 'Priority Channel 1 RX Frequency', 'Priority Channel 1 TX Frequency',
    'Priority Channel 2', 'Priority Channel 2 RX Frequency', 'Priority Channel 2 TX Frequency',
    'Revert Channel', 'Look Back Time A[s]', 'Look Back Time B[s]', 'Dropout Delay Time[s]',
    'Dwell Time[s]'
]

UMLAUT_MAP = {
    'ä': 'ae', 'ö': 'oe', 'ü': 'ue',
    'Ä': 'Ae', 'Ö': 'Oe', 'Ü': 'Ue',
    'ß': 'ss'
}

def sanitize_text(text):
    if not text or pd.isna(text):
        return ""
    s = str(text)
    for umlaut, replacement in UMLAUT_MAP.items():
        s = s.replace(umlaut, replacement)
    return s.strip()

def format_freq(val):
    try:
        f = float(str(val).replace(',', '.'))
        if f > 1000:
            f = f / 1000.0
        return f"{f:.5f}"
    except (ValueError, TypeError):
        return "0.00000"

def parse_tone(val):
    if pd.isna(val) or not val:
        return 'Off'
    s = sanitize_text(val)
    if s == '' or s.lower() in ['none', 'off', '0', '0.0']:
        return 'Off'

    dcs_match = re.search(r'D(\d{3})([NI])?', s, re.IGNORECASE)
    if dcs_match:
        code = dcs_match.group(1)
        direction = dcs_match.group(2).upper() if dcs_match.group(2) else 'N'
        return f"D{code}{direction}"

    try:
        f = float(s.replace(',', '.').replace('Hz', '').strip())
        return f"{f:.1f}"
    except ValueError:
        return 'Off'

def get_channel_name(row):
    callsign = sanitize_text(row.get('Callsign', ''))
    city = sanitize_text(row.get('City', '') or row.get('Name', ''))

    if callsign and city:
        return f"{callsign} {city}".strip()
    elif callsign:
        return callsign
    elif city:
        return city
    return "UNKNOWN"

def get_region_name(filename):
    base = os.path.basename(filename)
    base = re.sub(r'^export_', '', base, flags=re.IGNORECASE)
    base = re.sub(r'\.csv$', '', base, flags=re.IGNORECASE)
    base = base.replace('_', ' ').strip()
    return sanitize_text(base)

def read_export_csv_robust(file_path):
    for sep in [None, ';', ',']:
        try:
            df = pd.read_csv(file_path, dtype=str, sep=sep, engine='python', on_bad_lines='skip').fillna('')
            if len(df.columns) > 1:
                return df
        except Exception:
            pass
    return None

def main():
    csv_files = sorted(glob.glob('export_*.csv'))
    if not csv_files:
        print("[!] Keine 'export_*.csv' Dateien im aktuellen Verzeichnis gefunden!")
        return

    print(f"{len(csv_files)} Export-Dateien gefunden. Verarbeite Regionen...\n")

    channels = []
    zones = []
    scans = []
    used_channel_names = set()
    used_zone_names = set()
    used_scan_names = set()

    current_no = 100
    zone_id = 1
    scan_id = 1

    for f in csv_files:
        df_tmp = read_export_csv_robust(f)
        if df_tmp is None or df_tmp.empty:
            print(f"[!] Überspringe leere Datei: {f}")
            continue

        region_name = get_region_name(f)
        count = len(df_tmp)
        file_channels = []

        print(f" -> {region_name} ({f}): {count} Relais (Start-ID: {current_no})")

        for _, row in df_tmp.iterrows():
            channel_id = current_no
            current_no += 1

            raw_base_name = get_channel_name(row)
            candidate_name = raw_base_name[:16].strip()

            if candidate_name in used_channel_names:
                counter = 2
                while True:
                    suffix = f" {counter}"
                    max_base_len = 16 - len(suffix)
                    candidate_name = f"{raw_base_name[:max_base_len].strip()}{suffix}"
                    if candidate_name not in used_channel_names:
                        break
                    counter += 1

            used_channel_names.add(candidate_name)
            final_name = candidate_name

            mode_val = str(row.get('Modes', '')).upper()
            group_val = str(row.get('Export_Group', '')).upper()
            is_dmr = 'DMR' in mode_val or 'DMR' in group_val

            rx_freq = format_freq(row.get('RX_Freq', 0))
            tx_freq = format_freq(row.get('TX_Freq', 0))
            color_code = int(row.get('Color_Code', 1)) if pd.notna(row.get('Color_Code')) and str(row.get('Color_Code')).isdigit() else 1

            if not is_dmr:
                raw_enc = row.get('Uplink Tone') or row.get('Input Tone') or row.get('PL') or row.get('CTCSS In') or row.get('Tone')
                raw_dec = row.get('Downlink Tone') or row.get('Output Tone') or row.get('TSQ') or row.get('CTCSS Out')
                ctcss_enc = parse_tone(raw_enc)
                ctcss_dec = parse_tone(raw_dec)
            else:
                ctcss_enc = 'Off'
                ctcss_dec = 'Off'

            ch_data = {
                'No.': channel_id,
                'Channel Name': final_name,
                'Receive Frequency': rx_freq,
                'Transmit Frequency': tx_freq,
                'Channel Type': 'D-Digital' if is_dmr else 'A-Analog',
                'Transmit Power': 'High',
                'Band Width': '12.5K',
                'CTCSS/DCS Decode': ctcss_dec,
                'CTCSS/DCS Encode': ctcss_enc,
                'Contact': 'Lokales Relais' if is_dmr else 'None',
                'Contact Call Type': 'Group Call',
                'Contact TG/DMR ID': 9 if is_dmr else 0,
                'Radio ID': 'DM1EM',
                'Busy Lock/TX Permit': 'Same Color Code' if is_dmr else 'Off',
                'Squelch Mode': 'Carrier',
                'Optional Signal': 'Off',
                'DTMF ID': 1, '2Tone ID': 1, '5Tone ID': 1, 'PTT ID': 'Off',
                'Color Code': color_code,
                'Slot': 1,
                'Scan List': 'None',
                'Receive Group List': 'None',
                'PTT Prohibit': 'Off', 'Reverse': 'Off', 'TDMA': 'Off', 'TDMA Adaptive': 'Off',
                'AES Digital Encryption': 'Normal Encryption', 'Digital Encryption': 'Off',
                'Call Confirmation': 'Off', 'Talk Around(Simplex)': 'Off', 'Work Alone': 'Off',
                'Custom CTCSS': 131.8, '2TONE Decode': 1, 'Ranging': 'Off', 'Simplex': 'Off',
                'APRS RX': 'Off', 'Analog APRS PTT Mode': 'Off', 'Digital APRS PTT Mode': 'Off',
                'APRS Report Type': 'Off', 'Digital APRS Report Channel': 1,
                'Correct Frequency[Hz]': 0, 'SMS Confirmation': 'Off',
                'Exclude Channel From Roaming': 0, 'DMR MODE': 1, 'DataACK Disable': 1,
                'R5toneBot': 0, 'R5ToneEot': 0, 'Auto Scan': 0.0, 'Send Talker Alias': 0.0,
                'ARC4': 0.0, 'ex_emg_kind': 0.0
            }
            channels.append(ch_data)
            file_channels.append(ch_data)

        # Nächste Datei fängt beim nächsten vollen 50er an
        current_no = math.ceil(current_no / 50.0) * 50

        # --- ZONEN PRO REGION / DATEI ---
        df_region_ch = pd.DataFrame(file_channels)
        num_zone_chunks = math.ceil(len(df_region_ch) / 250.0)
        for i in range(0, len(df_region_ch), 250):
            chunk = df_region_ch.iloc[i:i + 250]
            part = (i // 250) + 1

            raw_z_name = f"{region_name} {part}" if num_zone_chunks > 1 else region_name
            z_name = raw_z_name[:16].strip()

            if z_name in used_zone_names:
                counter = 2
                while True:
                    sfx = f" {counter}"
                    z_name = f"{raw_z_name[:16-len(sfx)].strip()}{sfx}"
                    if z_name not in used_zone_names:
                        break
                    counter += 1
            used_zone_names.add(z_name)

            names = chunk['Channel Name'].tolist()
            rx_freqs = chunk['Receive Frequency'].tolist()
            tx_freqs = chunk['Transmit Frequency'].tolist()

            zones.append({
                'No.': str(zone_id),
                'Zone Name': z_name,
                'Zone Channel Member': '|'.join(names),
                'Zone Channel Member RX Frequency': '|'.join(rx_freqs),
                'Zone Channel Member TX Frequency': '|'.join(tx_freqs),
                'A Channel': names[0],
                'A Channel RX Frequency': rx_freqs[0],
                'A Channel TX Frequency': tx_freqs[0],
                'B Channel': names[1] if len(names) > 1 else names[0],
                'B Channel RX Frequency': rx_freqs[1] if len(names) > 1 else rx_freqs[0],
                'B Channel TX Frequency': tx_freqs[1] if len(names) > 1 else tx_freqs[0],
                'Zone Hide': '0'
            })
            zone_id += 1

        # --- SCANLISTEN PRO REGION / DATEI (Blaupause Format) ---
        num_scan_chunks = math.ceil(len(df_region_ch) / 50.0)
        for i in range(0, len(df_region_ch), 50):
            chunk = df_region_ch.iloc[i:i + 50]
            part = (i // 50) + 1

            raw_s_name = f"{region_name} {part}" if num_scan_chunks > 1 else f"{region_name}"
            s_name = raw_s_name[:16].strip()

            if s_name in used_scan_names:
                counter = 2
                while True:
                    sfx = f" {counter}"
                    s_name = f"{raw_s_name[:16-len(sfx)].strip()}{sfx}"
                    if s_name not in used_scan_names:
                        break
                    counter += 1
            used_scan_names.add(s_name)

            names = chunk['Channel Name'].tolist()
            rx_freqs = chunk['Receive Frequency'].tolist()
            tx_freqs = chunk['Transmit Frequency'].tolist()

            scans.append({
                'No.': str(scan_id),
                'Scan List Name': s_name,
                'Scan Channel Member': '|'.join(names),
                'Scan Channel Member RX Frequency': '|'.join(rx_freqs),
                'Scan Channel Member TX Frequency': '|'.join(tx_freqs),
                'Scan Mode': 'Off',
                'Priority Channel Select': 'Off',
                'Priority Channel 1': 'Off',
                'Priority Channel 1 RX Frequency': '',
                'Priority Channel 1 TX Frequency': '',
                'Priority Channel 2': 'Off',
                'Priority Channel 2 RX Frequency': '',
                'Priority Channel 2 TX Frequency': '',
                'Revert Channel': 'Selected',
                'Look Back Time A[s]': '0.0',
                'Look Back Time B[s]': '0.0',
                'Dropout Delay Time[s]': '0.0',
                'Dwell Time[s]': '0.0'
            })
            scan_id += 1

    # Speichern der Dateien im exakten AnyTone-Format
    pd.DataFrame(channels, columns=CHANNEL_COLUMNS).to_csv('Channel.CSV', index=False, encoding='utf-8', quoting=csv.QUOTE_ALL)
    pd.DataFrame(zones).to_csv('Zone.CSV', index=False, encoding='utf-8', quoting=csv.QUOTE_ALL)
    pd.DataFrame(scans, columns=SCANLIST_COLUMNS).to_csv('ScanList.CSV', index=False, encoding='utf-8', quoting=csv.QUOTE_ALL)

    print("\n -> Fertig! Channel.CSV, Zone.CSV und ScanList.CSV wurden exakt nach Blaupause erzeugt.")

if __name__ == "__main__":
    main()
