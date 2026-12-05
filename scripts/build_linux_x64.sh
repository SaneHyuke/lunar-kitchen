#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
# shellcheck source=scripts/lib_bundle.sh
source "$ROOT/scripts/lib_bundle.sh"

if [[ "$(uname -s)" != "Linux" || "$(uname -m)" != "x86_64" ]]; then
    echo "Build this distribution on Linux x86_64." >&2
    exit 1
fi

if ! command -v tar >/dev/null 2>&1; then
    echo "tar is required to build the distribution." >&2
    exit 1
fi

OUTPUT="${1:-$ROOT/dist/lunar-kitchen-linux-x64.tar.gz}"
OUTPUT_DIR="$(dirname -- "$OUTPUT")"
mkdir -p "$OUTPUT_DIR"
OUTPUT_DIR="$(cd -- "$OUTPUT_DIR" && pwd)"
OUTPUT="$OUTPUT_DIR/$(basename -- "$OUTPUT")"

STAGING="$(mktemp -d)"
trap 'rm -rf "$STAGING"' EXIT
BUNDLE="$STAGING/lunar-kitchen"

copy_app_payload "$BUNDLE"
verify_app_payload "$BUNDLE"
make_tarball "$STAGING" lunar-kitchen "$OUTPUT"
