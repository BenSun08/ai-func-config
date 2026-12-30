# Run only on a disposable x64 test account. All generated projects are retained.
# Prove the native Tauri bridge and OS choosers with Windows UI Automation.
param(
    [string]$Binary = "$PSScriptRoot\..\src-tauri\target\debug\busconfig-desktop.exe",
    [string]$Sample,
    [string]$Python = "$PSScriptRoot\..\..\.venv\Scripts\python.exe",
    [string]$Quartz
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
    & $Python -m synthetic.renderers.desktop --reviewed --output $Sample
    if ($LASTEXITCODE) { throw "Cannot create the synthetic inputs" }
    if (!$Quartz) {
        $Quartz = Join-Path $work "quartz"
        & $Python -m synthetic.renderers.quartz --reviewed --output $Quartz
        if ($LASTEXITCODE) { throw "Cannot create the synthetic original documents" }
    }
}
if ($Quartz) { $Quartz = (Resolve-Path -LiteralPath $Quartz).Path }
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

# On Server the shell controls can be exposed as UIA panes without
# ValuePattern/InvokePattern. Address only the real chooser owned by this
# process and verify the Unicode path before clicking its default button.
Add-Type -TypeDefinition @'
using System;
using System.Text;
using System.Runtime.InteropServices;
public static class BusConfigChooser {
    [DllImport("user32.dll")] static extern bool IsChild(IntPtr parent, IntPtr child);
    [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr w, out int pid);
    [DllImport("user32.dll", CharSet=CharSet.Unicode)]
    static extern int GetClassName(IntPtr w, StringBuilder value, int length);
    [DllImport("user32.dll", CharSet=CharSet.Unicode)]
    static extern IntPtr FindWindowEx(IntPtr w, IntPtr after, string cls, string title);
    [DllImport("user32.dll", CharSet=CharSet.Unicode)]
    static extern IntPtr SendMessageTimeout(IntPtr w, int msg, IntPtr count,
        string text, uint flags, uint timeout, out IntPtr result);
    [DllImport("user32.dll", CharSet=CharSet.Unicode)]
    static extern IntPtr SendMessageTimeout(IntPtr w, int msg, IntPtr count,
        StringBuilder text, uint flags, uint timeout, out IntPtr result);
    [DllImport("user32.dll", CharSet=CharSet.Unicode)]
    static extern bool PostMessage(IntPtr w, int msg, IntPtr wp, IntPtr lp);

    public static string Kind(IntPtr w) {
        var name = new StringBuilder(100);
        GetClassName(w, name, name.Capacity);
        return name.ToString();
    }
    public static IntPtr Edit(IntPtr control) {
        if (control == IntPtr.Zero || Kind(control) == "Edit") return control;
        var combo = FindWindowEx(control, IntPtr.Zero, "ComboBox", null);
        return FindWindowEx(combo == IntPtr.Zero ? control : combo, IntPtr.Zero, "Edit", null);
    }
    public static void Cancel(int pid, IntPtr dialog) {
        int actual;
        GetWindowThreadProcessId(dialog, out actual);
        if (actual != pid || Kind(dialog) != "#32770")
            throw new Exception("Unexpected dialog owner");
        if (!PostMessage(dialog, 0x10, IntPtr.Zero, IntPtr.Zero))
            throw new Exception("Cannot close owned chooser");
    }
    public static void Choose(int pid, IntPtr dialog, IntPtr field, IntPtr ok, string path) {
        foreach (var w in new [] {dialog, field, ok}) {
            int actual;
            GetWindowThreadProcessId(w, out actual);
            if (actual != pid) throw new Exception("Unexpected dialog owner");
        }
        if (Kind(dialog) != "#32770" || !IsChild(dialog, field) || !IsChild(dialog, ok)
            || Kind(field) != "Edit" || Kind(ok) != "Button")
            throw new Exception("Unexpected chooser control");
        IntPtr result;
        var text = new StringBuilder(path.Length + 2);
        if (SendMessageTimeout(field, 12, IntPtr.Zero, path, 2, 5000, out result) == IntPtr.Zero
            || SendMessageTimeout(field, 13, (IntPtr)text.Capacity, text, 2, 5000, out result) == IntPtr.Zero
            || text.ToString() != path) throw new Exception("Native path readback failed");
        if (!PostMessage(ok, 0xF5, IntPtr.Zero, IntPtr.Zero))
            throw new Exception("Native dialog did not accept action");
    }
}
'@

