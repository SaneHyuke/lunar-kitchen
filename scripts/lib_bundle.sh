#!/usr/bin/env bash
# Helpers compartilhados pelos scripts de empacotamento do Lunar Kitchen.
# Uso: source "$ROOT/scripts/lib_bundle.sh"

APP_MODULES=(
    gui.py
    kitchen.py
    config.py
    cache.py
    theme.py
    i18n.py
    filesystems.py
)

clean_pycache() {
    local dest="$1"
    find "$dest" -type d -name '__pycache__' -prune -exec rm -rf {} + 2>/dev/null || true
    find "$dest" -type f -name '*.pyc' -delete 2>/dev/null || true
}

require_file() {
    local path="$1"
    if [[ ! -e "$path" ]]; then
        echo "[bundle] arquivo obrigatório ausente: $path" >&2
        exit 1
    fi
}

copy_app_payload() {
    # copy_app_payload <destino>
    local dest="$1"
    require_file "$ROOT/gui.py"
    require_file "$ROOT/lunar-kitchen"
    require_file "$ROOT/scripts"
    require_file "$ROOT/tools"

    mkdir -p "$dest/Projects"
    cp -a \
        "$ROOT/lunar-kitchen" \
        "$ROOT/gui.sh" \
        "$ROOT/README.md" \
        "$ROOT/scripts" \
        "$ROOT/tools" \
        "$dest/"

    local module
    for module in "${APP_MODULES[@]}"; do
        require_file "$ROOT/$module"
        cp -a "$ROOT/$module" "$dest/"
    done

    # Dados locais do usuário nunca devem entrar no pacote.
    rm -f "$dest/tools/project"
    touch "$dest/Projects/.gitkeep"
    clean_pycache "$dest"
}

verify_app_payload() {
    # verify_app_payload <destino> - pega regressões como módulos esquecidos.
    local dest="$1"
    local module
    for module in "${APP_MODULES[@]}"; do
        require_file "$dest/$module"
    done
    require_file "$dest/lunar-kitchen"
    require_file "$dest/tools/checker"

    if command -v python3 >/dev/null 2>&1; then
        local compile_args=()
        for module in "${APP_MODULES[@]}"; do
            compile_args+=("$dest/$module")
        done
        python3 -m py_compile "${compile_args[@]}"
        clean_pycache "$dest"
    fi
}

make_tarball() {
    # make_tarball <staging> <nome-da-pasta> <saida>
    local staging="$1" folder="$2" output="$3"
    mkdir -p "$(dirname -- "$output")"
    tar -czf "$output" -C "$staging" "$folder"
    printf 'Created %s\n' "$output"
}
