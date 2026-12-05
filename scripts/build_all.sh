#!/usr/bin/env bash
# Gera todos os artefatos que nao dependem de Windows (Linux + Debian + Android).
# Uso: ./scripts/build_all.sh [versao]
set -euo pipefail

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
VERSION="${1:-${VERSION:-1.0.0}}"

"$ROOT/scripts/build_linux_x64.sh"
"$ROOT/scripts/build_deb.sh" "$VERSION"
"$ROOT/scripts/build_android_termux.sh"

if python3 -m PyInstaller --version >/dev/null 2>&1; then
    "$ROOT/scripts/build_linux_binary.sh"
else
    echo "PyInstaller ausente: pulando o binario Linux nativo." >&2
fi

ls -lh "$ROOT/dist"
