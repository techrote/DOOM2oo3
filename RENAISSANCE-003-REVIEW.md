## Renaissance 003 — cumulative playable candidate / Draft / HOLD

The cumulative implementation brings source-derived materials and dynamic lighting onto accepted master 844b06b7, corrects a steep-aim optical discontinuity and a reproduced Vulkan startup defect, and adds selective surface emission, native original-map comparisons, resource qualification and a portable Windows evaluator. Original presentation remains selectable. Original artwork supplies the material maps; no replacement art pack or game IWAD is distributed.

**Final source: c8da081c6fd121dbf7638d66bb9c460f709c4436**  
**Source tree: f6126a3076f7065d5f5ae73ce25cfbf1ee40f7e4**

Both required final runs completed **SUCCESS** on this exact source: [Linux qualification](https://github.com/techrote/DOOM2oo3/actions/runs/48220248803) and [Windows qualification](https://github.com/techrote/DOOM2oo3/actions/runs/48220248785). Linux includes the build/preflight, both map smokes, original-map comparisons, focused qualification and aggregate gate. The final checkpoint changes only the resource capture harness, tests and guide; production engine, shaders and material generation remain unchanged from 9b6d2b3.

### Download and package identity

[Download the retained Windows evaluator](https://github.com/techrote/DOOM2oo3/actions/runs/48222747460/artifacts/16246083252) · [Delivery receipt and checksums](https://github.com/techrote/DOOM2oo3/tree/985051d27f917aa933aed14d0cd165c2041e671b) · [Windows usage guide](https://github.com/techrote/DOOM2oo3/blob/c8da081c6fd121dbf7638d66bb9c460f709c4436/tools/windows_evaluator/README-WINDOWS.md)

The inner playable archive is **Doom2OO3-Windows-c8da081c6fd1.zip**, **58,369,313 bytes**.

SHA-256: **c9a0bfa7e94b8fe916dffd7030d7ee67ce77b6cf5bf0badddcf82cee0e22fae3**

The final delivery verifies both required runs and jobs, exact source commit/tree, the original artifact digest, every one of **203 packaged file hashes**, the frozen builder executable, and **15,813 matching decompressed source/frozen members across nine generated archives**. The actual extracted Windows chooser and command/negative cases passed. A separate download was also independently checked against the same identities and all 203 hashes without running the renderer.

[Retention run](https://github.com/techrote/DOOM2oo3/actions/runs/48222747460) succeeded. GitHub reports artifact expiry **2027-03-09 03:41:11 UTC**. The delivery harness has its own commit identity, separate from the renderer source. No release or merge was performed.

### Physical flashlight boundary

[PR #215](https://github.com/techrote/DOOM2oo3/pull/215) records the owner's rejected moving-flashlight evaluation on physical Windows hardware. Source corrections and hosted CPU Vulkan tests here do **not** establish correction of that physical failure.

**Physical-GPU STOP remains true; owner acceptance remains PENDING; this PR remains Draft/HOLD.** No automatic physical testing, merge or issue closure is authorized. [Retained boundary and adverse provenance](https://github.com/techrote/DOOM2oo3/blob/c8da081c6fd121dbf7638d66bb9c460f709c4436/docs/physical-gpu-stop.json). Its blob remains 1d495d9ef39a5bb98635c0c2e8230f27eb60f995. PR #215 remains open/draft at rejected head 41aefd1e8f8fd5902e05dd66c2248560391c5b50; issue #204 remains open.

### Resulting implementation

- The flashlight uses the presented camera and explicit owner identity, excludes the player pawn from its own caster set, and keeps a continuous optical up basis through steep aim. Stencil and Depth silhouettes use source alpha and affect their owning lamp; independent lights remain unaffected.
- Optional ordinary off-screen casters start Off. Unsupported actor/portal cases are excluded. Geometry-budget overflow uses a whole-scene ordinary-light fallback.
- A two-diagonal sprite-card bound corrects range/cone rejection for sheared or mirrored cards. The independent production-matrix fixture passes **68,811 assertions**; this special-card result is CPU geometry qualification.
- Source-derived world/sprite normals, structural relief, finish and selective emission preserve source albedo, dimensions and actor alpha. Per-material emission and its master toggle preserve authored values and update live material caches.
- Reviewed lamps, three displays, electrical switch actuators and complete lava/fire source families receive emission. Authored fixture lights remain visual light sources; this does not simulate electrical switch circuits.
- Classified sky artwork is excluded from Enhanced PBR. Fresh ambient fill defaults to **0.65**, preserving existing saved settings. Underhalls' rear corner and the Factory exterior wall remain appearance limitations.
- Fixed null/BRDF/palette descriptors are queued at Vulkan initialization even when classic-input playback skips precaching. The former software-Vulkan PBR startup crashes now complete without an added global wait or forced precache.
- The Windows chooser exposes Original, Flashlight, ClassicPBR and Enhanced, independent effect controls, isolated settings/saves, integrity verification and a standalone local material builder. Its initial flashlight shadow mode is Off.

### Final native and source qualification

All native rendering below uses **llvmpipe, a CPU Vulkan device**. These results do not qualify Windows gameplay, a physical GPU, display smoothness, hardware performance or owner acceptance.

| Check | Exact final result |
|---|---|
| Source preflight | 101 showcase tests passed / two known private-IWAD tests skipped; 13 delivery tests and five CI tests passed. Production-matrix geometry: 68,811 assertions passed. The separate retention harness passes 14 tests. |
| Original material preservation | **13,956 decompressed PNG/GLDEFS payloads** across preserved Doom II/DBP50 world/sprite profiles match. |
| Original maps | **PASS:** ten still cases, sixteen timing cases and eight 96-frame live sequences on MAP01/MAP02/MAP12. |
| Gameplay comparison | **578 shared recorded tics, zero mismatches:** Entryway roam 153, Entryway door 132, Underhalls switch 141, Factory roam 152. |
| Matched motion | **167 native same-tic pairs:** Entryway roam 40, door 47, Underhalls switch 52, Factory roam 28. Fixed 10 fps review previews, not real-time playback. |
| Flashlight | **PASS:** 14 subruns / 186 completed frames. Includes 32 uncapped poses, 13 same-game-tic groups with multiple presented poses, 48 ownership-lifecycle frames and 48 accepted steep Depth projections. |
| Steep optical continuity | Three crossings of the former branch threshold; minimum adjacent up-vector dot product **0.999715866**, against retained donor **-0.999715965**. Source alpha holes, closed occlusion and unrelated-light controls pass. |
| Ambient comparison | **COMPLETE:** nine enhanced views at fills 0.35/0.50/0.65 plus original Factory reference, all at paused level tic 18 with advancing renderer game tics. All **7,200 sky-region pixels** match Original at every fill. |
| Surface emission | **PASS:** four default frames plus 128 sequence frames across five phases. Selected/master OFF agree; exact restoration; no unrelated-floor change. |
| Lava/fire animation | **PASS:** 128 frames; all LAVA1–4 and FIREBLU1–2 frames covered in ON/OFF/restored phases; exact restoration and no unrelated-ceiling change. |
| Save/load and map transition | **PASS:** 128 native frames, three world generations and four matched restored player tics; normal process exit. Ordinary wipetype=0 keeps observation on the main-view hook; animated wipes are outside this qualification. |
| Resource filter/mode/resize | **PASS_CORE_VALIDATION_SOFTWARE_ONLY:** 64 frames covering all nine phases, zero dropped records, all four restored image comparisons exact. Live core validation/debug messenger reports zero VUID/error lines; producer and replay exit normally. |
| Portable Windows | **PASS_FULL_FROZEN_GENERATION:** native build, dependency closure, extracted chooser and command/integrity/negative cases; complete 15,813-member source/frozen generation match. No Windows gameplay claim. |

[Original-map report, images, raw summaries and timings](https://github.com/techrote/DOOM2oo3/tree/6c924085516bfb8f8f8a732b3eb61d9703e74fbd/run-48220248803-attempt-1) · [Focused receipts and images](https://github.com/techrote/DOOM2oo3/tree/db74c7b2510009ca8647d22c4122f553bfca3fd2/run-48220248803-attempt-1)

Gameplay equality covers recorded player XYZ/health/ammo/weapon and sorted monster/shootable-actor XYZ/health/frame/tics under identical imported input. Coordinates are serialized to six decimal places. This is not vanilla demo synchronization or exhaustive gameplay equivalence.

Resource phases are initial, filter changed/restored, Stencil, Depth, resize/restored, Stencil restored and Off restored. Observed phase counts are 15/6/6/6/6/6/6/6/7. Filter changes advance descriptor ownership generations 1→2→3; mode/resize transitions retain the expected owners. All six auxiliary material samplers remain stable while the global source-albedo sampler follows the selected policy. The harness uses ordinary native recording and timedemo scheduling, then closes observation before ordinary cleanup; it does not suppress generic fatal errors. [Scope and retained failed predecessor](https://github.com/techrote/DOOM2oo3/blob/c8da081c6fd121dbf7638d66bb9c460f709c4436/docs/VULKAN-RESOURCE-LIFECYCLE-003.md)

### Actual visual comparisons and motion

[Entryway: Original / Enhanced Off / Stencil / Depth](https://raw.githubusercontent.com/techrote/DOOM2oo3/6c924085516bfb8f8f8a732b3eb61d9703e74fbd/run-48220248803-attempt-1/stills/entryway-comparison.png) · [Underhalls comparison](https://raw.githubusercontent.com/techrote/DOOM2oo3/6c924085516bfb8f8f8a732b3eb61d9703e74fbd/run-48220248803-attempt-1/stills/underhalls-comparison.png) · [Corridor comparison](https://raw.githubusercontent.com/techrote/DOOM2oo3/6c924085516bfb8f8f8a732b3eb61d9703e74fbd/run-48220248803-attempt-1/stills/corridor-comparison.png) · [Factory comparison](https://raw.githubusercontent.com/techrote/DOOM2oo3/6c924085516bfb8f8f8a732b3eb61d9703e74fbd/run-48220248803-attempt-1/stills/factory-comparison.png)

[Entryway movement](https://raw.githubusercontent.com/techrote/DOOM2oo3/6c924085516bfb8f8f8a732b3eb61d9703e74fbd/run-48220248803-attempt-1/matched/entryway-roam-matched.mp4) · [Door motion](https://raw.githubusercontent.com/techrote/DOOM2oo3/6c924085516bfb8f8f8a732b3eb61d9703e74fbd/run-48220248803-attempt-1/matched/entryway-door-matched.mp4) · [Switch motion](https://raw.githubusercontent.com/techrote/DOOM2oo3/6c924085516bfb8f8f8a732b3eb61d9703e74fbd/run-48220248803-attempt-1/matched/underhalls-switch-matched.mp4) · [Factory motion](https://raw.githubusercontent.com/techrote/DOOM2oo3/6c924085516bfb8f8f8a732b3eb61d9703e74fbd/run-48220248803-attempt-1/matched/factory-roam-matched.mp4)

These clips contain native captured panes and labels, paired at the same recorded tic. Entryway roam activated sprite shadows; the main door/switch/Factory clips did not.

A separate exact-9b6 original Underhalls capture, using the same production rendering sources as final c8da, accepted real ShotgunGuy and Zombieman casters throughout 32 moving Depth frames. Eight exact camera/tic Off/Depth pairs darken **809–3,733 pixels** and brighten none; **176 common gameplay tics** match. [Active-shadow motion and provenance](https://github.com/techrote/DOOM2oo3/tree/6587ef1aed562ae5afd645d82d0cd27321931fdd/run-48217915951-attempt-1). Its 5 fps review preview is not real-time. The attempted Factory stairs viewpoint faced an intervening wall and remains **NOT_QUALIFIED**; the parent supplemental run remains failed.

### Performance and optimisation decision

The measured CPU RenderView interval and completed-view wall interval are separate. The latter reaches normal Vulkan submission/update/fence completion and includes its endpoint overhead. Neither is GPU time, total gameplay frame time, scanout or display FPS.

The main timing cohort uses 640×480, two llvmpipe CPU threads, fresh application caches and 32 samples per case/repeat, reversing order for repeat two. Camera/configuration/resolution match, but actor freeze leaves the map clock and pickup light pulses advancing. The following are observed per-repeat medians, **not exact-clock causal shadow-cost deltas**. Driver-global cache and hosted-runner scheduling remain uncontrolled.

| Scene / presentation | CPU RenderView medians, ms | Completed-view wall medians, ms |
|---|---:|---:|
| Entryway Original | 0.129 / 0.183 | 9.05 / 9.78 |
| Entryway Enhanced, shadows Off | 0.343 / 0.345 | 54.11 / 52.37 |
| Entryway Enhanced, Stencil | 0.461 / 0.477 | 64.94 / 69.24 |
| Entryway Enhanced, Depth | 0.377 / 0.374 | 70.12 / 68.92 |
| Underhalls Original | 0.155 / 0.129 | 8.85 / 12.67 |
| Underhalls Enhanced, shadows Off | 0.294 / 0.288 | 56.23 / 54.70 |
| Underhalls Enhanced, Stencil | 0.386 / 0.359 | 77.18 / 71.01 |
| Underhalls Enhanced, Depth | 0.322 / 0.307 | 74.92 / 69.44 |

[Full timing samples and scope](https://github.com/techrote/DOOM2oo3/tree/6c924085516bfb8f8f8a732b3eb61d9703e74fbd/run-48220248803-attempt-1/timings)

The supplementary [paused Entryway run](https://github.com/techrote/DOOM2oo3/actions/runs/48224808015) now **PASSes** on the exact final renderer/generator, with ten harness tests and twelve successful native processes. [Immutable report and samples](https://github.com/techrote/DOOM2oo3/blob/e5faa2bb4512fe97568d0d9cabb17c5cb48c7ecb/run-48224808015-attempt-1/report.json).

Each of the six 32-frame timing processes is preceded by a separate two-frame State probe. All cases remain at **level tic 18** with advancing outer game tics and the same camera/settings/source/addons. The State probes match **17 queried-light entries as a multiset**, all **three accepted optical poses**, and the native census of **55 active lights**. The queried subset is not the full census. Timing mode deliberately omits per-light instrumentation; source, fixture, paused clock and recorded settings bind it to its State probe. Probe images are exact within and between repeats of each mode.

| Paused Enhanced mode | Wall medians, repeat 1 / 2, ms | Pooled CPU-view median, ms | Pooled wall median / p95, ms |
|---|---:|---:|---:|
| Off | 63.27 / 62.38 | 0.363 | 62.88 / 68.36 |
| Stencil | 82.51 / 81.15 | 0.497 | 82.21 / 85.51 |
| Depth | 81.08 / 81.16 | 0.399 | 81.11 / 85.86 |

There are **64 timing samples per mode**. Relative to Enhanced Off, this cohort observes approximately **19.34 ms / 30.75%** more completed-view wall work for Stencil and **18.23 ms / 29.00%** for Depth. The roughly 1.10 ms Stencil/Depth pooled-median difference does not establish a reliable advantage; repeat order and tail variation remain material. These paused render-work intervals exclude pre-view gameplay pacing and are not gameplay FPS or hardware-GPU measurements.

The first extraction failure and second unsupported generator flag failed before native rendering; their exact sources/logs are retained. The third attempt produced two native frames but rejected raw FOV doubles 90 and 89.99999999999999. Both narrow to the same binary32 value at the actual production RenderViewpoint float parameter. The final harness corrects only this comparison, preserves raw FOV ranges and exact remaining pose/light/clock gates, and rejects a full binary32-ULP FOV change. [Immutable failed attempts and production-API evidence](https://github.com/techrote/DOOM2oo3/tree/e1632d71307bae0c8b180434500ae7419c9e03bf/pre-native-attempts). The original failed report remains unchanged.

The final complete evidence archive was independently downloaded and verified: **16,758,594 bytes**, SHA-256 **2363792dc4608e842cb9fdd40491a773c3f591c2d5d4b148b7ca96bdb6726206**. No production source or shader changed for this supplementary measurement.

The separate aperture-table experiment completes four paired RGB comparisons with **zero pixel differences**. Actual shader compilation removes the experiment's Sin/Cos/Sqrt operations. Its original/table/table/original wall medians are **9.16 / 15.25 / 9.59 / 14.49 ms**; pooled original median/p95 is **9.22 / 14.82 ms**, versus table **10.06 / 15.74 ms**. The original baseline itself drifts strongly. **No repeatable speedup is established; production GLSL remains unchanged.** [Experiment receipt](https://github.com/techrote/DOOM2oo3/blob/db74c7b2510009ca8647d22c4122f553bfca3fd2/run-48220248803-attempt-1/aperture/aperture-experiment.json)

### Retained adverse evidence and causal diagnosis

The historical 193 renderer **and generator** were replayed under external GDB. Real SIGSEGVs occurred in llvmpipe-generated shader code with shadows Off and with the weapon hidden. Removing either PBR pack alone still crashed; removing both completed. Ordinary startup completed with PBR, while input playback skipped precaching. Active core validation could report zero VUIDs during a crashing control.

Source inspection traced the differing startup path to fixed BRDF/null/palette descriptors not being queued when both precaching and startup callbacks were skipped. The corrected runtime completes every formerly failing original-map motion case. This diagnosis concerns the reproduced software-renderer startup failure; it does not establish the physical PR #215 failure's cause. [Permanent debugger evidence](https://github.com/techrote/DOOM2oo3/tree/evidence/dynamic-lighting-003-crash-replay/193173dc952bbda06d527df20a570951cac7d026)

Earlier invalid-command, observation-budget, wipe-image, Windows-environment, geometry-fixture link, sky-oracle and serialization failures remain retained. The 1dd changed pulse clock, 9b unsupported deadline/helper keyword/internal-CVar use, and 4f missed lifecycle phases remain failed attempts. In particular, 4f completed 96 resource frames but all nine command phases ran during warm-up; only final Off/filter-0/640×480 was observed. Final c8 uses supported demo scheduling and actually observes all nine phases. Completed subcases do not retroactively make an earlier failed run green.

### Guides

[Flashlight implementation and qualification boundaries](https://github.com/techrote/DOOM2oo3/blob/c8da081c6fd121dbf7638d66bb9c460f709c4436/docs/FLASHLIGHT_STABILITY.md) · [Material interpretation](https://github.com/techrote/DOOM2oo3/blob/c8da081c6fd121dbf7638d66bb9c460f709c4436/docs/MATERIAL-RENAISSANCE-003.md) · [Vulkan startup diagnosis](https://github.com/techrote/DOOM2oo3/blob/c8da081c6fd121dbf7638d66bb9c460f709c4436/docs/VULKAN-LAZY-STARTUP-003.md) · [Resource lifecycle](https://github.com/techrote/DOOM2oo3/blob/c8da081c6fd121dbf7638d66bb9c460f709c4436/docs/VULKAN-RESOURCE-LIFECYCLE-003.md) · [Windows evaluator](https://github.com/techrote/DOOM2oo3/blob/c8da081c6fd121dbf7638d66bb9c460f709c4436/tools/windows_evaluator/README-WINDOWS.md)

Three actual specialists handled flashlight/ownership, source materials, and Vulkan/performance/Windows qualification, with parent integration and independent source, receipt, image and package review. Physical owner evaluation remains a separate, currently stopped acceptance gate.
