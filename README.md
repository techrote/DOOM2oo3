# Material and ambient native review — 4f349875

Source: `4f3498758848afb309c7513375b65bc800cf912f`. Evidence only: do not merge this tree into the
implementation. This review performs no new renderer executions.

## Controlled ambient comparison is complete

The actual native report is **COMPLETE_SOFTWARE_VULKAN_COMPARISON**, with
zero failures. All ten captures completed: fill 0.35/0.50/0.65 on Entryway,
Underhalls and The Factory, plus a new original Factory reference.

Each capture retained two native frames at level tic 18 while game tics
advanced. Across all three fills, each scene holds its camera, shader and
material settings, actor/sprite state and full dynamic-light signatures
constant. The same signatures are stable between each capture's two frames.
Requested and active shadows are Off throughout. All source albedo samplers
are verified nearest. Factory's 7,200-pixel sky region matches the original
reference exactly at all three values.

[Actual ambient report](https://github.com/techrote/DOOM2oo3/blob/3929d71c9ba41d4bfb4d754108524692c1a04193/run-48216528240-attempt-1/ambient/ambient-comparison.json).

The prior failures remain preserved: `1dd5a78` caught a real pickup-light
pulse-phase mismatch, and `9b6d2b3` exposed an invalid reader deadline.
The current result uses the ordinary pause control and the corrected clock
predicate. It does not discard light fields or relabel either earlier run.

## Readability and visible limits

The controlled images support the chosen fresh fill 0.65, with existing saved
choices and specular fill 0.35 preserved.

| Fixed region | Pixels with maximum RGB≤8 at 0.35 | At 0.65 |
| --- | ---: | ---: |
| Entryway left wall |73.76%|55.56%|
| Underhalls left corner |91.37%|75.01%|
| Factory courtyard |78.41%|36.99%|

These percentages describe encoded pixels. They are not calibrated scene
luminance, renderer performance or an appearance acceptance score.

- **Entryway:** source step/wall detail and the actors are more readable at
  0.65; original colour relationships remain recognizable.
  [Actual comparison](https://raw.githubusercontent.com/techrote/DOOM2oo3/3929d71c9ba41d4bfb4d754108524692c1a04193/run-48216528240-attempt-1/ambient/stills/entryway-ambient.png).
- **Underhalls:** more stone and actor detail is visible while the local
  ceiling lamps and source-colour monitors retain contrast. The back-left
  corner remains dark.
  [Actual comparison](https://raw.githubusercontent.com/techrote/DOOM2oo3/3929d71c9ba41d4bfb4d754108524692c1a04193/run-48216528240-attempt-1/ambient/stills/underhalls-ambient.png).
- **The Factory:** more courtyard texels are visible and the fiery sky is
  exact. The large right building remains quite dark.
  [Actual comparison](https://raw.githubusercontent.com/techrote/DOOM2oo3/3929d71c9ba41d4bfb4d754108524692c1a04193/run-48216528240-attempt-1/ambient/stills/factory-ambient.png).

## Self-emission and animation

The selected-material and master self-emission tests both report
**PASS_SOFTWARE_VULKAN_ONLY**. Four default frames and 128 sequence frames
completed, with five phase lengths 25/24/24/24/31. Both OFF paths change
10,760 pixels, including 7,715 by more than two channel values, with maximum
change 77. Both restored images are exact; the unrelated floor changes zero
pixels. [Emission receipt](https://github.com/techrote/DOOM2oo3/blob/3929d71c9ba41d4bfb4d754108524692c1a04193/run-48216528240-attempt-1/materials/emission-qualification.json).

The animation test also reports **PASS_SOFTWARE_VULKAN_ONLY** across 128
frames. Its ON/OFF/restored phases contain 28/30/70 frames. Every LAVA1–4 and
FIREBLU1–2 source frame appears in each phase; matched states restore exactly,
and the unrelated ceiling stays unchanged. Independent floor regions change
3,317–3,627 pixels by more than two channel values, and wall regions change
9,888 or 13,522. This native fixture covers those two families; other reviewed
fire families retain source-mask evidence.
[Animation receipt](https://github.com/techrote/DOOM2oo3/blob/3929d71c9ba41d4bfb4d754108524692c1a04193/run-48216528240-attempt-1/animation/animation-qualification.json).

## Scope

These material subresults do not turn the **overall failed focused-native
job** into a pass. Other specialist gates have separate reports. Original-map
gameplay/performance and the portable Windows package also have their own
qualification.

Physical-GPU flashlight correction and owner appearance acceptance remain
unestablished. The dark corner and exterior-wall limitations are visible in
the retained images. Full clocks, signatures, region statistics, native
source/input identities and image/report hashes are in
[material-native-review.json](material-native-review.json).
