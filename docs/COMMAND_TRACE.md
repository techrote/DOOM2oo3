# Doom command trace and comparison

Doom2OO3 can record an opt-in JSONL trace at the point where each tic command is applied. Each tic row includes the raw Doom2OO3 command, a normalized Doom v1.9 short-tic projection, selected player state after the tic, and the raw per-tic special-command bytes. The source trace is kept separate from both DoomVK and vanilla demo outputs.

## Record a Doom2OO3 run

Use new output paths and an isolated config/save directory. `-warp 1` starts MAP01; `-record` writes the native DoomVK demo; `-commandtrace` starts the sidecar trace after map initialization.

```powershell
vkdoom.exe -iwad doom2.wad -warp 1 `
  -record "traces\pilot.zdem" `
  -commandtrace "traces\pilot.jsonl" `
  -config "traces\isolated-config.ini" `
  -savedir "traces\isolated-saves"
```

Stop the native recording with the `stop` console command; that also writes the trace end record. For a trace without a native demo, use `commandtracestop`. The console commands `commandtracestart <new-jsonl-path>` and `commandtracestop` can also start and stop a trace during a single-player level. A trace destination must not already exist.

The trace header records engine/version, map, skill, game flags, player count, tic rate, RNG seed, and whether the run is demo playback. Keep the exact IWAD/PWAD files and launch arguments alongside the trace; this build does not hash the loaded WAD stack. `rngChecksum` is Doom2OO3's partial four-stream checksum, not a vanilla PRNG index.

## Convert the command trace to vanilla input

The converter writes a separate, structurally valid Doom v1.9 version-109 short-tic demo. It refuses to overwrite an existing output by default.

```powershell
python tools/doom_command_trace.py to-v109 `
  "traces\pilot.jsonl" "traces\pilot-v109.lmp"
```

Play it in a vanilla-compatible Doom II executable with the normal demo command:

```powershell
vanilla-doom.exe -iwad doom2.wad -playdemo "traces\pilot-v109.lmp"
```

The converter supports single-player Doom/Doom II maps, skill and monster flags, forward/side movement, short-tic turning, attack/use, and the standard Doom weapon groups including the Doom II super shotgun. It reports short-tic yaw quantization and ignored engine-only button flags. It rejects pitch, roll, vertical movement, non-vanilla gameplay buttons, unsupported special commands, unknown weapon classes, and multiplayer/deathmatch traces. The recognized Doom2OO3 pitch-limit setup packet is ignored because vanilla Doom has no freelook setting.

Interrupted traces can be inspected and compared. Convert one only when you intend to use its complete prefix:

```powershell
python tools/doom_command_trace.py to-v109 `
  "traces\pilot.jsonl" "traces\pilot-prefix-v109.lmp" --allow-incomplete
```

## Compare traces

The comparator reports the first tic where the normalized vanilla input differs and the first tic where selected state differs:

```powershell
python tools/doom_command_trace.py compare `
  "traces\reference.jsonl" "traces\candidate.jsonl"
```

By default it compares position, momentum, angle, health, player state, kill/item/secret counts, and ready weapon. Choose another set with `--state-fields field1,field2`. The command comparison uses only the serialized fields from each trace's `vanillaCmd` projection; diagnostics such as `yawQuantized` and `representable` are ignored. Doom2OO3-only bits such as `BT_RUN` therefore do not create false command mismatches after conversion. The report also flags different RNG seeds and starting game tics. For controlled Doom2OO3 round trips, pass the recorded header seed back with `-rngseed`.

The harness accepts the same JSONL schema from another engine, but this repository instruments Doom2OO3 only. A vanilla engine must emit matching per-tic `cmd`/`vanillaCmd` and `state` records before the harness can report a measured cross-engine first divergence. The `rngChecksum` field is a partial checksum of four Doom2OO3 SFMT streams; it is not the Vanilla Doom `rndindex`. Until a vanilla trace adapter exists, the trace-to-v109 round trip can verify command preservation and current-rule Doom2OO3 playback; it cannot prove vanilla sync. Replay results still depend on each engine's simulation rules and random-call order.
