# Original and Enhanced gameplay at the same game tic

Renderer: `08d53a2dfa401cc34306774b61361c7d378fbe7f`. Preview helper: `3381531a62e6bf0455b8e77e90baf26f80a3d950`.

These are actual native original-map frames from software Vulkan. The left pane is Original and the right pane Enhanced, with Depth selected. Both captures use whole-tic presentation, identical inputs and the same recorded game tic. Image panes are unchanged; labels are added above them.

The four clips contain **138 paired native frames**, encoded at a fixed **10 FPS preview rate**. Shared image tics are unevenly spaced; this is neither real-time playback nor a frame-time measurement. All underlying eight sequences contain 96 native frames. Their separate gameplay comparison covers 626 common recorded tics with no player or sorted monster/shootable-actor state differences. This uses imported classic input under current engine rules, not vanilla demo synchronization.

The original capture report remains **FAIL** because its Factory sky predicate rejected the actual untextured sky cap in both presentations. These derived previews do not change that report. Physical flashlight correction and owner acceptance remain **unestablished**.

| Scenario | Paired frames | Active shadow modes in Enhanced |
| --- | ---: | --- |
| Entryway movement and combat |27|Off and Depth|
| Entryway door |41|Off|
| Underhalls switch |43|Off|
| Factory architecture |27|Off|

Depth selection does not imply a shadow is rendered when no eligible caster is present. The original source textures remain; the darker Enhanced Factory view is retained as evidence for the subsequent ambient-fill comparison.

## Entryway Roam

![Native matched views](entryway-roam-matched.png)

[Play matched native preview](entryway-roam-matched.mp4)

## Entryway Door

![Native matched views](entryway-door-matched.png)

[Play matched native preview](entryway-door-matched.mp4)

## Underhalls Switch

![Native matched views](underhalls-switch-matched.png)

[Play matched native preview](underhalls-switch-matched.mp4)

## Factory Roam

![Native matched views](factory-roam-matched.png)

[Play matched native preview](factory-roam-matched.mp4)

[Frame-by-frame provenance, input artifact and output hashes](matched-motion.json). [Original complete report and separate sequences](https://github.com/techrote/DOOM2oo3/tree/evidence/dynamic-lighting-003/08d53a2dfa401cc34306774b61361c7d378fbe7f/run-48203775196-attempt-1).
