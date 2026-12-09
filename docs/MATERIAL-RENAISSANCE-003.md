# Material controls and source emission

The renderer keeps the original WAD albedo and alpha. Generated normal,
roughness, metallic, occlusion, height and emission channels describe lighting
over that art; they do not replace the art, collision or animation.

## Select the material interpretation

Running the builder without enhancement options retains the original PR #190
material interpretation. Its world profile and composite-switch context are
frozen in two modules named in `tools/doom2_showcase/original-profile.json`.
The sprite auxiliary-map algorithm is unchanged.

For the original material pack:

`python tools/doom2_showcase/build.py --doom2 C:/doom2.wad --material-profile original --out build/original`

For calibrated finishes, structural relief, source lamps and displays:

`python tools/doom2_showcase/build.py --doom2 C:/doom2.wad --material-profile renaissance --relief --sprite-relief --emitter-lighting --emissive-surfaces --out build/renaissance`

Use a new output directory. Add `--dbp50 C:/DBP50.wad` for the supported
replacement WAD. Omitting `--material-profile` selects `renaissance` when an
enhancement option is requested; an explicit profile always wins. Height,
emission and room-light options remain separate from the normal/roughness
interpretation. Loading no material packs provides original presentation.

The Renaissance pack leaves classified sky artwork on the original unlit
texture path. Doom II's SKY1, SKY2, SKY3 and F_SKY1 receive no generated PBR
binding; effective replacement and custom sky entries follow the same rule.
This matters because even a flat normal map selects the PBR shader, while the
sky dome has no world-surface normal. The material build report lists these
entries under `unlit_artwork`. The frozen original profile retains its historic
archive contents, including those bindings, for exact reproducibility.

The retained candidate `193173dc` Factory comparison exposed a near-black
enhanced SKY2 despite an unchanged source albedo. Its submitted dome shader was
PBR, whereas the original case used the unlit texture path. The compact
`docs/evidence/material-sky-artwork-193-adverse.json` receipt keeps the evidence
paths, actual binding difference and a fixed sky-region pixel measurement.
The later native `d6abd7c0` Factory images restore that 7,200-pixel sky region
exactly: original and enhanced RGB pixels are identical. Both use the same
source albedo, nearest sampler, original textured sky strips and untextured
sky caps. The first capture reader incorrectly required effect 0 even for
the caps, which deliberately use `SHADER_NoTexture` (6). Its FAIL report is
retained. The corrected reader distinguishes strips, caps and stencil helpers;
`docs/evidence/material-sky-d6-native-review.json` binds its successful
reanalysis to the original observations, image hashes and artifact. This is
a recorded software-Vulkan sky restoration, not a fresh run or qualification
of the separately failing enhanced motion captures.

## Self-emission and nearby light

`--emissive-surfaces` adds native-resolution lighting masks for reviewed lamps,
three display textures and the currently illuminated actuator in reviewed
electrical switches. It uses the source palette, source device patch and paired
switch state. Grey housings, inactive buttons, bright metal, plastic lamps,
unreviewed replacement art and carved/organic switches do not gain arbitrary
emission. The material build report records each selected surface and mask
coverage. Masks are embedded in the normal/PBR pack; no extra archive is needed.

The emission option also completes the existing source-fire animation
families. LAVA1/2, FIREWALA/B, FIREMAG1 and FIREBLU1 reuse the reviewed luminous
regions of their companion frames, with the same source-palette thresholds.
Each frame retains its own artwork and native animation timing. Cool crust,
transparent pixels and changed replacement art stay excluded. This adds no
room-light emitters and leaves the previous emitter-only generation path
unchanged; emitted light and reflective surface animation remain separate.
`verify_animated_emission.py --iwad C:/doom2.wad --out new-source-review.json`
repeats the fourteen-frame source check without writing any artwork. The
checked-in `docs/evidence/material-animation-source-review-003.json` receipt
records source RGBA and mask hashes, all eight preserved masks, six added
masks, the engine ANIMATED ranges and their eight-tic frame interval. The
source COLORMAP supplies no automatic fullbright palette fallback for these
inputs. Actual native animation has its separate two-family pixel check below.

