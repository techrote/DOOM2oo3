# Bounded aperture resource experiment

The shipping shader remains unchanged. Hosted run
[48199781608](https://github.com/techrote/DOOM2oo3/actions/runs/48199781608)
at `d6abd7c054d8217a5439d55ae247d8b8ca92b765` produced two actual bundled-compiler
SPIR-V modules whose `ShadowPuppetDepthVisibility` each retained one `Sin`,
one `Cos`, and one `Sqrt` instruction in its 16-pair aperture loop.
The source-bound cache SHA-256 is
`8f3178def9142cff478f4365ed34783e91e48908ab52361306b382399929fe45`.
This establishes an optimization opportunity, not a measured speedup: the
device driver can still transform that compiler output.

`capture_aperture_experiment.py` compares two temporary runtime copies outside
the public evidence directory. Every executable, library and support-file byte
is checked against the original payload. The second `vkdoom.pk3` changes only
`shaders/scene/shadowpuppet_depth.glsl`; every other decompressed archive member
must match. Its table stores binary32 direction and radial scale separately,
preserving the original `scale * radius`, then `direction * distance / size`
operation order, all 16 antipodal pairs and their weights.

The engine's compiled commit remains the same in both variants. The report
therefore names the base archive and shader hashes separately, and each actual
native cache must contain that variant's include hash. A clean executable build
identity by itself is not resource equivalence. The original tree and downloaded
runtime are never modified.

Qualification requires exact output pixels in four paired static views:
softness 0 at FOV 30, softness 1 at FOV 30 and 90, and softness 2 at FOV 90.
The hard-versus-soft positive control must visibly differ. Only then does the
driver collect four uncapped, 32-frame intervals in original/table/table/original
order. It reports both CPU RenderView and completed-view wall median/p95 through
the normal graphics-fence endpoint. These are not GPU timestamps or game FPS.
Application caches are isolated; the driver-global cache is uncontrolled.

The CPU numerical sweep checks 14,680,288 binary32 offset components over
65,537 radii and seven texture sizes. Its host trigonometric model does not
guarantee GPU intrinsic rounding, which is why actual pixel checks are mandatory.
Each native process is limited to 60 seconds, the driver to 300 seconds plus
bounded process cleanup, and the workflow step to 360 seconds.

The experimental step runs only after the current continuity, core Vulkan
validation, and save/load lifecycle checks pass. Its success or failure remains
explicit in the retained report; it does not gate the unchanged shipping shader.
Physical flashlight correction, hardware performance and owner acceptance
remain unqualified by this software-Vulkan experiment.
