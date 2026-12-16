# Local Windows build of the portable app folder and installer.
#
# Usage (from the project root):
#   .\scripts\build_exe.ps1
#   .\scripts\build_exe.ps1 -NoInstall      # dependencies already installed
#   .\scripts\build_exe.ps1 -SkipInstaller  # only the portable folder

param(
    [switch]$NoInstall,
    [switch]$SkipInstaller
)

$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

# Remove a stale onefile exe left in dist by older builds.
$staleExe = Join-Path $root "dist\StalzoneCraftCalculator.exe"
if (Test-Path $staleExe) {
    Remove-Item $staleExe -Force
}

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

$appDir = Join-Path $root "dist\StalzoneCraftCalculator"
$exe = Join-Path $appDir "StalzoneCraftCalculator.exe"
if (-not (Test-Path $exe)) {
    throw "EXE was not built: $exe"
}

$sourceData = Join-Path $root "src\stalzone_calc\data"
$dataDir = Join-Path $appDir "data"
if (Test-Path $dataDir) {
    Remove-Item $dataDir -Recurse -Force
}
New-Item -ItemType Directory -Force -Path $dataDir | Out-Null
Copy-Item (Join-Path $sourceData "seed.json") (Join-Path $dataDir "seed.json")
Copy-Item (Join-Path $sourceData "icons") (Join-Path $dataDir "icons") -Recurse
Copy-Item (Join-Path $root "README.md") (Join-Path $appDir "README.md")

$size = [math]::Round(((Get-ChildItem $appDir -Recurse -File | Measure-Object Length -Sum).Sum / 1MB), 1)
Write-Host "Done: $appDir ($size MB)"

if ($SkipInstaller) {
    exit 0
}

$version = (Select-String -Path (Join-Path $root "pyproject.toml") -Pattern '^version = "([^"]+)"').Matches[0].Groups[1].Value
$isccCandidates = @(
    "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
    "${env:ProgramFiles}\Inno Setup 6\ISCC.exe",
    "${env:LOCALAPPDATA}\Programs\Inno Setup 6\ISCC.exe"
)
$iscc = $isccCandidates | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $iscc) {
    Write-Host "Inno Setup not found; installer was not built."
    Write-Host "Install Inno Setup 6 or run with -SkipInstaller."
    exit 0
}

& $iscc "/DAppVersion=$version" (Join-Path $root "packaging\installer.iss")
if ($LASTEXITCODE -ne 0) {
    throw "Inno Setup failed with exit code $LASTEXITCODE"
}

$setup = Join-Path $root "dist\StalzoneCraftCalculator-Setup-$version.exe"
if (-not (Test-Path $setup)) {
    throw "Installer was not built: $setup"
}

$setupSize = [math]::Round((Get-Item $setup).Length / 1MB, 1)
Write-Host "Installer: $setup ($setupSize MB)"
