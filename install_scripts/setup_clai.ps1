# Simple and safe setup script
$ErrorActionPreference = "Stop"

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Definition
$projectRoot = Split-Path -Parent $scriptDir
$venvPath = Join-Path $projectRoot ".venv"

Write-Host "============================" -ForegroundColor Cyan
Write-Host "    CLAI SETUP WIZARD       " -ForegroundColor Yellow
Write-Host "============================" -ForegroundColor Cyan

# 1. Setup Python VENV
Write-Host "[*] Checking Python environment..."
if (-not (Test-Path $venvPath)) {
    Write-Host "   Creating .venv..." -NoNewline
    python -m venv $venvPath
    Write-Host " DONE." -ForegroundColor Green
} else {
    Write-Host "   .venv already exists." -ForegroundColor Green
}

# 2. Install Dependencies
Write-Host "`n[*] Installing required packages..."
$pipExe = Join-Path $venvPath "Scripts\pip.exe"

# Upgrade pip first
& $pipExe install --upgrade pip | Out-Null

# Install libs
$packages = "rich", "click", "requests"
foreach ($pkg in $packages) {
    Write-Host "   Installing $pkg..." -NoNewline
    & $pipExe install $pkg | Out-Null
    Write-Host " FIXED." -ForegroundColor Green
}

# 3. Check Ollama
Write-Host "`n[*] Checking AI Engine (Ollama)..."
try {
    # Check if Ollama command exists
    $null = Get-Command ollama -ErrorAction Stop
    Write-Host "   Ollama found." -ForegroundColor Green
    
    # Check if service is running
    try {
        $response = Invoke-WebRequest -Uri "http://localhost:11434" -UseBasicParsing -ErrorAction Stop
        if ($response.StatusCode -eq 200) {
            Write-Host "   AI Service is RUNNING." -ForegroundColor Green
        }
    } catch {
        Write-Host "   [!] AI Service is stopped. Starting it..." -ForegroundColor Yellow
        Start-Process "ollama" "serve" -WindowStyle Hidden
        Start-Sleep -Seconds 5
        Write-Host "   Started." -ForegroundColor Green
    }

} catch {
    Write-Host "   [X] Ollama NOT found! Please install from https://ollama.com" -ForegroundColor Red
}

Write-Host "`n============================" -ForegroundColor Cyan
Write-Host "   SETUP COMPLETE!" -ForegroundColor Green
Write-Host "============================" -ForegroundColor Cyan
Write-Host "You can now run 'run_clai.bat' from the main folder."
Start-Sleep -Seconds 5
