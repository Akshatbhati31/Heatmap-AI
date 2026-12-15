<#
.SYNOPSIS
  Start Heatmap AI dev services (geospatial :8001, ml-ai :8000, frontend Vite).

.DESCRIPTION
  Uses scripts/run_server.py (explicit SelectorEventLoop; Windows/Python 3.14
  proactor workaround). Python interpreter is resolved per service, never
  hardcoded: -GeoPython/-MlPython params, then env GEO_PYTHON/ML_PYTHON,
  then <service>/.venv or <service>/venv, then python on PATH (with warning).
  Run from the repository root:  powershell -File scripts/start-dev.ps1 -Live

.PARAMETER Live
  Set SATELLITE_PROVIDER=planetary_computer + STAC_TIMEOUT_SECONDS=30 in the
  child process environment (genuine satellite mode). Without it the
  geospatial service stays in its configured default (demo unless .env says so).

.PARAMETER Stop
  Stop whatever is listening on ports 8000/8001/$FrontendPort, then exit.
#>
param(
    [string]$GeoPython,
    [string]$MlPython,
    [int]$FrontendPort = 5175,
    [switch]$Live,
    [switch]$Stop
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$logDir = Join-Path $env:TEMP 'heatmap-ai'
New-Item -ItemType Directory -Force -Path $logDir | Out-Null

function Get-PortPids([int]$Port) {
    @(Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue |
        Select-Object -ExpandProperty OwningProcess -Unique)
}

if ($Stop) {
    foreach ($p in @(8000, 8001, $FrontendPort)) {
        foreach ($pid in (Get-PortPids $p)) {
            Stop-Process -Id $pid -Force -ErrorAction SilentlyContinue
            Write-Host "Stopped PID $pid on port $p"
        }
    }
    return
}

function Resolve-Python([string]$Override, [string]$EnvName, [string]$ServiceDir, [string]$Label) {
    if ($Override) { return $Override }
    if ((Get-Variable -Name $EnvName -ValueOnly -ErrorAction SilentlyContinue)) {
        return (Get-Variable -Name $EnvName -ValueOnly)
    }
    foreach ($candidate in @(
        (Join-Path $ServiceDir '.venv\Scripts\python.exe'),
        (Join-Path $ServiceDir 'venv\Scripts\python.exe')
    )) {
        if (Test-Path $candidate) { return $candidate }
    }
    Write-Warning "$Label python not found in .venv/venv; falling back to 'python' on PATH. Install service deps or pass -GeoPython/-MlPython."
    return 'python'
}

$geoPy = Resolve-Python $GeoPython $env:GEO_PYTHON (Join-Path $root 'geospatial') 'geospatial'
$mlPy  = Resolve-Python $MlPython  $env:ML_PYTHON  (Join-Path $root 'ml-ai') 'ml-ai'
$runner = Join-Path $PSScriptRoot 'run_server.py'

if ($Live) {
    $env:SATELLITE_PROVIDER = 'planetary_computer'
    $env:STAC_TIMEOUT_SECONDS = '30'
    Write-Host 'Live mode: SATELLITE_PROVIDER=planetary_computer (process env only)'
}

$geo = Start-Process -FilePath $geoPy -ArgumentList "`"$runner`" 8001" `
    -WorkingDirectory (Join-Path $root 'geospatial') -WindowStyle Hidden -PassThru `
    -RedirectStandardOutput (Join-Path $logDir 'geo-out.log') `
    -RedirectStandardError (Join-Path $logDir 'geo-err.log')
$ml = Start-Process -FilePath $mlPy -ArgumentList "`"$runner`" 8000" `
    -WorkingDirectory (Join-Path $root 'ml-ai') -WindowStyle Hidden -PassThru `
    -RedirectStandardOutput (Join-Path $logDir 'ml-out.log') `
    -RedirectStandardError (Join-Path $logDir 'ml-err.log')
$fe = Start-Process -FilePath 'npm.cmd' -ArgumentList "run dev -- --port $FrontendPort --host 127.0.0.1" `
    -WorkingDirectory (Join-Path $root 'frontend') -WindowStyle Hidden -PassThru `
    -RedirectStandardOutput (Join-Path $logDir 'fe-out.log') `
    -RedirectStandardError (Join-Path $logDir 'fe-err.log')

Write-Host "geospatial  http://127.0.0.1:8001/health  (PID $($geo.Id), python $geoPy)"
Write-Host "ml-ai       http://127.0.0.1:8000/health  (PID $($ml.Id), python $mlPy)"
Write-Host "frontend    http://127.0.0.1:$FrontendPort/  (PID $($fe.Id))"
Write-Host "logs        $logDir"
Write-Host "stop with   powershell -File scripts/start-dev.ps1 -Stop -FrontendPort $FrontendPort"
