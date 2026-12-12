#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:$PATH"
PY="$HOME/Library/Application Support/MOGG AI/.venv/bin/python"
[[ -x "$PY" ]] || { echo 'Run install.command first.'; exit 1; }
cd engine
"$PY" diagnostics.py
"$PY" -m unittest -v test_impact test_final test_mirror test_premiere
"$PY" smoke_test.py
