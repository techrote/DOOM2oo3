# Vulkan startup descriptors: retained crash and correction

## Observed failure

The historical renderer `193173dc952bbda06d527df20a570951cac7d026`
crashes during original MAP01 recorded-input gameplay on hosted software Vulkan.
The external debugger harness at
`12b99114e3ce13e4c9cc12c312d5f61a69d3ff01` reached `main` and stopped the
faulting thread before the application's crash handler in all five controls:
Depth with the weapon, Depth with the weapon hidden, shadows Off, timing-only
observation, and sector-only weapon lighting. Each result remains
`STOPPED_SIGSEGV`; collecting the debugger evidence is not a gameplay pass.

The fault is a null indirect read in the generated shader code on `llvmpipe-0`:
`mov 0x78(%rax),%rcx` produces `rcx=0`, then `mov (%rcx),%rcx` faults.
The main thread is concurrently in `ImageViewBuilder::Create`, called from
`VkHardwareTexture::CreateTexture`, `CreateImage`, `GetImage`, and
`VkMaterial::GetDescriptorEntry`. This establishes a shader execution failure
during lazy texture creation; the stack alone does not identify a faulty driver.

The full logs and invocation records are retained in [Actions run
48201316138](https://github.com/techrote/DOOM2oo3/actions/runs/48201316138),
artifact `crash-replay-193-12b99114e3ce13e4c9cc12c312d5f61a69d3ff01-1`
(artifact ID `16237380274`, SHA-256
`abf68e477e5f2e50cb8b2eda70e0c7e403d1975e330434d767b737e8963cc0cc`).
The compact [receipt](evidence/vulkan-lazy-startup-193-adverse.json) preserves
source identities, case outcomes, and individual debugger-log hashes.
All three attempts, including the initial debugger-handshake failure, are also
preserved in a [durable evidence commit](https://github.com/techrote/DOOM2oo3/tree/c29e5b147e4c9570104dfdd6bc14831645d9a3ca),
with each original artifact digest and every retained file hash.

The third replay keeps both the executable and generator at the historical
source. Omitting both PBR packages permits four completed frames; omitting only
one, disabling relief, or disabling asynchronous loading still reproduces the
fault. Ordinary `+map MAP01` startup succeeds with both PBR packages. The core
validation layer and debug messenger were demonstrably active in another
crashing control and reported zero VUID/error lines. Absence of those messages
alone therefore did not establish safe dynamic descriptor use.

## Source defect and narrow correction

`VkDescriptorSetManager::Init` created buffer descriptors without initializing
the bindless slots for the null texture (0), BRDF lookup texture (1), or game
palette (2). Its only fixed-slot publication callers were
`StartPrecaching` and `SetTextureFilterMode`. The classic-input importer sets
`precache=false` around `G_InitNew`, while startup texture-filter callbacks can
be suppressed. That path can therefore reach a PBR shader's unconditional
`texture(textures[BrdfLUT], ...)` with slot 1 never written.

Initialization now queues those same three existing fixed-slot writes from
`VkDescriptorSetManager::Init`. The texture and sampler owners already exist at
that point in `VulkanRenderDevice::InitializeState`. The existing
`UpdateBindlessDescriptorSet` submission path publishes the writes, and the
existing transfer commands prepare their image contents before scene draws.
Sampler replacement and map-precache publication retain their existing order.
This change adds no device wait, forced precaching, gameplay change, or altered
material/shadow policy.

## Qualification boundary

The corrected executable at `08d53a2dfa401cc34306774b61361c7d378fbe7f`
completed all four previously crashing enhanced Depth motion sequences on
hosted software Vulkan: Entryway movement, the Entryway door, the Underhalls
switch, and Factory movement. Each sequence completed all 96 requested frames.
The same-input original and enhanced captures shared 626 recorded game tics
(161, 135, 148, and 182 respectively), with zero mismatches in the recorded
player position, health, ammunition, and weapon, or the sorted monster/shootable
actor position, health, frame, and state tics. This is bounded gameplay evidence
for these inputs; it is not exhaustive gameplay equivalence.

The [exact-source report](https://github.com/techrote/DOOM2oo3/blob/evidence/dynamic-lighting-003/08d53a2dfa401cc34306774b61361c7d378fbe7f/run-48203775196-attempt-1/report.json)
retains both the completed motion results and its two separate Factory sky
oracle failures. Those failures do not describe native crashes: the original
predicate rejected the engine's untextured sky-cap effect alongside its normal
unlit sky effect. Neither that report nor any historical crash receipt is
rewritten as a pass.

This native result supports the fixed-slot initialization correction for the
observed non-precached startup failure on llvmpipe. The PR #215 physical
flashlight stop and owner acceptance remain **HOLD**; software Vulkan evidence
cannot satisfy them.
