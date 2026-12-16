#!/bin/sh
set -eu
cd "$(dirname "$0")"
if ! command -v python3 >/dev/null 2>&1; then
    echo "Python 3.9 or later is required. See README.md." >&2
    exit 1
fi
exec python3 -I -B scripts/update.py
