$ErrorActionPreference = "Stop"
$Host.UI.RawUI.WindowTitle = "LeetCode Coach Web Server"
Set-Location -LiteralPath $PSScriptRoot

Write-Host "LeetCode Coach - starting..." -ForegroundColor Cyan

$port = 8766
$settingsPath = Join-Path $PSScriptRoot "user_data\settings.json"
if (Test-Path -LiteralPath $settingsPath) {
    try {
        $savedSettings = Get-Content -LiteralPath $settingsPath -Raw | ConvertFrom-Json
        if ($savedSettings.local_port -ge 1024 -and $savedSettings.local_port -le 65535) {
            $port = [int]$savedSettings.local_port
        }
    }
    catch {
        Write-Host "Warning: settings.json is invalid; using port 8766." -ForegroundColor Yellow
    }
}

$connection = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue
if ($connection) {
    $oldPid = $connection[0].OwningProcess
    $oldCommand = (Get-CimInstance Win32_Process -Filter "ProcessId=$oldPid" -ErrorAction SilentlyContinue).CommandLine
    if ($oldCommand -like "*run_web.py*") {
        Write-Host "Stopping previous LeetCode Coach service (PID $oldPid)..."
        Stop-Process -Id $oldPid -Force
        Start-Sleep -Milliseconds 500
    }
    else {
        throw "Port $port is occupied by another program (PID $oldPid). Close it and try again."
    }
}

$python = $null
$pythonArgs = @()

# Prefer the bundled runtime because Windows Store may expose a broken
# python.exe application alias that Get-Command incorrectly accepts.
$bundled = Join-Path $env:USERPROFILE ".cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe"
if (Test-Path -LiteralPath $bundled) {
    $python = $bundled
}

if (-not $python) {
    $pythonCommand = Get-Command python -CommandType Application -ErrorAction SilentlyContinue
    if ($pythonCommand -and
        $pythonCommand.Source -notlike "*\Microsoft\WindowsApps\python.exe" -and
        (Test-Path -LiteralPath $pythonCommand.Source)) {
        $python = $pythonCommand.Source
    }
}

if (-not $python) {
    $pyCommand = Get-Command py -CommandType Application -ErrorAction SilentlyContinue
    if ($pyCommand -and (Test-Path -LiteralPath $pyCommand.Source)) {
        $python = $pyCommand.Source
        $pythonArgs = @("-3")
    }
}

if (-not $python) {
    throw "Python 3 was not found. Install Python 3.10+ and enable Add Python to PATH."
}

$env:PYTHONUTF8 = "1"
$version = & $python @pythonArgs --version 2>&1
if ($LASTEXITCODE -ne 0) {
    throw "The selected Python runtime could not start: $python"
}
Write-Host "Using $version" -ForegroundColor DarkGray

Write-Host "Browser address: http://127.0.0.1:$port" -ForegroundColor Green
Write-Host "Keep this window open. Press Ctrl+C to stop." -ForegroundColor DarkGray
Start-Job -ScriptBlock {
    Start-Sleep -Seconds 1
    Start-Process "http://127.0.0.1:$using:port"
} | Out-Null
& $python @pythonArgs "run_web.py"
