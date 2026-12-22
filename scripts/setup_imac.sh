#!/bin/bash
# Installera den fristående RixVox-träningen på Apple Silicon.
set -euo pipefail

cd "$(dirname "$0")/.."
if [[ "$(uname -s)" != Darwin || "$(uname -m)" != arm64 ]]; then
    echo "Installationen kräver macOS med Apple Silicon. Öppna Terminal utan Rosetta." >&2
    exit 1
fi
if [[ -x /opt/homebrew/bin/brew ]]; then
    eval "$(/opt/homebrew/bin/brew shellenv)"
fi
if ! command -v brew >/dev/null 2>&1; then
    echo "Installera Homebrew från https://brew.sh och kör sedan detta kommando igen." >&2
    exit 1
fi
if ! brew list --versions python@3.14 >/dev/null 2>&1; then
    brew install python@3.14
fi
python_path="$(brew --prefix python@3.14)/bin/python3.14"
if [[ ! -x .venv/bin/python ]]; then
    "$python_path" -m venv .venv
fi
.venv/bin/python - <<'PY'
import platform
import sys
if sys.version_info[:2] != (3, 14) or platform.machine() != 'arm64':
    raise SystemExit('Befintlig .venv behöver Python 3.14 på arm64. Använd en separat ny klon.')
PY
.venv/bin/python -m pip install --only-binary=:all: --require-hashes --no-cache-dir \
    -r requirements-training.lock -r requirements-klang.lock
.venv/bin/python -m pip check
.venv/bin/python scripts/train_rixvox_birthplace.py --help >/dev/null
echo "Installation klar. Starta från repots rot med bash scripts/train_birthplace.sh"
