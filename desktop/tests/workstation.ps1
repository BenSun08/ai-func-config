# Run only on a disposable x64 test account. All generated projects are retained.
# Prove the native Tauri bridge and OS choosers with Windows UI Automation.
param(
    [string]$Binary = "$PSScriptRoot\..\src-tauri\target\debug\busconfig-desktop.exe",
    [string]$Sample,
    [string]$Python = "$PSScriptRoot\..\..\.venv\Scripts\python.exe"
)
$ErrorActionPreference = "Stop"
Add-Type -AssemblyName UIAutomationClient
Add-Type -AssemblyName UIAutomationTypes
$Binary = (Resolve-Path -LiteralPath $Binary).Path
$Python = (Resolve-Path -LiteralPath $Python).Path
$homeDir = Join-Path ([Environment]::GetFolderPath("LocalApplicationData")) "org.busconfig.workstation\projects"
$before = @()
if (Test-Path -LiteralPath $homeDir) {
    $before = @(Get-ChildItem -LiteralPath $homeDir -Directory | Select-Object -ExpandProperty Name)
}
$work = Join-Path $env:TEMP ("BusConfig UI " + [char]0x8f66 + [char]0x8f86 + " " + [guid]::NewGuid())
New-Item -ItemType Directory -Path $work | Out-Null
$output = New-Item -ItemType Directory -Path (Join-Path $work "output")
if (!$Sample) {
    $Sample = Join-Path $work "sample"
    & $Python -m synthetic.renderers.desktop --output $Sample
    if ($LASTEXITCODE) { throw "Cannot create the synthetic inputs" }
}
$Sample = (Resolve-Path -LiteralPath $Sample).Path
$title = "Prism " + [char]0x4ea4 + [char]0x4ed8 + " 08"
$scope = [Windows.Automation.TreeScope]::Descendants
$uia = [Windows.Automation.AutomationElement]
$trueCondition = [Windows.Automation.Condition]::TrueCondition

function Wait-Until([scriptblock]$Test, [string]$Label) {
    $deadline = [datetime]::UtcNow.AddSeconds(90)
    do {
        if ($app.HasExited) { throw "Host exited at $Label" }
        try {
            $item = & $Test
            if ($item) { return $item }
        } catch [Windows.Automation.ElementNotAvailableException] {
            # A render replaced the element. Acquire the new one.
        }
        Start-Sleep -Milliseconds 200
    } while ([datetime]::UtcNow -lt $deadline)
    # Only IDs of test controls are safe to report. Never log typed text or selected paths.
    $ids = @()
    if ($app.MainWindowHandle -ne [IntPtr]::Zero) {
        $root = $uia::FromHandle($app.MainWindowHandle)
        $ids = @($root.FindAll($scope, $trueCondition) | ForEach-Object {
            $item = $_.Current
            if ($item.AutomationId -match "^[A-Za-z0-9_-]{1,36}$") { $item.AutomationId }
        } | Select-Object -Unique -First 45)
    }
    Write-Host "Control IDs" $ids
    throw "Timeout at $Label"
}

function Find-Element([string]$Name, [switch]$Enabled) {
    $app.Refresh()
    if ($app.MainWindowHandle -eq [IntPtr]::Zero) { return }
    $root = $uia::FromHandle($app.MainWindowHandle)
    $match = [Windows.Automation.PropertyCondition]::new($uia::AutomationIdProperty, $Name)
    $element = $root.FindFirst($scope, $match)
    if ($element -and (!$Enabled -or $element.Current.IsEnabled)) { return $element }
}

function Get-Ready([string]$Name) {
    Wait-Until { Find-Element $Name -Enabled } "control $Name"
}

function Invoke-Element($Element) {
    $pattern = $Element.GetCurrentPattern([Windows.Automation.InvokePattern]::Pattern)
    $pattern.Invoke()
}

function Invoke-Control([string]$Name) {
    Write-Host "Invoke" $Name
    $control = Get-Ready $Name
    Invoke-Element $control
}

function Set-Control([string]$Name, [string]$Value) {
    $field = Get-Ready $Name
    $edit = $field.GetCurrentPattern([Windows.Automation.ValuePattern]::Pattern)
    $edit.SetValue($Value)
    # WebView2 applies SetValue asynchronously in the renderer. Reacquire
    # the current accessibility node to observe the committed DOM value.
    Wait-Until {
        $current = Find-Element $Name -Enabled
        if ($current) {
            $pattern = $current.GetCurrentPattern([Windows.Automation.ValuePattern]::Pattern)
            $pattern.Current.Value -ceq $Value
        }
    } "input readback at $Name" | Out-Null
}

function Get-Chooser {
    $windows = $uia::RootElement.FindAll([Windows.Automation.TreeScope]::Children, $trueCondition)
    foreach ($win in $windows) {
        if ($win.Current.ProcessId -ne $app.Id) { continue }
        if ($win.Current.ClassName -eq "#32770") { return $win }
        $class = [Windows.Automation.PropertyCondition]::new($uia::ClassNameProperty, "#32770")
        $owned = $win.FindFirst($scope, $class)
        if ($owned) { return $owned }
    }
}

