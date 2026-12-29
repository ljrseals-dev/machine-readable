#!/usr/bin/env bash
# Uses real FTLC if it is on PATH, otherwise the g++ shim in tests/.
set -euo pipefail
cd "$(dirname "$0")/.."
if command -v ftlc >/dev/null 2>&1; then export MT_TEST_FTLC=ftlc; fi
python3 -m unittest discover tests -v
