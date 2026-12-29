#!/usr/bin/env bash
# Installs FTLC using the official installer (documented at github.com/rysana-os/ftlc).
# The script is downloaded to a temp file first so you can read it before it runs.
set -euo pipefail

tmp="$(mktemp)"
trap 'rm -f "$tmp"' EXIT
curl -fsSL https://ftlc.sh -o "$tmp"
echo "Downloaded installer ($(wc -c < "$tmp") bytes). Review it with: less $tmp"
read -r -p "Run it now? [y/N] " ans
[[ "$ans" =~ ^[Yy]$ ]] || { echo "Aborted."; exit 1; }
bash "$tmp"

if command -v ftlc >/dev/null 2>&1; then
    echo "FTLC is available: $(command -v ftlc)"
    ftlc --version || true
else
    echo "ftlc is not on PATH yet. If the installer printed an 'export PATH=...' line,"
    echo "add it to ~/.zshrc or ~/.bashrc and open a new shell."
    exit 1
fi