function Select-Path([string]$Name, [string]$Path) {
    $full = (Resolve-Path -LiteralPath $Path).Path
    Invoke-Control $Name
    Wait-Until { Get-Chooser } "native chooser for $Name" | Out-Null
    $editCondition = [Windows.Automation.PropertyCondition]::new(
        $uia::ControlTypeProperty, [Windows.Automation.ControlType]::Edit
    )
    $observed = @{}
    $pair = Wait-Until {
        $picker = Get-Chooser
        if (!$picker) { return }
        $edit = $null
        $ok = $null
        foreach ($el in $picker.FindAll($scope, $trueCondition)) {
            $item = $el.Current
            $id = $item.AutomationId
            if ($id -notin @("1", "1148", "1152", "1001")) { continue }
            $canEdit = $el.GetCurrentPropertyValue($uia::IsValuePatternAvailableProperty)
            $canInvoke = $el.GetCurrentPropertyValue($uia::IsInvokePatternAvailableProperty)
            $kind = $item.ControlType.ProgrammaticName
            $key = "$id $kind value=$canEdit invoke=$canInvoke"
            if (!$observed.ContainsKey($key)) {
                Write-Host "Native chooser" $key
                $observed[$key] = $true
            }
            if ($id -eq "1" -and $canInvoke) { $ok = $el }
            # File Open exposes the filename as a ComboBox (1148) with an
            # inner Edit on some Windows builds. Folder mode can use 1152.
            # Do not type in an unrelated 1001 field such as shell search.
            if ($id -in @("1148", "1152")) {
                $child = $el.FindFirst($scope, $editCondition)
                if ($child -and $child.GetCurrentPropertyValue($uia::IsValuePatternAvailableProperty)) {
                    $edit = $child
                } elseif ($canEdit) {
                    $edit = $el
                }
            }
        }
        if ($ok -and $edit) { return @{Control=$edit; Submit=$ok} }
    } "filename and acceptance controls for $Name"
    $value = $pair.Control.GetCurrentPattern([Windows.Automation.ValuePattern]::Pattern)
    $value.SetValue($full)
    Wait-Until { $value.Current.Value -eq $full } "native path readback at $Name" | Out-Null
    Invoke-Element $pair.Submit
    Wait-Until { !(Get-Chooser) } "chooser close for $Name" | Out-Null
}

function Close-App {
    if (!$app.CloseMainWindow() -or !$app.WaitForExit(15000)) { throw "Cannot close workstation" }
}

function Start-Workstation {
    Start-Process -FilePath $Binary -WorkingDirectory $work -PassThru
}

$app = Start-Workstation
try {
    Get-Ready "nav-projects" | Out-Null
    if (!(Find-Element "create")) { Invoke-Control "nav-projects" }
    Set-Control "project-name" ("Prism " + [char]0x5c55 + [char]0x8f66)
    Set-Control "actor" "Test engineer"
    Invoke-Control "create"
    Select-Path "library-import" (Join-Path $Sample "library.xlsx")
    Invoke-Control "library-publish"
    Invoke-Control "next"
    Select-Path "experience-import" (Join-Path $Sample "experience.xlsx")
    Invoke-Control "experience-test"
    Invoke-Control "experience-publish"
    Invoke-Control "next"
    Write-Host "Library and tested experience published"
    foreach ($role in @("vehicle","pins","switches","logic")) {
        Select-Path "pick-$role" (Join-Path $Sample "orders\complete\$role.xlsx")
        # Wait for the picker result to have reached the re-rendered application.
        $file = "$role.xlsx"
        Wait-Until {
            $root = $uia::FromHandle($app.MainWindowHandle)
            $match = [Windows.Automation.PropertyCondition]::new($uia::NameProperty, $file)
            $root.FindFirst($scope, $match)
        } "selected input $role" | Out-Null
    }
    Invoke-Control "bind"
    Invoke-Control "next"
    Invoke-Control "start"
    Get-Ready "compare-F-CALL" | Out-Null
    Invoke-Control "next"
    Write-Host "Whole-order R0 available"
    Set-Control "correction-value" "text"
    Set-Control "correction-reason" "Change display for exhibit"
    Invoke-Control "preview"
    Invoke-Control "apply-review"
    Wait-Until { !(Find-Element "apply-review") } "commit of new revision" | Out-Null
    Invoke-Control "confirm"
    Invoke-Control "confirm-save"
    Invoke-Control "next"
    Set-Control "delivery-title" $title
    Select-Path "export" $output.FullName
    Wait-Until {
        $root = $uia::FromHandle($app.MainWindowHandle)
        $match = [Windows.Automation.PropertyCondition]::new($uia::NameProperty, $title)
        $root.FindFirst($scope, $match)
    } "committed export in history" | Out-Null
    Close-App
    $folders = @(Get-ChildItem -LiteralPath $homeDir -Directory | Where-Object {
        $_.Name -match "^[0-9a-f]{32}$" -and $_.Name -notin $before
    })
    if ($folders.Count -ne 1) { throw "Expected one new project" }
    $slot = $folders[0].Name
    & $Python -I -B "$PSScriptRoot\check_pair.py" $folders[0].FullName $output.FullName $title
    if ($LASTEXITCODE) { throw "Invalid pair" }
    $app = Start-Workstation
    Get-Ready "nav-projects" | Out-Null
    if (!(Find-Element "delivery-title")) {
        if (!(Find-Element "create")) { Invoke-Control "nav-projects" }
        Invoke-Control "open-$slot"
    }
    Get-Ready "delivery-title" | Out-Null
    Wait-Until {
        $restored = Find-Element "delivery-title" -Enabled
        if ($restored) {
            $pattern = $restored.GetCurrentPattern([Windows.Automation.ValuePattern]::Pattern)
            $pattern.Current.Value -ceq $title
        }
    } "exported D1 after reopening" | Out-Null
    Close-App
    Write-Host "Native workstation rehearsal passed"
} finally {
    if (!$app.HasExited) { $app.Kill() }
}
