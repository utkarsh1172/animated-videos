$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$os = Get-CimInstance Win32_OperatingSystem
$cpu = Get-CimInstance Win32_Processor
$gpu = Get-CimInstance Win32_VideoController
$drive = Get-PSDrive -Name (Get-Item .).PSDrive.Name
$cuda = 'not detected'
if (Get-Command nvidia-smi -ErrorAction SilentlyContinue) {
    $line = (nvidia-smi | Select-String 'CUDA Version:').Line
    if ($line -match 'CUDA Version:\s*(\S+)') { $cuda=$Matches[1] }
}
$wsl = 'unavailable'
if (Get-Command wsl.exe -ErrorAction SilentlyContinue) {
    $wslStatus=Start-Process wsl.exe -WindowStyle Hidden -ArgumentList "--status" -PassThru -Wait
    if ($wslStatus.ExitCode -eq 0) {$wsl='installed'} else {$wsl='not configured'}
}
$report=[ordered]@{
    Windows=$os.Caption
    Build=$os.BuildNumber
    WSL=$wsl
    Processor=($cpu.Name -join ' / ')
    Cores=$cpu.NumberOfCores
    RAM_GiB=[math]::Round($os.TotalVisibleMemorySize/1MB,2)
    FreeRAM_GiB=[math]::Round($os.FreePhysicalMemory/1MB,2)
    GPU=($gpu.Name -join ' / ')
    AdapterBytes=$gpu.AdapterRAM
    Driver=$gpu.DriverVersion
    CUDA_Driver_Max=$cuda
    CUDA_Toolkit_Found=[bool](Get-Command nvcc -ErrorAction SilentlyContinue)
    DiskFree_GiB=[math]::Round($drive.Free/1GB,2)
    Engine='CPU'
}
if (Test-Path .venv\Scripts\python.exe) {
    $report.Python=(& .\.venv\Scripts\python.exe -V)
}
if (Test-Path .engine\Scripts\python.exe) {
    $report.PyTorch=(& .\.engine\Scripts\python.exe -c "import torch; print(torch.__version__, 'CUDA usable',torch.cuda.is_available())")
    if ($LASTEXITCODE -ne 0) {throw 'PyTorch import failed'}
}
New-Item -ItemType Directory -Force logs | Out-Null
$report | ConvertTo-Json | Set-Content -Encoding utf8 logs/hardware.json
[PSCustomObject]$report | Format-List
