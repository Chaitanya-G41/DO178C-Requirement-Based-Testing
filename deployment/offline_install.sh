#!/usr/bin/env bash
set -euo pipefail
project_dir="$(cd "$(dirname "$0")/.." && pwd)"
python3 -m venv "$project_dir/.venv"
"$project_dir/.venv/bin/python" -m pip install --no-index --find-links "$project_dir/wheelhouse" -r "$project_dir/requirements.txt"
"$project_dir/.venv/bin/python" -m pytest -q "$project_dir/tests"
