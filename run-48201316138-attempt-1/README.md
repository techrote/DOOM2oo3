# Doom2OO3 native visual comparisons

Source: `12b99114e3ce13e4c9cc12c312d5f61a69d3ff01`

Capture status: **FAIL**. Physical GPU acceptance: **pending**.

These are unchanged native captures of the original maps. Completed comparisons and rejected attempts are distinguished in [report.json](report.json). No IWAD, derived material pack or fixture package is included.

## Completed still captures

Each sheet labels its actual presentation modes. The report records the camera, resolution, requested/active shadow mode and device for every case.

### Corridor

![Corridor native comparison](stills/corridor-comparison.png)

### Entryway

![Entryway native comparison](stills/entryway-comparison.png)

### Underhalls

![Underhalls native comparison](stills/underhalls-comparison.png)

## Native motion sequences

These MP4s play completed native frames in order at a fixed 20 FPS preview rate. They show gameplay and visual changes; they are not real-time performance recordings. Original and enhanced inputs are identical within each paired scenario.

- [entryway door original](motion/entryway-door-original.mp4)
- [entryway roam original](motion/entryway-roam-original.mp4)
- [factory roam original](motion/factory-roam-original.mp4)
- [underhalls switch original](motion/underhalls-switch-original.mp4)

## Matched CPU-work measurements

Frozen cameras, unlayered software Vulkan, fresh per-case application caches and two reversed mode orders. The driver-global cache is uncontrolled. Values cover CPU RenderView work and exclude later finish/presentation; they are not hardware-GPU frame times or display FPS. Raw samples are in [timings/summary.json](timings/summary.json).

| Case | Frames | Median ms | p95 ms |
| --- | ---: | ---: | ---: |
| timing-entryway-1-depth | 32 | 0.4704 | 0.5041 |
| timing-entryway-1-off | 32 | 0.4092 | 0.4524 |
| timing-entryway-1-original | 32 | 0.2060 | 0.2377 |
| timing-entryway-1-stencil | 32 | 0.5319 | 0.5888 |
| timing-entryway-2-depth | 32 | 0.4578 | 0.4825 |
| timing-entryway-2-off | 32 | 0.4254 | 0.4665 |
| timing-entryway-2-original | 32 | 0.2569 | 0.3851 |
| timing-entryway-2-stencil | 32 | 0.5399 | 0.6089 |
| timing-underhalls-1-depth | 32 | 0.3654 | 0.4334 |
| timing-underhalls-1-off | 32 | 0.3576 | 0.3879 |
| timing-underhalls-1-original | 32 | 0.2265 | 0.2613 |
| timing-underhalls-1-stencil | 32 | 0.4533 | 0.5126 |
| timing-underhalls-2-depth | 32 | 0.3396 | 0.3810 |
| timing-underhalls-2-off | 32 | 0.3632 | 0.4970 |
| timing-underhalls-2-original | 32 | 0.1745 | 0.2184 |
| timing-underhalls-2-stencil | 32 | 0.4656 | 0.4931 |

## Completed-view wall measurements

Separate CPU wall intervals for the same frozen views, ending after the normal Vulkan submission, presentation call and graphics-fence wait. They include HUD work and observer end serialization, exclude simulation before RenderView and display scan-out, and add no synchronization. These CPU-device intervals are not hardware-GPU time or game FPS.

| Case | Frames | Median ms | p95 ms |
| --- | ---: | ---: | ---: |
| timing-entryway-1-depth | 32 | 74.9543 | 75.6210 |
| timing-entryway-1-off | 32 | 57.2723 | 62.9255 |
| timing-entryway-1-original | 32 | 12.0920 | 26.8812 |
| timing-entryway-1-stencil | 32 | 72.2812 | 72.8379 |
| timing-entryway-2-depth | 32 | 74.8865 | 79.9183 |
| timing-entryway-2-off | 32 | 59.1503 | 60.2606 |
| timing-entryway-2-original | 32 | 24.3520 | 30.9715 |
| timing-entryway-2-stencil | 32 | 72.7619 | 73.7787 |
| timing-underhalls-1-depth | 32 | 77.8163 | 78.8953 |
| timing-underhalls-1-off | 32 | 62.6420 | 64.3610 |
| timing-underhalls-1-original | 32 | 12.0861 | 12.6497 |
| timing-underhalls-1-stencil | 32 | 82.3151 | 96.6257 |
| timing-underhalls-2-depth | 32 | 76.9189 | 82.8089 |
| timing-underhalls-2-off | 32 | 66.6944 | 73.2908 |
| timing-underhalls-2-original | 32 | 11.3401 | 12.9861 |
| timing-underhalls-2-stencil | 32 | 81.1671 | 82.8495 |

## Retained failures

This attempt contains **6 failed checks**. Completed subcases do not make the complete attempt pass. All failure details, including any cases omitted from this short list, remain in report.json.

- factory-original: Factory sky did not use its unlit pipeline effect
- factory-depth: Factory sky did not use its unlit pipeline effect
- entryway-roam-depth: Engine returned -11; see entryway-roam-depth.log
- entryway-door-depth: Engine returned -11; see entryway-door-depth.log
- underhalls-switch-depth: Engine returned -11; see underhalls-switch-depth.log
- factory-roam-depth: Engine returned -11; see factory-roam-depth.log

Complete frames, raw observations, process receipts and adverse logs remain in the corresponding Actions artifact. Selected unchanged keyframes and logs are retained here. The physical-GPU stop remains in force.
