#!/usr/bin/env bash
set -euo pipefail

SOURCE="${BASH_SOURCE[0]}"
if command -v readlink >/dev/null 2>&1; then
    RESOLVED="$(readlink -f "$SOURCE" 2>/dev/null || true)"
    if [[ -n "$RESOLVED" ]]; then
        SOURCE="$RESOLVED"
    fi
fi
ROOT="$(cd -- "$(dirname -- "$SOURCE")" && pwd)"
exec "$ROOT/lunar-kitchen" "$@"
