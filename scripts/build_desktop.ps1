# SignalLens desktop build (Windows): frontend export + PyInstaller one-folder
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Push-Location $root
try {
    Write-Host "1/3 build frontend static export"
    Push-Location (Join-Path $root "apps\web")
    npm run build
    Pop-Location

    Write-Host "2/3 prepare desktop deps"
    & (Join-Path $root "apps\api\.venv\Scripts\python.exe") -m pip install -q pywebview pyinstaller
    New-Item -ItemType Directory -Force (Join-Path $root "apps\desktop\build") | Out-Null

    Write-Host "3/3 PyInstaller one-folder"
    Push-Location (Join-Path $root "apps\desktop")
    & (Join-Path $root "apps\api\.venv\Scripts\python.exe") -m PyInstaller --noconfirm --clean signallens.spec
    Pop-Location

    Write-Host "output: apps\desktop\dist\SignalLens\SignalLens.exe"
}
finally {
    Pop-Location
}
