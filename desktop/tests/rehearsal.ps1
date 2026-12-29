# Disposable x64 accounts only. Use the same candidate and kit on both target OS builds.
param(
    [Parameter(Mandatory=$true)][string]$Candidate,
    [string]$Kit = $PSScriptRoot,
    [string]$Evidence = (Join-Path $env:TEMP ("BusConfig drill " + [char]0x8f66 + " " + [guid]::NewGuid())),
    [ValidateRange(1,20)][int]$Repeat = 3
)
$ErrorActionPreference = "Stop"
$Candidate = (Resolve-Path -LiteralPath $Candidate).Path
$Kit = (Resolve-Path -LiteralPath $Kit).Path
$Evidence = (New-Item -ItemType Directory -Path $Evidence).FullName

function Get-Sha([string]$File) {
    (Get-FileHash -LiteralPath $File -Algorithm SHA256).Hash.ToLowerInvariant()
}

function Test-Bundle([string]$Root) {
    $file = Join-Path $Root "SHA256SUMS"
    $pins = @{}
    foreach ($line in [IO.File]::ReadAllLines($file)) {
        if ($line -notmatch '^([0-9a-f]{64})  ([A-Za-z0-9_./+-]+)$') { throw "Bad manifest" }
        $name = $Matches[2]
        $value = $Matches[1]
        if ($name.StartsWith("/") -or $name.Contains("..") -or $pins.ContainsKey($name)) {
            throw "Unsafe manifest"
        }
        $pins[$name] = $value
    }
    foreach ($entry in (Get-ChildItem -LiteralPath $Root -Recurse -Force)) {
        if ($entry.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw "Link in delivery" }
        if ($entry.PSIsContainer -or $entry.FullName -eq $file) { continue }
        $key = $entry.FullName.Substring($Root.Length + 1).Replace("\","/")
        if (!$pins.ContainsKey($key) -or $pins[$key] -ne (Get-Sha $entry.FullName)) {
            throw "Unlisted or changed file"
        }
        $pins.Remove($key)
    }
    if ($pins.Count) { throw "Missing delivery files" }
    Get-Sha $file
}

function Get-WebVersion {
    $key = "Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"
    foreach ($path in @("HKLM:\SOFTWARE\WOW6432Node\$key", "HKCU:\SOFTWARE\$key")) {
        $v = (Get-ItemProperty -LiteralPath $path -Name pv -ErrorAction SilentlyContinue).pv
        if ($v -and $v -ne "0.0.0.0") { return $v }
    }
    return "absent"
}

function Invoke-Installer([int]$Expected) {
    $proc = Start-Process -FilePath $setup -ArgumentList "/S" -PassThru
    if (!$proc.WaitForExit(600000)) { throw "Installer timeout" }
    if ($proc.ExitCode -ne $Expected) { throw "Installer exit code $($proc.ExitCode)" }
}

$record = [ordered]@{ status="incomplete"; stage="integrity"; requested=$Repeat }
try {
    $record.kit = Test-Bundle $Kit
    $record.candidate = Test-Bundle $Candidate
    $record.manifest = Get-Sha (Join-Path $Candidate "BUILD.json")
    $build = Get-Content -Raw -LiteralPath (Join-Path $Candidate "BUILD.json") | ConvertFrom-Json
    if ($build.version -notmatch '^\d+\.\d+\.\d+$') { throw "Unexpected version" }
    $name = "BusConfig-" + $build.version + "-x64-" + $record.manifest.Substring(0,12)
    $setup = Join-Path $Candidate ($name + "-offline.exe")
    $record.installer = Get-Sha $setup
    $appFolder = Join-Path ([Environment]::GetFolderPath("LocalApplicationData")) "Programs\BusConfig\$name"
    if (Test-Path -LiteralPath $appFolder) { throw "Rehearsal needs a fresh build location" }
    $binary = Join-Path $appFolder "busconfig-desktop.exe"
    $python = Join-Path $appFolder "runtime\python.exe"
    $record.stage = "inventory"
    $os = Get-CimInstance Win32_OperatingSystem
    $cpu = Get-CimInstance Win32_Processor | Select-Object -First 1
    $record.os = $os.Caption
    $record.version = $os.Version
    $record.client = ($os.ProductType -eq 1)
    $record.arch = $os.OSArchitecture
    $record.x64 = [Environment]::Is64BitOperatingSystem -and $cpu.Architecture -eq 9
    $record.cpu = $cpu.Name
    $record.cores = $cpu.NumberOfCores
    $record.logical = [Environment]::ProcessorCount
    $record.memoryKiB = $os.TotalVisibleMemorySize
    $record.webviewBefore = Get-WebVersion
    $record.pythonOnPath = [bool](Get-Command python.exe -ErrorAction SilentlyContinue)
    $record.activeAdaptersBefore = @(Get-NetAdapter | Where-Object Status -eq "Up").Count
    $record.stage = "install"
    $clock = [Diagnostics.Stopwatch]::StartNew()
    Invoke-Installer 0
    $record.installMs = $clock.ElapsedMilliseconds
    $record.webviewAfter = Get-WebVersion
    if ($record.webviewAfter -eq "absent") { throw "Missing WebView2" }
    if (!(Test-Path -LiteralPath (Join-Path ([Environment]::GetFolderPath("Programs")) ($name + ".lnk")))) {
        throw "Start menu entry missing"
    }
    Invoke-Installer 11
    & $python -I -B (Join-Path $appFolder "verify.py") $record.manifest
    if ($LASTEXITCODE) { throw "Reinstalled or changed application" }
    $record.stage = "host"
    & "$Kit\host.ps1" -Binary $binary -Measurements "$Evidence\host.json"
    $record.stage = "workstation"
    & "$Kit\workstation.ps1" -Binary $binary -Python $python -Sample "$Kit\sample" -Quartz "$Kit\quartz"
    $record.stage = "worker"
    & $python -I -B "$Kit\rehearse.py" "$Evidence\runs" --repeat $Repeat
    if ($LASTEXITCODE) { throw "Worker or upgrade drill failed" }
    $record.stage = "verification"
    & $python -I -B (Join-Path $appFolder "verify.py") $record.manifest
    if ($LASTEXITCODE) { throw "Installed files changed" }
    $record.activeAdaptersAfter = @(Get-NetAdapter | Where-Object Status -eq "Up").Count
    $record.stage = "complete"
    $record.status = "passed"
} finally {
    $json = $record | ConvertTo-Json
    $json | Set-Content -LiteralPath "$Evidence\machine.json" -Encoding UTF8
    Write-Host $json
}
