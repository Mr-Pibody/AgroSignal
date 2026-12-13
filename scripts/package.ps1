$ErrorActionPreference = "Stop"
$Root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location $Root
python scripts/package.py
if ($LASTEXITCODE -ne 0) { throw "Création de l'archive échouée." }
