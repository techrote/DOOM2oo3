# Exact 9b flashlight component review

**The flashlight component passed all 14 native subruns (186 completed frames) on clean source `9b6d2b3fad3af63a522fbefee589c1ef1942d6ab`, using CPU llvmpipe and disabled ray queries. Physical-GPU acceptance remains false.** The containing focused job failed its separate resource and ambient gates; that overall failure is retained.

[Authoritative native manifest](https://github.com/techrote/DOOM2oo3/blob/evidence/dynamic-lighting-003-focused/9b6d2b3fad3af63a522fbefee589c1ef1942d6ab/run-48213681700-attempt-1/flashlight/manifest.json) · [Full focused job](https://github.com/techrote/DOOM2oo3/actions/runs/48213681700/job/147998993931) · [Full raw Actions artifact](https://github.com/techrote/DOOM2oo3/actions/runs/48213681700/artifacts/16243231380)

## What was actually observed

| Check | Observed result |
| --- | --- |
| Static alpha and independent light | Stencil and Depth each matched all 15,089 opaque and 53,317 clear receiver samples. All 12,373 independent-blue-fill samples within the opaque set matched. |
| Unchanged controls | Four complete-image controls each matched all 76,800 pixels, with zero channel difference. |
| Uncapped camera and submitted-card motion | 32 distinct camera poses and 32 caster centers; six game tics contained multiple presented camera and caster poses. The 26 actor light-query centers are simulation samples. |
| Presented transform | Maximum lamp-origin error 6.90e-6 map units, submitted caster-center error 6.33e-6, and light-relative card-basis error 4.17e-8. |
| Caster lifecycle | 48 frames: 8 solid, 14 corpse, 16 destroyed and 10 recreated. Two sampled destruction/recreation transitions; all 76,800 pixels of every frame match the applicable static control. |
| Steep aim | All 48 actual Depth projections accepted across three old-threshold crossings, with matched Off poses and visible shadows on both sides. Minimum adjacent native up-vector dot 0.9997158666. The retained old formula gives -0.9997159651 at those same observed poses. |

Every submitted caster snapshot in this manifest is complete. The steep projection's maximum up-vector error is 3.73e-6 and origin error is 2.32e-5 map units. Its old-formula comparison is a mathematical negative control; no new old-engine rendering is claimed.

The native engine SHA-256 is `19c275c99cb4766fc369de7ff628f79bf05e00fe8112a434153ed5b739164579`. The original input, flashlight package, fixture and verifier hashes are copied without alteration in `qualification.json` and `native-manifest.json`. The copied native manifest retains Git blob `568dccd5ebdbd18f4d1e0aa0fe6d6622a66358bd`.

[Recorded motion preview](https://github.com/techrote/DOOM2oo3/blob/evidence/dynamic-lighting-003-focused/9b6d2b3fad3af63a522fbefee589c1ef1942d6ab/run-48213681700-attempt-1/flashlight/motion/motion-preview.gif) uses 100 ms per sampled frame; it is not realtime playback.

## Separate transformed-card source correction

The integrated C++ fixture passed **68,811 assertions** using the engine's actual Cephes math. Its independent transformed-corner case exposes the former short-diagonal bound: old radius 41.7297096252 versus corrected 49.9229621887. A real corner lies 355.112237176 units from a 360-unit light despite the old broad-phase rejection. Horizontal and vertical mirroring preserve the corrected bound; ordinary upright behavior is unchanged.

[The separate source-audit receipt](https://github.com/techrote/DOOM2oo3/tree/evidence/dynamic-lighting-003-card-bounds/fbc2a9040d8790eed0864e19196d5fe1c7ac2962) preserves the 448 cumulative link failure, the actual undefined-`c_sqrt` diagnostic and the isolated corrected pass. This branch adds the integrated 9b test-output excerpt: 98 showcase tests discovered, 96 passed and two private-input checks skipped. The excerpt's exact line span and original job ID are recorded; it is explicitly an excerpt, not the full build log.

**The transformed-card containment case is CPU geometric qualification. The native continuity fixture uses upright cards.** Its native PASS supplies regression evidence after the correction, without claiming a new native rolled-actor scene.

## Overall failure and limits

The unchanged full decoded focused-job log retains the final gate with resources and ambient marked failure. A flashlight PASS does not convert that job to success. Later harness repairs and supplemental original-map views must have their own source and attempt identities.

Actions reports ZIP SHA-256 `879bfb3871f635a2b98e17436110dc9963a017acf4765cb292c226d9332bbaa0` for artifact 16243231380 (98,313,454 bytes). This reviewer could not download the full ZIP while the executor was unavailable and therefore does not claim an independent byte-level ZIP verification. GitHub-fetched manifest and job-log content are retained directly.

The existing physical-GPU stop from the flashlight investigation remains in force. No physical flashlight correction, owner acceptance, hardware performance or unobserved original-map coverage is established by this component receipt.