function Select-Path([string]$Name, [string]$Path) {
    $full = (Resolve-Path -LiteralPath $Path).Path
    Invoke-Control $Name
    $observed = @{}
    $pair = Wait-Until {
        $picker = Get-Chooser
        if (!$picker) { return }
        $edit = [IntPtr]::Zero
        $ok = [IntPtr]::Zero
        foreach ($el in $picker.FindAll($scope, $trueCondition)) {
            $item = $el.Current
            $id = $item.AutomationId
            if ($id -notin @("1", "1148", "1152", "1001")) { continue }
            $window = [IntPtr]$item.NativeWindowHandle
            $class = [BusConfigChooser]::Kind($window)
            $key = "$id $class"
            if (!$observed.ContainsKey($key)) {
                Write-Host "Native chooser" $key
                $observed[$key] = $true
            }
            if ($id -eq "1" -and $class -eq "Button") { $ok = $window }
            # 1001 may be the search box. Only walk the filename or folder field.
            if ($id -in @("1148", "1152")) {
                $field = [BusConfigChooser]::Edit($window)
                if ($field -ne [IntPtr]::Zero) { $edit = $field }
            }
        }
        if ($ok -ne [IntPtr]::Zero -and $edit -ne [IntPtr]::Zero) {
            return @{Field=$edit; Submit=$ok; Dialog=[IntPtr]$picker.Current.NativeWindowHandle}
        }
    } "filename and acceptance controls for $Name"
    [BusConfigChooser]::Choose($app.Id, $pair.Dialog, $pair.Field, $pair.Submit, $full)
    Wait-Until { !(Get-Chooser) } "chooser close for $Name" | Out-Null
}

function Close-App {
    if (!$app.CloseMainWindow() -or !$app.WaitForExit(15000)) { throw "Cannot close workstation" }
}

function Start-Workstation {
    Start-Process -FilePath $Binary -WorkingDirectory $work -PassThru
}

function Wait-Name([string]$Value) {
    Wait-Until {
        $root = $uia::FromHandle($app.MainWindowHandle)
        $match = [Windows.Automation.PropertyCondition]::new($uia::NameProperty, $Value)
        $root.FindFirst($scope, $match)
    } "displayed value" | Out-Null
}

function Wait-Delivery([string]$Title) {
    # The editable title can already be in the accessibility tree while
    # the chooser is closing. A new project has no history until commit.
    Wait-Name (-join [char[]](0x6b64,0x7248,0x672c,0x7684,0x4ea4,0x4ed8,0x8bb0,0x5f55))
    Wait-Name $Title
}

function Open-DeliveredProject([string]$Slot) {
    # Each rehearsal retains its projects. The new slot may be on a later
    # page on an account that has exercised the installer more than once.
    $visited = @{}
    $open = Wait-Until {
        $target = Find-Element "open-$Slot" -Enabled
        if ($target) { return $target }
        $next = Find-Element "projects-next" -Enabled
        if (!$next) { return }
        $root = $uia::FromHandle($app.MainWindowHandle)
        $first = $root.FindAll($scope, $trueCondition) | ForEach-Object {
            $_.Current.AutomationId
        } | Where-Object { $_ -match "^(open|upgrade)-[0-9a-f]{32}$" } | Select-Object -First 1
        if ($first -and !$visited.ContainsKey($first)) {
            Invoke-Element $next
            $visited[$first] = $true
        }
    } "delivered project in project list"
    Invoke-Element $open
}

