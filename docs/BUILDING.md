# Build and run Doom2OO3

This cumulative tree retains the PR #195 Vulkan crash, synchronization, resource-lifetime, PBR and performance fixes, and adds the opt-in Renaissance material and flashlight work. The original presentation remains selectable. The inherited historical qualification programme is outside the active development scope.

## Windows 11 (primary)
Requires Visual Studio 2022 with Desktop development with C++, x64 compiler and Windows SDK, CMake 3.24+, and Git. Use Developer PowerShell from the repository root:

```powershell
cmake -S . -B build/windows -G "Visual Studio 17 2022" -A x64 -DPK3_QUIET_ZIPDIR=ON
cmake --build build/windows --config RelWithDebInfo --parallel 4
& .\build\windows\RelWithDebInfo\vkdoom.exe --version
& .\build\windows\RelWithDebInfo\vkdoom.exe -iwad "C:\doom2.wad"
```

Build output includes `vkdoom.exe`, `vktool.exe`, PK3 resources, DLLs and runtime assets. The `vkdoom` name, version stamp and `ShadeDoomVK` identity are deliberately retained. Run with Vulkan enabled and a real GPU for the owner's visual assessment. Do not mistake a successful compile or software renderer smoke for visual acceptance.

## Original material and flashlight add-ons
`tools/doom2_showcase/` creates local opt-in Doom II/DBP50 normal/metallic/roughness/AO packs, flashlight and optional gallery. The original material profile retains the frozen original interpretation. It never replaces original source albedo or sprite pixels and does not redistribute proprietary WADs.

```powershell
py -m pip install numpy "Pillow>=10.1"
py tools/doom2_showcase/build.py --doom2 "C:\doom2.wad" --out ".\build\addons"
.\tools\doom2_showcase\launch.ps1 -Game DoomII -Exe ".\build\windows\RelWithDebInfo\vkdoom.exe" -Doom2 "C:\doom2.wad" -Packages ".\build\addons"
```

`--dbp50 "C:\path\to\DBP50.wad"` and `--gallery` are optional. Generate into a **new** output folder. The generator checks known WAD identities; use supported originals or explicitly extend input support instead of bypassing validation. With no `--doom2`, the builder can create the standalone flashlight using only Python's standard library.

For the enhanced material profile, add `--material-profile renaissance --relief --sprite-relief --emitter-lighting --emissive-surfaces`. These controls generate source-derived auxiliary maps and map-matched light definitions. Relief, fixture lighting, PBR self emission, and flashlight shadows remain separately adjustable in game.

## Portable Windows evaluation

The Windows workflow creates a source-bound ZIP with the native engine, a standalone material generator, dependency notices and `RUN-WINDOWS.cmd`. Extract the entire ZIP into a writable directory and supply your own IWAD. The evaluator needs no Python installation or build tools. See [the evaluator guide](../tools/windows_evaluator/README-WINDOWS.md) for presentation choices, independent controls, local saves and manifest verification.

Packaging checks the actual x64 executable identities and native DLL import closure, extracts the ZIP into a path containing spaces, and exercises its launcher and bundled generator with a restricted executable search path. The mission branch also compares full original and enhanced material payloads against the source generator. Retained failure archives are explicitly unqualified; a successful package test still leaves physical GPU visual acceptance pending.

## Linux (secondary)
Requires a C++17 compiler, CMake 3.24+, Git, Python 3 and normal SDL2/GTK/webp/VPX development dependencies:

```bash
sudo apt-get install build-essential git python3 libsdl2-dev libvpx-dev libgtk-3-dev libwebp-dev
python3 tools/fetch_build_deps.py --platform linux --output build/deps
cmake -S . -B build/linux -DCMAKE_BUILD_TYPE=RelWithDebInfo -DCMAKE_PREFIX_PATH="$PWD/build/deps/zmusic" -DPK3_QUIET_ZIPDIR=ON
cmake --build build/linux --parallel 4
LD_LIBRARY_PATH="$PWD/build/deps/zmusic/lib" ./build/linux/vkdoom -iwad /path/to/doom2.wad
```

Build system dependencies under `tools/lemon`, `tools/re2c`, `tools/zipdir` and `tools/updaterevision` are retained exactly from PR #195.

## Checks
A focused Windows Actions build compiles the engine and creates the portable evaluator described above. For graphical changes add relevant *short* negative tests (stale descriptors, invalid resource reuse, portal leakage, broken render fallback) and provide a runnable Windows result. Keep checks connected to the changed code and preserve their adverse results.

The Linux Vulkan workflow builds one runtime and runs two independent Freedoom map smokes on standard `ubuntu-24.04` runners. Each worker verifies the runtime archive and source SHA before launching native Vulkan through Mesa llvmpipe. The smoke checks rendered geometry, a nonblank screenshot and clean completion, retaining the log and image for each map.

The mission branch additionally retains bounded original-map stills and motion, matched CPU RenderView and completed-view wall intervals, focused material/flashlight checks, one explicit Khronos validation capture, and ordinary save/load/map lifecycle observations. CPU Vulkan timings are labelled with their actual scope; they are not hardware GPU timings or owner acceptance. The historical crash replay identifies its older executable separately from the current diagnostic harness.

The Git history includes the old ShadeDoomVK investigation, but it is deliberately outside this project's active planning scope.
