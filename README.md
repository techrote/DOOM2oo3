# Retained 08d steep-angle captures: separate reanalysis

This branch preserves a **post-run reanalysis of native CPU Vulkan captures**, not a replacement for the original run. The original flashlight qualification failed after rendering because a NumPy `int64` could not be serialized, and it produced no flashlight manifest. That original outcome remains **FAIL / manifest missing**. Its unmodified traceback is retained in [original-flashlight-driver.log](original-flashlight-driver.log).

The repaired verifier passes the retained 48 Off and 48 Depth frames, including three crossings of the former 78.52-degree projection-axis threshold. No engine was executed for this reanalysis. The physical-GPU flashlight stop from PR #215 remains in force; neither this branch nor the hosted run establishes physical correction or owner acceptance.

## Provenance and limits

| Item | Exact identity |
| --- | --- |
| Native renderer and original harness | `08d53a2dfa401cc34306774b61361c7d378fbe7f` |
| Repaired verifier | `a3a1906f861bf5ae3d35c377e919068fa5aa6478` |
| Verifier file Git blob | `9eb5653a941a967d4f5a7ac376bc70838c2122af` |
| Original Actions run | [48203775196](https://github.com/techrote/DOOM2oo3/actions/runs/48203775196) |
| Original focused artifact | `16238685190` |
| Downloaded ZIP SHA256 | `2f6a4b7255a433e384280a5f7356073cc6283c61737301acd868278bc5e31e10` |
| Actual observed device | llvmpipe, LLVM 20.1.2, device type 4, ray queries disabled |
| Sequence | Copyright-free `FLCSTEEP` fixture, 320×240, 48 capped frames per mode |

The artifact ZIP digest was verified before extraction. `reanalysis.json` hashes every raw JSON, engine log and observed image used by this reanalysis. The copied files under `native/` are unchanged. The artifact did not retain these cases' `clean.ini` or `invocation.json`; actual settings and native identities are present in their observer records and engine logs. This capped sequence qualifies steep projection continuity only. The separate uncapped motion test owns the between-tic interpolation claim.

The [original focused publication](https://github.com/techrote/DOOM2oo3/tree/evidence/dynamic-lighting-003-focused/08d53a2dfa401cc34306774b61361c7d378fbe7f/run-48203775196-attempt-1) retains the historical full-suite outcome. A future fresh run with the repaired verifier is a separate qualification event.

## Results from the retained frames

| Check | Result |
| --- | --- |
| Actual accepted Depth projection matrices | 48 / 48 |
| Matching Off and Depth presented poses | 48 / 48 |
| Observer record drops | 0 in both modes |
| Crossings of former 78.521659° threshold | 3 |
| Smallest adjacent actual projection-up dot product | 0.9997158661 |
| Old donor basis evaluated on the same observed poses | −0.9997159651 |
| Maximum projection-up error against independent pose calculation | 0.0000037248 |
| Maximum projection-origin error | 0.0000217351 Doom units |
| Receiver shadow on both sides of threshold | Observed |
| Retained observer bytes, Off / Depth | 201,115 / 232,279 |

The donor number is a mathematical evaluation of the old axis-switch formula at the recorded poses, not an additional native donor render. The actual matrices come from the accepted light projection submitted by the current renderer. All 48 per-frame image differences, caster counts, poses and matched Off frames are available in [reanalysis.json](reanalysis.json).

Native examples below are unmodified images, not reconstructed illustrations. Frame 1 is above the old threshold; frame 12 is below it.

| View | Shadows Off | Depth shadows |
| --- | --- | --- |
| Steeper aim, frame 1 | ![Off, frame 1](native/steep-off/frame.frame-1.png) | ![Depth, frame 1](native/steep-depth/frame.frame-1.png) |
| Shallower aim, frame 12 | ![Off, frame 12](native/steep-off/frame.frame-12.png) | ![Depth, frame 12](native/steep-depth/frame.frame-12.png) |

## Reporting regression checks

The old 08d verifier reproduces `Object of type int64 is not JSON serializable` on these same captures. The repaired producer converts its NumPy comparison to a Python `bool`, preserving the strict JSON encoder. The complete positive result serializes successfully with `allow_nan=False`.

[synthetic-missing-projection.json](synthetic-missing-projection.json) is explicitly a **synthetic negative**, not another native capture: the analysis removes one accepted projection from a memory copy and sets that frame's active shadow mode to zero. The repaired verifier returns `PARTIAL_CASTER_OR_RECEIVER_COVERAGE`, reports 47 accepted projections, and serializes the complete partial result. The original native files are never modified. Separately, the cumulative harness now writes its manifest before requiring full `PASS`, so partial coverage exits nonzero.

## Reproduce without rendering

Use an ordinary source checkout with the named commits available, Python 3, NumPy and Pillow. Point `--out` to a new path; the script refuses to overwrite an earlier receipt.

```sh
git -C /path/to/source fetch origin specialist/flashlight-report-003
git -C /path/to/source worktree add --detach /tmp/doom2oo3-steep-verifier a3a1906f861bf5ae3d35c377e919068fa5aa6478
python3 reanalyze_08d_steep.py \
  --checkout /tmp/doom2oo3-steep-verifier \
  --input-root native \
  --out /tmp/doom2oo3-steep-reanalysis/reanalysis.json
```

The script verifies the exact repaired file blob and the actual renderer identity, checks all raw/image coverage, reruns both repaired positive and synthetic negative checks, and reproduces the original encoder failure. It launches no renderer and requires no game WAD.
