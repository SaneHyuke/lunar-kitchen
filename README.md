# Lunar Kitchen

Interface gráfica para organizar projetos de ROM Android e executar ferramentas
de unpack, repack e manutenção de imagens no Linux.

> **Estado do projeto:** o aplicativo combina uma interface Python/Tkinter com
> scripts Bash existentes. Nem todas as operações foram migradas para a
> interface, e vários recursos ainda estão em desenvolvimento ou são ideias
> para versões futuras.

## Requisitos

O projeto é voltado principalmente a distribuições Linux baseadas em Debian.
Instale os requisitos básicos com:

```bash
sudo apt update
sudo apt install python3 python3-tk bash android-sdk-libsparse-utils simg2img
```

`lz4` é opcional e necessário apenas para compressão e descompressão nesse
formato:

```bash
sudo apt install lz4
```

Para gerar imagens de partição (`erofs`, `ext4` e `f2fs`), instale as
ferramentas de sistema correspondentes:

```bash
sudo apt install erofs-utils e2fsprogs f2fs-tools
```

A tela **Compactar** mostra em tempo real quais ferramentas foram detectadas e
quais estão ausentes.

Alguns fluxos podem exigir outras ferramentas do sistema ou permissões
adicionais. A interface e os scripts exibem os erros quando uma dependência
necessária não está disponível.

## Instalação e execução

```bash
git clone -b sanehyuke-lunar-kitchen-executable https://github.com/XhakaTK/lunar-kitchen.git
cd lunar-kitchen
./lunar-kitchen
```

O executável abre a interface gráfica. `./gui.sh` também está disponível como
launcher compatível. Os launchers resolvem symlinks, então funcionam também
quando chamados por `/usr/bin/lunar-kitchen`.

## Pacotes por plataforma

