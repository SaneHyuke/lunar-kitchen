#!/bin/bash
# Inicia a interface grafica (GUI) da Lunar Kitchen.
# Uso: ./gui.sh

if [ ! -e ./tools/checker ]; then
    echo "[Erro 1] Voce nao esta no diretorio correto!"
    echo "Encerrando... Execute a partir da raiz da Lunar Kitchen."
    exit 1
fi

if command -v python3 >/dev/null 2>&1; then
    PY=python3
else
    echo "[Erro 2] python3 nao encontrado. Instale com:"
    echo "  sudo apt update && sudo apt install -y python3 python3-tk"
    exit 1
fi

# Verifica suporte Tkinter
if ! "$PY" -c "import tkinter" >/dev/null 2>&1; then
    echo "[Erro 3] Tkinter nao disponivel. Instale com:"
    echo "  sudo apt update && sudo apt install -y python3-tk"
    exit 1
fi

exec "$PY" "$(dirname "$0")/gui.py"
