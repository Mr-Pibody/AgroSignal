[CmdletBinding()]
param([switch]$E2E)
$ErrorActionPreference = "Stop"
Set-StrictMode -Version Latest
$Root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location $Root
if (-not (Test-Path ".env")) { throw "Fichier .env absent. Exécute .\scripts\setup.ps1 d'abord." }
if (-not (Test-Path ".venv\Scripts\python.exe")) { throw "Environnement Python absent. Exécute .\scripts\setup.ps1." }

# Lit uniquement les variables nécessaires au test ; ne les affiche jamais.
$envLines = Get-Content ".env"
$vars = @{}
foreach ($line in $envLines) {
    if ($line -match '^\s*([A-Za-z_][A-Za-z0-9_]*)=(.*)$' -and -not $line.TrimStart().StartsWith('#')) {
        $vars[$Matches[1]] = $Matches[2].Trim().Trim('"').Trim("'")
    }
}
$pgUser = if ($vars.ContainsKey('POSTGRES_USER')) { $vars['POSTGRES_USER'] } else { 'agrosignal' }
$pgPassword = if ($vars.ContainsKey('POSTGRES_PASSWORD')) { $vars['POSTGRES_PASSWORD'] } else { throw 'POSTGRES_PASSWORD absent du .env.' }
$pgPort = if ($vars.ContainsKey('POSTGRES_PORT')) { $vars['POSTGRES_PORT'] } else { '5432' }

Write-Host "Démarrage du service PostgreSQL pour les tests..." -ForegroundColor Cyan
docker compose up -d db
if ($LASTEXITCODE -ne 0) { throw "Impossible de démarrer PostgreSQL." }
$deadline = (Get-Date).AddMinutes(2)
$healthy = $false
do {
    Start-Sleep -Seconds 2
    $state = docker inspect --format '{{.State.Health.Status}}' agrosignal-db 2>$null
    if (($state | Out-String).Trim() -eq 'healthy') { $healthy = $true }
} while (-not $healthy -and (Get-Date) -lt $deadline)
if (-not $healthy) { docker compose logs --tail=60 db; throw "PostgreSQL n'est pas healthy." }

$exists = docker compose exec -T db psql -U $pgUser -d postgres -tAc "SELECT 1 FROM pg_database WHERE datname = 'agrosignal_test'"
if ($LASTEXITCODE -ne 0) { throw "Impossible de vérifier la base de test." }
if (($exists | Out-String).Trim() -ne '1') {
    docker compose exec -T db createdb -U $pgUser agrosignal_test
    if ($LASTEXITCODE -ne 0) { throw "Création de la base dédiée agrosignal_test échouée." }
}
$env:TEST_DATABASE_URL = "postgresql+psycopg://{0}:{1}@127.0.0.1:{2}/agrosignal_test" -f $pgUser, $pgPassword, $pgPort

Write-Host "`n=== Backend : Ruff + Pytest (base dédiée agrosignal_test) ===" -ForegroundColor Cyan
Push-Location "backend"
try {
    & "..\.venv\Scripts\ruff.exe" check src tests
    if ($LASTEXITCODE -ne 0) { throw "Ruff a détecté des problèmes." }
    & "..\.venv\Scripts\ruff.exe" format --check src tests
    if ($LASTEXITCODE -ne 0) { throw "Ruff format a détecté des fichiers non formatés." }
    & "..\.venv\Scripts\python.exe" -m pytest -q
    if ($LASTEXITCODE -ne 0) { throw "Les tests backend ont échoué." }
} finally { Pop-Location }

Write-Host "`n=== Frontend : tests, lint et build ===" -ForegroundColor Cyan
Push-Location "frontend"
try {
    & npm run test
    if ($LASTEXITCODE -ne 0) { throw "Tests frontend échoués." }
    & npm run lint
    if ($LASTEXITCODE -ne 0) { throw "Lint frontend échoué." }
    & npm run build
    if ($LASTEXITCODE -ne 0) { throw "Build frontend échoué." }
    if ($E2E) {
        & npm run e2e
        if ($LASTEXITCODE -ne 0) { throw "Tests E2E échoués. Vérifie que .\scripts\start.ps1 a été exécuté." }
    }
} finally { Pop-Location }
Write-Host "`nTous les contrôles demandés sont terminés avec succès." -ForegroundColor Green