function Start-Order([string]$Case, [string]$Project, [switch]$Original) {
    $inputs = if ($Original) { $Quartz } else { $Sample }
    $library = if ($Original) { "library.docx" } else { "library.xlsx" }
    Get-Ready "nav-projects" | Out-Null
    if (!(Find-Element "create")) { Invoke-Control "nav-projects" }
    Set-Control "project-name" $Project
    Set-Control "actor" "Test engineer"
    Invoke-Control "create"
    Select-Path "library-import" (Join-Path $inputs $library)
    if ($Original) {
        Invoke-Control "chapter-6"
        Get-Ready "chapters-next" | Out-Null
        Invoke-Control "dialog-close"
        Wait-Until { !(Find-Element "dialog-close") } "closed chapter" | Out-Null
    }
    Wait-Until {
        $mode = Find-Element "mode"
        $mode -and $mode.Current.Name -and !$mode.Current.IsOffscreen -and
            $mode.Current.BoundingRectangle.Width -gt 0
    } "visible model setting" | Out-Null
    $bounds = $uia::FromHandle($app.MainWindowHandle).Current.BoundingRectangle
    Write-Host "Native window width and height" $bounds.Width $bounds.Height
    Invoke-Control "library-publish"
    Invoke-Control "next"
    Select-Path "experience-import" (Join-Path $inputs "experience.xlsx")
    Invoke-Control "experience-test"
    Invoke-Control "experience-publish"
    Invoke-Control "next"
    Write-Host "Library and tested experience published"
    foreach ($role in @("vehicle","pins","switches","logic")) {
        $inputFile = Join-Path $inputs "orders\$Case\$role.xlsx"
        Select-Path "pick-$role" $inputFile
        Wait-Name "$role.xlsx"
        if ($role -eq "vehicle" -and $Case -eq "complete") {
            Invoke-Control "pick-vehicle"
            $chooser = Wait-Until { Get-Chooser } "owned chooser for cancellation"
            [BusConfigChooser]::Cancel($app.Id, [IntPtr]$chooser.Current.NativeWindowHandle)
            Wait-Until { !(Get-Chooser) } "cancelled chooser" | Out-Null
            # The previous filename stays visible throughout cancellation. Wait
            # for WebView2 to finish handling the native reply before the next click.
            Wait-Name (-join [char[]](0x5df2,0x53d6,0x6d88,0x9009,0x62e9,0x3002))
            Wait-Name "vehicle.xlsx"
        }
    }
    if ($Original) {
        Invoke-Control "calibrate"
        # WebView2 can expose an aria-pressed button as a toggle.
        $tab = Get-Ready "layout-pins"
        $pattern = $null
        if ($tab.TryGetCurrentPattern([Windows.Automation.InvokePattern]::Pattern, [ref]$pattern)) {
            $pattern.Invoke()
        } else {
            $tab.GetCurrentPattern([Windows.Automation.TogglePattern]::Pattern).Toggle()
        }
        Wait-Name "001"
        Invoke-Control "calibration-cancel"
        Wait-Until { !(Find-Element "calibration-confirm") } "cancelled preview" | Out-Null
        if (Find-Element "next") { throw "Cancelled preview bound the originals" }
        Invoke-Control "calibrate"
        Invoke-Control "calibration-confirm"
    } else {
        Invoke-Control "bind"
    }
    Invoke-Control "next"
    Invoke-Control "start"
    $comparison = if ($Original) { "compare-F-Q-S1-08_2" } else { "compare-F-CALL" }
    Get-Ready $comparison | Out-Null
    Invoke-Control "next"
    Write-Host "Whole-order R0 available"
}

