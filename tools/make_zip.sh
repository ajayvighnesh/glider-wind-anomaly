#!/usr/bin/env bash
# Packs the project into one zip (without regenerable intermediate data).
# Usage: bash tools/make_zip.sh [output.zip]
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"; NAME="glider-wind-anomaly"
OUT="$(realpath -m "${1:-$ROOT/../$NAME.zip}")"
TMP="$(mktemp -d)"; cp -r "$ROOT" "$TMP/$NAME"
rm -rf "$TMP/$NAME/data/processed" "$TMP/$NAME/data/clean"
find "$TMP/$NAME" \( -name '__pycache__' -o -name '*.aux' -o -name '*.log' -o -name '*.out' \) -prune -exec rm -rf {} +
rm -f "$OUT"; (cd "$TMP" && zip -qr "$OUT" "$NAME"); rm -rf "$TMP"
echo "Wrote $OUT"
