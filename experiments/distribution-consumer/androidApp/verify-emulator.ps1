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
    $control = $Tree.SelectSingleNode("//node[@clickable='true' and (@text='$Label' or node/@text='$Label')]")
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
$initial = Read-Hierarchy 'initial'
if (!$initial.SelectSingleNode("//node[@text='Taps: 0']")) { throw 'Expected initial count 0' }
$api = [int](Invoke-Target shell getprop ro.build.version.sdk)
$material = if ($api -ge 33) { 'AndroidAgsl' } else { 'AndroidVisualFallback' }
if (!$initial.SelectSingleNode("//node[@text='Glass path: $material']")) { throw "Expected $material on API $api" }

$glass = Find-Control $initial 'Glass +1'
$shift = Find-Control $initial 'Shift stripes'
Save-Screenshot 'phase-a'
$trace = '/data/local/tmp/adaptiveglass-verify.trace'
Invoke-Target shell am profile start $package $trace
try {
    Tap-Control $shift
    Save-Screenshot 'phase-b'
    Tap-Control $glass
} finally {
    Invoke-Target shell am profile stop $package
}
Invoke-Target pull $trace (Join-Path $Evidence 'render.trace') | Out-Null

$afterTap = Read-Hierarchy 'after-tap'
if (!$afterTap.SelectSingleNode("//node[@text='Taps: 1']")) { throw 'Expected one callback' }
Tap-Control (Find-Control $afterTap 'Disable')
$disabled = Read-Hierarchy 'disabled'
Tap-Control $glass
$afterDisabledTap = Read-Hierarchy 'after-disabled-tap'
if (!$afterDisabledTap.SelectSingleNode("//node[@text='Taps: 1']")) { throw 'Disabled button changed count' }
Tap-Control (Find-Control $disabled 'Enable')
Tap-Control $glass
$reenabled = Read-Hierarchy 'reenabled'
if (!$reenabled.SelectSingleNode("//node[@text='Taps: 2']")) { throw 'Re-enabled button did not invoke callback' }
Tap-Control (Find-Control $reenabled 'Hide probe')
$hidden = Read-Hierarchy 'hidden'
if ($hidden.SelectSingleNode("//node[@text='Glass +1']")) { throw 'Hidden probe is still present' }
Tap-Control (Find-Control $hidden 'Show probe')
$shown = Read-Hierarchy 'shown'
Tap-Control (Find-Control $shown 'Glass +1')
$afterShow = Read-Hierarchy 'after-show'
if (!$afterShow.SelectSingleNode("//node[@text='Taps: 3']")) { throw 'Recreated probe did not invoke one callback' }
Invoke-Target shell logcat -d -b crash | Out-File (Join-Path $Evidence 'crash.txt') -Encoding utf8
Write-Output "PASS: API $api ($material), background shift, disable, re-enable and recreation."
