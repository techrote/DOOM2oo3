# Doom2OO3 native visual comparisons

Source: `c8da081c6fd121dbf7638d66bb9c460f709c4436`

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

[Play matched preview](matched/entryway-roam-matched.mp4) — 40 paired frames; native active shadow modes [0, 2] (0 Off, 2 Depth).

### Entryway Door

![entryway-door matched native views](matched/entryway-door-matched.png)

[Play matched preview](matched/entryway-door-matched.mp4) — 47 paired frames; native active shadow modes [0] (0 Off, 2 Depth).

### Underhalls Switch

![underhalls-switch matched native views](matched/underhalls-switch-matched.png)

[Play matched preview](matched/underhalls-switch-matched.mp4) — 52 paired frames; native active shadow modes [0] (0 Off, 2 Depth).

### Factory Roam

![factory-roam matched native views](matched/factory-roam-matched.png)

[Play matched preview](matched/factory-roam-matched.mp4) — 28 paired frames; native active shadow modes [0] (0 Off, 2 Depth).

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
| timing-entryway-1-depth | 32 | 0.3774 | 0.3984 |
| timing-entryway-1-off | 32 | 0.3432 | 0.4091 |
| timing-entryway-1-original | 32 | 0.1288 | 0.1974 |
| timing-entryway-1-stencil | 32 | 0.4615 | 0.5013 |
| timing-entryway-2-depth | 32 | 0.3738 | 0.4512 |
| timing-entryway-2-off | 32 | 0.3453 | 0.3660 |
| timing-entryway-2-original | 32 | 0.1826 | 0.2404 |
| timing-entryway-2-stencil | 32 | 0.4771 | 0.5211 |
| timing-underhalls-1-depth | 32 | 0.3221 | 0.3479 |
| timing-underhalls-1-off | 32 | 0.2940 | 0.3300 |
| timing-underhalls-1-original | 32 | 0.1555 | 0.1775 |
| timing-underhalls-1-stencil | 32 | 0.3863 | 0.4194 |
| timing-underhalls-2-depth | 32 | 0.3068 | 0.3292 |
| timing-underhalls-2-off | 32 | 0.2883 | 0.3237 |
| timing-underhalls-2-original | 32 | 0.1288 | 0.1646 |
| timing-underhalls-2-stencil | 32 | 0.3592 | 0.3798 |

## Completed-view wall measurements

Separate CPU wall intervals for the same frozen views, ending after the normal Vulkan submission, presentation call and graphics-fence wait. They include HUD work and observer end serialization, exclude simulation before RenderView and display scan-out, and add no synchronization. These CPU-device intervals are not hardware-GPU time or game FPS.

| Case | Frames | Median ms | p95 ms |
| --- | ---: | ---: | ---: |
| timing-entryway-1-depth | 32 | 70.1194 | 74.3391 |
| timing-entryway-1-off | 32 | 54.1124 | 62.0989 |
| timing-entryway-1-original | 32 | 9.0471 | 9.2700 |
| timing-entryway-1-stencil | 32 | 64.9354 | 74.7080 |
| timing-entryway-2-depth | 32 | 68.9221 | 71.0268 |
| timing-entryway-2-off | 32 | 52.3651 | 53.2013 |
| timing-entryway-2-original | 32 | 9.7759 | 15.4262 |
| timing-entryway-2-stencil | 32 | 69.2438 | 72.3860 |
| timing-underhalls-1-depth | 32 | 74.9189 | 80.3591 |
| timing-underhalls-1-off | 32 | 56.2254 | 59.6294 |
| timing-underhalls-1-original | 32 | 8.8513 | 9.1588 |
| timing-underhalls-1-stencil | 32 | 77.1842 | 84.5671 |
| timing-underhalls-2-depth | 32 | 69.4424 | 70.9872 |
| timing-underhalls-2-off | 32 | 54.7015 | 65.9311 |
| timing-underhalls-2-original | 32 | 12.6715 | 13.0142 |
| timing-underhalls-2-stencil | 32 | 71.0107 | 76.7191 |

Complete frames, raw observations, process receipts and adverse logs remain in the corresponding Actions artifact. Selected unchanged keyframes and logs are retained here. The physical-GPU stop remains in force.
