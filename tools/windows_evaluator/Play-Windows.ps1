param(
    [string]$Iwad,
    [ValidateSet('Original', 'Flashlight', 'ClassicPBR', 'Enhanced')]
    [string]$Presentation = 'Enhanced',
    [ValidatePattern('^[A-Za-z][A-Za-z0-9_]{0,7}$')]
    [string]$Map = 'MAP01',
    [ValidateRange(640, 7680)] [int]$Width = 1280,
    [ValidateRange(480, 4320)] [int]$Height = 720,
    [ValidateSet('Off', 'Stencil', 'Depth')] [string]$Shadows = 'Off',
    [switch]$NoWorldRelief, [switch]$NoSpriteRelief,
    [switch]$NoEmitters, [switch]$NoEmission,
    [switch]$NoPrompt, [switch]$PlanOnly, [switch]$VerifyOnly, [switch]$Wait,
    [Parameter(DontShow)] [switch]$UiProbe,
    [Parameter(DontShow)] [string]$UiProbeImage
)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
$root = $PSScriptRoot
$manifest = & (Join-Path $root 'Verify-Package.ps1') -Root $root -Quiet
if ($VerifyOnly) {
    Write-Output "Package verified: $($manifest.source.commit)"
    exit 0
}

function Show-Launcher {
    param([switch]$Probe, [string]$ProbeImage)
    Add-Type -AssemblyName System.Windows.Forms
    Add-Type -AssemblyName System.Drawing
    [Windows.Forms.Application]::EnableVisualStyles()
    $form = New-Object Windows.Forms.Form
    $form.Text = 'Doom2OO3 - Windows evaluator'
    $form.ClientSize = New-Object Drawing.Size(620, 426)
    $form.StartPosition = 'CenterScreen'
    $form.FormBorderStyle = 'FixedDialog'
    $form.MaximizeBox = $false
    function Add-Label([string]$Text, [int]$Y) {
        $label = New-Object Windows.Forms.Label
        $label.Text = $Text
        $label.Location = New-Object Drawing.Point(18, $Y)
        $label.Size = New-Object Drawing.Size(584, 24)
        $form.Controls.Add($label)
    }
    Add-Label 'Select your own IWAD. No game data is included or uploaded.' 16
    $path = New-Object Windows.Forms.TextBox
    $path.Location = New-Object Drawing.Point(18, 44)
    $path.Size = New-Object Drawing.Size(494, 26)
    $path.Text = $Iwad
    $form.Controls.Add($path)
    $browse = New-Object Windows.Forms.Button
    $browse.Text = 'Browse...'
    $browse.Location = New-Object Drawing.Point(522, 42)
    $browse.Size = New-Object Drawing.Size(80, 28)
    $browse.Add_Click({
        $dialog = New-Object Windows.Forms.OpenFileDialog
        $dialog.Filter = 'Doom IWAD (*.wad)|*.wad|All files (*.*)|*.*'
        $dialog.Title = 'Choose your local Doom IWAD'
        if ($dialog.ShowDialog() -eq [Windows.Forms.DialogResult]::OK) { $path.Text = $dialog.FileName }
        $dialog.Dispose()
    })
    $form.Controls.Add($browse)
    Add-Label 'Presentation / starting map / window size' 88
    $mode = New-Object Windows.Forms.ComboBox
    $mode.Location = New-Object Drawing.Point(18, 114)
    $mode.Size = New-Object Drawing.Size(286, 28)
    $mode.DropDownStyle = 'DropDownList'
    $mode.Items.AddRange(@('Original', 'Flashlight', 'ClassicPBR', 'Enhanced'))
    $mode.SelectedItem = $Presentation
    $form.Controls.Add($mode)
    $mapBox = New-Object Windows.Forms.ComboBox
    $mapBox.Location = New-Object Drawing.Point(318, 114)
    $mapBox.Size = New-Object Drawing.Size(94, 28)
    $mapBox.Items.AddRange([object[]](1..32 | ForEach-Object { 'MAP{0:00}' -f $_ }))
    $mapBox.Text = $Map
    $form.Controls.Add($mapBox)
    $resolution = New-Object Windows.Forms.ComboBox
    $resolution.Location = New-Object Drawing.Point(426, 114)
    $resolution.Size = New-Object Drawing.Size(176, 28)
    $resolution.DropDownStyle = 'DropDownList'
    $resolution.Items.AddRange(@("$Width x $Height", '1280 x 720', '1600 x 900', '1920 x 1080'))
    $resolution.SelectedIndex = 0
    $form.Controls.Add($resolution)
    Add-Label 'Enhanced effects (also adjustable while playing)' 158
    $boxes = @()
    $labels = @('World relief', 'Sprite relief', 'Fixture lights', 'Surface emission')
    $values = @(!$NoWorldRelief, !$NoSpriteRelief, !$NoEmitters, !$NoEmission)
    for ($index = 0; $index -lt 4; ++$index) {
        $box = New-Object Windows.Forms.CheckBox
        $box.Text = $labels[$index]
        $box.Location = New-Object Drawing.Point((18 + ($index % 2) * 290), (188 + [int][Math]::Floor($index / 2) * 30))
        $box.Size = New-Object Drawing.Size(280, 26)
        $box.Checked = $values[$index]
        $form.Controls.Add($box)
        $boxes += $box
    }
    Add-Label 'Flashlight shadows: hardware motion acceptance is still pending.' 260
    $shadowMode = New-Object Windows.Forms.ComboBox
    $shadowMode.Location = New-Object Drawing.Point(18, 288)
    $shadowMode.Size = New-Object Drawing.Size(180, 28)
    $shadowMode.DropDownStyle = 'DropDownList'
    $shadowMode.Items.AddRange(@('Off', 'Stencil', 'Depth'))
    $shadowMode.SelectedItem = $Shadows
    $form.Controls.Add($shadowMode)
    Add-Label 'L: flashlight   O: flashlight options   F1: materials   R / V / B: compare' 336
    $play = New-Object Windows.Forms.Button
    $play.Text = 'Play'
    $play.Location = New-Object Drawing.Point(422, 376)
    $play.Size = New-Object Drawing.Size(84, 32)
    $play.Add_Click({
        if (-not (Test-Path -LiteralPath $path.Text -PathType Leaf)) {
            [Windows.Forms.MessageBox]::Show('Choose an existing local IWAD.', 'Doom2OO3') | Out-Null
        } elseif ($mapBox.Text -notmatch '^[A-Za-z][A-Za-z0-9_]{0,7}$') {
            [Windows.Forms.MessageBox]::Show('Enter a map name such as MAP01 or E1M1.', 'Doom2OO3') | Out-Null
        } else { $form.DialogResult = [Windows.Forms.DialogResult]::OK; $form.Close() }
    })
    $form.Controls.Add($play)
    $cancel = New-Object Windows.Forms.Button
    $cancel.Text = 'Cancel'
    $cancel.DialogResult = [Windows.Forms.DialogResult]::Cancel
    $cancel.Location = New-Object Drawing.Point(518, 376)
    $cancel.Size = New-Object Drawing.Size(84, 32)
    $form.Controls.Add($cancel)
    $form.AcceptButton = $play
    $form.CancelButton = $cancel
    $mode.Add_SelectedIndexChanged({
        foreach ($box in $boxes) { $box.Enabled = $mode.SelectedItem -eq 'Enhanced' }
        $shadowMode.Enabled = $mode.SelectedItem -ne 'Original'
    })
    foreach ($box in $boxes) { $box.Enabled = $mode.SelectedItem -eq 'Enhanced' }
    $shadowMode.Enabled = $mode.SelectedItem -ne 'Original'
    if ($Probe) {
        $form.CreateControl()
        $modes = @{}
        foreach ($item in @('Original', 'Flashlight', 'ClassicPBR', 'Enhanced')) {
            $mode.SelectedItem = $item
            $modes[$item] = @{ effects_enabled = $boxes[0].Enabled; shadows_enabled = $shadowMode.Enabled }
        }
        $summary = @{ controls = $form.Controls.Count; modes = $modes; shadows = [string]$shadowMode.SelectedItem }
        if ($ProbeImage) {
            $mode.SelectedItem = $Presentation
            $form.Show()
            $form.Refresh()
            [Windows.Forms.Application]::DoEvents()
            $bitmap = $null
            try {
                foreach ($control in $form.Controls) {
                    if (!$form.ClientRectangle.Contains($control.Bounds)) {
                        throw "Launcher control is outside the client area: $($control.Text)"
                    }
                }
                $bitmap = New-Object Drawing.Bitmap($form.Width, $form.Height)
                $form.DrawToBitmap($bitmap, (New-Object Drawing.Rectangle(0, 0, $form.Width, $form.Height)))
                $bitmap.Save($ProbeImage, [Drawing.Imaging.ImageFormat]::Png)
                $summary.image = @{
                    file = [IO.Path]::GetFileName($ProbeImage)
                    sha256 = (Get-FileHash -LiteralPath $ProbeImage -Algorithm SHA256).Hash.ToLowerInvariant()
                    width = $bitmap.Width; height = $bitmap.Height
                    presentation = [string]$mode.SelectedItem
                    source_commit = $manifest.source.commit
                    scope = 'Actual extracted WinForms controls rendered by Windows; no game or physical GPU capture.'
                }
            } finally {
                if ($null -ne $bitmap) { $bitmap.Dispose() }
                $form.Close()
            }
        }
        $form.Dispose()
        return $summary
    }
    $result = $null
    if ($form.ShowDialog() -eq [Windows.Forms.DialogResult]::OK) {
        $size = ([string]$resolution.SelectedItem) -split ' x '
        $result = @{
            Iwad = $path.Text; Presentation = [string]$mode.SelectedItem; Map = $mapBox.Text
            Width = [int]$size[0]; Height = [int]$size[1]; Shadows = [string]$shadowMode.SelectedItem
            NoWorldRelief = !$boxes[0].Checked; NoSpriteRelief = !$boxes[1].Checked
            NoEmitters = !$boxes[2].Checked; NoEmission = !$boxes[3].Checked
        }
    }
    $form.Dispose()
    return $result
}

