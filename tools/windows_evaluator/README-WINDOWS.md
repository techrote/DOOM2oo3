# Doom2OO3 portable Windows evaluator

Extract the entire archive into a writable folder, then double-click **RUN-WINDOWS.cmd**.
Choose your own IWAD, presentation, starting map and resolution, then Play. Python,
Visual Studio and administrator access are not needed. Do not run from inside a ZIP.
The native engine requires 64-bit Windows, an AVX2-capable CPU and a working Vulkan
driver. Texture filtering starts at the crisp nearest setting; later choices in
the ordinary video options are preserved.

## Presentation choices

| Choice | Appearance and content |
| --- | --- |
| Original | Original art and sector lighting, with the new effects disabled. Uses the Vulkan engine; this is not a vanilla DOS renderer. |
| Flashlight | Original assets plus the configurable flashlight. |
| ClassicPBR | The preserved original material interpretation, generated locally from your supported Doom II IWAD, plus the flashlight. |
| Enhanced | Source-derived world/sprite relief, material response, fixture lights and surface emission. Each effect remains adjustable. |

ClassicPBR and Enhanced accept the generator's supported original Doom II IWAD identity.
An unsupported or repacked IWAD is rejected without replacing files. Original and
Flashlight can still be used with engine-supported IWADs. Generation is local and
cached by the full verified input hash, source identity and profile. No game data,
generated original-game textures, telemetry or captures are uploaded by this package.

## Controls

| Key / menu | Action |
| --- | --- |
| L | Toggle the flashlight. |
| O / Options → Local Flashlight | Beam power, reach, horizontal/vertical spread, mounting position, aim and shadow mode. |
| J | Cycle flashlight shadow modes. |
| F1 / Options → PBR Material Editor | Pick a material and adjust its saved response, including self emission. |
| R / V / B in Enhanced | Compare world relief, sprite relief and fixture lighting independently. |
| Options → Emitter lighting | Adjust fixture intensity and ambient fill; optionally show the lighting comparison HUD. |
| F1 material menu / console gl_pbr_emission | Toggle PBR self emission without switching fixture lights or changing saved per-material values. |

The first launcher selection starts flashlight shadows **Off**. Depth and Stencil
remain selectable in the launcher and the flashlight options. Rendering is initially
capped at 144 FPS, with 35 Hz tic-rate capping disabled so interpolated motion is exercised.
The ordinary video options remain available.

Material packs do not replace source albedo, actor collision, AI, weapon damage,
map triggers or original map geometry. The fixture-light pack creates visual light
actors and uses map checksums to avoid applying a layout to a different map.

## Physical acceptance remains open

PR #215 failed on physical Windows hardware: a moving flashlight flashed/flickered/tore
and appeared to reorient. The historical software-Vulkan passes did not establish
moving-flashlight correctness. The cumulative candidate is **experimental / Draft / HOLD**.
No hosted test or this package grants physical-GPU acceptance.

For a short owner check, compare Off and Depth while walking, strafing, turning,
looking up/down and passing actors at close range. Use MAP01, MAP02 and MAP12; check
animated sprites, doors, switches and light behind architecture. Also switch modes,
resize, save/load and change maps. Record the GPU, driver, resolution, source commit
and chosen settings with any adverse result. Keep unsuccessful clips and logs.
Physical visual acceptance and matched hardware performance are separate decisions.

## Local files and integrity

The launcher verifies the packaged SHA-256 manifest before launching. Source commit
and tree are recorded in PACKAGE-SHA256.json, SOURCE.txt and build-version.txt.
WINDOWS-IMPORTS.json records normal and delay DLL imports for the engine, tool and
every native runtime DLL. Packaging rejects missing app-local dependencies without
using the build worker's PATH or the material generator's private DLL directory.
The engine is configured with the static MSVC runtime; the generated import audit
checks the actual linked binaries. A working Windows Vulkan driver is still required.
Generated materials, isolated settings and saves are under user/ inside the extracted
folder. Each presentation has its own settings and save directory. Existing data is
never deleted to repair a failed generation. Keep the whole folder when moving it.

The original generator source remains editable under source/doom2_showcase/.
The standalone tool and its Python/dependency licenses are under tools/material-generator/.
Complete engine source is available at the exact GitHub commit in SOURCE.txt, with
the GPL and retained third-party notices.

To launch without the chooser from PowerShell:

    .\Play-Windows.ps1 -Iwad C:\Games\doom2.wad -Presentation Enhanced -Map MAP12 -Width 1920 -Height 1080 -Shadows Depth -NoPrompt

Use -NoWorldRelief, -NoSpriteRelief, -NoEmitters or -NoEmission for initial independent
comparisons. -VerifyOnly checks the package without running the game. -PlanOnly emits
the resolved command and source/input identities without generating assets or launching.
