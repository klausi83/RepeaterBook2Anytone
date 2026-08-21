import pandas as pd
import re
import os

def read_csv_safe(file_path):
    """Liest CSV-Dateien flexibel mit Komma oder Semikolon ein."""
    if not os.path.exists(file_path):
        return None
    try:
        df = pd.read_csv(file_path, dtype=str, sep=';').fillna('')
        if len(df.columns) <= 1:
            df = pd.read_csv(file_path, dtype=str, sep=',').fillna('')
        return df
    except Exception as e:
        print(f"[!] Fehler beim Lesen von '{file_path}': {e}")
        return None

def check_codeplug():
    errors = []
    warnings = []

    # 1. DATEIEN EINLESEN
    df_ch = read_csv_safe('Channel_full.CSV')
    if df_ch is None:
        df_ch = read_csv_safe('Channel.CSV')

    df_z = read_csv_safe('Zone.CSV')
    df_s = read_csv_safe('ScanList.CSV')

    df_tg = read_csv_safe('talkgroups.csv')
    if df_tg is None:
        df_tg = read_csv_safe('DigitalContactList.CSV')

    df_rid = read_csv_safe('RadioIDList.CSV')

    known_channel_names = set()
    known_channel_ids = set()
    known_contact_names = set()
    known_radio_ids = set()

    print("=== STARTE CODEPLUG-VALIDIERUNG ===\n")

    # 2. RADIO ID LISTE PRÜFEN
    if df_rid is not None:
        print(f"[✓] Prüfe RadioIDList.CSV ({len(df_rid)} Eintrags-IDs)...")
        for idx, row in df_rid.iterrows():
            line_no = idx + 2
            name = row.get('Name', '').strip()
            rid = str(row.get('Radio ID', '')).strip()

            if name:
                known_radio_ids.add(name)
                if len(name) > 16:
                    errors.append(f"RadioIDList.CSV (Zeile {line_no}): Name '{name}' zu lang (max. 16 Zeichen).")
            if rid and not rid.isdigit():
                errors.append(f"RadioIDList.CSV (Zeile {line_no}): Radio ID '{rid}' ist nicht numerisch.")
    else:
        warnings.append("RadioIDList.CSV wurde nicht gefunden (wird für Radio-ID-Quervergleich übersprungen).")

    # 3. TALKGROUPS / CONTACTS PRÜFEN
    if df_tg is not None:
        print(f"[✓] Prüfe talkgroups.csv ({len(df_tg)} Contacts/TGs)...")
        for idx, row in df_tg.iterrows():
            line_no = idx + 2
            name = row.get('Name', '').strip()
            tg_id = str(row.get('Radio ID', '')).strip()

            if name:
                if name in known_contact_names:
                    warnings.append(f"talkgroups.csv (Zeile {line_no}): doppelter Contact-Name '{name}'.")
                known_contact_names.add(name)

                if len(name) > 16:
                    errors.append(f"talkgroups.csv (Zeile {line_no}): Contact '{name}' zu lang (max. 16 Zeichen).")
            else:
                errors.append(f"talkgroups.csv (Zeile {line_no}): Leerer Contact-Name.")

            if not tg_id.isdigit():
                errors.append(f"talkgroups.csv (Zeile {line_no}): TG/Radio ID '{tg_id}' muss numerisch sein.")
    else:
        warnings.append("talkgroups.csv wurde nicht gefunden (wird für DMR-Contact-Quervergleich übersprungen).")

    # 4. CHANNEL.CSV PRÜFEN & QUERVERGLEICHE
    if df_ch is not None:
        print(f"[✓] Prüfe Channel.CSV/Channel_full.CSV ({len(df_ch)} Kanäle)...")
        if len(df_ch) > 4000:
            errors.append(f"Channel.CSV: Zu viele Kanäle ({len(df_ch)}). AnyTone unterstützt max. 4000.")

        for idx, row in df_ch.iterrows():
            line_no = idx + 2
            ch_no = row.get('No.', '').strip()
            ch_name = row.get('Channel Name', '').strip()
            ch_type = row.get('Channel Type', '').strip()
            contact = row.get('Contact', '').strip()
            radio_id_ref = row.get('Radio ID', '').strip()

            # Kanal-ID Duplikate prüfen
            if ch_no:
                if ch_no in known_channel_ids:
                    errors.append(f"Channel.CSV (Zeile {line_no}): Doppelte Kanalnummer/No. '{ch_no}'.")
                known_channel_ids.add(ch_no)

            # Kanalname Eindeutigkeit & Länge prüfen
            if ch_name:
                if ch_name in known_channel_names:
                    errors.append(f"Channel.CSV (Zeile {line_no}): Doppelter Kanalname '{ch_name}' (Verursacht Name Conflict!).")
                known_channel_names.add(ch_name)

                if len(ch_name) > 16:
                    errors.append(f"Channel.CSV (Zeile {line_no}): Kanalname '{ch_name}' ist zu lang ({len(ch_name)}/16 Zeichen).")
                if re.search(r'[äöüÄÖÜß]', ch_name):
                    warnings.append(f"Channel.CSV (Zeile {line_no}): Name '{ch_name}' enthält Umlaute.")
            else:
                errors.append(f"Channel.CSV (Zeile {line_no}): Leerer Kanalname.")

            # Frequenzen
            for f_col in ['Receive Frequency', 'Transmit Frequency']:
                val = row.get(f_col, '')
                try:
                    f = float(val)
                    if f <= 0:
                        errors.append(f"Channel.CSV (Zeile {line_no}): Ungültige Frequenz '{val}' in {f_col}.")
                except ValueError:
                    errors.append(f"Channel.CSV (Zeile {line_no}): {f_col} '{val}' ist keine Zahl.")

            # Quervergleich: Radio ID in RadioIDList.CSV?
            if radio_id_ref and known_radio_ids and radio_id_ref not in known_radio_ids:
                errors.append(f"Channel.CSV (Zeile {line_no}): Radio ID Name '{radio_id_ref}' existiert nicht in RadioIDList.CSV.")

            # Quervergleich: Contact bei Digital-Kanal in talkgroups.csv?
            if 'D-Digital' in ch_type and contact != 'None':
                if known_contact_names and contact not in known_contact_names:
                    errors.append(f"Channel.CSV (Zeile {line_no}): Contact '{contact}' existiert nicht in talkgroups.csv!")

    else:
        errors.append("Channel.CSV / Channel_full.CSV nicht gefunden!")

    # 5. ZONE.CSV PRÜFEN (Name, Limits, Frequenz-Pipes)
    if df_z is not None:
        print(f"[✓] Prüfe Zone.CSV ({len(df_z)} Zonen)...")
        zone_names = set()
        for idx, row in df_z.iterrows():
            line_no = idx + 2
            z_name = row.get('Zone Name', '').strip()

            if len(z_name) > 16:
                errors.append(f"Zone.CSV (Zeile {line_no}): Zonenname '{z_name}' zu lang ({len(z_name)}/16 Zeichen).")
            if z_name in zone_names:
                errors.append(f"Zone.CSV (Zeile {line_no}): Doppelter Zonenname '{z_name}'.")
            zone_names.add(z_name)

            members = [m.strip() for m in row.get('Zone Channel Member', '').split('|') if m.strip()]
            rx_freqs = [f.strip() for f in row.get('Zone Channel Member RX Frequency', '').split('|') if f.strip()]
            tx_freqs = [f.strip() for f in row.get('Zone Channel Member TX Frequency', '').split('|') if f.strip()]

            if len(members) > 250:
                errors.append(f"Zone.CSV (Zeile {line_no}): Zone '{z_name}' hat {len(members)} Kanäle (max. 250 erlaubt).")

            # Frequenz-Vollständigkeit in Zonen prüfen
            if len(members) != len(rx_freqs) or len(members) != len(tx_freqs):
                errors.append(f"Zone.CSV (Zeile {line_no}): Zone '{z_name}' hat unvollständige Frequenz-Einträge (Mitglieder: {len(members)}, RX-Freqs: {len(rx_freqs)}, TX-Freqs: {len(tx_freqs)}).")

            # Quervergleich: Existieren alle Zonen-Mitglieder in Channel.CSV?
            if known_channel_names:
                missing = [m for m in members if m not in known_channel_names]
                if missing:
                    errors.append(f"Zone.CSV (Zeile {line_no}): Zone '{z_name}' enthält unbekannte Kanäle: {missing[:3]}")

    # 6. SCANLIST.CSV PRÜFEN (Name, Limits, Frequenz-Pipes)
    if df_s is not None:
        print(f"[✓] Prüfe ScanList.CSV ({len(df_s)} Scan-Listen)...")
        scan_names = set()
        for idx, row in df_s.iterrows():
            line_no = idx + 2
            s_name = row.get('Scan List Name', '').strip()

            if len(s_name) > 16:
                errors.append(f"ScanList.CSV (Zeile {line_no}): Name '{s_name}' zu lang ({len(s_name)}/16 Zeichen).")
            if s_name in scan_names:
                errors.append(f"ScanList.CSV (Zeile {line_no}): Doppelte Scan-Liste '{s_name}'.")
            scan_names.add(s_name)

            members = [m.strip() for m in row.get('Scan Channel Member', '').split('|') if m.strip()]
            rx_freqs = [f.strip() for f in row.get('Scan Channel Member RX Frequency', '').split('|') if f.strip()]
            tx_freqs = [f.strip() for f in row.get('Scan Channel Member TX Frequency', '').split('|') if f.strip()]

            if len(members) > 50:
                errors.append(f"ScanList.CSV (Zeile {line_no}): Liste '{s_name}' hat {len(members)} Kanäle (max. 50 erlaubt).")

            # Frequenz-Vollständigkeit in Scanlisten prüfen
            if len(members) != len(rx_freqs) or len(members) != len(tx_freqs):
                errors.append(f"ScanList.CSV (Zeile {line_no}): ScanList '{s_name}' fehlen Frequenzdaten! (Importfehler --3-- droht)")

            # Quervergleich: Existieren alle Scan-Mitglieder in Channel.CSV?
            if known_channel_names:
                missing = [m for m in members if m not in known_channel_names]
                if missing:
                    errors.append(f"ScanList.CSV (Zeile {line_no}): ScanList '{s_name}' enthält unbekannte Kanäle: {missing[:3]}")

    # ERGEBNISAUSGABE
    print("\n" + "="*60)
    print(" VALIDIERUNGS-ERGEBNIS")
    print("="*60)

    if warnings:
        print(f"\n[WARNUNGEN: {len(warnings)}]")
        for w in warnings[:15]:
            print(f" - {w}")

    if errors:
        print(f"\n[FEHLER GEFUNDEN: {len(errors)}]")
        for e in errors[:25]:
            print(f" [X] {e}")
        if len(errors) > 25:
            print(f" ... und {len(errors) - 25} weitere Fehler.")
        print("\nBitte behebe die genannten Fehler vor dem Import in die CPS!")
    else:
        print("\nKeine kritischen Fehler gefunden! Der Codeplug sollte sich sauber importieren lassen.")

if __name__ == "__main__":
    check_codeplug()
