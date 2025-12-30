#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
source .venv-scripts/bin/activate
export YOLO_CONFIG_DIR="$PWD/.yolo-config"
exec "$SHELL" -i