The reviewed display textures are COMPSTA1, COMPSTA2 and COMPTALL. COMPTALL's
yellow hazard stripe and keyboard paint remain reflective. SPACEW3's inactive
dark panels receive neither a display mask nor inferred room-light emitters.
The source-mask review receipt in `docs/evidence/material-emission-source-review-003.json`
retains the adverse and corrected mask counts, coordinates and input hashes;
these are source-image checks, not native-rendering acceptance.

**Self emission** in **Options → PBR materials** controls the selected material's
brightness from its emission maps. The range is 0–2, with 1 preserving the
authored result. Zero restores its ordinary reflective shading. It does not
alter an adjacent room's lighting. **Enable PBR self emission** in the same menu
is the saved master switch (`gl_pbr_emission`, default true). It zeros only the
effective emission upload and preserves saved and unsaved per-material values;
re-enabling it restores those strengths. It updates immediate and LevelMesh
material caches. Original non-PBR palette brightmaps retain their behavior.
The per-material slider is disabled when the material has no brightmap or glow
map. The previously documented `gl_brightmaps` variable does not exist in this
engine; its rejected native capture remains adverse evidence.

The independent emitter-lighting add-on places real point/directional sources.
Those sources, the flashlight and projectile lights retain their own controls.
A brighter monitor mask alone does not cast light or shadows onto other objects.
Switch indicators likewise use the material belonging to the current SW1/SW2
texture selected by Doom's existing switch handling. For example, MAP02's
reviewed SW1COMM/SW2COMM pair has separate source-device masks. Added room
emitters are installed from the authored/inferred layout; they do not monitor
switch textures or implement switch-controlled electrical circuits. Existing
door, floor and sector-light actions retain their original gameplay handling.

The five existing saved material controls remain available: roughness,
metallicity, normal strength, ambient occlusion and relief depth. Existing
five-value `.materials` files load with unit self-emission. New saves use a
sixth value. Selecting another material or closing the editor discards unsaved
changes, as before.

## Repeatable material editing

The console exposes the same preview and save operations as the menu:

- `pbr_material select wall:COMPSTA1`
- `pbr_material set emission 0`
- `pbr_material show`
- `pbr_material save`
- `pbr_material defaults`
- `pbr_material discard`

`pick` selects the aimed surface. Other parameter names are `roughness`,
`metallic`, `normal`, `ao` and `depth`. Preview changes are unsaved until `save`.

## Verification

Run `python -m unittest discover -s tools/doom2_showcase -p 'test_material*.py'`
for source-mask, preserved-profile and compiled saved-row parser controls.
The C++ check also parses every GLSL surface field and compiles offset assertions
against the production CPU structure. It exercises default, zero and restored
emission setters. It reports a skip if no C++ compiler is installed.

With the baseline Git commit available and the supported WADs locally,
`verify_original_materials.py --doom2 C:/doom2.wad --dbp50 C:/DBP50.wad --out build/original-check`
rebuilds both versions of the original pipeline and compares every
decompressed PNG and GLDEFS member. It retains a compact hash/count report and
deletes generated artwork used in the comparison. ZIP timestamps are excluded.
Both builders run with one numerical-library worker. A failed generator retains
its return code, duration and log in an ERROR report; it is not a payload match.

