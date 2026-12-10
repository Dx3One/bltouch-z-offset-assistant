#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
python3 -m pip install --upgrade pyinstaller pyserial
python3 -m PyInstaller --onefile --windowed --name OffsetCalc OffsetCalc.py
echo "Fertig: dist/OffsetCalc"
