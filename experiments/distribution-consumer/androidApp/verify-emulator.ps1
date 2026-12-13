param(
    [Parameter(Mandatory)][ValidatePattern('^emulator-\d+$')][string]$Serial,
    [Parameter(Mandatory)][string]$Apk,
    [Parameter(Mandatory)][string]$Evidence
)

$ErrorActionPreference = 'Stop'
$package = 'moe.rinn.adaptiveglass.consumer.android'
$apkPath = (Resolve-Path -LiteralPath $Apk).Path
New-Item -ItemType Directory -Force -Path $Evidence | Out-Null
$Evidence = (Resolve-Path -LiteralPath $Evidence).Path

function Invoke-Target {
    $result = & adb -s $Serial @args
    if ($LASTEXITCODE -ne 0) { throw "adb failed on $Serial ($args)" }
    $result
}

function Read-Hierarchy([string]$Name) {
    $local = Join-Path $Evidence "$Name.xml"
    $remote = '/data/local/tmp/adaptiveglass-verify.xml'
    for ($attempt = 0; $attempt -lt 3; $attempt++) {
        $status = Invoke-Target shell uiautomator dump $remote
        if ($status -match 'UI hierchary dumped|UI hierarchy dumped') {
            Invoke-Target pull $remote $local | Out-Null
            return [xml](Get-Content -LiteralPath $local -Raw -Encoding utf8)
        }
        Start-Sleep -Seconds 1
    }
    throw 'Could not obtain a settled UI hierarchy'
}

function Find-Control($Tree, [string]$Label) {
    $control = $Tree.SelectSingleNode("//node[@clickable='true' and (@text='$Label' or @content-desc='$Label' or node/@text='$Label')]")
    if (!$control) { throw "Missing control $Label" }
    $control
}

function Tap-Control($Control) {
    $matches = [regex]::Matches($Control.bounds, '\d+')
    if ($matches.Count -ne 4) { throw "Invalid control bounds" }
    $x = [int](([int]$matches[0].Value + [int]$matches[2].Value) / 2)
    $y = [int](([int]$matches[1].Value + [int]$matches[3].Value) / 2)
    Invoke-Target shell input tap $x $y | Out-Null
}

function Save-Screenshot([string]$Name) {
    Start-Sleep -Milliseconds 700
    $remote = '/data/local/tmp/adaptiveglass-verify.png'
    Invoke-Target shell screencap -p $remote
    Invoke-Target pull $remote (Join-Path $Evidence "$Name.png") | Out-Null
}

if ((Invoke-Target shell getprop sys.boot_completed) -ne '1') { throw "Emulator is still booting" }
Invoke-Target emu avd name | Out-File (Join-Path $Evidence 'emulator.txt') -Encoding utf8
Invoke-Target shell getprop | Where-Object {
    $_ -match 'ro.build.fingerprint|ro.build.version.sdk|ro.product.cpu.abi|ro.product.model'
} | Out-File (Join-Path $Evidence 'emulator.txt') -Append -Encoding utf8
(Get-FileHash -LiteralPath $apkPath -Algorithm SHA256).Hash | Set-Content (Join-Path $Evidence 'apk.sha256') -Encoding utf8

Invoke-Target shell input keyevent 82
Invoke-Target install -r $apkPath
Invoke-Target shell am force-stop $package
Invoke-Target shell am start -W -n "$package/.MainActivity" | Tee-Object -FilePath (Join-Path $Evidence 'launch.txt')
Start-Sleep -Seconds 3
function Assert-Counts($Tree, [int]$Text, [int]$Icon) {
    if (!$Tree.SelectSingleNode("//node[@text='Taps: $Text']") -or
        !$Tree.SelectSingleNode("//node[@text='Icon taps: $Icon']")) {
        throw "Expected text count $Text and icon count $Icon"
    }
}

