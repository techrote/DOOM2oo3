# Doom2OO3

A **playable** Vulkan Doom II remaster built around the original crisp textures, sprites, maps and gameplay. The visual target is an imagined 2003 remaster: source-derived material relief, local fixture lighting, a configurable flashlight and light-relative actor silhouettes.

## Renaissance 003

The cumulative implementation is under review in [draft PR #216](https://github.com/techrote/DOOM2oo3/pull/216). It combines the accepted renderer foundation with the owner's material and shadow source work, then adds continuous steep-pitch flashlight orientation, bounded optional off-screen casters, preserved original material profiles, reviewed source emission and a portable Windows evaluator.

The owner's failed physical Windows flashlight playtest in [PR #215](https://github.com/techrote/DOOM2oo3/pull/215) remains unresolved by physical evidence. The [physical-GPU stop](docs/physical-gpu-stop.json) stays in force. Hosted software-Vulkan captures and package checks do not establish physical flashlight correction or owner acceptance. The evaluator initially selects flashlight shadows **Off** and applies the launcher's chosen mode. The standalone add-on's new default leaves earlier saved preferences intact.

The draft PR links source-bound original-map stills, native motion sequences, focused flashlight/material results, matched CPU-work measurements and Windows package receipts as they become available. Every attempt retains its failures. Fixed-rate motion previews are not display-FPS measurements, and software-Vulkan CPU timings are not hardware-GPU timings.

## Portable Windows evaluator

Use the qualified, source-identified Windows ZIP and checksum linked from PR #216. Extract the entire archive and run **RUN-WINDOWS.cmd**. Choose your own supported Doom II WAD, select a presentation, and press Play. The package includes the engine, its required files and a standalone material builder; Python and a development environment are not needed on the evaluator's machine. Material packs are generated locally from the selected original WAD.

| Presentation | What it loads |
| --- | --- |
| Original | Original art and sector lighting, with bundled visual extras disabled |
| Flashlight | Original presentation plus the configurable flashlight |
| Classic PBR | The preserved original procedural material profile and flashlight |
| Enhanced | Renaissance materials, structural relief, reviewed emissive surfaces, authored fixture lights and flashlight |

Press **L** to toggle the flashlight, **O** for its settings and **J** to cycle Off, Stencil and Depth shadows. Off-screen caster continuity is a separate opt-in control. The **PBR materials** menu edits the aimed wall, flat or sprite; changes remain previews until saved. Material interpretation, room lighting, surface self-emission and shadow mode have separate controls. See the [Windows evaluator guide](tools/windows_evaluator/README-WINDOWS.md) for controls, local files and package verification.

The renderer retains the source diffuse image and sprite alpha. Generated normal, roughness, metallic, occlusion, height and emission channels describe how light interacts with that art. They do not replace the visible artwork or change collision, actor animation, damage or map semantics. See [material controls and preservation](docs/MATERIAL-RENAISSANCE-003.md) and [flashlight stability notes](docs/FLASHLIGHT_STABILITY.md) for implementation details and the limits of the recorded evidence.

## Native comparisons from Renaissance 003

These are actual native captures of the original maps from source `1dd5a78`, using software Vulkan at 640×480. Each image labels its actual presentation. This original-map run completed all still checks and eight 96-frame sequences, with no recorded player/monster differences across 616 shared game tics. Its separate focused job retained an ambient-comparison failure; no physical acceptance is implied.

### Underhalls (MAP02)

![Original and enhanced Underhalls, with original monitor art and actors](https://raw.githubusercontent.com/techrote/DOOM2oo3/evidence/dynamic-lighting-003/1dd5a78ac36a80b8203076237834939786061c96/run-48207540802-attempt-1/stills/underhalls-comparison.png)

### Entryway corridor (MAP01)

![Original and enhanced Entryway corridor, with source-derived panel relief and fixture emission](https://raw.githubusercontent.com/techrote/DOOM2oo3/evidence/dynamic-lighting-003/1dd5a78ac36a80b8203076237834939786061c96/run-48207540802-attempt-1/stills/corridor-comparison.png)

### The Factory (MAP12)

![Original and enhanced Factory architecture with preserved original sky](https://raw.githubusercontent.com/techrote/DOOM2oo3/evidence/dynamic-lighting-003/1dd5a78ac36a80b8203076237834939786061c96/run-48207540802-attempt-1/stills/factory-comparison.png)

The darker Factory view is retained. The subsequent matched ambient study compares 0.35, 0.50 and 0.65 while retaining the same sky and source artwork; appearance choices are documented with their native evidence in [material notes](docs/MATERIAL-RENAISSANCE-003.md).

- [Complete stills, separate native motion sequences and both timing scopes](https://github.com/techrote/DOOM2oo3/tree/evidence/dynamic-lighting-003/1dd5a78ac36a80b8203076237834939786061c96/run-48207540802-attempt-1).
- [Original/Enhanced gameplay previews paired at identical game tics](https://github.com/techrote/DOOM2oo3/tree/affc21f1ab970c517807cb929cec3b16d7482fa5). These earlier 08d previews contain 138 matched native frame pairs at a declared 10 FPS preview rate and preserve their parent capture's sky-oracle FAIL.
- [Actual native lava/fire animation preview and provenance](https://github.com/techrote/DOOM2oo3/tree/372eb8d0d62a99872ccc31a6dbb6f86baad154a7). A synthetic room exercises the original animated source assets; the fixed preview rate is not performance.
- [Actual extracted Windows chooser and qualification receipts](https://github.com/techrote/DOOM2oo3/tree/evidence/dynamic-lighting-003-diagnostics/1dd5a78ac36a80b8203076237834939786061c96/run-48210413237-attempt-1).

## Retained donor comparisons

Earlier captures from [fork #6](https://github.com/techronomicon-labs/Doom2OO3/pull/6) and [fork #7](https://github.com/techronomicon-labs/Doom2OO3/pull/7) remain separately labelled donor evidence: [Entryway](docs/screenshots/doom2-entryway-enhanced.png), [fixture-lit corridor](docs/screenshots/doom2-corridor-emitter-lighting.png), and [Factory depth shadows](docs/screenshots/doom2-factory-depth-shadows.png). They predate the cumulative candidate and do not qualify it.

**Exact foundation:** [ShadeDoomVK PR #195 merged commit](https://github.com/techrote/ShadeDoomVK/commit/2cc70f33295881f73c7460364c6fa8e4e546efb3). Production engine/shaders, renderer crash/correctness/performance fixes, bundled assets and the #190 material/flashlight generator are preserved from that commit. The later legacy issue programme and its multi-hour verification infrastructure are intentionally *not* part of this checkout. The Git history remains available for targeted recovery.

That foundation does not establish that dynamic actor shadows were finished in #195. The engine executable is still named `vkdoom`, and internal `ShadeDoomVK` build-identity strings are retained for compatibility.

## Windows build

Open **Visual Studio 2022 Developer PowerShell** (Desktop development with C++, x64 Windows SDK) in the repository root:

```powershell
cmake -S . -B build/windows -G "Visual Studio 17 2022" -A x64 -DPK3_QUIET_ZIPDIR=ON
cmake --build build/windows --config RelWithDebInfo --parallel 4
& .\build\windows\RelWithDebInfo\vkdoom.exe --version
```

Play with your own Doom II WAD:

```powershell
& .\build\windows\RelWithDebInfo\vkdoom.exe -iwad "C:\doom2.wad"
```

## Original procedural PBR and flashlight (#190)

Generate opt-in local materials from **your own** Doom II WAD (Python 3.11+, NumPy and Pillow):

```powershell
py -m pip install numpy pillow
py tools/doom2_showcase/build.py --doom2 "C:\doom2.wad" --out ".\build\addons"
.\tools\doom2_showcase\launch.ps1 -Game DoomII -Exe ".\build\windows\RelWithDebInfo\vkdoom.exe" -Doom2 "C:\doom2.wad" -Packages ".\build\addons"
```

Add `--dbp50 "C:\path\to\DBP50.wad"` and `--gallery` if desired; build into a fresh `--out` directory each time. The input-hash checks deliberately reject unsupported/repacked WADs; do not fabricate compatible hashes. No copyrighted game WADs or generated WAD-derived assets are distributed here.

Press **L** for the flashlight and **O** for its options in the supported add-on configuration. See [building notes](docs/BUILDING.md) for dependencies and Linux compilation.

## What is preserved / what is gone

- **Preserved:** PR #195 renderer safety/correctness fixes, original game resource packages, GPL/third-party licensing, and the original procedural material profile and gallery. The current renderer adds the cumulative visual implementation described above.
- **Removed from the working tree:** historical PF/SDVK programme documents, RAG/ledger and issue graph, multi-hour renderer-oracle/physical-forensic harnesses, obsolete checkers, and legacy CI.
- **Current qualification:** native Windows compilation and portable-package checks; source-bound software-Vulkan scenes, original-map input replays, source-material equivalence and bounded Vulkan validation. Real graphical quality and physical flashlight correction still require owner evaluation.

## Implementation priority

Ship visible results first, with correctness safeguards. Actor shadows must affect the *right light* on real scene receivers; an easy floor-darkening decal is not an acceptable replacement. Follow [AGENTS.md](AGENTS.md) rather than any old ShadeDoomVK planning document found in Git history.

Licensed under GPL-3.0 with retained upstream and third-party notices. See `LICENSE` and `docs/licenses/`.
