param(
    [string]$Root = $PSScriptRoot,
    [switch]$Quiet
)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
$packageRoot = [IO.Path]::GetFullPath($Root).TrimEnd('\', '/')
$manifestPath = Join-Path $packageRoot 'PACKAGE-SHA256.json'
$manifest = Get-Content -LiteralPath $manifestPath -Raw | ConvertFrom-Json
if ($manifest.format -ne 1 -or $manifest.architecture -ne 'x86_64' -or
    $manifest.source.commit -notmatch '^[0-9a-f]{40}$' -or $manifest.source.tree -notmatch '^[0-9a-f]{40}$') {
    throw 'Unsupported or invalid evaluator manifest.'
}
if ($manifest.game_iwad_included -ne $false -or $manifest.physical_gpu_acceptance -ne 'PENDING') {
    throw 'Evaluator acceptance or game-content contract is invalid.'
}
$prefix = $packageRoot + [IO.Path]::DirectorySeparatorChar
$count = 0
foreach ($entry in $manifest.files.PSObject.Properties) {
    if ([IO.Path]::IsPathRooted($entry.Name) -or $entry.Name -match '(^|[/\\])\.\.([/\\]|$)' -or
        $entry.Name -match ':' -or $entry.Value -notmatch '^[0-9a-f]{64}$') {
        throw "Invalid manifest entry: $($entry.Name)"
    }
    $path = [IO.Path]::GetFullPath((Join-Path $packageRoot $entry.Name))
    if (-not $path.StartsWith($prefix, [StringComparison]::OrdinalIgnoreCase) -or
        -not (Test-Path -LiteralPath $path -PathType Leaf)) {
        throw "Missing or invalid evaluator file: $($entry.Name)"
    }
    if ((Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash.ToLowerInvariant() -ne $entry.Value) {
        throw "Evaluator file changed or download was damaged: $($entry.Name)"
    }
    ++$count
}
foreach ($required in @('runtime/vkdoom.exe', 'runtime/vktool.exe', 'runtime/game_support.pk3',
                        'Local-Flashlight.pk3', 'tools/material-generator/Build-Materials.exe', 'Play-Windows.ps1', 'WINDOWS-IMPORTS.json')) {
    if ($null -eq $manifest.files.PSObject.Properties[$required]) { throw "Required file is not listed: $required" }
}
$imports = Get-Content -LiteralPath (Join-Path $packageRoot 'WINDOWS-IMPORTS.json') -Raw | ConvertFrom-Json
if ($imports.status -ne 'PASS' -or $imports.source.commit -ne $manifest.source.commit -or
    $imports.host_PATH_used -ne $false -or $imports.generator_internal_used -ne $false) {
    throw 'Native dependency audit is missing or does not match the package source.'
}
if (-not $Quiet) { Write-Host "Verified $count files from source $($manifest.source.commit). Physical GPU acceptance: pending." }
return $manifest
