# Exercise the real WebView2 and Python child on a disposable local desktop.
param(
    [string]$Binary = "$PSScriptRoot\..\src-tauri\target\debug\busconfig-desktop.exe",
    [string]$Measurements
)
$ErrorActionPreference = "Stop"
Add-Type -AssemblyName UIAutomationClient
Add-Type -AssemblyName UIAutomationTypes
$Binary = (Resolve-Path -LiteralPath $Binary).Path
$work = Join-Path $env:TEMP ("BusConfig " + [char]0x8f66 + [char]0x8f86 + " " + [guid]::NewGuid())
New-Item -ItemType Directory -Path $work | Out-Null

function Wait-Condition([scriptblock]$Check, [string]$Message) {
    $until = [datetime]::UtcNow.AddSeconds(45)
    do {
        try {
            $result = & $Check
        } catch [Windows.Automation.ElementNotAvailableException] {
            $result = $false
        }
        if ($result) { return $result }
        Start-Sleep -Milliseconds 250
    } while ([datetime]::UtcNow -lt $until)
    if (!$app.HasExited) {
        $nodes = @(Get-WindowElements $app)
        $status = @($nodes | Where-Object { $_.Current.AutomationId -eq "status" })
        $retry = @($nodes | Where-Object { $_.Current.AutomationId -eq "retry" -and $_.Current.IsEnabled })
        Write-Host "Accessibility nodes" $nodes.Count "status" $status.Count "retry enabled" $retry.Count
        Write-Host "WebViews" @(Get-ChildrenOf $app.Id "msedgewebview2.exe").Count "workers" @(Get-Workers $app.Id).Count
    }
    throw $Message
}

function Get-ChildrenOf([int]$Id, [string]$Name) {
    Get-CimInstance Win32_Process -Filter "ParentProcessId=$Id AND Name='$Name'"
}

function Get-Workers([int]$Id) {
    foreach ($proc in @(Get-ChildrenOf $Id "python.exe")) {
        $proc
        Get-ChildrenOf $proc.ProcessId "python.exe"
    }
}

function Get-WindowElements($Process) {
    $Process.Refresh()
    if ($Process.HasExited) { throw "Host exited before ready" }
    if ($Process.MainWindowHandle -eq [IntPtr]::Zero) { return }
    $root = [Windows.Automation.AutomationElement]::FromHandle($Process.MainWindowHandle)
    $root.FindAll([Windows.Automation.TreeScope]::Descendants, [Windows.Automation.Condition]::TrueCondition)
}

function Test-Ready($Process) {
    foreach ($element in (Get-WindowElements $Process)) {
        if ($element.Current.AutomationId -eq "status" -and $element.Current.Name -match 'v1\D+9\D') {
            return $true
        }
    }
    return $false
}

function Assert-NoListener($Process, $Workers) {
    $ids = @($Process.Id) + @($Workers | ForEach-Object { $_.ProcessId })
    $listeners = Get-NetTCPConnection -State Listen | Where-Object { $ids -contains $_.OwningProcess }
    if ($listeners) { throw "Host or worker owns a listening TCP socket" }
}

function Assert-Stopped($Workers) {
    foreach ($worker in $Workers) {
        $processId = $worker.ProcessId
        Wait-Condition { -not (Get-Process -Id $processId -ErrorAction SilentlyContinue) } "Orphan worker" | Out-Null
    }
}

$os = Get-CimInstance Win32_OperatingSystem
Write-Host "OS" $os.Caption $os.Version $os.OSArchitecture
Write-Host "Host" (Get-Item $Binary).VersionInfo.FileVersion (Get-FileHash $Binary).Hash
$samples = @()
foreach ($round in 1..2) {
    $clock = [Diagnostics.Stopwatch]::StartNew()
    $app = Start-Process -FilePath $Binary -WorkingDirectory $work -PassThru
    try {
        Wait-Condition { Test-Ready $app } "Missing WebView2 status and systems page" | Out-Null
        $ready = $clock.ElapsedMilliseconds
        $web = Get-ChildrenOf $app.Id "msedgewebview2.exe" | Select-Object -First 1
        if (-not $web) { throw "WebView2 process missing" }
        Write-Host "WebView2" (Get-Item -LiteralPath $web.ExecutablePath).VersionInfo.FileVersion
        $workers = @(Get-Workers $app.Id)
        if (!$workers.Count -or @(Get-ChildrenOf $app.Id "python.exe").Count -ne 1) { throw "Expected one worker tree" }
        Assert-NoListener $app $workers
        $samples += [ordered]@{ round=$round; readyMs=$ready; hostPeakAtReady=$app.PeakWorkingSet64 }
        if ($round -eq 1) {
            # A venv redirector can be the first node. Kill the actual worker.
            Stop-Process -Id $workers[-1].ProcessId -Force
            Wait-Condition { -not (Test-Ready $app) } "Worker death not observed" | Out-Null
            $retry = Get-WindowElements $app | Where-Object {
                $_.Current.AutomationId -eq "retry"
            } | Select-Object -First 1
            if (!$retry) { throw "Missing reconnect action" }
            $retry.GetCurrentPattern([Windows.Automation.InvokePattern]::Pattern).Invoke()
            Wait-Condition { Test-Ready $app } "Reconnect failed" | Out-Null
            Assert-Stopped $workers
            $workers = @(Get-Workers $app.Id)
            if (!$workers.Count) { throw "No replacement worker" }
            Assert-NoListener $app $workers
            if (!$app.CloseMainWindow()) { throw "Close refused" }
        } else {
            Stop-Process -Id $app.Id -Force
        }
        if (!$app.WaitForExit(10000)) { throw "Host did not exit" }
        Assert-Stopped $workers
    } finally {
        if (!$app.HasExited) { $app.Kill() }
    }
}
if ($Measurements) {
    $json = $samples | ConvertTo-Json
    $json | Set-Content -LiteralPath $Measurements -Encoding UTF8
    Write-Host $json
}
Write-Host "Host checks passed"
