#!/usr/bin/env bash
set -euo pipefail

echo "==> Installing dependencies for Arch Linux / Omarchy..."

if ! command -v pacman >/dev/null 2>&1; then
  echo "Error: pacman not found. This script is for Arch-based systems." >&2
  exit 1
fi

sudo pacman -Syu --needed --noconfirm \
  python \
  python-pip \
  tk

echo ""
echo "==> Installing Python packages (pyserial, pyinstaller)..."
python3 -m pip install --upgrade --user pyserial pyinstaller

echo ""
echo "Done."
echo "Run the app with:  python3 OffsetCalc.py"
echo "Build (optional): ./build_linux.sh"
