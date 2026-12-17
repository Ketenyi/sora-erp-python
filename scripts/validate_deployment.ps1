param(
    [switch]$CollectStatic
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $ProjectRoot
$Python = Join-Path (Split-Path -Parent $ProjectRoot) ".venv\Scripts\python.exe"
if (-not (Test-Path $Python)) {
    throw "Virtual environment Python not found: $Python"
}

& $Python scripts\validate_deployment.py
if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
}

& $Python manage.py makemigrations --check --dry-run
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

& $Python manage.py showmigrations
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

if ($CollectStatic) {
    & $Python manage.py collectstatic --noinput
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}
