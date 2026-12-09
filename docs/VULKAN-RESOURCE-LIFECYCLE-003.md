# Deterministic native resource lifecycle fixture

This is a resource correctness fixture, not an ordinary gameplay or performance
measurement. It uses the unchanged engine's supported native recorder and timedemo
commands; it adds no renderer clock hook or public setting.

The first bounded process records the static FLCSTILL scene through `-record`.
Ordinary `wait 256; stop; wait 2; quit` closes the native FORM/ZDEM stream.
Its engine identity, actual invocation, return code, validation log, input byte
count and SHA-256 are retained. The temporary demo and source-only fixture stay
outside published evidence.

The second process uses the supported `-timedemo` path, which executes one
simulation tic before each main view. The existing console commands cycle filter
0/6/0, Off/Stencil/Depth, and 640×480/800×600/640×480. Thirty-two warmup frames
exclude actor/light startup; 64 observed frames must include all nine phases
with at least two completed frames each. The observed level tic and game tic
must each advance exactly once per frame. Every live owner, sampler, restoration
image, validation and capacity gate remains active; no recording limit is raised.

After observation completes and the observer disables itself, the script waits
until the ordinary `map FLCSTILL` command can reset native demo playback, then
quits. Directly quitting an active timedemo would reach the engine's intentional
benchmark-summary error path during cleanup. The collection marker must precede
both cleanup markers, the process must return normally with code zero, and that
benchmark-summary text is rejected. The later unobserved reset is cleanup only;
it adds no save/load or map-transition qualification.

## Retained scheduling failure

At source `4f3498758848afb309c7513375b65bc800cf912f`, the earlier adaptive-clock
attempt returned normally, collected 96 frames without dropped records, and
wrote 14,448,017 raw bytes. All observations were already in the final Off /
filter 0 / 640×480 state, at level tics 112–414. The ordinary console sequence
had completed while 32 slow software-Vulkan warmup frames elapsed. The observed
material owner was already generation 3. That attempt remains FAIL and does not
qualify the missing transitions.

The new deterministic fixture requires a fresh native result. Hosted software
Vulkan cannot establish physical flashlight correction or owner acceptance.