$app = Start-Workstation
try {
    Start-Order "complete" ("Prism " + [char]0x5c55 + [char]0x8f66)
    Set-Control "correction-value" "text"
    Set-Control "correction-reason" "Change display for exhibit"
    Invoke-Control "preview"
    Invoke-Control "apply-review"
    # Closing the modal precedes the asynchronous revision read. Wait for the
    # replacement form so we never click the previous revision's confirmation.
    Wait-Until {
        if (Find-Element "apply-review") { return }
        $reason = Find-Element "correction-reason" -Enabled
        if ($reason) {
            $pattern = $reason.GetCurrentPattern([Windows.Automation.ValuePattern]::Pattern)
            $pattern.Current.Value -ceq ""
        }
    } "committed working revision" | Out-Null
    Invoke-Control "confirm"
    Invoke-Control "confirm-save"
    Invoke-Control "next"
    Set-Control "delivery-title" $title
    $defaultLayout = (Get-Ready "template").Current.Name
    Select-Path "template" (Join-Path $Sample "experience.xlsx")
    Wait-Name "experience.xlsx"
    Select-Path "export" $output.FullName
    Wait-Until {
        $root = $uia::FromHandle($app.MainWindowHandle)
        foreach ($element in $root.FindAll($scope, $trueCondition)) {
            if ($element.Current.Name -like "*(WRONG_WORKSHEET)*") { return $true }
        }
    } "incompatible template warning" | Out-Null
    if (Get-ChildItem -LiteralPath $output.FullName -Force) { throw "Failed export left files" }
    Invoke-Control "template"
    Wait-Name $defaultLayout
    Select-Path "template" (Join-Path $Sample "template.xlsx")
    Wait-Name "template.xlsx"
    Select-Path "export" $output.FullName
    Wait-Delivery $title
    Write-Host "Cancelled repick retained the input. Invalid layout refused and export recovered"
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
        Open-DeliveredProject $slot
    }
    Get-Ready "delivery-title" | Out-Null
    Wait-Until {
        $restored = Find-Element "delivery-title" -Enabled
        if ($restored) {
            $pattern = $restored.GetCurrentPattern([Windows.Automation.ValuePattern]::Pattern)
            $pattern.Current.Value -ceq $title
        }
    } "exported D1 after reopening" | Out-Null
    # Leave the delivered project unchanged. Bind an independent conflict in a fresh slot.
    Start-Order "conflict" "Prism conflict"
    Get-Ready "issue-0" | Out-Null
    $confirm = Wait-Until { Find-Element "confirm" } "blocked confirmation"
    if ($confirm.Current.IsEnabled) { throw "Conflict permitted confirmation" }
    Invoke-Control "view-root"
    Wait-Until { !(Find-Element "confirm") } "read-only R0" | Out-Null
    Invoke-Control "nav-delivery"
    Get-Ready "next" | Out-Null
    if (Find-Element "export") { throw "Conflict permitted delivery" }
    Invoke-Control "next"
    Get-Ready "issue-0" | Out-Null
    Write-Host "Conflict blocked confirmation and delivery"
    if ($Quartz) {
        $existing = @(Get-ChildItem -LiteralPath $homeDir -Directory | Select-Object -ExpandProperty Name)
        $nativeOutput = New-Item -ItemType Directory -Path (Join-Path $work "native")
        $nativeTitle = "Quartz delivery 09"
        Start-Order "complete" "Quartz originals" -Original
        Invoke-Control "confirm"
        Invoke-Control "confirm-save"
        Invoke-Control "next"
        Set-Control "delivery-title" $nativeTitle
        Select-Path "export" $nativeOutput.FullName
        Wait-Delivery $nativeTitle
    }
    Close-App
    if ($Quartz) {
        $new = @(Get-ChildItem -LiteralPath $homeDir -Directory | Where-Object {
            $_.Name -match "^[0-9a-f]{32}$" -and $_.Name -notin $existing
        })
        if ($new.Count -ne 1) { throw "Expected one original-document project" }
        & $Python -I -B "$PSScriptRoot\check_pair.py" $new[0].FullName $nativeOutput.FullName $nativeTitle quartz
        if ($LASTEXITCODE) { throw "Invalid Quartz pair" }
    }
    Write-Host "Native workstation rehearsal passed"
} finally {
    if (!$app.HasExited) { $app.Kill() }
}
