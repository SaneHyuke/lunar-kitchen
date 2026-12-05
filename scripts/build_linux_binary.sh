#!/usr/bin/env bash
# Gera um executavel Linux nativo (PyInstaller, modo onedir) com as
# ferramentas e scripts ao lado do binario.
set -euo pipefail

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
# shellcheck source=scripts/lib_bundle.sh
source "$ROOT/scripts/lib_bundle.sh"

if [[ "$(uname -s)" != "Linux" ]]; then
    echo "Build this binary on Linux." >&2
    exit 1
fi

if ! command -v python3 >/dev/null 2>&1; then
    echo "python3 is required." >&2
    exit 1
fi

if ! python3 -m PyInstaller --version >/dev/null 2>&1; then
    echo "PyInstaller is required: python3 -m pip install pyinstaller" >&2
    exit 1
fi

OUTPUT="${1:-$ROOT/dist/lunar-kitchen-linux-x64-binary.tar.gz}"
OUTPUT_DIR="$(dirname -- "$OUTPUT")"
mkdir -p "$OUTPUT_DIR"
OUTPUT_DIR="$(cd -- "$OUTPUT_DIR" && pwd)"
OUTPUT="$OUTPUT_DIR/$(basename -- "$OUTPUT")"

STAGING="$(mktemp -d)"
WORK="$(mktemp -d)"
trap 'rm -rf "$STAGING" "$WORK"' EXIT

python3 -m PyInstaller \
    --noconfirm --clean --onedir \
    --name lunar-kitchen \
    --distpath "$STAGING" \
    --workpath "$WORK" \
    --specpath "$WORK" \
    "$ROOT/gui.py"

APP="$STAGING/lunar-kitchen"
cp -a "$ROOT/tools" "$ROOT/scripts" "$ROOT/README.md" "$APP/"
mkdir -p "$APP/Projects"
rm -f "$APP/tools/project"
touch "$APP/Projects/.gitkeep"
clean_pycache "$APP"

make_tarball "$STAGING" lunar-kitchen "$OUTPUT"
