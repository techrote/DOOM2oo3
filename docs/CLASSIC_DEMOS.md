# Classic Doom demo input

Doom2OO3 can replay the recorded inputs from a vanilla Doom v1.9 demo with the dedicated `-playclassicinput` option. It does not convert the file to the native Doom2OO3 demo format. Native `-playdemo` still expects an IFF `FORM ZDEM` file; wrapping classic tic bytes in that container is not valid because the two formats encode commands differently.

## Playback

For the supplied Doom II MAP01 demo:

```powershell
& .\build\windows\RelWithDebInfo\vkdoom.exe `
  -iwad ".\assets\wads\doom2.wad" `
  -playclassicinput ".\captures\merged-master-visual-comparison\DoomII\MAP01\00-pilot\runs\dsda-map01-uvmax-source\lv01m035.lmp"
```

Load the same IWAD and any map PWAD used by the recording. Doom2OO3 checks that the header-selected map exists before starting. The file is read as input and is never rewritten. The in-game console equivalent is `playclassicinput path/to/demo.lmp`.

## Supported input

- Doom-family, single-player demos with the 13-byte Doom v1.9 header and version byte 109.
- Four-byte short-tic commands, including signed forward/side/turn bytes, attack/use, classic weapon-group selection, and Doom II's super-shotgun extra-weapon bit.
- Episode/map headers for E1M1–E4M9 or MAP01–MAP32, according to the loaded game's map naming mode.
- The respawn, fast-monster, and no-monster header flags. Skill is read from the zero-based classic skill field.
- Either a bare demo ending at its `0x80` marker or a bounded DSDA PWAD metadata trailer containing exactly `FEATURES`, `PORTNAME`, and `CMDLINE` lumps. Trailer directory/lump bounds and names are checked. The parsed values are reported as source provenance, and the complete trailer stays attached to the unchanged input buffer.

Other trailing bytes, malformed or unknown trailer lumps, truncated tics, a missing end marker, unsupported version/variant headers, multiplayer/deathmatch headers, special pause/save commands, and missing maps fail with an error. Inputs over 8 MiB are rejected before allocation.

## Replay behavior

The importer keeps the original file bytes and source metadata separate from its tic-command mapping. It applies those commands through Doom2OO3's current game rules, including the current weapon-slot selection and RNG policy. It does **not** emulate vanilla Doom or DSDA physics/RNG, and it does not claim vanilla demo sync; speedrun timing and sync comparisons are unsupported. In the supplied MAP01 run, all 1,431 inputs were consumed, but pickups and a player death diverged from the intended DSDA run early.

## Why direct input playback

Native `FORM ZDEM` playback reads Doom2OO3's packed `DEM_USERCMD` tic commands; classic demos store four-byte Doom tic commands. A converter would have to run those inputs through current Doom2OO3 simulation and record the resulting commands with the native writer. That would produce a valid native demo, but it would preserve the current-rule divergence rather than fix differences in simulation order or PRNG calls. Direct playback keeps the original input stream and trailer intact, at the cost of using the dedicated `-playclassicinput` command instead of `-playdemo`. No native `.lmp` output is created.

The importer preserves the user's `gl_precache` setting. A pilot run still logged synchronous MAP01 shader preparation before gameplay; startup latency remains a separate issue from parsing and input playback.

## Parser tests

The standalone tests cover valid v109 headers and tic decoding, weapon selection, DSDA trailer metadata, truncated headers/tics, absent end markers, unsupported versions and players, special commands, malformed/unknown trailers, invalid trailing bytes, and the input-size limit:

```powershell
cmake -S tests/classicinput -B build/classicinput-parser-tests -G "Visual Studio 17 2022" -A x64
cmake --build build/classicinput-parser-tests --config RelWithDebInfo --parallel 2
ctest --test-dir build/classicinput-parser-tests -C RelWithDebInfo --output-on-failure
& .\build\classicinput-parser-tests\RelWithDebInfo\classicinput_parser_tests.exe `
  ".\captures\merged-master-visual-comparison\DoomII\MAP01\00-pilot\runs\dsda-map01-uvmax-source\lv01m035.lmp"
```
