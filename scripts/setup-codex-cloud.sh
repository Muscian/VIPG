#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")/.."
for tool in git ssh python3; do
    command -v "$tool" >/dev/null || { echo "Missing dependency: $tool" >&2; exit 1; }
done
python3 -c 'import sys; sys.exit("Python >= 3.11 required" if sys.version_info < (3, 11) else 0)'
python3 -m venv .venv
.venv/bin/python -m pip install -e '.[test,distribution]'