function Assert-Size($Control, [double]$Density) {
    $bounds = [regex]::Matches($Control.bounds, '\d+')
    $width = [int]$bounds[2].Value - [int]$bounds[0].Value
    $height = [int]$bounds[3].Value - [int]$bounds[1].Value
    if ($width -lt 47.5 * $Density -or $height -lt 47.5 * $Density) {
        throw "Control smaller than 48 dp: $($Control.bounds)"
    }
}

$initial = Read-Hierarchy 'initial'
Assert-Counts $initial 0 0
$api = [int](Invoke-Target shell getprop ro.build.version.sdk)
$densityLine = (Invoke-Target shell wm density | Select-Object -Last 1)
$density = [int]([regex]::Match($densityLine, '\d+$').Value) / 160
$glass = Find-Control $initial 'Glass +1'
$icon = Find-Control $initial 'Add drop'
Assert-Size $glass $density
Assert-Size $icon $density
Save-Screenshot 'phase-a'
$trace = '/data/local/tmp/adaptiveglass-verify.trace'
Invoke-Target shell am profile start $package $trace
try {
    Tap-Control (Find-Control $initial 'Shift stripes')
    Save-Screenshot 'phase-b'
    # Force a fresh effect while the profiler is active.
    $visibility = Find-Control $initial 'Hide probe'
    Tap-Control $visibility
    Start-Sleep -Milliseconds 350
    Tap-Control $visibility
    Start-Sleep -Milliseconds 700
    Tap-Control $glass
    Tap-Control $icon
} finally {
    Invoke-Target shell am profile stop $package
}
Invoke-Target pull $trace (Join-Path $Evidence 'render.trace') | Out-Null

$afterTap = Read-Hierarchy 'after-tap'
Assert-Counts $afterTap 1 1
Tap-Control (Find-Control $afterTap 'Change callback')
Tap-Control $glass
Tap-Control $icon
$afterChange = Read-Hierarchy 'callback-changed'
Assert-Counts $afterChange 11 11

Tap-Control (Find-Control $afterChange 'Disable')
$disabled = Read-Hierarchy 'disabled'
foreach ($label in 'Glass +1', 'Add drop') {
    if (!$disabled.SelectSingleNode("//node[@enabled='false' and (@text='$label' or @content-desc='$label' or node/@text='$label')]")) {
        throw "Disabled semantics missing for $label"
    }
}
Tap-Control $glass
Tap-Control $icon
Assert-Counts (Read-Hierarchy 'after-disabled-tap') 11 11
Tap-Control (Find-Control $disabled 'Enable')
Tap-Control $glass
Tap-Control $icon
$reenabled = Read-Hierarchy 'reenabled'
Assert-Counts $reenabled 21 21

Tap-Control (Find-Control $reenabled 'Hide probe')
$hidden = Read-Hierarchy 'hidden'
if ($hidden.SelectSingleNode("//node[@text='Glass +1' or @content-desc='Add drop']")) { throw 'Hidden controls are still present' }
Tap-Control (Find-Control $hidden 'Show probe')
$shown = Read-Hierarchy 'shown'
Tap-Control (Find-Control $shown 'Glass +1')
Tap-Control (Find-Control $shown 'Add drop')
$afterShow = Read-Hierarchy 'after-show'
Assert-Counts $afterShow 31 31

Tap-Control (Find-Control $afterShow 'Dark theme')
Save-Screenshot 'dark'
$dark = Read-Hierarchy 'dark'
Find-Control $dark 'Light theme' | Out-Null
Tap-Control (Find-Control $dark 'Glass +1')
Tap-Control (Find-Control $dark 'Add drop')
Assert-Counts (Read-Hierarchy 'dark-taps') 41 41

Invoke-Target shell logcat -d -b crash | Out-File (Join-Path $Evidence 'crash.txt') -Encoding utf8
Write-Output "PASS: API $api, both buttons, callback replacement, disabled semantics, recreation and dark theme."
