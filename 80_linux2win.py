#!/usr/bin/env python3
import sys

def convert_to_windows(file_paths):
    for path in file_paths:
        try:
            with open(path, 'rb') as f:
                content = f.read()
            # Zuerst vereinheitlichen (falls gemischt), dann nach CRLF wandeln
            normalized = content.replace(b'\r\n', b'\n').replace(b'\r', b'\n')
            windows_content = normalized.replace(b'\n', b'\r\n')

            with open(path, 'wb') as f:
                f.write(windows_content)
            print(f"[✓] {path} -> Windows (CRLF)")
        except Exception as e:
            print(f"[X] Fehler bei Datei '{path}': {e}", file=sys.stderr)

if __name__ == '__main__':
    if len(sys.argv) < 2:
        print("Nutzung: python3 linux2win.py <datei1> [datei2 ...]")
        sys.exit(1)
    convert_to_windows(sys.argv[1:])
