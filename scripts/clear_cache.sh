#!/usr/bin/env bash
# Remove cached thought binaries and sources.
set -euo pipefail
CACHE="${MACHINE_THOUGHT_CACHE:-${HOME:?HOME is not set}/.machine_thought_cache}"
case "$CACHE" in ""|"/"|"$HOME") echo "Refusing to delete '$CACHE'"; exit 1;; esac
if [[ -d "$CACHE" ]]; then
    rm -rf -- "$CACHE"
    echo "Cleared $CACHE"
else
    echo "No cache directory at $CACHE"
fi
