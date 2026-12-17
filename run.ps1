$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

& (Join-Path $PSScriptRoot "install.ps1")
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

$python = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
& $python (Join-Path $PSScriptRoot "server.py")
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
