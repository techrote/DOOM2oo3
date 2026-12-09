# Doom2OO3 native visual comparisons

Source: `4f3498758848afb309c7513375b65bc800cf912f`

Capture status: **PASS**. Physical GPU acceptance: **pending**.

These are unchanged native captures of the original maps. Completed comparisons and rejected attempts are distinguished in [report.json](report.json). No IWAD, derived material pack or fixture package is included.

## Completed still captures

Each sheet labels its actual presentation modes. The report records the camera, resolution, requested/active shadow mode and device for every case.

### Corridor

![Corridor native comparison](stills/corridor-comparison.png)

### Entryway

![Entryway native comparison](stills/entryway-comparison.png)

### Factory

![Factory native comparison](stills/factory-comparison.png)

### Underhalls

![Underhalls native comparison](stills/underhalls-comparison.png)

## Comparisons at the same game tic

The left pane is Original and the right pane Enhanced. Native image panes are unchanged; labels are added above them. Both views use the whole-tic presentation and identical recorded input. These clips use a fixed **10 FPS preview rate**, not real-time playback or performance measurement. Exact source frame paths, game tics, hashes and active shadow modes are recorded in [matched-motion.json](matched/matched-motion.json).

Preview status: **COMPLETE_MATCHED_NATIVE_PREVIEW**. The parent capture status remains **PASS**.

### Entryway Roam

![entryway-roam matched native views](matched/entryway-roam-matched.png)

[Play matched preview](matched/entryway-roam-matched.mp4) — 24 paired frames; native active shadow modes [0, 2] (0 Off, 2 Depth).

### Entryway Door

![entryway-door matched native views](matched/entryway-door-matched.png)

[Play matched preview](matched/entryway-door-matched.mp4) — 37 paired frames; native active shadow modes [0] (0 Off, 2 Depth).

### Underhalls Switch

![underhalls-switch matched native views](matched/underhalls-switch-matched.png)

[Play matched preview](matched/underhalls-switch-matched.mp4) — 44 paired frames; native active shadow modes [0] (0 Off, 2 Depth).

### Factory Roam

![factory-roam matched native views](matched/factory-roam-matched.png)

[Play matched preview](matched/factory-roam-matched.mp4) — 36 paired frames; native active shadow modes [0] (0 Off, 2 Depth).

## Native motion sequences

These MP4s play completed native frames in order at a fixed 20 FPS preview rate. They show gameplay and visual changes; they are not real-time performance recordings. Original and enhanced inputs are identical within each paired scenario.

- [entryway door depth](motion/entryway-door-depth.mp4)
- [entryway door original](motion/entryway-door-original.mp4)
- [entryway roam depth](motion/entryway-roam-depth.mp4)
- [entryway roam original](motion/entryway-roam-original.mp4)
- [factory roam depth](motion/factory-roam-depth.mp4)
- [factory roam original](motion/factory-roam-original.mp4)
- [underhalls switch depth](motion/underhalls-switch-depth.mp4)
- [underhalls switch original](motion/underhalls-switch-original.mp4)

## Matched CPU-work measurements

Frozen cameras, unlayered software Vulkan, fresh per-case application caches and two reversed mode orders. The driver-global cache is uncontrolled. Values cover CPU RenderView work and exclude later finish/presentation; they are not hardware-GPU frame times or display FPS. Raw samples are in [timings/summary.json](timings/summary.json).

| Case | Frames | Median ms | p95 ms |
| --- | ---: | ---: | ---: |
| timing-entryway-1-depth | 32 | 0.3857 | 0.4538 |
| timing-entryway-1-off | 32 | 0.3907 | 0.4457 |
| timing-entryway-1-original | 32 | 0.1212 | 0.1755 |
| timing-entryway-1-stencil | 32 | 0.5297 | 0.5595 |
| timing-entryway-2-depth | 32 | 0.3341 | 0.3718 |
| timing-entryway-2-off | 32 | 0.3820 | 0.4083 |
| timing-entryway-2-original | 32 | 0.1443 | 0.1854 |
| timing-entryway-2-stencil | 32 | 0.4385 | 0.5276 |
| timing-underhalls-1-depth | 32 | 0.3589 | 0.4012 |
| timing-underhalls-1-off | 32 | 0.3496 | 0.3829 |
| timing-underhalls-1-original | 32 | 0.1498 | 0.1777 |
| timing-underhalls-1-stencil | 32 | 0.4263 | 0.4738 |
| timing-underhalls-2-depth | 32 | 0.3368 | 0.3903 |
| timing-underhalls-2-off | 32 | 0.3342 | 0.3743 |
| timing-underhalls-2-original | 32 | 0.1392 | 0.2518 |
| timing-underhalls-2-stencil | 32 | 0.4323 | 0.4783 |

## Completed-view wall measurements

Separate CPU wall intervals for the same frozen views, ending after the normal Vulkan submission, presentation call and graphics-fence wait. They include HUD work and observer end serialization, exclude simulation before RenderView and display scan-out, and add no synchronization. These CPU-device intervals are not hardware-GPU time or game FPS.

| Case | Frames | Median ms | p95 ms |
| --- | ---: | ---: | ---: |
| timing-entryway-1-depth | 32 | 75.0710 | 80.7038 |
| timing-entryway-1-off | 32 | 60.7444 | 64.6444 |
| timing-entryway-1-original | 32 | 11.5274 | 24.2529 |
| timing-entryway-1-stencil | 32 | 70.5079 | 72.5763 |
| timing-entryway-2-depth | 32 | 75.1263 | 80.4521 |
| timing-entryway-2-off | 32 | 55.8581 | 56.3975 |
| timing-entryway-2-original | 32 | 11.6369 | 11.9036 |
| timing-entryway-2-stencil | 32 | 70.0023 | 75.6220 |
| timing-underhalls-1-depth | 32 | 75.7883 | 81.3100 |
| timing-underhalls-1-off | 32 | 60.4846 | 64.6702 |
| timing-underhalls-1-original | 32 | 11.1095 | 14.9717 |
| timing-underhalls-1-stencil | 32 | 78.9053 | 81.3873 |
| timing-underhalls-2-depth | 32 | 75.3680 | 82.1929 |
| timing-underhalls-2-off | 32 | 60.2067 | 61.5049 |
| timing-underhalls-2-original | 32 | 11.0424 | 11.3293 |
| timing-underhalls-2-stencil | 32 | 79.4567 | 87.2167 |

Complete frames, raw observations, process receipts and adverse logs remain in the corresponding Actions artifact. Selected unchanged keyframes and logs are retained here. The physical-GPU stop remains in force.
