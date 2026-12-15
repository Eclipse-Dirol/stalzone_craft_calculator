# Local Windows build of the standalone exe.
#
# Usage (from the project root):
#   .\scripts\build_exe.ps1
#   .\scripts\build_exe.ps1 -NoInstall   # dependencies already installed

param(
    [switch]$NoInstall
)

$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

$python = Join-Path $root ".venv\Scripts\python.exe"
if (-not (Test-Path $python)) {
    Write-Host "Creating .venv ..."
    python -m venv .venv
}

if (-not $NoInstall) {
    & $python -m pip install --upgrade pip
    & $python -m pip install -e .
    & $python -m pip install "pyinstaller>=6.6"
}

& $python -m PyInstaller --noconfirm --clean "packaging/stalzone_calc.spec"
if ($LASTEXITCODE -ne 0) {
    throw "PyInstaller failed with exit code $LASTEXITCODE"
}

$exe = Join-Path $root "dist\StalzoneCraftCalculator.exe"
if (-not (Test-Path $exe)) {
    throw "EXE was not built: $exe"
}

$size = [math]::Round((Get-Item $exe).Length / 1MB, 1)
Write-Host "Done: $exe ($size MB)"
