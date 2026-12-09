# Native sampler, shadow-mode and window lifecycle check

`capture_resource_lifecycle.py` exercises ordinary user controls in one bounded
software Vulkan process with the real Khronos core-validation layer active.
It changes global texture filtering from 0 to 6 and back, cycles Off, Stencil,
and Depth shadows, resizes the window from 640 × 480 to 800 × 600 and back,
then restores Stencil and Off. Each adjacent phase changes one setting.

The existing static flashlight room uses the owner's `COMPSTA1` wall and its
generated PBR maps. This makes the normal PBR shader consume the fixed BRDF
lookup descriptor while filter changes retire and replace material descriptors
and hardware samplers. Increased repetition makes the original wall minify so
the filtering change has a visible positive control. No artwork is replaced or
included in public evidence.

The checker requires all nine phases, at least two completed frames per phase,
the actual PBR shader route, the expected immutable albedo sampler arguments,
three distinct live bindless owner generations for filter 0/6/0, and advancing
allocation/retirement counters. Explicit auxiliary-map sampling must remain
unchanged. The material owner remains stable through shadow and size changes;
unrelated texture/probe epochs and resource-map identity must also remain
stable. Descriptor failures, invalid retirements, duplicate activations, missing
frames, or Vulkan validation errors fail the check.

Every native PNG must match its recorded dimensions. Static pixels must remain
identical within each phase, and returning to the same settings must restore
the exact 640 × 480 RGB image. Filtering, Stencil and Depth each need a visible
positive image effect. The checker also verifies that the presented flashlight
pose continues to match the static camera throughout the transitions.

The process is limited to 120 seconds plus bounded cleanup, 96 recorded frames,
and the existing 16 MiB observation cap. It does not raise recorder limits or
change renderer behavior. Its owner receipt is the existing dynamic bindless
index/generation/epoch/span; the observer does not expose fixed-slot or individual
framebuffer-handle identities. Synchronization validation is requested, while
actual activation is positively established for the core layer and engine debug
messenger. This is resource and image evidence, not a performance sample or
physical-GPU acceptance. Native execution remains pending until an exact-source
Actions artifact supplies the result.

```sh
python3 tools/doom2_showcase/capture_resource_lifecycle.py \
  --engine build/runtime/vkdoom --source-sha "$SOURCE_SHA" \
  --iwad build/input/doom2.wad --addons build/capture-addons \
  --out build/evidence-focused/resources
```

The harness selects a single explicit lavapipe ICD, uses a fresh configuration
and application cache, and creates a 1024 × 768 Xvfb display when no display is
present. CI may also supply an Xvfb display at least 800 × 600. It preserves raw
renderer observations, every PNG, native logs, command inputs and process status
on failure. The source-only fixture is temporary. The compact outcome is
`resource-lifecycle-qualification.json`; `resource-lifecycle.png` shows the nine
phases. The historical PR #215 physical flashlight stop remains **HOLD**.
