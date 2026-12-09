# Doom2OO3 native visual comparisons

Source: `08d53a2dfa401cc34306774b61361c7d378fbe7f`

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
| timing-entryway-1-depth | 32 | 0.4304 | 0.5478 |
| timing-entryway-1-off | 32 | 0.4033 | 0.6093 |
| timing-entryway-1-original | 32 | 0.1546 | 0.2445 |
| timing-entryway-1-stencil | 32 | 0.5155 | 0.5649 |
| timing-entryway-2-depth | 32 | 0.4456 | 0.4775 |
| timing-entryway-2-off | 32 | 0.3570 | 0.4018 |
| timing-entryway-2-original | 32 | 0.1678 | 0.1910 |
| timing-entryway-2-stencil | 32 | 0.4603 | 0.4900 |
| timing-underhalls-1-depth | 32 | 0.3264 | 0.3568 |
| timing-underhalls-1-off | 32 | 0.3448 | 0.3840 |
| timing-underhalls-1-original | 32 | 0.1477 | 0.1628 |
| timing-underhalls-1-stencil | 32 | 0.4344 | 0.5182 |
| timing-underhalls-2-depth | 32 | 0.3355 | 0.4405 |
| timing-underhalls-2-off | 32 | 0.3384 | 0.4741 |
| timing-underhalls-2-original | 32 | 0.1333 | 0.1486 |
| timing-underhalls-2-stencil | 32 | 0.4468 | 0.4896 |

## Completed-view wall measurements

Separate CPU wall intervals for the same frozen views, ending after the normal Vulkan submission, presentation call and graphics-fence wait. They include HUD work and observer end serialization, exclude simulation before RenderView and display scan-out, and add no synchronization. These CPU-device intervals are not hardware-GPU time or game FPS.

| Case | Frames | Median ms | p95 ms |
| --- | ---: | ---: | ---: |
| timing-entryway-1-depth | 32 | 76.5516 | 80.9277 |
| timing-entryway-1-off | 32 | 56.1065 | 61.3636 |
| timing-entryway-1-original | 32 | 11.9023 | 23.9802 |
| timing-entryway-1-stencil | 32 | 70.0002 | 71.1911 |
| timing-entryway-2-depth | 32 | 71.9293 | 73.2509 |
| timing-entryway-2-off | 32 | 57.1912 | 58.5057 |
| timing-entryway-2-original | 32 | 11.7297 | 11.9850 |
| timing-entryway-2-stencil | 32 | 70.5582 | 71.7567 |
| timing-underhalls-1-depth | 32 | 75.9468 | 81.5107 |
| timing-underhalls-1-off | 32 | 60.7540 | 67.0583 |
| timing-underhalls-1-original | 32 | 11.0483 | 11.4220 |
| timing-underhalls-1-stencil | 32 | 85.0890 | 89.1394 |
| timing-underhalls-2-depth | 32 | 80.9270 | 82.9027 |
| timing-underhalls-2-off | 32 | 64.0286 | 67.6459 |
| timing-underhalls-2-original | 32 | 10.8647 | 11.0521 |
| timing-underhalls-2-stencil | 32 | 79.4581 | 86.0163 |

## Retained failures

This attempt contains **2 failed checks**. Completed subcases do not make the complete attempt pass. All failure details, including any cases omitted from this short list, remain in report.json.

- factory-original: Factory sky did not use its unlit pipeline effect
- factory-depth: Factory sky did not use its unlit pipeline effect

Complete frames, raw observations, process receipts and adverse logs remain in the corresponding Actions artifact. Selected unchanged keyframes and logs are retained here. The physical-GPU stop remains in force.
