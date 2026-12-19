param(
    [switch]$SetupOnly
)

$ErrorActionPreference = "Stop"
$Project = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$Python = "C:\Program Files\VELLDOT\.venv\Scripts\python.exe"
$Dist = Join-Path $Project "dist"

Set-Location $Project

& $Python manage.py collectstatic --noinput --clear
if ($LASTEXITCODE -ne 0) { throw "Static asset collection failed." }

& $Python -m PyInstaller `
    --noconfirm --clean --onedir --windowed `
    --name VelldotSetup `
    --paths $Project `
    --collect-all django `
    --collect-all cryptography `
    --collect-all psycopg `
    --collect-all reportlab `
    --collect-all openpyxl `
    --collect-all PIL `
    --collect-all segno `
    --collect-all dns `
    --add-data "templates;templates" `
    --add-data "static;static" `
    --add-data "apps;apps" `
    --add-data "config;config" `
    --add-data "staticfiles;staticfiles" `
    --hidden-import imaplib `
    --hidden-import smtplib `
    --hidden-import poplib `
    --hidden-import email `
    scripts\setup_wizard.py
if ($LASTEXITCODE -ne 0) { throw "Velldot setup wizard build failed." }

if ($SetupOnly) {
    Write-Host "Setup-only build: $Dist\VelldotSetup"
    exit 0
}

& $Python -m PyInstaller `
    --noconfirm --clean --onedir --console `
    --name VelldotERP `
    --paths $Project `
    --collect-all django `
    --collect-all cryptography `
    --collect-all psycopg `
    --collect-all whitenoise `
    --collect-all waitress `
    --collect-all reportlab `
    --collect-all openpyxl `
    --collect-all PIL `
    --collect-all segno `
    --collect-all dns `
    --add-data "templates;templates" `
    --add-data "static;static" `
    --add-data "apps;apps" `
    --add-data "config;config" `
    --add-data "staticfiles;staticfiles" `
    --hidden-import imaplib `
    --hidden-import smtplib `
    --hidden-import poplib `
    --hidden-import email `
    scripts\velldot_server.py
if ($LASTEXITCODE -ne 0) { throw "Velldot ERP runtime build failed." }

Copy-Item "C:\ProgramData\VELLDOT\service\VelldotERP.exe" `
    (Join-Path $Dist "VelldotERP.exe") -Force
Copy-Item "$Project\installer\VelldotERP.xml" `
    (Join-Path $Dist "VelldotERP.xml") -Force

Write-Host "Application bundle: $Dist\VelldotERP"
Write-Host "Setup bundle: $Dist\VelldotSetup"
