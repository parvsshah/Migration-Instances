#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LAYER_DIR="${SCRIPT_DIR}/../backend/lambda-layer"
PYTHON_BIN="${PYTHON_BIN:-python3}"

rm -rf "${LAYER_DIR}/python"
mkdir -p "${LAYER_DIR}/python"

"${PYTHON_BIN}" -m pip install \
  --disable-pip-version-check \
  --no-cache-dir \
  -r "${LAYER_DIR}/requirements.txt" \
  -t "${LAYER_DIR}/python"

echo "Lambda Layer dependencies installed in: ${LAYER_DIR}/python"
