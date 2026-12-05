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
launcher compatível.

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

## Criar uma distribuição Linux x86_64

Em uma máquina Linux x86_64, execute:

```bash
./scripts/build_linux_x64.sh
```

O arquivo `dist/lunar-kitchen-linux-x64.tar.gz` contém a interface, os scripts,
as ferramentas incluídas e os recursos visuais. Python 3 com Tkinter, Bash e as
dependências de sistema necessárias aos fluxos escolhidos continuam sendo
instalados separadamente.

As preferências ficam em `~/.config/lunar-kitchen/config.json` (ou no diretório
definido por `XDG_CONFIG_HOME`), e o cache de análise em
`~/.cache/lunar-kitchen` (ou `XDG_CACHE_HOME`).

## Limitações e melhorias futuras

O projeto ainda não inclui barra de progresso com estimativa de tempo, fila de
tarefas, histórico de operações com desfazer/refazer nem verificação automática
de atualizações. A leitura com hashes e compressão não convertem formatos de
ROM e não substituem a validação contra checksums publicados.

A geração de imagens EROFS, EXT4 e F2FS está disponível, mas o unpack/repack
completo desses formatos ainda depende das ferramentas externas e dos scripts
legados. A detecção de tipo reconhece alguns cabeçalhos, mas isso não significa
que todos os fluxos de edição estejam disponíveis para todos os formatos.
