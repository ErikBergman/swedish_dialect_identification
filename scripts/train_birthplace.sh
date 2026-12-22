#!/bin/bash
# Förhindra viloläge medan den återupptagbara träningen arbetar.
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ ! -x .venv/bin/python ]]; then
    echo "Kör först bash scripts/setup_imac.sh" >&2
    exit 1
fi
export OMP_NUM_THREADS=4
export OPENBLAS_NUM_THREADS=4
export VECLIB_MAXIMUM_THREADS=4
if [[ "$(uname -s)" == Darwin ]]; then
    exec caffeinate -i .venv/bin/python -u scripts/train_rixvox_birthplace.py "$@"
fi
exec .venv/bin/python -u scripts/train_rixvox_birthplace.py "$@"
