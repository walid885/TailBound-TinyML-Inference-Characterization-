#!/usr/bin/env bash
# Open a shell with ESP-IDF loaded, at the repo root, and start Claude Code in it.
# Usage:  ./scripts/claude-shell.sh            (IDF at ~/esp/esp-idf)
#         IDF_EXPORT=/path/to/export.sh ./scripts/claude-shell.sh
set -e
cd "$(dirname "$0")/.."
IDF_EXPORT="${IDF_EXPORT:-$HOME/esp/esp-idf/export.sh}"
if [ ! -f "$IDF_EXPORT" ]; then
  echo "ESP-IDF export script not found at $IDF_EXPORT - set IDF_EXPORT=..." >&2
  exit 1
fi
# shellcheck disable=SC1090
. "$IDF_EXPORT" > /dev/null
echo "ESP-IDF: $(idf.py --version)"
echo "Host Python: $(.venv/bin/python --version 2>/dev/null || echo 'missing - run: python3 -m venv .venv && .venv/bin/pip install -r requirements.txt')"
echo "Serial devices:"; ls /dev/ttyUSB* /dev/ttyACM* 2>/dev/null || echo "  none found"
exec claude "$@"
