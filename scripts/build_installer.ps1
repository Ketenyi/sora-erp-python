param(
    [ValidateSet("PyInstaller", "Package")]
    [string]$Step = "Package"
)

$ErrorActionPreference = "Stop"
$Project = Resolve-Path (Join-Path $PSScriptRoot "..")
Set-Location $Project

$Python = "C:\Program Files\VELLDOT\.venv\Scripts\python.exe"
if (-not (Test-Path $Python)) {
    throw "Application virtual environment was not found: $Python"
}

$Dist = Join-Path $Project "dist"
$Build = Join-Path $Project "build"
New-Item -ItemType Directory -Force $Dist | Out-Null

& $Python -m PyInstaller `
    --noconfirm `
    --clean `
    --onedir `
    --windowed `
    --name VelldotSetup `
    --paths $Project `
    --add-data "templates;templates" `
    --add-data "static;static" `
    --add-data "apps;apps" `
    --add-data "config;config" `
    scripts\setup_wizard.py

if ($LASTEXITCODE -ne 0) {
    throw "PyInstaller setup wizard build failed."
}

$InnoCandidates = @(
    "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
    "$env:ProgramFiles\Inno Setup 6\ISCC.exe"
)
$Iscc = $InnoCandidates | Where-Object { Test-Path $_ } | Select-Object -First 1

if ($Step -eq "PyInstaller") {
    Write-Host "Setup wizard package created in $Dist\VelldotSetup"
    exit 0
}

if (-not $Iscc) {
    Write-Host "PyInstaller package is ready."
    Write-Host "Install Inno Setup 6, then run:"
    Write-Host "  ISCC.exe `"$Project\installer\VelldotSetup.iss`""
    exit 2
}

& $Iscc "$Project\installer\VelldotSetup.iss"
if ($LASTEXITCODE -ne 0) {
    throw "Inno Setup compilation failed."
}

Write-Host "Installer created in $Project\dist"
