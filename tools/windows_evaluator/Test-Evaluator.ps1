param([Parameter(Mandatory)] [string]$Package)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
$root = (Get-Item -LiteralPath $Package).FullName
$exe = Join-Path $root 'tools/material-generator/Build-Materials.exe'
$play = Join-Path $root 'Play-Windows.ps1'
$verify = Join-Path $root 'Verify-Package.ps1'
foreach ($script in @($play, $verify)) {
    $tokens = $null
    $errors = $null
    [Management.Automation.Language.Parser]::ParseFile($script, [ref]$tokens, [ref]$errors) | Out-Null
    if ($errors.Count -gt 0) { throw "PowerShell syntax error: $errors" }
}
& powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File $play -VerifyOnly
if ($LASTEXITCODE -ne 0) { throw 'Windows PowerShell 5.1 package verification failed.' }
$manifest = Get-Content -LiteralPath (Join-Path $root 'PACKAGE-SHA256.json') -Raw | ConvertFrom-Json
# Invoke the extracted payload with only Windows' directories on PATH. The PE
# audit independently rejects redistributables accidentally supplied by the
# worker's System32; this execution also checks the actual ZIP's native files.
$originalPath = $env:PATH
try {
    $env:PATH = "$env:SystemRoot\System32;$env:SystemRoot"
    foreach ($binary in @('vkdoom.exe', 'vktool.exe')) {
        $version = (& (Join-Path $root "runtime/$binary") --version) -join [Environment]::NewLine
        if ($LASTEXITCODE -ne 0 -or $version -notmatch "(?m)^Commit: $($manifest.source.commit)\r?$" -or
            $version -notmatch '(?m)^Working tree: clean\r? -STA -NoLogo -NoProfile -ExecutionPolicy Bypass -File $play -UiProbe
if ($LASTEXITCODE -ne 0) { throw 'Native WinForms launcher construction failed.' }
$ui = ($uiText -join [Environment]::NewLine) | ConvertFrom-Json
if ($ui.shadows -ne 'Off' -or $ui.modes.Original.effects_enabled -or $ui.modes.Original.shadows_enabled -or
    !$ui.modes.Enhanced.effects_enabled -or !$ui.modes.Enhanced.shadows_enabled) {
    throw 'Launcher effect controls do not follow presentation mode.'
}
$scratch = Join-Path (Split-Path -Parent $root) 'delivery-checks'
New-Item -ItemType Directory -Path $scratch | Out-Null
$badIwad = Join-Path $scratch 'owner input with spaces.wad'
[IO.File]::WriteAllBytes($badIwad, [byte[]](73, 87, 65, 68, 0, 0, 0, 0, 12, 0, 0, 0))
foreach ($mode in @('Original', 'Flashlight', 'ClassicPBR', 'Enhanced')) {
    $planText = & powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File $play -Iwad $badIwad -Presentation $mode -PlanOnly
    if ($LASTEXITCODE -ne 0) { throw "Could not resolve $mode launcher command." }
    $plan = ($planText -join [Environment]::NewLine) | ConvertFrom-Json
    if ($plan.arguments[$plan.arguments.IndexOf('-iwad') + 1] -ne $badIwad -or
        $plan.arguments[$plan.arguments.IndexOf('+gl_shadow_puppets') + 1] -ne '0' -or
        $plan.arguments[$plan.arguments.IndexOf('+cl_capfps') + 1] -ne 'false') {
        throw "Invalid $mode input identity, initial shadow mode or interpolation setting."
    }
    if ($mode -eq 'Original' -and $plan.arguments -contains '-file') { throw 'Original mode must not load remaster add-ons.' }
}
$help = & $exe --help
if ($LASTEXITCODE -ne 0 -or ($help -join ' ') -notmatch '--material-profile' -or
    ($help -join ' ') -notmatch '--emissive-surfaces') { throw 'Frozen material CLI is incomplete.' }
& $exe --out (Join-Path $scratch 'flashlight')
if ($LASTEXITCODE -ne 0) { throw 'Frozen material tool did not build a flashlight.' }
$sourceFlash = Get-FileHash -LiteralPath (Join-Path $root 'Local-Flashlight.pk3')
$frozenFlash = Get-FileHash -LiteralPath (Join-Path $scratch 'flashlight/Local-Flashlight.pk3')
if ($sourceFlash.Hash -ne $frozenFlash.Hash) { throw 'Frozen flashlight differs from source generation.' }
& $exe --doom2 $badIwad --out (Join-Path $scratch 'rejected')
if ($LASTEXITCODE -eq 0 -or (Test-Path -LiteralPath (Join-Path $scratch 'rejected'))) {
    throw 'Unsupported material IWAD was accepted or left a partial output.'
}
# Tamper an otherwise verified source file, require rejection, then restore bytes.
$target = Join-Path $root 'SOURCE.txt'
$original = [IO.File]::ReadAllBytes($target)
try {
    [IO.File]::AppendAllText($target, 'tampered')
    $rejected = $false
    try { & $verify -Root $root -Quiet | Out-Null } catch { $rejected = $true }
    if (!$rejected) { throw 'Package verification accepted a modified payload.' }
} finally { [IO.File]::WriteAllBytes($target, $original) }
& $verify -Root $root -Quiet | Out-Null
Write-Host 'WINDOWS_EVALUATOR_PASS: native identities, manifest, WinForms controls, 4 launch modes, frozen generator, negative inputs.'
exit 0
) { throw "Extracted native identity failed: $binary" }
    }
} finally { $env:PATH = $originalPath }
$uiText = & powershell.exe -STA -NoLogo -NoProfile -ExecutionPolicy Bypass -File $play -UiProbe
if ($LASTEXITCODE -ne 0) { throw 'Native WinForms launcher construction failed.' }
$ui = ($uiText -join [Environment]::NewLine) | ConvertFrom-Json
if ($ui.shadows -ne 'Off' -or $ui.modes.Original.effects_enabled -or $ui.modes.Original.shadows_enabled -or
    !$ui.modes.Enhanced.effects_enabled -or !$ui.modes.Enhanced.shadows_enabled) {
    throw 'Launcher effect controls do not follow presentation mode.'
}
$scratch = Join-Path (Split-Path -Parent $root) 'delivery-checks'
New-Item -ItemType Directory -Path $scratch | Out-Null
$badIwad = Join-Path $scratch 'owner input with spaces.wad'
[IO.File]::WriteAllBytes($badIwad, [byte[]](73, 87, 65, 68, 0, 0, 0, 0, 12, 0, 0, 0))
foreach ($mode in @('Original', 'Flashlight', 'ClassicPBR', 'Enhanced')) {
    $planText = & powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File $play -Iwad $badIwad -Presentation $mode -PlanOnly
    if ($LASTEXITCODE -ne 0) { throw "Could not resolve $mode launcher command." }
    $plan = ($planText -join [Environment]::NewLine) | ConvertFrom-Json
    if ($plan.arguments[$plan.arguments.IndexOf('-iwad') + 1] -ne $badIwad -or
        $plan.arguments[$plan.arguments.IndexOf('+gl_shadow_puppets') + 1] -ne '0' -or
        $plan.arguments[$plan.arguments.IndexOf('+cl_capfps') + 1] -ne 'false') {
        throw "Invalid $mode input identity, initial shadow mode or interpolation setting."
    }
    if ($mode -eq 'Original' -and $plan.arguments -contains '-file') { throw 'Original mode must not load remaster add-ons.' }
}
$help = & $exe --help
if ($LASTEXITCODE -ne 0 -or ($help -join ' ') -notmatch '--material-profile' -or
    ($help -join ' ') -notmatch '--emissive-surfaces') { throw 'Frozen material CLI is incomplete.' }
