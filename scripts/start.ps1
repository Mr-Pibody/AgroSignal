$ErrorActionPreference = "Stop"
Set-StrictMode -Version Latest
$Root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location $Root
if (-not (Test-Path ".env")) { throw "Fichier .env absent. Exécute d'abord .\scripts\setup.ps1" }
if (-not (Get-Command docker -ErrorAction SilentlyContinue)) { throw "Docker Desktop est requis." }
Write-Host "Construction et démarrage d'AgroSignal..." -ForegroundColor Cyan
docker compose up -d --build
if ($LASTEXITCODE -ne 0) { throw "docker compose up a échoué. Consulte : docker compose logs --tail=100" }
$deadline = (Get-Date).AddMinutes(3)
$ready = $false
do {
    Start-Sleep -Seconds 3
    try {
        $r = Invoke-RestMethod -Uri "http://127.0.0.1:8000/ready" -TimeoutSec 4
        if ($r.status -eq "ready") { $ready = $true }
    } catch { }
} while (-not $ready -and (Get-Date) -lt $deadline)
if (-not $ready) {
    docker compose ps
    docker compose logs --tail=80 api db
    throw "AgroSignal ne répond pas à /ready après 3 minutes. Les données ne sont pas supprimées."
}
Write-Host "`nAgroSignal est prêt : http://localhost:8000" -ForegroundColor Green
Write-Host "Documentation API : http://localhost:8000/docs"
Write-Host "Comptes de démonstration : voir README.md (usage local uniquement)."
