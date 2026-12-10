#!/usr/bin/env bash
set -euo pipefail

echo "==> Installing dependencies for Debian / Ubuntu..."

if ! command -v apt-get >/dev/null 2>&1; then
  echo "Error: apt-get not found. This script is for Debian/Ubuntu systems." >&2
  exit 1
fi

sudo apt-get update
sudo apt-get install -y \
  python3 \
  python3-pip \
  python3-tk

echo ""
echo "==> Installing Python packages (pyserial, pyinstaller)..."
# On newer Debian/Ubuntu (PEP 668), prefer --user to avoid system package conflicts.
if python3 -m pip install --help 2>&1 | grep -q -- "--break-system-packages"; then
  python3 -m pip install --upgrade --user pyserial pyinstaller
else
  python3 -m pip install --upgrade --user pyserial pyinstaller
fi

echo ""
echo "Done."
echo "Run the app with:  python3 OffsetCalc.py"
echo "Build (optional): ./build_linux.sh"
echo ""
echo "Note: If 'pip install' fails due to externally-managed environment (PEP 668),"
echo "      create a venv: python3 -m venv .venv && source .venv/bin/activate && pip install pyserial pyinstaller"
