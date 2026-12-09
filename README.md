# Retained historical PBR startup crash diagnostics

Renderer under test throughout this branch: `193173dc952bbda06d527df20a570951cac7d026`.

These are diagnostic replays of the historical renderer on CPU lavapipe. The
three harness revisions, material-generator identities, command lines and
artifact digests are retained separately. This branch contains reports,
configuration and debugger logs. It contains no runtime, IWAD, private generated
material packages or replacement game artwork.

**The physical-GPU stop and owner-acceptance boundary remain unchanged.**
These replays neither establish physical flashlight correction nor qualify
the later candidate renderer.

## Attempts and provenance

| Attempt | Harness source | Material generator | Diagnostic interpretation |
| --- | --- | --- | --- |
| [48199781608](run-48199781608-attempt-1/cases/report.json) | `d6abd7c054d8217a5439d55ae247d8b8ca92b765` | Same `d6abd7c` checkout | All five native processes reported SIGSEGV, but GDB never completed its startup handshake. No fault stack survived. The original report's collection status was too permissive and is retained unchanged. |
| [48201316138](run-48201316138-attempt-1/cases/report.json) | `12b99114e3ce13e4c9cc12c312d5f61a69d3ff01` | Detached exact `193173dc952bbda06d527df20a570951cac7d026` | All five controls stopped under GDB with native identity, main-breakpoint readiness and actual fault stacks. |
| [48203775196](run-48203775196-attempt-1/cases/report.json) | `08d53a2dfa401cc34306774b61361c7d378fbe7f` | Detached exact `193173dc952bbda06d527df20a570951cac7d026` | Eight bounded controls isolate the PBR/startup dependency; two complete four frames and six reproduce SIGSEGV. |

The first attempt generated materials from the checked-out harness revision,
as shown by its [generation step](https://github.com/techrote/DOOM2oo3/actions/runs/48199781608/job/147948838325).
Its `SOURCE.txt` did not yet record a separate generator field. The following
attempts record the detached historical generator explicitly in `SOURCE.txt`.
Actual loaded package hashes are retained in the raw reports; they are not
inferred from a package filename.

[artifact-index.json](artifact-index.json) records each downloaded ZIP's byte
size and SHA-256, the run/job IDs, source identities, and byte counts and SHA-256
for every retained original file. All three artifact digests were verified
before extraction. Files copied from the artifacts are preserved byte for byte.
The original case outcomes are not rewritten to match later interpretation.

## What the first attempt established

The first harness used `startup-with-shell off` together with an exec wrapper.
GDB remained in startup while the program reached the map. The engine's own
crash handler then tried to attach another debugger to an already traced
process; GDB ultimately reported termination during startup. Its five cases
were correctly marked `INCOMPLETE`, but the top-level collection gate accepted
native identity alone. That top-level status is **not usable crash collection**.

The later harness enables shell startup for the wrapper, stops at `main`,
records `D2K3_GDB_STARTUP_READY`, then continues. It only accepts a real
SIGSEGV/SIGABRT stop with a retained backtrace, or four completed zero-drop
frames. The original failed logs and permissive report remain in the first
attempt directory.

## Retained fault and initial controls

The second attempt reproduces the fault with:

- Depth shadows and the visible weapon.
- The weapon hidden.
- Flashlight shadows disabled.
- The timing observer in place of the full state observer.
- Sector-only viewmodel lighting.

The fault occurs in an `llvmpipe` worker executing anonymous JIT code. In the
[baseline log](run-48201316138-attempt-1/cases/state-depth-weapon/gdb.log),
the instruction at `0x7ffff3fd4319` reads through `rcx=0`. The main thread is
concurrently creating a texture image view through
`VkMaterial::GetDescriptorEntry`. This localizes the observed fault to shader
execution; it does not by itself distinguish invalid application descriptors
from a driver defect.

## Material and startup controls

The third attempt keeps the renderer and material generator at the exact
historical source. Each subrun is bounded to 60 seconds and requests four
completed observed frames after four warmup frames.

| Control | Actual result |
| --- | --- |
| All PBR packages, classic input startup | SIGSEGV retained under GDB |
| World PBR omitted, sprite PBR retained | SIGSEGV retained under GDB |
| Sprite PBR omitted, world PBR retained | SIGSEGV retained under GDB |
| Both PBR packages omitted | Four completed frames, zero dropped observer records |
| World and sprite relief disabled | SIGSEGV retained under GDB |
| Asynchronous texture loading disabled | SIGSEGV retained under GDB |
| Ordinary `+map MAP01` startup with all PBR packages | Four completed frames, zero dropped observer records |
| Baseline with actual Khronos core validation | Layer and debug messenger active; zero VUID/error lines; SIGSEGV retained under GDB |

See the [raw third report](run-48203775196-attempt-1/cases/report.json) and each
case's `invocation.json`, `clean.ini`, debugger commands and `gdb.log`.
The active core-validation case demonstrates that its absence of validation
messages did not establish safe dynamic descriptor use.

## Source diagnosis and subsequent correction

The historical [descriptor initializer](https://github.com/techrote/DOOM2oo3/blob/193173dc952bbda06d527df20a570951cac7d026/src/common/rendering/vulkan/descriptorsets/vk_descriptorset.cpp)
does not publish the fixed bindless null texture, BRDF lookup texture or palette
slots. Its only publication paths are a sampler/filter change and
`StartPrecaching` in the [render device](https://github.com/techrote/DOOM2oo3/blob/193173dc952bbda06d527df20a570951cac7d026/src/common/rendering/vulkan/vk_renderdevice.cpp).
The [classic-input import](https://github.com/techrote/DOOM2oo3/blob/193173dc952bbda06d527df20a570951cac7d026/src/g_game.cpp)
deliberately disables precaching during map setup, while startup CVar callbacks
can be suppressed. The [PBR shader](https://github.com/techrote/DOOM2oo3/blob/193173dc952bbda06d527df20a570951cac7d026/wadsrc/static/shaders/scene/lightmodel_pbr.glsl)
samples the fixed BRDF lookup slot.

This source defect is consistent with the retained worker fault and the
independent PBR/startup controls. Candidate
`08d53a2dfa401cc34306774b61361c7d378fbe7f` queues those live fixed descriptors
during device initialization, before the first normal submission. It does not
change gameplay or force texture precaching. **Actual qualification of that
candidate is separate from every historical replay retained here.**
