# Moving flashlight: investigation and current boundary

PR [#215](https://github.com/techrote/DOOM2oo3/pull/215) failed the owner's
15 November 2026 physical Windows playtest: the moving flashlight flickered,
tore and appeared to reorient. Its software-Vulkan passes remain adverse-context
evidence, not evidence of physical correction. The staged repair
`ebda4235b21abaf8f94dafe7a7bff9136ddd5460` excluded player pawns from the old
actor-silhouette selector; that repair was never established by another owner
playtest in #215. Neither that PR nor issue #204 is closed by this work.

## Causal findings

- #215's source light is a separate `SpotLight` actor. Excluding only the light's
  actor does not exclude the player's interpolated pawn. A near-eye pawn can
  become a moving occluder. This is a source-level causal hypothesis for the
  reported failure, not a retrospective measurement of the owner's GPU.
- The later [fork #7](https://github.com/techronomicon-labs/Doom2OO3/pull/7),
  merge `7c4a717dc9541beb1b72bf3c7c76dfa8165da634`, excludes all player pawns
  from flashlight casters and ties the beam, mount and shadow projection to the
  displayed view. The cumulative candidate uses that implementation, not a
  second competing copy of #215's four-caster SSBO path. The donor's reported
  Windows tests remain donor evidence; they do not qualify this candidate.
- The donor still switched its depth-projection up axis at
  `abs(forward.y) = 0.98` (about 78.52 degrees of untrimmed pitch). A smoothly
  pitching lamp could abruptly rotate the
  depth texel grid. The candidate carries the presented head-up vector through
  the same optical frame and projects it perpendicular to the beam. The basis
  remains continuous at steep pitches and through vertical. No simulation
  position, actor angle, collision or demo state is modified.
- Invalid/nonfinite optical-frame data falls back to ordinary lighting. Older
  flashlight packages without head-local vectors retain their actor pose.

## Focused CPU check

Run `python tools/doom2_showcase/test_flashlight_frame.py` with a C++17 compiler.
The fixture compiles the production optical-frame helper and compares it with
an independent Euler-matrix oracle. It exercises moving/settled eye poses,
mount offsets, roll, steep pitch, both vertical poles and malformed data.

The initial execution passed 68,521 assertions. The minimum dot product
between adjacent candidate up vectors in the 0.01-degree pitch sweep was
`0.999999984769`. The retained donor implementation reached
`-0.724450097297`, so the negative control still distinguishes its discontinuity.
These are optical-frame calculations, not gameplay captures or GPU timings.

## Off-screen continuity and whole-scene limits

The optional **Keep off-screen shadows** control in the flashlight's **O** menu
supplements the submitted sprite list with eligible ordinary upright actors.
Their frame, mirror, interpolation, floor clipping and source-alpha geometry use
the same resolver as visible casters. Range/cone rejection happens before alpha
extraction and line-of-sight tracing. Player pawns, pickups, missiles, models,
invisible actors, portal sources and special camera-dependent transforms do not
enter this supplemental path. It starts **off** while original-map and physical
qualification remain open; `gl_shadow_puppet_offscreen` provides a direct A/B control.

A complete frame now permits at most 65,536 rectangular mask caps and contour
segments across all casters, as well as the existing 8,192-piece per-mask bound.
If the scene exceeds that total, the whole flashlight returns to ordinary
lighting for that frame. It never uploads a silently truncated set of casters.
The `flashlight-shadow` diagnostic reports off-screen caster count and mask-piece
usage, or a `geometry-budget` fallback. The CPU fixture includes the exact bound,
an overfull next mask, independent next-frame ownership and `SIZE_MAX` negative
inputs. Recompiling the current helper and budget fixture passed 68,786 checks,
including the retained donor discontinuity. These calculations still do not
qualify the cumulative native renderer or gameplay.

## Physical acceptance remains open

The existing physical-GPU stop remains in force. This work performs no physical
GPU stress or driver changes and does not claim physical flashlight correction
or owner acceptance. Fresh standalone add-on profiles start with flashlight
shadows off, while existing standalone saved preferences are retained. The
portable evaluator explicitly applies its selected mode on each launch, with
Off as its initial/default choice. The owner can compare Off, Stencil and Depth
using **J** or the **O** settings.
The current source must still be judged in an authorized Windows playtest,
including walking/turning, close enemies, steep aim, doors, actor animation,
wide/tall beams, save/load, and map transitions.

## Native continuity fixture

Generate the small, copyright-free fixture with
`python tools/doom2_showcase/flashlight_continuity_scene.py --out continuity.pk3`.
Load it after `Local-Flashlight.pk3` with a Doom II compatible IWAD. Use
`FLCSTILL`, `fov 30`, mount X 0/Y -16/Z 12, aim yaw/pitch 0, range 360 and
equal horizontal/vertical spreads of 56. The blocker is in a separate sector
outside the camera's frustum while its shadow can reach the visible rear wall.

Capture matched Depth and Stencil frames with
`gl_shadow_puppet_offscreen false` and `true`. The diagnostic should identify
the supplemental caster. A wide `fov 90` control submits the caster normally;
the setting should then make no difference. In `FLCDOOR`, a closed sector
between the lamp and blocker should prevent the new caster. Turning the
flashlight off should leave the independent blue fill unchanged across modes.
The automated verifier is:

```sh
python tools/doom2_showcase/capture_flashlight_continuity.py \
  --engine /path/to/vkdoom --iwad /path/to/doom2.wad \
  --addons /path/to/addons --out /path/to/fresh-output \
  --source-sha FULL_BUILD_COMMIT --require-software
```

It selects one explicit lavapipe ICD before launching, verifies the actual
device and build identity afterwards, and bounds every native subprocess to
less than 120 seconds. Ten matched static captures check disabled/visible
caster controls, both shadow backends, a closed door and an independent blue
light. Receiver rays through the generated source alpha provide the reference
silhouette; no expected result image is substituted for a rendered frame.

An additional 320-by-240 sequence runs uncapped with both camera and actor
motion. The state observer records the accepted production flashlight pose
even when there is no visible actor lighting query. Every completed frame is
checked against that frame's camera position and orientation. The verifier
also reads the actual submitted caster card, compares its center with the
actor's previous/current simulation positions at the presented interpolation
fraction, and checks its horizontal axis against the light-to-caster direction.
Actor lighting-query origins are labeled as simulation centers. Caster
observations are limited to 16 cards and a 12 KiB JSON body, with an explicit
complete flag under the observer's 16 KiB record limit. The verifier
reports whether distinct presented poses were actually observed within one
game tic. If software rendering never achieves that cadence, between-tic
coverage is explicitly unavailable and the overall result is partial. The
preview GIF uses a declared fixed playback delay and is not a realtime speed
claim. Raw PNGs, observer JSON, logs, command lines and hashes are retained,
including failures.

A separate 48-frame capped sequence follows one actual caster through solid,
nonsolid corpse, destroyed and recreated phases in the same process. Phase logs
are joined to completed frame tics; bounded state observations record each
submitted caster's semantic TID, class, solidity and health. Shadowed and
unshadowed pixels are compared with their static controls after every phase.
The test requires a sampled destruction followed by a new actor generation;
it makes no claim about allocator pointer reuse.

The additional `FLCSTEEP` trajectory sweeps 71.5 to 85.5 degrees of upward aim
over a 32-tic cycle. Forty-eight capped frames retain the actual accepted depth
projection matrix and compare its basis with the presented camera. A matched
Off sequence checks actual receiving pixels; absent casters or unmatched views
are reported as partial coverage. The earlier motion PASS below used modest
pitch changes. The retained steep captures, their separate post-run reanalysis,
and the subsequent complete native qualification are described below. The harness writes its manifest before requiring full
`PASS`, so a partial observation now exits nonzero while retaining its evidence.

## Retained hosted native evidence

Source `b33ff31c03a94878ed449fd305ee8d7152516aca` passed the first focused
continuity run on CPU lavapipe. Its [immutable attempt manifest](https://github.com/techrote/DOOM2oo3/blob/evidence/dynamic-lighting-003-focused/b33ff31c03a94878ed449fd305ee8d7152516aca/run-48188777187-attempt-1/flashlight/manifest.json)
records the exact engine, input hashes, controls and device. Both Stencil and
Depth matched all 15,089 opaque, 53,317 clear and 12,373 independent-blue-fill
receiver samples. The disabled off-screen, visible-caster, closed-door and
flashlight-off comparisons each had zero channel difference across 76,800
pixels. The new path submitted one off-screen caster with 12 mask pieces.

The uncapped capture recorded 32 distinct camera poses; 13 game tics contained
multiple distinct presented poses. Maximum flashlight position error against
the displayed view was `6.55e-6` map units and direction error was `3.28e-7`.
The [actual sampled motion preview](https://github.com/techrote/DOOM2oo3/blob/evidence/dynamic-lighting-003-focused/b33ff31c03a94878ed449fd305ee8d7152516aca/run-48188777187-attempt-1/flashlight/motion/motion-preview.gif)
uses 100 ms per recorded frame. Full raw state and every PNG remain in
[Actions artifact 16231779169](https://github.com/techrote/DOOM2oo3/actions/runs/48188777187/artifacts/16231779169).
The containing job also retains an incomplete material probe and its overall
failed status; the flashlight result is reported separately.

That run predates the new lifecycle and submitted-card interpolation checks.
The subsequent source `193173dc952bbda06d527df20a570951cac7d026` passed both
checks on the same explicitly selected CPU lavapipe device. Its
[attempt manifest](https://github.com/techrote/DOOM2oo3/blob/evidence/dynamic-lighting-003-focused/193173dc952bbda06d527df20a570951cac7d026/run-48193894621-attempt-1/flashlight/manifest.json)
binds the actual clean build, inputs and harness to these observations:

| Check | Actual result |
| --- | --- |
| Static alpha and independent light | Both backends again matched 15,089 opaque and 53,317 clear samples; all 12,373 blue-fill samples within the opaque set matched. Four full-image negative controls each had zero channel difference. |
| Uncapped motion | 32 camera poses and 32 submitted caster centers; 15 game tics each contained multiple distinct camera and caster poses. |
| Flashlight transform | Maximum origin error `6.45e-6` map units; direction/up errors at most `3.23e-7`. |
| Submitted card | Maximum interpolated-center error `4.95e-6` map units and light-relative horizontal-axis error `4.50e-8`; source dimensions and gravity-down direction preserved. |
| Caster lifecycle | 48 frames: 8 solid, 14 corpse, 16 destroyed and 10 recreated. Two sampled destruction/recreation transitions; all 76,800 pixels of every frame exactly matched the applicable static control. |

The raw motion records independently show different submitted cards at tic 47,
fractions `0.329427` and `0.846891`. The lifecycle records show no casting card at
tic 88, then one eligible actor with TID 1004 at tic 89; the next cycle creates
TID 1005. Every recorded casting snapshot is complete, and neither sequence
dropped observer records. The 17 distinct actor light-query centers are
simulation positions, not the 32 interpolated submitted card centers.

The [recorded motion preview](https://github.com/techrote/DOOM2oo3/blob/evidence/dynamic-lighting-003-focused/193173dc952bbda06d527df20a570951cac7d026/run-48193894621-attempt-1/flashlight/motion/motion-preview.gif)
uses 100 ms per sampled frame. Full state, all PNGs and failed material evidence
remain in [Actions artifact 16234556714](https://github.com/techrote/DOOM2oo3/actions/runs/48193894621/artifacts/16234556714),
ZIP SHA-256 `d858135f8a3332dc46697c328ed573248e66ce74d808d3c5f98d0f1fe6084c64`.
The containing focused job again failed its material gate; the flashlight PASS
does not erase that failure. These bounded fixture results do not qualify all
original maps, physical flashlight correction or owner acceptance.
The same source also retains four enhanced-motion SIGSEGVs in its
[original-map attempt](https://github.com/techrote/DOOM2oo3/blob/evidence/dynamic-lighting-003/193173dc952bbda06d527df20a570951cac7d026/run-48193894621-attempt-1/report.json).
Those crashes block gameplay acceptance independently of the focused fixture.

## Later steep captures and reporting failures

The first steep sequence on `d6abd7c054d8217a5439d55ae247d8b8ca92b765`
exhausted the full-state observer's 16 MiB budget: 42 observed frames, 41
completed images and 62 dropped records. The later `12b9911` attempt retained
the same incomplete coverage. Neither attempt qualified steep depth shadows.
The harness subsequently selected the bounded Frames observer for this
sequence only, preserving the accepted optical and caster snapshots without
duplicating every surface draw. Static, lifecycle and uncapped motion captures
continue to use full State observations.

Source `08d53a2dfa401cc34306774b61361c7d378fbe7f` then recorded all 48 Off and
48 Depth steep frames without drops. However, its verifier used a NumPy boolean
when counting threshold crossings, making the sum a NumPy `int64`. JSON
serialization failed after rendering and again while writing the final
manifest. The [original focused attempt](https://github.com/techrote/DOOM2oo3/tree/evidence/dynamic-lighting-003-focused/08d53a2dfa401cc34306774b61361c7d378fbe7f/run-48203775196-attempt-1)
remains failed with a missing flashlight manifest. It is not converted to a
successful full-suite result.

The [separate reanalysis receipt](https://github.com/techrote/DOOM2oo3/tree/evidence/dynamic-lighting-003-steep-reanalysis/08d53a2dfa401cc34306774b61361c7d378fbe7f)
preserves all 96 unmodified PNGs, raw observations, logs, original traceback,
input hashes and a reproducible analysis script. It uses repaired verifier
`a3a1906f861bf5ae3d35c377e919068fa5aa6478`, with zero additional renderer
executions. The producer converts the comparison to a Python `bool`; the strict
JSON encoder is retained. The complete positive report and a synthetic missing-
projection negative both serialize, while the original encoder failure is
reproduced on the same captured input. The synthetic negative remains partial
and is explicitly distinct from native evidence.

That bounded CPU Vulkan reanalysis observed 48 accepted actual depth
projections and three crossings of the old 78.521659-degree axis threshold.
The smallest adjacent projection-up dot product was `0.9997158661`; evaluating
the old donor axis-switch formula at those same observed poses gave
`-0.9997159651`. The donor number is a mathematical negative control, not another
native render. Maximum projection-up error against the independent pose
calculation was `3.73e-6`, and origin error was `2.18e-5` map units. All 48
Off/Depth poses matched, with receiver shadow pixels on both sides of the
threshold. Retained observer bytes were 201,115 Off and 232,279 Depth. This
capped sequence makes no between-tic cadence claim and no physical-GPU claim.

## Separate original-map startup fault

The historical `193173d` motion crash was isolated under an external debugger
before changing the renderer. [Immutable diagnostic evidence](https://github.com/techrote/DOOM2oo3/tree/evidence/dynamic-lighting-003-crash-replay/193173dc952bbda06d527df20a570951cac7d026)
retains three attempts, including the first unusable startup/attachment attempt
and the later actual stacks. With the exact historical engine and material
generator, the fault occurred in a llvmpipe shader worker and persisted with
shadows disabled, the weapon hidden, relief disabled and asynchronous texture
creation disabled. Removing both PBR packages or entering with ordinary
`+map MAP01` completed the bounded capture. Active Khronos core validation
reported no VUID before the reproduced fault; that silence did not establish
descriptor safety.

The source defect was in fixed Vulkan descriptor initialization. The global
null, BRDF and palette slots were only published by texture-filter changes or
precaching, while classic-input playback skips precaching. Initializing those
slots when their descriptor manager is created removes that startup dependency;
it does not change gameplay or force precaching. See
[the causal implementation note](VULKAN-LAZY-STARTUP-003.md).

The [actual 08d original-map report](https://github.com/techrote/DOOM2oo3/blob/evidence/dynamic-lighting-003/08d53a2dfa401cc34306774b61361c7d378fbe7f/run-48203775196-attempt-1/report.json)
then completed all four previously crashing enhanced motion paths, each with
96 frames, alongside the four Original controls. Entryway roam, Entryway door,
Underhalls switch and Factory roam respectively had 161, 135, 148 and 182 common
game tics, with no mismatches in the recorded player/monster state. The overall
run still failed its two Factory sky checks; those failures remain in the
report. This establishes a bounded software-Vulkan startup correction on those
paths, independently of the still-open physical flashlight acceptance.

## Fresh complete flashlight qualification

Source `1dd5a78ac36a80b8203076237834939786061c96` subsequently completed the
entire flashlight harness with an actual
[PASS manifest](https://github.com/techrote/DOOM2oo3/blob/evidence/dynamic-lighting-003-focused/1dd5a78ac36a80b8203076237834939786061c96/run-48207540802-attempt-1/flashlight/manifest.json).
All 14 subruns identify that exact clean source, native Vulkan on CPU llvmpipe
and disabled ray queries. The strict final coverage gate exited successfully;
this is a fresh native run, distinct from the 08d reanalysis.

| Check | Observed result |
| --- | --- |
| Ten static controls | Both Stencil and Depth matched all 15,089 opaque and 53,317 clear receiver samples. All 12,373 independent-blue-fill samples within the opaque set matched. Four full-image negative controls had zero channel difference. |
| Uncapped camera and caster motion | 32 distinct presented camera poses and 32 submitted caster centers; 12 game tics each contained multiple distinct camera and caster poses. The 19 actor light-query centers are simulation samples. |
| Interpolation and light-relative cards | Maximum flashlight origin error `6.55e-6` map units; submitted caster-center error `4.98e-6`; card-basis error `6.68e-8`. |
| Same-process caster lifecycle | 48 frames: 8 solid, 14 corpse, 16 destroyed and 10 recreated; two sampled destruction/recreation transitions. Every frame's 76,800 pixels exactly matched its applicable static control. |
| Steep aim | All 48 actual Depth projections accepted across three old-threshold crossings; matched Off poses and receiving shadows on both sides. Minimum adjacent projection-up dot `0.9997158661`. |

The fresh [motion preview](https://github.com/techrote/DOOM2oo3/blob/evidence/dynamic-lighting-003-focused/1dd5a78ac36a80b8203076237834939786061c96/run-48207540802-attempt-1/flashlight/motion/motion-preview.gif)
uses 100 ms per sampled frame and is not realtime playback. Full raw state,
all frames and the containing job's adverse evidence are retained in
[artifact 16238154202](https://github.com/techrote/DOOM2oo3/actions/runs/48207540802/artifacts/16238154202),
ZIP SHA-256 `2606bd63a188a4596692dcd8fd5dc130ec8305010ecd1d10d076009aa9b1dcc0`.
The exact native engine SHA-256 is
`0a2cbe546b5399b51147334935917f8528de2ebfb9eac7467496e557005ee8c4`.

The containing focused job still failed its separate ambient-comparison gate;
its flashlight, material, animation, core-validation, shader-inspection and
save/load outcomes succeeded. This component PASS does not erase the overall
failure, qualify unobserved original-map cases, or change the physical-GPU
stop. Standalone and evaluator defaults remain as documented above.
