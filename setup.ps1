param([switch]$EditorOnly)
$ErrorActionPreference = 'Stop'
$env:UV_LINK_MODE='copy'
Set-Location -LiteralPath $PSScriptRoot
$env:UV_PYTHON_INSTALL_DIR = Join-Path $PSScriptRoot '.python'
function Confirm-StudioCommand([string]$Step) {
    if ($LASTEXITCODE -ne 0) { throw "$Step failed. See the preceding error." }
}
if (-not (Test-Path .\uv.exe)) {
    $wheel = (Invoke-RestMethod https://pypi.org/pypi/uv/json).urls |
        Where-Object filename -like '*win_amd64.whl' | Select-Object -First 1
    Invoke-WebRequest -UseBasicParsing $wheel.url -OutFile uv.zip
    if ((Get-FileHash uv.zip).Hash -ne $wheel.digests.sha256) {throw 'uv integrity check failed'}
    Expand-Archive uv.zip .tools -Force
    Copy-Item (Get-ChildItem .tools -Recurse -Filter uv.exe)[0].FullName .\uv.exe
}
function Install-StudioPackages([string]$Folder,[string]$Lock) {
    $python = "$Folder\Scripts\python.exe"
    if (-not (Test-Path $python)) {
        .\uv.exe venv $Folder --python 3.11 --system-certs
        Confirm-StudioCommand 'Python 3.11 installation'
    }
    & $python -c "import sys; assert sys.version_info[:2]==(3,11) and sys.maxsize>2**32"
    Confirm-StudioCommand '64-bit Python check'
    .\uv.exe pip install --system-certs --python $python --only-binary :all: --require-hashes -r $Lock
    if ($LASTEXITCODE -ne 0) {
        Write-Warning 'Trying Windows HTTPS downloads with the pinned wheel hashes'
        & .\.venv\Scripts\python.exe wheels.py $Lock
        Confirm-StudioCommand 'Verified wheel download'
        .\uv.exe pip install --no-index --find-links .wheels --python $python --only-binary :all: --require-hashes -r $Lock
        Confirm-StudioCommand 'Local dependency installation'
    }
}
Install-StudioPackages '.venv' 'requirements.lock'
Install-StudioPackages '.google' 'google.lock'
.\.venv\Scripts\python.exe studio.py
Confirm-StudioCommand 'Hardware, config and FFmpeg check'
if (-not $EditorOnly) {
    if (-not (Test-Path backend\main.py)) {
        curl.exe -fsSL https://github.com/Comfy-Org/ComfyUI/archive/refs/tags/v0.49.0.zip -o comfy.zip
        Confirm-StudioCommand 'ComfyUI download'
        if ((Get-FileHash comfy.zip).Hash -ne '3829385CB48A0B4C297DBDC2E0421BD62372631A1912521EB08E111E4F58CCAD') { throw 'ComfyUI archive hash mismatch' }
        .\.venv\Scripts\python.exe -m zipfile -e comfy.zip .
        Confirm-StudioCommand 'ComfyUI extract'
        Rename-Item ComfyUI-0.49.0 backend
    }
    Install-StudioPackages '.engine' 'engine.lock'
    & .\hardware.ps1
}
.\.venv\Scripts\python.exe models.py
Write-Host 'Setup finished. Model downloads require explicit selection.'
