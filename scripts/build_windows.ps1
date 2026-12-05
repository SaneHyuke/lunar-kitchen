# Gera o pacote do Windows (PyInstaller onedir + ZIP).
# Uso: pwsh -File scripts/build_windows.ps1 [-Version 1.2.3]
param(
    [string]$Version = $env:VERSION
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

Write-Host "== Lunar Kitchen :: Windows build =="
if ($Version) {
    $Version = $Version -replace '^v', ''
    Write-Host "Versao: $Version"
}

python -m pip install --upgrade pip pyinstaller pillow
if ($LASTEXITCODE -ne 0) { throw "Falha ao instalar dependencias Python." }

python scripts/make_logo.py
if ($LASTEXITCODE -ne 0) { throw "Falha ao gerar o logo." }

$Icon = Join-Path $Root "tools/assets/lunar_logo.ico"
$IconArgs = @()
if (Test-Path $Icon) {
    $IconArgs = @("--icon", $Icon)
}

New-Item -ItemType Directory -Force -Path (Join-Path $Root "build/pyinstaller") | Out-Null

python -m PyInstaller `
    --noconfirm --clean --onedir --windowed `
    --name LunarKitchen `
    --distpath (Join-Path $Root "dist") `
    --workpath (Join-Path $Root "build/pyinstaller") `
    --specpath (Join-Path $Root "build/pyinstaller") `
    @IconArgs `
    gui.py
if ($LASTEXITCODE -ne 0) { throw "Falha no PyInstaller." }

$App = Join-Path $Root "dist/LunarKitchen"
New-Item -ItemType Directory -Force -Path (Join-Path $App "tools/assets") | Out-Null
New-Item -ItemType Directory -Force -Path (Join-Path $App "Projects") | Out-Null

Copy-Item "tools/assets/lunar_logo.png" (Join-Path $App "tools/assets") -Force
if (Test-Path "tools/assets/lunar_logo_64.png") {
    Copy-Item "tools/assets/lunar_logo_64.png" (Join-Path $App "tools/assets") -Force
}
if (Test-Path $Icon) {
    Copy-Item $Icon (Join-Path $App "tools/assets") -Force
}
Copy-Item "README.md" $App -Force

$Zip = Join-Path $Root "dist/lunar-kitchen-windows-x64.zip"
if (Test-Path $Zip) { Remove-Item $Zip -Force }
Compress-Archive -Path (Join-Path $App '*') -DestinationPath $Zip -Force

Write-Host "Created $Zip"
