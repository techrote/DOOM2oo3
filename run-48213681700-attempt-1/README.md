# Focused native evidence

Source: `9b6d2b3fad3af63a522fbefee589c1ef1942d6ab`

Physical GPU acceptance: **pending**. Completed components do not erase a failed containing attempt. Exact outcomes and unchanged file hashes are in [publication.json](publication.json).

| Component | Native outcome | Receipt |
| --- | --- | --- |
| Presented flashlight and caster lifecycle | PASS | [report](flashlight/manifest.json) |
| Material emission and restoration | PASS_SOFTWARE_VULKAN_ONLY | [report](materials/emission-qualification.json) |
| Lava and fire animation | PASS_SOFTWARE_VULKAN_ONLY | [report](animation/animation-qualification.json) |
| Active core Vulkan validation | PASS_CORE_VALIDATION_SOFTWARE_ONLY | [report](validation/validation-qualification.json) |
| Save/load and map ownership | PASS_SOFTWARE_VULKAN_ONLY | [report](lifecycle/lifecycle-qualification.json) |
| Sampler, shadow-mode and resize lifecycle | FAIL | [report](resources/resource-lifecycle-qualification.json) |
| Matched ambient alternatives | INCOMPLETE | [report](ambient/ambient-comparison.json) |
| Nonshipping aperture experiment | FAIL | [report](aperture/aperture-experiment.json) |

## Native visual comparisons

Comparison sheets add labels and may resize panes for review. Underlying native PNGs are retained unchanged. The GIF uses a fixed preview rate, not real-time playback or frame-time measurement.

### Presented flashlight motion

![Sampled native flashlight motion](flashlight/motion/motion-preview.gif)

All native frames, raw state and adverse logs remain in the corresponding Actions artifact. Sparse keyframes and the explicitly selected comparison sheets are retained here. No game input, material pack or fixture PK3 is included.
