# Native material review — 9b6d2b3

This is an evidence-only snapshot for source `9b6d2b3fad3af63a522fbefee589c1ef1942d6ab`. Do not merge this
tree into the implementation. It records actual software-Vulkan material
results and a separate failed ambient reader. It makes no physical-GPU or
owner-acceptance claim.

## Results actually observed

The original profile matches all **13,956 decompressed PNG/GLDEFS payloads**
against baseline `844b06b7`: 2,309 normal and 4,669 sprite payloads for each
of Doom II and DBP50, with no additions, omissions or changed payloads.
ZIP timestamps are excluded from that comparison.
[Original-profile receipt](https://github.com/techrote/DOOM2oo3/blob/6f247ff101c4e65183958ace630e70c8cb00e25b/run-48213681700-attempt-1/timings/original-profile-comparison.json).

Selected and master self-emission controls each change **10,760 pixels**
(7,715 by more than two channel values, maximum change 77). Both restore
exactly, and the unrelated floor has zero changed pixels. Four default
frames and all 128 sequence frames completed; the five phases contain
23/23/22/23/37 frames.
[Native emission receipt](https://github.com/techrote/DOOM2oo3/blob/c93c53c3e2232052c5449aa0e2f97e137bfcc1ea/run-48213681700-attempt-1/materials/emission-qualification.json).

The animated-material fixture also passes all 128 native frames. The ON/OFF/
restored phases contain 21/23/84 frames, with all four LAVA and both FIREBLU
source frames present in each phase. Every matched animation state restores
exactly; the unrelated ceiling is unchanged. Independent floor regions
change 3,317–3,627 pixels by more than two channel values; wall regions
change 9,888 or 13,522. This native fixture covers those two families only;
other fire families have source-mask checks.
[Native animation receipt](https://github.com/techrote/DOOM2oo3/blob/c93c53c3e2232052c5449aa0e2f97e137bfcc1ea/run-48213681700-attempt-1/animation/animation-qualification.json).

## Actual original-map views at fill 0.65

The original-map report is PASS, with 623 common gameplay tics and zero
mismatches in the sampled player/actor state. The submitted fill is
0.649999976 and specular fill 0.349999994. The Factory sky's 7,200-pixel region
matches original presentation exactly.
[Original-map report](https://github.com/techrote/DOOM2oo3/blob/6f247ff101c4e65183958ace630e70c8cb00e25b/run-48213681700-attempt-1/report.json).

- **Entryway:** original wall and step artwork and the foreground actor remain
  recognizable; the local material response is stronger and step detail is
  readable. [Comparison image](https://raw.githubusercontent.com/techrote/DOOM2oo3/6f247ff101c4e65183958ace630e70c8cb00e25b/run-48213681700-attempt-1/stills/entryway-comparison.png).
- **Underhalls:** original monitor colours and fixture shapes remain, with
  clearer lamp bevel and metal response. The back-left actor and corner are
  still dark. [Comparison image](https://raw.githubusercontent.com/techrote/DOOM2oo3/6f247ff101c4e65183958ace630e70c8cb00e25b/run-48213681700-attempt-1/stills/underhalls-comparison.png).
- **The Factory:** courtyard texels remain readable and the fiery sky is
  restored. The large right exterior wall remains substantially darker than
  original. This camera requests Depth but records active mode 0, so it supplies
  no active Depth-shadow evidence. [Comparison image](https://raw.githubusercontent.com/techrote/DOOM2oo3/6f247ff101c4e65183958ace630e70c8cb00e25b/run-48213681700-attempt-1/stills/factory-comparison.png).

These are visual observations, not owner appearance acceptance. The dark
corner and exterior are retained limitations.

## Ambient failure and exact state reanalysis

The original ambient report remains **INCOMPLETE**. Its nine processes each
completed two native frames, but the reader incorrectly demanded that a
`wait 8; pause` console sequence stop level time by tic 12.

The unchanged raw observations instead show **level tic 18 in all 18 frames**,
with game tics advancing by 4–5. The ordinary pause worked. Independent
JavaScript reanalysis of the existing six-decimal state normalization finds
all five submitted-state groups equal within each pair and across the three
fills on each map. The counts per frame are:

| Scene | Materials | Pipelines | Sprites | Actors | Lights |
| --- | ---: | ---: | ---: | ---: | ---: |
| Entryway | 56 | 56 | 8 | 8 | 15 |
| Underhalls | 27 | 27 | 15 | 15 | 11 |
| Factory | 126 | 126 | 32 | 31 | 79 |

[Failed native ambient report](https://github.com/techrote/DOOM2oo3/blob/c93c53c3e2232052c5449aa0e2f97e137bfcc1ea/run-48213681700-attempt-1/ambient/ambient-comparison.json)
and [unchanged raw clock summary](https://github.com/techrote/DOOM2oo3/blob/13d735cb82593055653efb90b9f6a0135d4e2386/run-48215857018-attempt-1/raw-frame-summary.json)
remain available. Reader correction `9f5e9a83` removes only the unsupported
deadline, retaining the post-camera minimum, stopped level time, advancing
game tics and full light/material signatures.

No renderer was run for this review. The original Factory reference was
never executed after the old gate failed, so the state reanalysis is **not**
a complete ten-image ambient comparison. The new cumulative native run must
complete that reference and all strict gates. The whole focused job also
remains failed; individual material passes do not replace its other gates.

Full source, image, native-report and input identities are in
[material-native-review.json](material-native-review.json).
