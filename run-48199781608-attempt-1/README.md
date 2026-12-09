# Doom2OO3 native visual comparisons

Source: `d6abd7c054d8217a5439d55ae247d8b8ca92b765`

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
| timing-entryway-1-depth | 32 | 0.2589 | 0.2950 |
| timing-entryway-1-off | 32 | 0.2486 | 0.3051 |
| timing-entryway-1-original | 32 | 0.1196 | 0.1367 |
| timing-entryway-1-stencil | 32 | 0.3261 | 0.3491 |
| timing-entryway-2-depth | 32 | 0.2690 | 0.3227 |
| timing-entryway-2-off | 32 | 0.2471 | 0.4003 |
| timing-entryway-2-original | 32 | 0.1160 | 0.1714 |
| timing-entryway-2-stencil | 32 | 0.4006 | 0.4346 |
| timing-underhalls-1-depth | 32 | 0.2401 | 0.3175 |
| timing-underhalls-1-off | 32 | 0.1962 | 0.2265 |
| timing-underhalls-1-original | 32 | 0.1336 | 0.1594 |
| timing-underhalls-1-stencil | 32 | 0.2557 | 0.2948 |
| timing-underhalls-2-depth | 32 | 0.2058 | 0.2809 |
| timing-underhalls-2-off | 32 | 0.2008 | 0.2469 |
| timing-underhalls-2-original | 32 | 0.1358 | 0.1632 |
| timing-underhalls-2-stencil | 32 | 0.2860 | 0.3666 |

## Retained failures

This attempt contains **6 failed checks**. Completed subcases do not make the complete attempt pass. All failure details, including any cases omitted from this short list, remain in report.json.

- factory-original: Factory sky did not use its unlit pipeline effect
- factory-depth: Factory sky did not use its unlit pipeline effect
- entryway-roam-depth: Engine returned -11; see entryway-roam-depth.log
- entryway-door-depth: Engine returned -11; see entryway-door-depth.log
- underhalls-switch-depth: Engine returned -11; see underhalls-switch-depth.log
- factory-roam-depth: Engine returned -11; see factory-roam-depth.log

Complete frames, raw observations, process receipts and adverse logs remain in the corresponding Actions artifact. Selected unchanged keyframes and logs are retained here. The physical-GPU stop remains in force.
