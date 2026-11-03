#!/usr/bin/env bash
set -euo pipefail
PROJECT_ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PROJECT_ROOT"
export OMP_NUM_THREADS=1
export OPENBLAS_NUM_THREADS=1
export VECLIB_MAXIMUM_THREADS=1
export PYTHONUNBUFFERED=1

python3 - <<'PY'
import shutil, sys
if sys.version_info[:2] != (3, 14):
    raise SystemExit('Startkommandot är verifierat med Python 3.14. Välj den versionen på PATH.')
if shutil.disk_usage('.').free < 6 * 1024**3:
    raise SystemExit('Behöver minst 6 GiB ledigt för diskreserv.')
if not shutil.which('rclone'):
    raise SystemExit('rclone saknas på PATH.')
PY
if [ ! -x .venv/bin/python ]; then
    python3 -m venv .venv
fi
if ! .venv/bin/python - <<'PY'
from importlib.metadata import version
from pathlib import Path
for line in Path('requirements-training.lock').read_text().splitlines():
    if line and not line.startswith('#'):
        name, expected = line.split()[0].split('==')
        if version(name) != expected:
            raise SystemExit(1)
PY
then
    .venv/bin/python - <<'PY'
import shutil
if shutil.disk_usage('.').free < 6 * 1024**3 + 512 * 1024**2:
    raise SystemExit('Behöver minst 6,5 GiB ledigt när träningspaket måste installeras.')
PY
    .venv/bin/python -m pip install --only-binary=:all: --require-hashes --no-cache-dir -r requirements-training.lock
fi
exec .venv/bin/python scripts/train.py "$@"
