#!/usr/bin/env bash
# Gera o pacote portatil para Android/Termux (interface Tkinter).
set -euo pipefail

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
# shellcheck source=scripts/lib_bundle.sh
source "$ROOT/scripts/lib_bundle.sh"

OUTPUT="${1:-$ROOT/dist/lunar-kitchen-android-termux.tar.gz}"
OUTPUT_DIR="$(dirname -- "$OUTPUT")"
mkdir -p "$OUTPUT_DIR"
OUTPUT_DIR="$(cd -- "$OUTPUT_DIR" && pwd)"
OUTPUT="$OUTPUT_DIR/$(basename -- "$OUTPUT")"

STAGING="$(mktemp -d)"
trap 'rm -rf "$STAGING"' EXIT
BUNDLE="$STAGING/lunar-kitchen"

mkdir -p "$BUNDLE/tools" "$BUNDLE/Projects"
cp -a "$ROOT/lunar-kitchen" "$ROOT/gui.sh" "$ROOT/README.md" "$ROOT/scripts" "$BUNDLE/"
for module in "${APP_MODULES[@]}"; do
    require_file "$ROOT/$module"
    cp -a "$ROOT/$module" "$BUNDLE/"
done
cp -a "$ROOT/tools/checker" "$BUNDLE/tools/"
cp -a "$ROOT/tools/assets" "$BUNDLE/tools/"
cp -a "$ROOT/packaging/termux/install-termux.sh" "$BUNDLE/"
cp -a "$ROOT/packaging/termux/README.txt" "$BUNDLE/README-ANDROID.txt"
touch "$BUNDLE/Projects/.gitkeep"

# O shebang padrão usa /usr/bin/env, que não existe no Termux.
for script in lunar-kitchen gui.sh install-termux.sh; do
    sed -i '1s|^#!.*|#!/data/data/com.termux/files/usr/bin/bash|' "$BUNDLE/$script"
    chmod +x "$BUNDLE/$script"
done
clean_pycache "$BUNDLE"

verify_app_payload "$BUNDLE"
make_tarball "$STAGING" lunar-kitchen "$OUTPUT"
