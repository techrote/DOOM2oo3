# Doom2OO3 native visual comparisons

Source: `9b6d2b3fad3af63a522fbefee589c1ef1942d6ab`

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

[Play matched preview](matched/entryway-roam-matched.mp4) — 23 paired frames; native active shadow modes [0, 2] (0 Off, 2 Depth).

### Entryway Door

![entryway-door matched native views](matched/entryway-door-matched.png)

[Play matched preview](matched/entryway-door-matched.mp4) — 40 paired frames; native active shadow modes [0] (0 Off, 2 Depth).

### Underhalls Switch

![underhalls-switch matched native views](matched/underhalls-switch-matched.png)

[Play matched preview](matched/underhalls-switch-matched.mp4) — 44 paired frames; native active shadow modes [0] (0 Off, 2 Depth).

### Factory Roam

![factory-roam matched native views](matched/factory-roam-matched.png)

[Play matched preview](matched/factory-roam-matched.mp4) — 29 paired frames; native active shadow modes [0] (0 Off, 2 Depth).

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
| timing-entryway-1-depth | 32 | 0.3519 | 0.3921 |
| timing-entryway-1-off | 32 | 0.2723 | 0.3425 |
| timing-entryway-1-original | 32 | 0.1559 | 0.1794 |
| timing-entryway-1-stencil | 32 | 0.3861 | 0.4480 |
| timing-entryway-2-depth | 32 | 0.3977 | 0.4471 |
| timing-entryway-2-off | 32 | 0.3938 | 0.5766 |
| timing-entryway-2-original | 32 | 0.1610 | 0.1773 |
| timing-entryway-2-stencil | 32 | 0.4967 | 0.6291 |
| timing-underhalls-1-depth | 32 | 0.3857 | 0.5377 |
| timing-underhalls-1-off | 32 | 0.3536 | 0.3988 |
| timing-underhalls-1-original | 32 | 0.1113 | 0.1322 |
| timing-underhalls-1-stencil | 32 | 0.4319 | 0.4773 |
| timing-underhalls-2-depth | 32 | 0.3873 | 0.4216 |
| timing-underhalls-2-off | 32 | 0.3029 | 0.3753 |
| timing-underhalls-2-original | 32 | 0.1517 | 0.1785 |
| timing-underhalls-2-stencil | 32 | 0.4551 | 0.4753 |

## Completed-view wall measurements

Separate CPU wall intervals for the same frozen views, ending after the normal Vulkan submission, presentation call and graphics-fence wait. They include HUD work and observer end serialization, exclude simulation before RenderView and display scan-out, and add no synchronization. These CPU-device intervals are not hardware-GPU time or game FPS.

| Case | Frames | Median ms | p95 ms |
| --- | ---: | ---: | ---: |
| timing-entryway-1-depth | 32 | 70.5030 | 76.6773 |
| timing-entryway-1-off | 32 | 61.0975 | 62.8109 |
| timing-entryway-1-original | 32 | 24.2607 | 26.9818 |
| timing-entryway-1-stencil | 32 | 76.9652 | 80.5684 |
| timing-entryway-2-depth | 32 | 75.5266 | 79.3583 |
| timing-entryway-2-off | 32 | 57.7675 | 63.2665 |
| timing-entryway-2-original | 32 | 11.6064 | 11.8665 |
| timing-entryway-2-stencil | 32 | 70.6585 | 79.6370 |
| timing-underhalls-1-depth | 32 | 80.0466 | 83.2693 |
| timing-underhalls-1-off | 32 | 61.0936 | 68.9816 |
| timing-underhalls-1-original | 32 | 11.1271 | 11.5068 |
| timing-underhalls-1-stencil | 32 | 80.6692 | 91.3620 |
| timing-underhalls-2-depth | 32 | 77.0139 | 78.1778 |
| timing-underhalls-2-off | 32 | 65.7741 | 68.3515 |
| timing-underhalls-2-original | 32 | 11.2110 | 11.5750 |
| timing-underhalls-2-stencil | 32 | 80.2118 | 81.6865 |

Complete frames, raw observations, process receipts and adverse logs remain in the corresponding Actions artifact. Selected unchanged keyframes and logs are retained here. The physical-GPU stop remains in force.
