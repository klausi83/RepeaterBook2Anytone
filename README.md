# RepeaterBook2Anytone

A toolset to convert Ham Radio RepeaterBook CSV exports into CSV files ready for import into Anytone CPS software.

> [!IMPORTANT]
> This code was generated using Gemini and is currently not optimized for seamless workflows.

## Overview
This system is designed to generate a comprehensive repeater and channel list for the **Anytone D578UVii**. Since the regional state ("Bundesland") field in German RepeaterBook exports is often unreliable, the first script enriches the data using the OpenStreetMap (OSM) API.

As the Anytone D578UVii only supports the 2m and 70cm amateur radio bands, the system filters frequencies accordingly. It then structures the data, creates zone files with human-readable names, and generates scan lists—all while adhering to the strict capacity limits of the radio. A validation script is included to ensure the final codeplug imports successfully into the CPS.

---

## Usage Instructions

The scripts should be executed in the following sequence:

### 1. Geocoding States (`01_Bundesland.py`)
Enriches missing regional states ("Bundesland") using the OpenStreetMap Nominatim API.
* **Input**: RepeaterBook CSV export file(s).
* **Usage**: `python 01_Bundesland.py <file_path>`

### 2. Filtering and Preprocessing (`05_Filter.py`)
Parses frequencies, filters for 2m/70cm bands, cleans CTCSS/DCS tones, and segments data into regional/mode-specific temporary files.
* **Input**: Geocoded CSV files.
* **Output**: `export_<Region>_<Mode>_<Band>.csv`
* **Usage**: `python 05_Filter.py <file_path>`

### 3. Channel, Zone, and Scan List Generation (`10_ChannelName.py`)
Generates the final Anytone-compatible files, handling text sanitization and enforcing name length/size constraints.
* **Input**: Intermediate `export_*.csv` files.
* **Output**: `Channel.CSV`, `Zone.CSV`, `ScanList.CSV`
* **Usage**: `python 10_ChannelName.py`

### 4. Simplex Concatenation (`20_Cat_Channels.py`)
Merges a manual simplex channel list (`Channel_Simplex.csv`) with the generated `Channel.CSV` and updates zones and scan lists accordingly.
* **Input**: `Channel.CSV`, `Zone.CSV`, `ScanList.CSV`, and `Channel_Simplex.csv`.
* **Output**: Updated `Channel_full.CSV`, `Zone.CSV`, and `ScanList.CSV` (US format).
* **Usage**: `python 20_Cat_Channels.py`

### 5. Line Ending Converter (`80_linux2win.py`)
**Important:** If preparing files on Linux, you must convert the resulting CSVs to Windows format (`CRLF`), otherwise the CPS software (running on Windows or Wine) will fail to read the line breaks.
* **Usage**: `python3 80_linux2win.py Channel_full.CSV Zone.CSV ScanList.CSV`

### 6. Codeplug Validator (`90_validate.py`)
Performs pre-import checks (e.g., name length exceeding 16 characters, duplicate IDs, exceeding the 4000-channel limit, or zone/scan-list overflows).
* **Usage**: `python 90_validate.py`

---

## Requirements
* Python 3.x
* Required Libraries: `pandas`, `requests`
* Import Environment: Anytone CPS (Windows or Wine)
