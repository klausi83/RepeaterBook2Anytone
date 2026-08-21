#!/usr/bin/env python3
import sys

def convert_to_linux(file_paths):
    for path in file_paths:
        try:
            with open(path, 'rb') as f:
                content = f.read()
            # Alle Windows CR-Zeichen (\r) entfernen
            linux_content = content.replace(b'\r\n', b'\n').replace(b'\r', b'\n')

            with open(path, 'wb') as f:
                f.write(linux_content)
            print(f"[✓] {path} -> Linux (LF)")
        except Exception as e:
            print(f"[X] Fehler bei Datei '{path}': {e}", file=sys.stderr)

if __name__ == '__main__':
    if len(sys.argv) < 2:
        print("Nutzung: python3 win2linux.py <datei1> [datei2 ...]")
        sys.exit(1)
    convert_to_linux(sys.argv[1:])
