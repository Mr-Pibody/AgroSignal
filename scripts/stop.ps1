$ErrorActionPreference = "Stop"
$Root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location $Root
# 'down' conserve le volume PostgreSQL ; ne jamais ajouter -v ici.
docker compose down
if ($LASTEXITCODE -ne 0) { throw "Arrêt Docker Compose échoué." }
Write-Host "Conteneurs arrêtés. Le volume PostgreSQL et les données sont conservés." -ForegroundColor Green