As releases publicadas no GitHub incluem artefatos prontos para cada plataforma.
Para gerar localmente, veja [Criar uma distribuição](#criar-uma-distribuição).

### Linux — tar.gz

```bash
tar -xzf lunar-kitchen-linux-x64.tar.gz
cd lunar-kitchen
./lunar-kitchen
```

Requer `python3` e `python3-tk` (veja [Requisitos](#requisitos)). O pacote inclui
os scripts e as ferramentas em `tools/`.

### Linux — binário nativo

Compilado com PyInstaller (modo onedir). Extraia e execute:

```bash
tar -xzf lunar-kitchen-linux-x64-binary.tar.gz
cd lunar-kitchen
./lunar-kitchen
```

As ferramentas e scripts ficam ao lado do binário; não é necessário ter o
código-fonte.

### Debian/Ubuntu — .deb

```bash
sudo apt install ./lunar-kitchen_<versao>_all.deb
lunar-kitchen
```

O pacote instala em `/opt/lunar-kitchen`, cria o atalho `lunar-kitchen`,
o ícone e a entrada de menu. Depende de `python3`, `python3-tk` e `bash`;
recomenda `erofs-utils`, `e2fsprogs`, `f2fs-tools`,
`android-sdk-libsparse-utils`, `simg2img` e `lz4`.

### Windows — .zip

Extraia `lunar-kitchen-windows-x64.zip` e execute `LunarKitchen.exe`.

A interface de projetos, arquivos e configurações funciona no Windows. Os
fluxos que dependem de ferramentas Linux (unpack, repack, mount, scripts Bash e
`mkfs.*`) mostram uma mensagem explicando que estão disponíveis apenas no Linux.
O executável não é assinado; o SmartScreen pode pedir confirmação.

### Android — Termux (tar.gz)

Requer o app **Termux** e uma sessão gráfica com **Termux:X11**:

```bash
tar -xzf lunar-kitchen-android-termux.tar.gz
cd lunar-kitchen
bash install-termux.sh
./lunar-kitchen
```

O instalador instala `python`, `python-tkinter`, `bash` e `coreutils`. Como os
binários de unpack/repack são x86_64, esses fluxos não rodam em aparelhos ARM;
o gerenciamento de projetos e arquivos funciona. Para o fluxo completo de ROM,
use a versão Linux.

## Releases automáticos

Os workflows ficam em `.github/workflows/`:

- `ci.yml` roda testes no Linux, smoke test no Windows e valida os pacotes
  (tar.gz, binário PyInstaller, `.deb` e Termux) em cada push/PR.
- `release.yml` é disparado por tags `v*` (ou manualmente) e publica no GitHub
  Releases:
  - `lunar-kitchen-linux-x64.tar.gz`
  - `lunar-kitchen-linux-x64-binary.tar.gz`
  - `lunar-kitchen_<versao>_all.deb`
  - `lunar-kitchen-windows-x64.zip`
  - `lunar-kitchen-android-termux.tar.gz`
  - `SHA256SUMS`

Para publicar uma versão:

```bash
git tag v1.2.3
git push origin v1.2.3
```

## Recursos disponíveis

- **Projetos:** criar, selecionar e excluir projetos. Cada projeto organiza os
  arquivos nas pastas `Input`, `Build` e `Output`; favoritos, notas, projetos
  recentes e importação/exportação de arquivos ZIP também estão disponíveis.
- **Arquivos do projeto:** importar arquivos de imagem e arquivos compactados,
  visualizar tamanho e tipo detectado, e remover arquivos da área do projeto.
- **Detecção de tipo:** identifica formatos conhecidos a partir do cabeçalho do
  arquivo e mantém um cache persistente com expiração configurável; formatos
  não reconhecidos aparecem como desconhecidos.
- **Unpack de `super.img`:** fluxo integrado em Python, incluindo conversão de
  imagem sparse quando necessário e extração das partições.
- **Compactar partições:** gera imagens `erofs`, `ext4` ou `f2fs` a partir das
  pastas `system`, `vendor`, `product` e `odm`, com escolha de tamanho,
  compressão/nível EROFS e verificação das ferramentas instaladas
  (`mkfs.erofs`, `mkfs.ext4`, `mkfs.f2fs` e `sload.f2fs`). Somente a imagem de
  saída é criada; as pastas de origem não são modificadas.
- **Tema e preferências:** três temas (escuro, tecnológico e claro) e
  configuração persistente do tema, do idioma e do cache de análise de imagens.
- **Informações de arquivo:** tipo detectado e tamanho para arquivos e pastas do
  projeto.
- **Leitura e hashes:** lê o arquivo completo e calcula MD5, SHA-1 e SHA-256.
  Isso não valida os hashes contra valores esperados nem prova que o conteúdo
  esteja semanticamente íntegro.
- **Compressão:** comprime e descomprime arquivos com gzip; LZ4 está disponível
  quando o executável `lz4` estiver instalado.
- **Outras operações:** atalhos para scripts existentes de unpack, repack,
  empacotamento de ROM, montagem e desmontagem de partições, redimensionamento,
  desativação de vbmeta e debloat.
- **Saída das operações:** tarefas longas são executadas em segundo plano e
  exibem a saída em um console na interface. É possível interromper o processo
  em execução; algumas operações também podem solicitar entrada pelo console.

Com exceção do gerenciamento de projetos, das ferramentas de arquivos e do
unpack de `super.img`, as operações de unpack/repack ainda dependem dos scripts
Bash legados. Os recursos variam de acordo com o formato de imagem e as
ferramentas instaladas.

## Uso básico

1. Abra **Projects** e crie ou selecione um projeto.
2. Em **Files**, importe os arquivos para `Input`, `Build` ou `Output`.
3. Use **Unpack**, **Repack** ou **Tools** para iniciar uma operação disponível.
4. Acompanhe a saída no console inferior da janela.

## Criar uma distribuição

### Linux x86_64 (tar.gz)

```bash
./scripts/build_linux_x64.sh
```

Gera `dist/lunar-kitchen-linux-x64.tar.gz` com a interface, todos os módulos
Python, os scripts e as ferramentas incluídas. O script usa o manifesto
compartilhado `scripts/lib_bundle.sh` e valida o conteúdo antes de empacotar.

### Binário Linux nativo

```bash
python3 -m pip install pyinstaller
./scripts/build_linux_binary.sh
```

Gera `dist/lunar-kitchen-linux-x64-binary.tar.gz` com o binário PyInstaller
(onedir) e as pastas `tools/`, `scripts/` e `Projects/` ao lado dele.

### Debian/Ubuntu (.deb)

```bash
sudo apt install dpkg-dev
./scripts/build_deb.sh 1.2.3
```

Gera `dist/lunar-kitchen_1.2.3_all.deb`.

### Android/Termux

```bash
./scripts/build_android_termux.sh
```

Gera `dist/lunar-kitchen-android-termux.tar.gz` com o instalador do Termux.

### Windows

Em um Windows com Python 3.12:

```powershell
pwsh -File scripts/build_windows.ps1
```

Gera `dist/lunar-kitchen-windows-x64.zip` contendo `LunarKitchen.exe`.

### Tudo de uma vez (Linux)

```bash
./scripts/build_all.sh 1.2.3
```

Gera tar.gz, `.deb`, pacote Termux e, se o PyInstaller estiver instalado, o
binário nativo. O pacote Windows precisa ser gerado em um runner Windows.

Python 3 com Tkinter, Bash e as dependências de sistema necessárias aos fluxos
escolhidos continuam sendo instalados separadamente.

As preferências ficam em `~/.config/lunar-kitchen/config.json` (ou no diretório
definido por `XDG_CONFIG_HOME`), e o cache de análise em
`~/.cache/lunar-kitchen` (ou `XDG_CACHE_HOME`).

Os projetos ficam em `Projects/` ao lado da aplicação quando essa pasta é
gravável (pacotes portáteis). Em instalações do sistema, como o `.deb` em
`/opt/lunar-kitchen`, eles vão para `~/.local/share/lunar-kitchen/Projects`
(ou `XDG_DATA_HOME`). Defina `LUNAR_KITCHEN_HOME` para escolher outro diretório
de dados. Os scripts legados são executados a partir desse diretório de dados,
com links para as ferramentas instaladas.

## Limitações e melhorias futuras

O projeto ainda não inclui barra de progresso com estimativa de tempo, fila de
tarefas, histórico de operações com desfazer/refazer nem verificação automática
de atualizações. A leitura com hashes e compressão não convertem formatos de
ROM e não substituem a validação contra checksums publicados.

A geração de imagens EROFS, EXT4 e F2FS está disponível, mas o unpack/repack
completo desses formatos ainda depende das ferramentas externas e dos scripts
legados. A detecção de tipo reconhece alguns cabeçalhos, mas isso não significa
que todos os fluxos de edição estejam disponíveis para todos os formatos.
