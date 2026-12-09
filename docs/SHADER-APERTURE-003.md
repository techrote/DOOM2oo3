# Inspecting the actual compiled aperture shader

`tools/doom2_showcase/inspect_shadow_aperture_spirv.py` reads the renderer's
version-2 shader cache. The cache contains the SPIR-V emitted by the bundled
glslang compiler and the SHA1 of every included source lump. This permits a
compiler operation review without building another compiler or launching an
additional renderer process.

Use the existing bounded software-Vulkan depth-shadow capture with
`-sdvkobservecache /absolute/path/to/fresh-empty-directory`. The observer already
requires this directory to be fresh and records its path in the native build
metadata. After the renderer has exited and saved its cache, run:

```text
python tools/doom2_showcase/inspect_shadow_aperture_spirv.py --cache /absolute/path/to/fresh-empty-directory/shadercache.zdsc --observation /path/to/frame.renderer.json --shader wadsrc/static/shaders/scene/shadowpuppet_depth.glsl --source-sha FULL_BUILD_COMMIT --out /path/to/new-shadow-aperture-spirv.json
```

The inspector requires a complete, clean, exact-source software-Vulkan
observation, the same isolated cache directory and a matching private shader
include hash. It counts static `Sin`, `Cos` and `Sqrt` instructions, loop merges,
image gathers/fetches and helper call sites inside the actual named functions.
The result binds the cache, native observation, GLSL include and selected
SPIR-V modules by hash. Missing, stale, truncated or mismatched inputs retain
an INCOMPLETE analysis report.

The JSON records compiler output only. A final device driver can fold, unroll,
lower or otherwise transform that code. A static instruction change does not
establish a frame-time improvement, and compiled function presence does not
prove every branch executed. Physical-GPU acceptance remains separate.

Keep raw caches in the Actions artifact and publish the compact inspection
receipt with the matching capture. The source-only parser tests contain small
synthetic binary fixtures; they are not described as native compiled shaders.