if ($UiProbe) { Show-Launcher -Probe -ProbeImage $UiProbeImage | ConvertTo-Json -Depth 5; exit 0 }
if (!$NoPrompt -and !$PlanOnly) {
    $selection = Show-Launcher
    if ($null -eq $selection) { exit 0 }
    foreach ($name in $selection.Keys) { Set-Variable -Name $name -Value $selection[$name] }
}
if (!$Iwad -or !(Test-Path -LiteralPath $Iwad -PathType Leaf)) { throw 'Supply an existing local IWAD with -Iwad.' }
$iwadPath = (Get-Item -LiteralPath $Iwad).FullName
$stream = [IO.File]::OpenRead($iwadPath)
try {
    $header = New-Object byte[] 12
    if ($stream.Read($header, 0, 12) -ne 12 -or [Text.Encoding]::ASCII.GetString($header, 0, 4) -ne 'IWAD') {
        throw 'Select a game IWAD, not a mod PWAD or a ZIP file.'
    }
} finally { $stream.Dispose() }
$iwadHash = (Get-FileHash -LiteralPath $iwadPath -Algorithm SHA256).Hash.ToLowerInvariant()
$userRoot = Join-Path $root 'user'
$profileRoot = Join-Path $userRoot ($iwadHash.Substring(0, 16) + '/' + $Presentation)
$config = Join-Path $profileRoot 'settings.ini'
$saves = Join-Path $profileRoot 'saves'
$engine = Join-Path $root 'runtime/vkdoom.exe'
$addons = @()
$enhanced = $Presentation -eq 'Enhanced'
if ($Presentation -ne 'Original') { $addons += Join-Path $root 'Local-Flashlight.pk3' }

