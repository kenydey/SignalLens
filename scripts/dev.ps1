# SignalLens 本地开发（PowerShell / Windows）
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Push-Location $root
$api = $null
try {
    New-Item -ItemType Directory -Force -Path (Join-Path $root "data") | Out-Null

    $venv = Join-Path $root "apps\api\.venv"
    if (-not (Test-Path $venv)) {
        python -m venv $venv
        & (Join-Path $venv "Scripts\python.exe") -m pip install --upgrade pip
        & (Join-Path $venv "Scripts\python.exe") -m pip install -e "apps/api[dev]"
    }

    if (-not (Test-Path (Join-Path $root "apps\web\node_modules"))) {
        Push-Location (Join-Path $root "apps\web")
        npm install
        Pop-Location
    }

    $api = Start-Process -FilePath (Join-Path $venv "Scripts\python.exe") \
        -ArgumentList "-m","uvicorn","signallens.main:app","--app-dir","apps/api/src","--host","127.0.0.1","--port","8000" \
        -WorkingDirectory $root -PassThru
    Write-Host "API: http://127.0.0.1:8000 (PID $($api.Id))"

    Push-Location (Join-Path $root "apps\web")
    npm run dev
}
finally {
    if ($null -ne $api -and -not $api.HasExited) { Stop-Process -Id $api.Id -Force }
    Pop-Location
}
