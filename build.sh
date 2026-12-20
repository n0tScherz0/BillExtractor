#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

# Ensure user-local Node.js is on PATH if present
export PATH="$HOME/.local/bin:$PATH"

echo "Building Vite frontend (ui/dist)..."
(cd ui && npm install && npm run build)

if [ ! -d ".venv" ]; then
  python3 -m venv .venv
fi

echo "Installing Python dependencies..."
.venv/bin/python -m pip install --upgrade pip
.venv/bin/pip install -r requirements.txt pywebview pyinstaller

echo "Building standalone executable..."
.venv/bin/pyinstaller --clean --noconfirm SolarGridBillOps.spec

echo ""
echo "Build complete: dist/SolarGridBillOps"