if ($Presentation -in @('ClassicPBR', 'Enhanced')) {
    $materialProfile = if ($enhanced) { 'renaissance' } else { 'original' }
    $cache = Join-Path $userRoot ('materials/' + $iwadHash.Substring(0, 16) + '/' +
        $manifest.source.commit.Substring(0, 12) + '/' + $materialProfile)
    $receipt = Join-Path $cache 'evaluator-materials.json'
    $required = @('DoomII-NormalPBR.pk3', 'DoomII-SpritePBR.pk3')
    if ($enhanced) { $required += 'DoomII-Emitter-Lighting.pk3' }
    if (!$PlanOnly) {
        if (!(Test-Path -LiteralPath $cache)) {
            $generator = Join-Path $root 'tools/material-generator/Build-Materials.exe'
            $generatorArgs = @('--doom2', $iwadPath, '--out', $cache, '--material-profile', $materialProfile)
            if ($enhanced) { $generatorArgs += @('--relief', '--sprite-relief', '--emitter-lighting', '--emissive-surfaces') }
            Write-Host 'Generating materials locally from your IWAD. This is needed once per source/profile.'
            & $generator @generatorArgs
            if ($LASTEXITCODE -ne 0) { throw 'Material generation failed. Original and Flashlight modes remain available.' }
            $hashes = [ordered]@{}
            foreach ($name in $required) {
                $hashes[$name] = (Get-FileHash -LiteralPath (Join-Path $cache $name) -Algorithm SHA256).Hash.ToLowerInvariant()
            }
            @{ source = $manifest.source.commit; iwad_sha256 = $iwadHash; profile = $materialProfile; files = $hashes } |
                ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $receipt -Encoding UTF8
        }
        if (!(Test-Path -LiteralPath $receipt -PathType Leaf)) {
            throw "Material cache is incomplete: $cache. Move that directory aside and try again; it has been preserved."
        }
        $built = Get-Content -LiteralPath $receipt -Raw | ConvertFrom-Json
        if ($built.source -ne $manifest.source.commit -or $built.iwad_sha256 -ne $iwadHash -or $built.profile -ne $materialProfile) {
            throw 'Material cache source/input/profile does not match this launch.'
        }
        foreach ($name in $required) {
            if ($null -eq $built.files.PSObject.Properties[$name] -or
                (Get-FileHash -LiteralPath (Join-Path $cache $name) -Algorithm SHA256).Hash.ToLowerInvariant() -ne $built.files.$name) {
                throw "Generated material cache changed: $name"
            }
        }
    }
    foreach ($name in $required) { $addons += Join-Path $cache $name }
}