& $exe --out (Join-Path $scratch 'flashlight')
if ($LASTEXITCODE -ne 0) { throw 'Frozen material tool did not build a flashlight.' }
$sourceFlash = Get-FileHash -LiteralPath (Join-Path $root 'Local-Flashlight.pk3')
$frozenFlash = Get-FileHash -LiteralPath (Join-Path $scratch 'flashlight/Local-Flashlight.pk3')
if ($sourceFlash.Hash -ne $frozenFlash.Hash) { throw 'Frozen flashlight differs from source generation.' }
& $exe --doom2 $badIwad --out (Join-Path $scratch 'rejected')
if ($LASTEXITCODE -eq 0 -or (Test-Path -LiteralPath (Join-Path $scratch 'rejected'))) {
    throw 'Unsupported material IWAD was accepted or left a partial output.'
}
# Tamper an otherwise verified source file, require rejection, then restore bytes.
$target = Join-Path $root 'SOURCE.txt'
$original = [IO.File]::ReadAllBytes($target)
try {
    [IO.File]::AppendAllText($target, 'tampered')
    $rejected = $false
    try { & $verify -Root $root -Quiet | Out-Null } catch { $rejected = $true }
    if (!$rejected) { throw 'Package verification accepted a modified payload.' }
} finally { [IO.File]::WriteAllBytes($target, $original) }
& $verify -Root $root -Quiet | Out-Null
Write-Host 'WINDOWS_EVALUATOR_PASS: native identities, manifest, WinForms controls, 4 launch modes, frozen generator, negative inputs.'
exit 0
