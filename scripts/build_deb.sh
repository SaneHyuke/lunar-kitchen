#!/usr/bin/env bash
# Gera o pacote Debian (.deb) do Lunar Kitchen.
# Uso: ./scripts/build_deb.sh [versao]
set -euo pipefail

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
# shellcheck source=scripts/lib_bundle.sh
source "$ROOT/scripts/lib_bundle.sh"

VERSION="${1:-${VERSION:-1.0.0}}"
VERSION="${VERSION#v}"
ARCH="all"
PACKAGE="lunar-kitchen"
OUTPUT="$ROOT/dist/${PACKAGE}_${VERSION}_${ARCH}.deb"

if ! command -v dpkg-deb >/dev/null 2>&1; then
    echo "dpkg-deb is required to build the .deb package." >&2
    exit 1
fi

STAGING="$(mktemp -d)"
trap 'rm -rf "$STAGING"' EXIT

APPDIR="$STAGING/opt/$PACKAGE"
copy_app_payload "$APPDIR"
verify_app_payload "$APPDIR"

install -Dm644 "$ROOT/packaging/lunar-kitchen.desktop" \
    "$STAGING/usr/share/applications/lunar-kitchen.desktop"

install -Dm644 "$ROOT/tools/assets/lunar_logo.png" \
    "$STAGING/usr/share/icons/hicolor/256x256/apps/lunar-kitchen.png"
install -Dm644 "$ROOT/tools/assets/lunar_logo_64.png" \
    "$STAGING/usr/share/icons/hicolor/64x64/apps/lunar-kitchen.png"

mkdir -p "$STAGING/usr/bin"
ln -s "/opt/$PACKAGE/lunar-kitchen" "$STAGING/usr/bin/lunar-kitchen"

INSTALLED_SIZE="$(du -sk "$STAGING" | cut -f1)"

mkdir -p "$STAGING/DEBIAN"
sed \
    -e "s|@VERSION@|$VERSION|g" \
    -e "s|@INSTALLED_SIZE@|$INSTALLED_SIZE|g" \
    "$ROOT/packaging/deb/control.in" > "$STAGING/DEBIAN/control"

(
    cd "$STAGING"
    find opt usr -type f -print0 | xargs -0 md5sum > DEBIAN/md5sums
)

mkdir -p "$(dirname -- "$OUTPUT")"
dpkg-deb --build --root-owner-group "$STAGING" "$OUTPUT"
dpkg-deb --info "$OUTPUT" >/dev/null
printf 'Created %s\n' "$OUTPUT"