if (!$PlanOnly) {
    New-Item -ItemType Directory -Force -Path $saves | Out-Null
    if (!(Test-Path -LiteralPath $config)) {
        @('[GlobalSettings]', 'vk_rayquery=false', 'gl_levelmesh=false', 'gl_shadow_puppets=0', 'gl_texture_filter=0') |
            Set-Content -LiteralPath $config -Encoding ascii
    }
}
$argv = @('-iwad', $iwadPath, '-noautoload', '-noautoexec', '-config', $config, '-savedir', $saves,
          '-window', '-width', [string]$Width, '-height', [string]$Height)
if ($Presentation -eq 'Original' -or $Presentation -eq 'Flashlight') { $argv += '-noextras' }
if ($addons.Count -gt 0) { $argv += @('-file') + $addons }
$shadowIndex = if ($Presentation -eq 'Original') { 0 } else { @('Off', 'Stencil', 'Depth').IndexOf($Shadows) }
$argv += @('+vid_rendermode', '4', '+vk_rayquery', 'false', '+gl_levelmesh', 'false',
    '+gl_ubershaders', 'false', '+gl_light_shadows', '0', '+gl_shadow_puppets', [string]$shadowIndex,
    '+gl_world_relief', ([string]($enhanced -and !$NoWorldRelief)).ToLowerInvariant(),
    '+gl_sprite_lighting_relief', ([string]($enhanced -and !$NoSpriteRelief)).ToLowerInvariant(),
    '+gl_emitter_lighting', ([string]($enhanced -and !$NoEmitters)).ToLowerInvariant(),
    '+gl_pbr_emission', ([string]($Presentation -ne 'Original' -and (!$enhanced -or !$NoEmission))).ToLowerInvariant(),
    '+cl_capfps', 'false', '+vid_maxfps', '144', '+map', $Map)
if ($Presentation -eq 'Original') {
    $argv += @('+gl_lights', 'false', '+gl_light_sprites', 'false', '+gl_light_particles', 'false',
               '+gl_lightprobe', 'false', '+gl_customshader', 'false', '+gl_ssao', '0', '+gl_bloom', 'false')
} else {
    $argv += @('+gl_lights', 'true', '+gl_light_sprites', 'true', '+gl_light_particles', 'true',
               '+gl_viewmodel_lighting', '2', '+gl_spritelight', '2', '+gl_customshader', 'true',
               '+bind', 'L', 'netevent SDVKFlashlightToggle', '+bind', 'O', 'openmenu SDVKFlashlightOptions',
               '+bind', 'J', 'shadow_puppets_cycle', '+bind', 'F1', 'openmenu PBRMaterialMenu')
}
if ($enhanced) {
    $argv += @('+bind', 'R', 'toggle gl_world_relief', '+bind', 'V', 'toggle gl_sprite_lighting_relief',
               '+bind', 'B', 'toggle gl_emitter_lighting')
}
$plan = [ordered]@{
    source_commit = $manifest.source.commit; source_tree = $manifest.source.tree
    iwad_sha256 = $iwadHash; presentation = $Presentation; map = $Map
    executable = $engine; arguments = $argv; physical_gpu_acceptance = 'PENDING'
}
if ($PlanOnly) { $plan | ConvertTo-Json -Depth 5; exit 0 }
$plan | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath (Join-Path $profileRoot 'last-launch.json') -Encoding UTF8
function Quote-Argument([string]$Text) {
    if ($Text.Contains('"')) { throw 'A command argument contains an invalid double quote.' }
    return '"' + [regex]::Replace($Text, '(\\+)$', '$1$1') + '"'
}
$arguments = ($argv | ForEach-Object { Quote-Argument $_ }) -join ' '
$process = Start-Process -FilePath $engine -WorkingDirectory (Split-Path -Parent $engine) -ArgumentList $arguments -PassThru
Write-Host "Started Doom2OO3 ($Presentation). L: flashlight; O: settings; F1: materials."
if ($Wait) { $process.WaitForExit(); exit $process.ExitCode }
