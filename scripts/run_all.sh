#!/usr/bin/env bash
# Full reproduction: tests -> smoke test -> every condition for every configured topic -> tables.
set -euo pipefail
cd "$(dirname "$0")/.."
PY="${PY:-python}"
$PY -m pytest tests -q
$PY run.py --smoke --ablations
mkdir -p runs
$PY run.py --stage evaluate 2>&1 | tee runs/evaluate.log
$PY run.py --stage report
