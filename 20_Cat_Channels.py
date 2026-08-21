import os
import csv
import pandas as pd

ZONE_FILE = "Zone.CSV"
SCANLIST_FILE = "ScanList.CSV"


def read_csv_safe(file_path):
  """Liest CSV-Dateien flexibel ein."""
  if not os.path.exists(file_path):
    return None
  try:
    df = pd.read_csv(file_path, dtype=str, sep=";").fillna("")
    if len(df.columns) <= 1:
      df = pd.read_csv(file_path, dtype=str, sep=",").fillna("")
    return df
  except Exception as e:
    print(f"[!] Fehler beim Lesen von '{file_path}': {e}")
    return None


def process_concatenation():
  print(
      "=== STARTE ZUSAMMENFÜHRUNG IM US-FORMAT (KOMMA-TRENNZEICHEN) ==="
  )

  # 1. DATEIEN EINLESEN
  df_ch = read_csv_safe("Channel.CSV")
  df_simp = read_csv_safe("Channel_Simplex.csv")

  if df_ch is None or df_simp is None:
    print("[!] Fehler: 'Channel.CSV' oder 'Channel_Simplex.csv' fehlt!")
    return

  # 2. PRÜFUNG AUF ID-ÜBERSCHNEIDUNGEN
  rep_ids = set(df_ch["No."].astype(str).str.strip())
  simp_ids = set(df_simp["No."].astype(str).str.strip())
  overlap = rep_ids.intersection(simp_ids)

  if overlap:
    print(
        f"[!] WARNUNG: {len(overlap)} ID-Überschneidungen gefunden! Erste 5:"
        f" {list(overlap)[:5]}"
    )
  else:
    print("[✓] Keine Überschneidungen in den Kanal-IDs festgestellt.")

  # 3. CHANNEL_FULL.CSV ERZEUGEN (Eindeutige Namen sichern, originale IDs bleiben erhalten)
  used_names = set(df_ch["Channel Name"].dropna().tolist())
  simp_rows = []

  for _, row in df_simp.iterrows():
    base_name = str(row.get("Channel Name", "")).strip()
    final_name = base_name
    counter = 2
    while final_name in used_names:
      suffix = f" {counter}"
      max_len = 16 - len(suffix)
      final_name = f"{base_name[:max_len]}{suffix}"
      counter += 1

    used_names.add(final_name)
    row_dict = row.to_dict()
    row_dict["Channel Name"] = final_name
    simp_rows.append(row_dict)

  df_simp_unique = pd.DataFrame(simp_rows)
  df_full = pd.concat([df_ch, df_simp_unique], ignore_index=True)

  # US-Format Export (Kommasepariert)
  df_full.to_csv("Channel_full.CSV", index=False, encoding="utf-8",quoting=csv.QUOTE_ALL, sep=",")
  print(
      "[✓] 'Channel_full.CSV' im US-Format (Kommasepariert) erfolgreich"
      " gespeichert."
  )

  # 4. KANÄLE FÜR ZONEN & SCANLISTEN TRENNEN
  pmr_mask = df_simp_unique["Channel Name"].str.contains(
      "PMR", case=False, na=False
  )
  df_pmr = df_simp_unique[pmr_mask]
  df_afu = df_simp_unique[~pmr_mask]

  # 5. ZONEN ERGÄNZEN (US-Format)
  df_z = read_csv_safe(ZONE_FILE)
  if df_z is not None:
    new_zones = []
    next_z_id = len(df_z) + 1

    def build_zone_dict(z_id, z_name, df_subset):
      if df_subset.empty:
        return None

      names = df_subset["Channel Name"].astype(str).tolist()
      rx_freqs = df_subset["Receive Frequency"].astype(str).tolist()
      tx_freqs = df_subset["Transmit Frequency"].astype(str).tolist()

      first_ch, first_rx, first_tx = names[0], rx_freqs[0], tx_freqs[0]
      second_ch = names[1] if len(names) > 1 else first_ch
      second_rx = rx_freqs[1] if len(names) > 1 else first_rx
      second_tx = tx_freqs[1] if len(names) > 1 else first_tx

      return {
          "No.": str(z_id),
          "Zone Name": z_name,
          "Zone Channel Member": "|".join(names),
          "Zone Channel Member RX Frequency": "|".join(rx_freqs),
          "Zone Channel Member TX Frequency": "|".join(tx_freqs),
          "A Channel": first_ch,
          "A Channel RX Frequency": first_rx,
          "A Channel TX Frequency": first_tx,
          "B Channel": second_ch,
          "B Channel RX Frequency": second_rx,
          "B Channel TX Frequency": second_tx,
          "Zone Hide": "0",
      }

    z_afu = build_zone_dict(next_z_id, "Simplex AFU", df_afu)
    if z_afu:
      new_zones.append(z_afu)
      next_z_id += 1

    z_pmr = build_zone_dict(next_z_id, "PMR", df_pmr)
    if z_pmr:
      new_zones.append(z_pmr)

    if new_zones:
      for col in df_z.columns:
        for nz in new_zones:
          if col not in nz:
            nz[col] = ""

      df_z_updated = pd.concat([df_z, pd.DataFrame(new_zones)], ignore_index=True)
      df_z_updated.to_csv(ZONE_FILE, index=False, encoding="utf-8",quoting=csv.QUOTE_ALL, sep=",")
      print(f"[✓] Zonen in '{ZONE_FILE}' im US-Format aktualisiert.")

  # 6. SCAN-LISTEN ERGÄNZEN (US-Format)
  df_s = read_csv_safe(SCANLIST_FILE)
  if df_s is not None:
    new_scans = []
    next_s_id = len(df_s) + 1

    def build_scan_entry(s_id, s_name, df_subset):
      if df_subset.empty:
        return None
      names = df_subset["Channel Name"].astype(str).tolist()
      rx_freqs = df_subset["Receive Frequency"].astype(str).tolist()
      tx_freqs = df_subset["Transmit Frequency"].astype(str).tolist()

      p1_ch, p1_rx, p1_tx = names[0], rx_freqs[0], tx_freqs[0]
      p2_ch = names[1] if len(names) > 1 else p1_ch
      p2_rx = rx_freqs[1] if len(names) > 1 else p1_rx
      p2_tx = tx_freqs[1] if len(names) > 1 else p1_tx

      return {
          "No.": str(s_id),
          "Scan List Name": s_name,
          "Scan Channel Member": "|".join(names),
          "Scan Channel Member RX Frequency": "|".join(rx_freqs),
          "Scan Channel Member TX Frequency": "|".join(tx_freqs),
          "Scan Mode": "Off",
          "Priority Channel Select": "Off",
          "Priority Channel 1": p1_ch,
          "Priority Channel 1 RX Frequency": p1_rx,
          "Priority Channel 1 TX Frequency": p1_tx,
          "Priority Channel 2": p2_ch,
          "Priority Channel 2 RX Frequency": p2_rx,
          "Priority Channel 2 TX Frequency": p2_tx,
          "Revert Channel": "Selected",
          "Look Back Time A[s]": "1.5",
          "Look Back Time B[s]": "2.5",
          "Dropout Delay Time[s]": "2.9",
          "Dwell Time[s]": "2.9",
      }

    if not df_afu.empty:
      for i in range(0, len(df_afu), 50):
        chunk = df_afu.iloc[i : i + 50]
        s_name = "SC_Simplex_AFU" if i == 0 else f"SC_AFU_{i//50 + 1}"
        scan_dict = build_scan_entry(next_s_id, s_name, chunk)
        if scan_dict:
          new_scans.append(scan_dict)
          next_s_id += 1

    if not df_pmr.empty:
      scan_dict = build_scan_entry(next_s_id, "SC_PMR", df_pmr)
      if scan_dict:
        new_scans.append(scan_dict)

    if new_scans:
      for col in df_s.columns:
        for ns in new_scans:
          if col not in ns:
            ns[col] = ""

      df_s_updated = pd.concat([df_s, pd.DataFrame(new_scans)], ignore_index=True)
      df_s_updated.to_csv(SCANLIST_FILE, index=False, encoding="utf-8",quoting=csv.QUOTE_ALL, sep=",")
      print(f"[✓] Scan-Listen in '{SCANLIST_FILE}' im US-Format aktualisiert.")


if __name__ == "__main__":
  process_concatenation()