The hosted [original-profile receipt](https://github.com/techrote/DOOM2oo3/blob/evidence/dynamic-lighting-003/b33ff31c03a94878ed449fd305ee8d7152516aca/run-48188777187-attempt-1/timings/original-profile-comparison.json)
records a PASS for clean candidate `b33ff31c` against baseline `844b06b7`:
13,956 identical decompressed payloads, with no missing, added or changed
members. Doom II and DBP50 each matched 2,309 normal/PBR members and 4,669
sprite/PBR members. This result proves that candidate's original-profile
payload preservation for the two recorded WAD hashes. It does not qualify the
subsequent display-mask corrections or native emission controls; those have
separate checks. The recorded generation durations are not renderer timings.

The new emission factor occupies an appended 16-byte surface-uniform block.
Earlier field offsets, including flashlight receiver identity, remain fixed;
C++ offset/size assertions and the GLSL structure change together. The default
factor takes the inherited shader path without multiplying values. Qualification
must include native default/zero/restore comparisons and normal shader variants.

The appended field changes the uniform array from 120 to 117 rows per block:
560 bytes per row and 65,520 bytes per descriptor range. Allocation, row copies,
shader array length and LevelMesh uploads all use the production structure's
size. The existing stream policy reserves its first and last allocated blocks;
its 298 usable blocks now hold 34,866 rows before the explicit wait and reset.
A compiled production-method check crosses every block boundary and two full
stream resets at 16-, 64-, 256- and 4,096-byte alignment, verifying guarded
memory, indices, dynamic offsets and each uploaded row. This is a CPU range
check, not a GPU synchronization test or an explanation of the original-map
motion crash. Its source-bound receipt is
`docs/evidence/material-uniform-layout-003.json`.

For a bounded software-renderer pixel check, select one Lavapipe or SwiftShader
ICD using `VK_DRIVER_FILES` or `VK_ICD_FILENAMES`, then run:

```text
python tools/doom2_showcase/capture_material_emission.py --engine /path/to/vkdoom --source-sha FULL_BUILD_COMMIT --iwad /path/to/doom2.wad --addons /path/to/renaissance --out /path/to/new-emission-check
```

The source-only fixture references the owner's COMPSTA1 display and surrounds
it with constant synthetic materials. It captures the default presentation and
a native selected-material 1 → 0 → 1 sequence followed by master OFF → ON in
one renderer process, within the observer's 128-frame PNG limit. Submitted
factors on an unrelated PBR control distinguish individual and global effects.
The oracle requires a clean build of the requested commit,
a CPU Vulkan device, submitted emission factors, a fixed camera, no active lights, a visible bounded
OFF difference, unchanged unrelated floor pixels and exact default/restored
image equality. All frame PNGs, renderer observations, command lines, logs and
input hashes are retained, including failures. Nearest albedo sampling is set
in the fresh INI before Vulkan sampler creation and verified against each
submitted source/control albedo sampler; a requested CVAR value alone is not
accepted as evidence. Explicit auxiliary-layer filters remain unchanged.
The generated comparison sheet
is a fixture qualification, not a substitute for original-map gameplay.

The retained `193173d` attempt completed four default and 128 sequence frames,
but its first retained sequence frame was level tic 35: the initial 24-tic ON
hold had already ended. The strict five-phase gate therefore remained
INCOMPLETE. The recorded selected-OFF and master-OFF images both differed from
the separate default by 11,810 pixels (8,281 above a two-level channel delta),
while both restores matched that default exactly and the foreground floor
remained unchanged. The compact
`docs/evidence/material-emission-193-incomplete.json` receipt binds those
observations to the original adverse report and image hashes. The fixture now
holds initial ON for 60 tics and retains the later 24-tic intervals and all
128 requested frames.

The fresh candidate `d6abd7c0` capture passes the full five-phase software
Vulkan gate. It retains 25 initial-ON, 24 selected-OFF, 24 restored-ON, 24
master-OFF and 31 restored-ON frames. Both OFF paths change 10,760 pixels
(7,715 above a two-level channel delta); both restores match default exactly,
and the unrelated floor has no changed pixels. The submitted albedo samplers
are verified nearest throughout. The compact
`docs/evidence/material-emission-d6-native.json` receipt binds this result to
the full hosted report, source/driver identity, input hashes and phase images.
This qualifies the recorded static COMPSTA1 fixture on software Vulkan; it
does not replace the separate original-map, animation or physical-GPU checks.

For original-map emission comparisons, the Entryway corridor's TEKGREN5 lamp
stripe and Underhalls' FLAT2 lamp are reviewed source fixtures. Keep nearby room
lighting fixed while selecting the corresponding wall or flat material and
changing only its emission factor.

The separate native animation check uses the original LAVA1–4 floor and
FIREBLU1–2 wall families, with no embedded source art or dynamic lights:

```text
python tools/doom2_showcase/capture_material_animation.py --engine /path/to/vkdoom --source-sha FULL_BUILD_COMMIT --iwad /path/to/doom2.wad --addons /path/to/renaissance --out /path/to/new-animation-check
```

One 128-frame process records master emission ON, OFF and restored ON. Every
phase must contain all resolved native frames, each with its own authored
native-size mask and actual nearest albedo sampler. The comparison pairs
images only when the resolved floor and wall frame names both match; it
requires stable pixels within each state, visible OFF differences in both
the floor and wall regions, an
unchanged unrelated ceiling and exact restored pixels. Native frame order
must follow the original animation cycle. The report and raw images retain
any failed phase or binding check. `animation-on-off-restored.png` is a native
fixture comparison, not original-map gameplay or physical-GPU acceptance.
The other reviewed fire families retain their fourteen-frame source-mask
receipt; this two-family fixture does not claim native coverage of all fire
textures.

Candidate `08d53a2d` passes that native two-family check on software Vulkan:
all six source frames appear in each phase, each matched animation state
restores exactly, and the unrelated ceiling stays unchanged. The independent
surface gates pass within that same native run: the floor region changes
3,317–3,627 pixels above a two-level channel delta and the wall region changes
9,888 or 13,522. The source, driver, image hashes, retained native result and
independent surface measurements are in
`docs/evidence/material-animation-08d-native.json`.

## Ambient readability and fresh default

Fresh enhanced games now use `gl_emitter_ambient 0.65`. Existing saved choices
are preserved, ambient specular remains 0.35, and the menu still exposes the
full fill control. Original presentation does not enable emitter lighting.
The ordinary original-map capture default is also 0.65 so new review images
represent the fresh evaluator.

This choice follows the actual `1dd5a78a` Underhalls and Factory comparisons
at 0.35, 0.50 and 0.65. Both scenes held submitted material, pipeline, sprite,
actor and light signatures equal. At 0.65, more stone, actor and courtyard
detail is visible while the local fixture contrast and original colours remain.
The Factory exterior is still dark: 0.65 is the best of these tested choices,
not a universal appearance pass. Its 7,200-pixel sky region stays exactly equal
to original presentation at all three values.

That run's Entryway comparison remains **INCOMPLETE**. The 0.35 capture reached
level tic 56, while 0.50 and 0.65 reached tic 55. Three built-in pickup pulse
lights changed radius and derived strength: ARMORBONUS at (176,1248,18), and
HEALTHPOTION at (544,1568,66) and (544,1632,66). These are not inferred fixture
lights. `FDynamicLight::Tick` advances their pulses from `Level->maptime`;
actor freeze does not stop that clock. The light guard correctly detected the
confound. The failed report, exact source observations, controlled scene
statistics and visual decision are bound by
`docs/evidence/material-ambient-1dd-native-review.json`.

The bounded comparison driver keeps shadows Off, matching the fresh
evaluator, and holds the other controls fixed. Its ambient-only fixture now
uses the ordinary `wait 8; pause` command after positioning the camera. Each
process retains two native state frames and requires a stopped level clock
while game tics advance, plus equal submitted state within the two frames and
across all three ambient values. No pulse-light fields are discarded. The
existing HUD control hides the pause plaque; no world pixels are edited.
Failure to establish the same clock or light state remains INCOMPLETE.
Normal gameplay and timing captures do not use this pause fixture.

```text
python tools/doom2_showcase/capture_material_ambient.py --engine /path/to/vkdoom --source-sha FULL_BUILD_COMMIT --iwad /path/to/doom2.wad --addons /path/to/renaissance --out /path/to/new-ambient-comparison
```

Ten bounded processes cover Entryway, Underhalls and The Factory, plus an
original Factory sky reference. Each has a fresh configuration and shader
cache and the existing 120-second process limit. `ambient-comparison.json`
records actual Stage B settings, source/package hashes, stopped and advancing
native clocks, matched submitted state and fixed pixel regions. The comparison
sheets retain native images. Region statistics describe encoded RGB and
explicitly named dark-pixel thresholds; they are not calibrated luminance or
an appearance score. Completion means the controlled comparison was collected.
The revised pause fixture still needs its own successful native result; the
earlier failed Entryway comparison is not relabelled.

These controls do not establish physical-GPU flashlight correction. PR #215's
adverse Windows evidence and the physical test stop remain in force.
