Lunar Kitchen - Android / Termux
===============================

Este pacote roda a interface do Lunar Kitchen dentro do Termux (Android).

Requisitos
----------
1. Termux instalado (F-Droid ou GitHub).
2. Termux:X11 instalado para exibir a interface grafica.
3. Conexao com a internet para instalar os pacotes do Termux.

Instalacao
----------
Extraia o pacote e execute:

    bash install-termux.sh

O instalador instala python, python-tkinter, bash e coreutils.

Execucao
--------
Dentro de uma sessao grafica do Termux:X11:

    ./lunar-kitchen

Se necessario:

    bash lunar-kitchen

Limitacoes
----------
- Os binarios de unpack/repack/mount incluidos na versao Linux sao x86_64 e
  nao executam em aparelhos ARM. Os botoes desses fluxos exibem erro.
- A geracao de imagens EROFS/EXT4/F2FS depende das ferramentas do sistema
  (mkfs.erofs, mkfs.ext4, mkfs.f2fs, sload.f2fs), que normalmente nao estao
  disponiveis no Termux.
- O gerenciamento de projetos e arquivos funciona localmente.
- Para os fluxos completos de ROM Android, use a versao Linux (.deb ou tar.gz).
