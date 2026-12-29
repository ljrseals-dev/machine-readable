#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
FTLC_BIN="${FTLC:-ftlc}"
if ! command -v "$FTLC_BIN" >/dev/null 2>&1; then
    echo "Compiler '$FTLC_BIN' not found. Run scripts/install_ftlc.sh or set FTLC=/path/to/ftlc."
    exit 1
fi
python3 machine_thought_ftlc.py demo
