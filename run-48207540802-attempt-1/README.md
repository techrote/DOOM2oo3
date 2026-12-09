# Doom2OO3 native visual comparisons

Source: `1dd5a78ac36a80b8203076237834939786061c96`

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
| timing-entryway-1-depth | 32 | 0.3535 | 0.4252 |
| timing-entryway-1-off | 32 | 0.3773 | 0.5122 |
| timing-entryway-1-original | 32 | 0.1622 | 0.1919 |
| timing-entryway-1-stencil | 32 | 0.3732 | 0.4601 |
| timing-entryway-2-depth | 32 | 0.3694 | 0.4279 |
| timing-entryway-2-off | 32 | 0.2505 | 0.3102 |
| timing-entryway-2-original | 32 | 0.1577 | 0.1995 |
| timing-entryway-2-stencil | 32 | 0.4591 | 0.5092 |
| timing-underhalls-1-depth | 32 | 0.3446 | 0.4504 |
| timing-underhalls-1-off | 32 | 0.2477 | 0.3448 |
| timing-underhalls-1-original | 32 | 0.1460 | 0.1641 |
| timing-underhalls-1-stencil | 32 | 0.4109 | 0.4453 |
| timing-underhalls-2-depth | 32 | 0.3301 | 0.4011 |
| timing-underhalls-2-off | 32 | 0.2873 | 0.3150 |
| timing-underhalls-2-original | 32 | 0.1369 | 0.1650 |
| timing-underhalls-2-stencil | 32 | 0.3703 | 0.5144 |

## Completed-view wall measurements

Separate CPU wall intervals for the same frozen views, ending after the normal Vulkan submission, presentation call and graphics-fence wait. They include HUD work and observer end serialization, exclude simulation before RenderView and display scan-out, and add no synchronization. These CPU-device intervals are not hardware-GPU time or game FPS.

| Case | Frames | Median ms | p95 ms |
| --- | ---: | ---: | ---: |
| timing-entryway-1-depth | 32 | 70.7193 | 73.8260 |
| timing-entryway-1-off | 32 | 60.2102 | 64.4464 |
| timing-entryway-1-original | 32 | 11.4914 | 11.7610 |
| timing-entryway-1-stencil | 32 | 68.0702 | 70.5545 |
| timing-entryway-2-depth | 32 | 73.1121 | 81.5430 |
| timing-entryway-2-off | 32 | 54.8277 | 62.9350 |
| timing-entryway-2-original | 32 | 11.5103 | 22.2086 |
| timing-entryway-2-stencil | 32 | 69.7854 | 71.6263 |
| timing-underhalls-1-depth | 32 | 79.8387 | 82.3397 |
| timing-underhalls-1-off | 32 | 57.9554 | 63.7472 |
| timing-underhalls-1-original | 32 | 23.4558 | 24.3246 |
| timing-underhalls-1-stencil | 32 | 77.9169 | 84.3285 |
| timing-underhalls-2-depth | 32 | 78.6338 | 85.2999 |
| timing-underhalls-2-off | 32 | 61.9301 | 65.2814 |
| timing-underhalls-2-original | 32 | 10.9870 | 23.4238 |
| timing-underhalls-2-stencil | 32 | 77.3255 | 85.2836 |

Complete frames, raw observations, process receipts and adverse logs remain in the corresponding Actions artifact. Selected unchanged keyframes and logs are retained here. The physical-GPU stop remains in force.
