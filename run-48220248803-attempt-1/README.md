# Focused native evidence

Source: `c8da081c6fd121dbf7638d66bb9c460f709c4436`

Physical GPU acceptance: **pending**. Completed components do not erase a failed containing attempt. Exact outcomes and unchanged file hashes are in [publication.json](publication.json).

| Component | Native outcome | Receipt |
| --- | --- | --- |
| Presented flashlight and caster lifecycle | PASS | [report](flashlight/manifest.json) |
| Material emission and restoration | PASS_SOFTWARE_VULKAN_ONLY | [report](materials/emission-qualification.json) |
| Lava and fire animation | PASS_SOFTWARE_VULKAN_ONLY | [report](animation/animation-qualification.json) |
| Active core Vulkan validation | PASS_CORE_VALIDATION_SOFTWARE_ONLY | [report](validation/validation-qualification.json) |
| Save/load and map ownership | PASS_SOFTWARE_VULKAN_ONLY | [report](lifecycle/lifecycle-qualification.json) |
| Sampler, shadow-mode and resize lifecycle | PASS_CORE_VALIDATION_SOFTWARE_ONLY | [report](resources/resource-lifecycle-qualification.json) |
| Matched ambient alternatives | COMPLETE_SOFTWARE_VULKAN_COMPARISON | [report](ambient/ambient-comparison.json) |
| Nonshipping aperture experiment | PASS_EXPERIMENT_SOFTWARE_ONLY | [report](aperture/aperture-experiment.json) |

## Native visual comparisons

Comparison sheets add labels and may resize panes for review. Underlying native PNGs are retained unchanged. The GIF uses a fixed preview rate, not real-time playback or frame-time measurement.

### Entryway ambient fill

![Native ambient alternatives](ambient/stills/entryway-ambient.png)

### Factory ambient fill

![Native ambient alternatives](ambient/stills/factory-ambient.png)

### Underhalls ambient fill

![Native ambient alternatives](ambient/stills/underhalls-ambient.png)

### Ordinary resource changes

![Native filter, shadow and resize phases](resources/resource-lifecycle.png)

### Presented flashlight motion

![Sampled native flashlight motion](flashlight/motion/motion-preview.gif)

All native frames, raw state and adverse logs remain in the corresponding Actions artifact. Sparse keyframes and the explicitly selected comparison sheets are retained here. No game input, material pack or fixture PK3 is included.
