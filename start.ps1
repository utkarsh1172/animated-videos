param([switch]$EditorOnly,[switch]$EngineOnly)
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
if (-not (Test-Path .venv\Scripts\python.exe)) {throw 'Run setup.ps1 first'}
$env:HF_HUB_OFFLINE='1'
$env:TRANSFORMERS_OFFLINE='1'
$env:GRADIO_ANALYTICS_ENABLED='False'
$env:OMP_NUM_THREADS='4'
$env:MKL_NUM_THREADS='4'
$env:OMP_WAIT_POLICY='PASSIVE'
function Test-StudioEndpoint([string]$Url) {
    try { return (Invoke-WebRequest -UseBasicParsing $Url -TimeoutSec 2).StatusCode -eq 200 }
    catch {return $false}
}
if (-not $EditorOnly -and (Test-Path .engine\Scripts\python.exe) -and -not (Test-StudioEndpoint 'http://127.0.0.1:8188/system_stats')) {
    New-Item -ItemType Directory -Force logs | Out-Null
    $process=Start-Process -WindowStyle Hidden -FilePath .\.engine\Scripts\python.exe -ArgumentList '-u','engine.py','--cpu','--offline','--listen','127.0.0.1','--disable-all-custom-nodes','--disable-auto-launch','--cache-none' -RedirectStandardOutput logs/engine.out -RedirectStandardError logs/engine.err -PassThru
    for ($i=0; $i -lt 90; $i++) {
        if (Test-StudioEndpoint 'http://127.0.0.1:8188/system_stats') {break}
        if ($process.HasExited) {Get-Content logs/engine.err -Tail 15; throw 'ComfyUI startup failed'}
        Start-Sleep -Seconds 1
    }
    if ($i -eq 90) {throw 'ComfyUI startup timed out. Check logs/engine.err'}
    Write-Host "Local CPU backend started with PID $($process.Id)"
}
if ($EngineOnly) {return}
$freePort=$null
foreach ($port in 7860,7861) {
    if (Test-StudioEndpoint "http://127.0.0.1:$port/") {
        try { $config = (Invoke-WebRequest -UseBasicParsing -TimeoutSec 3 "http://127.0.0.1:$port/config").Content }
        catch {continue}
        if ($config -match 'Free tier profile') {
            Write-Host "Dashboard already running at http://127.0.0.1:$port"
            return
        }
    } elseif (-not $freePort) { $freePort=$port }
}
if (-not $freePort) {throw 'Both dashboard ports are occupied'}
$env:STUDIO_PORT="$freePort"
.\.venv\Scripts\python.exe app.py

