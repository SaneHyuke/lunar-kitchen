#!/data/data/com.termux/files/usr/bin/bash
# Instalador do Lunar Kitchen no Termux (Android).
# Execute com: bash install-termux.sh
set -euo pipefail

HERE="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"

echo "== Lunar Kitchen :: Termux (Android) =="
echo "Instalando Python, Tkinter e utilitarios basicos..."
pkg update -y || true
pkg install -y python python-tkinter bash coreutils

if ! python -c "import tkinter" >/dev/null 2>&1; then
    echo "[erro] Tkinter nao esta disponivel neste Termux." >&2
    echo "       Tente: pkg install python-tkinter" >&2
    exit 1
fi

chmod +x "$HERE/lunar-kitchen" "$HERE/gui.sh" 2>/dev/null || true

cat <<'MSG'

Dependencias instaladas. Proximos passos:
  1. Instale o app Termux:X11 (F-Droid) e abra uma sessao grafica.
     Um gerenciador de janelas (ex.: openbox) pode ser necessario.
  2. Na sessao grafica do Termux, entre nesta pasta e execute:
       ./lunar-kitchen
  3. Se o comando direto falhar, use:
       bash lunar-kitchen

Limitacoes no Android/Termux:
  - unpack/repack/mount usam ferramentas Linux x86_64 e nao funcionam em ARM.
  - a geracao de imagens EROFS/EXT4/F2FS depende de ferramentas externas.
  - para os fluxos completos de ROM, use a versao Linux (tar.gz ou .deb).

MSG
