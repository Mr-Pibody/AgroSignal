[CmdletBinding()]
param(
    [switch]$SkipPython,
    [switch]$SkipFrontend,
    [switch]$SkipPlaywrightBrowser
)
$ErrorActionPreference = "Stop"
Set-StrictMode -Version Latest
$Root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location $Root

function Assert-Command([string]$Name, [string]$Hint) {
    if (-not (Get-Command $Name -ErrorAction SilentlyContinue)) {
        throw "$Name est introuvable. $Hint"
    }
}
function New-UrlSafeSecret([int]$ByteCount = 48) {
    $bytes = New-Object byte[] $ByteCount
    $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    try { $rng.GetBytes($bytes) } finally { $rng.Dispose() }
    return [Convert]::ToBase64String($bytes).TrimEnd('=').Replace('+','-').Replace('/','_')
}
function Set-DotEnvValue([string]$Content, [string]$Name, [string]$Value) {
    $pattern = "(?m)^$([regex]::Escape($Name))=.*$"
    if ($Content -match $pattern) {
        return [regex]::Replace($Content, $pattern, "$Name=$Value")
    }
    return ($Content.TrimEnd() + "`r`n$Name=$Value`r`n")
}

Write-Host "`n=== AgroSignal | Préparation de l'environnement Windows ===" -ForegroundColor Cyan
Assert-Command python "Installe Python 3.11 ou plus récent."
Assert-Command node "Installe Node.js 20 ou plus récent."
Assert-Command npm "Installe npm avec Node.js."
Assert-Command docker "Installe Docker Desktop et démarre-le."
& docker compose version | Out-Null
if ($LASTEXITCODE -ne 0) { throw "Docker Compose v2 est requis. Démarre Docker Desktop puis recommence." }

$pyVersion = (& python -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')").Trim()
$parts = $pyVersion.Split('.') | ForEach-Object { [int]$_ }
if (($parts[0] -lt 3) -or (($parts[0] -eq 3) -and ($parts[1] -lt 11))) {
    throw "Python 3.11+ requis ; version détectée : $pyVersion"
}
$nodeVersion = (& node -p "process.versions.node").Trim()
$nodeMajor = [int]($nodeVersion.Split('.')[0])
if ($nodeMajor -lt 20) { throw "Node.js 20+ requis ; version détectée : $nodeVersion" }

if (-not (Test-Path ".env")) {
    $content = Get-Content ".env.example" -Raw
    $dbPassword = New-UrlSafeSecret 32
    $jwtSecret = New-UrlSafeSecret 48
    $content = Set-DotEnvValue $content "POSTGRES_PASSWORD" $dbPassword
    $content = Set-DotEnvValue $content "DATABASE_URL" "postgresql+psycopg://agrosignal:$dbPassword@db:5432/agrosignal"
    $content = Set-DotEnvValue $content "SECRET_KEY" $jwtSecret
    Set-Content -Path ".env" -Value $content -Encoding ascii
    Write-Host "Fichier .env créé avec des secrets aléatoires (valeurs masquées)." -ForegroundColor Green
} else {
    $content = Get-Content ".env" -Raw
    if ($content -match '__GENERATED_BY_SETUP_SCRIPT__') {
        $dbPassword = New-UrlSafeSecret 32
        $jwtSecret = New-UrlSafeSecret 48
        $content = Set-DotEnvValue $content "POSTGRES_PASSWORD" $dbPassword
        $content = Set-DotEnvValue $content "DATABASE_URL" "postgresql+psycopg://agrosignal:$dbPassword@db:5432/agrosignal"
        $content = Set-DotEnvValue $content "SECRET_KEY" $jwtSecret
        Set-Content -Path ".env" -Value $content -Encoding ascii
        Write-Host "Les valeurs de remplacement du .env ont été remplacées par des secrets aléatoires." -ForegroundColor Green
    } else {
        Write-Host "Fichier .env existant conservé ; aucune valeur n'a été écrasée." -ForegroundColor Yellow
    }
}

if (-not $SkipPython) {
    if (-not (Test-Path ".venv\Scripts\python.exe")) {
        & python -m venv .venv
        if ($LASTEXITCODE -ne 0) { throw "Création de l'environnement virtuel échouée." }
    }
    & ".venv\Scripts\python.exe" -m pip install --upgrade pip
    if ($LASTEXITCODE -ne 0) { throw "Mise à jour de pip échouée." }
    Push-Location "backend"
    try {
        & "..\.venv\Scripts\python.exe" -m pip install -e ".[dev]"
        if ($LASTEXITCODE -ne 0) { throw "Installation des dépendances backend échouée." }
    } finally { Pop-Location }
}
if (-not $SkipFrontend) {
    Push-Location "frontend"
    try {
        & npm ci
        if ($LASTEXITCODE -ne 0) { throw "npm ci a échoué." }
        if (-not $SkipPlaywrightBrowser) {
            & npx playwright install chromium
            if ($LASTEXITCODE -ne 0) { throw "Installation du navigateur Playwright échouée." }
        }
    } finally { Pop-Location }
}
Write-Host "`nPréparation terminée. Lance ensuite : .\scripts\start.ps1" -ForegroundColor Green
