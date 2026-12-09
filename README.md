# Transformed shadow-card bound: source audit and retained checks

A source audit found a concrete range/cone culling defect in already-supported rolled or tilted sprite cards. Pixel-stretch compensation can make their axes non-orthogonal, but the broad phase used only half the length of `Across + Down`. The other diagonal can be longer. Mirroring the same artwork exchanges those diagonals without changing its actual geometry.

The production correction selects the larger diagonal. It adds no new shadow path or shader, and retains the ordinary upright result. [Implementation commit](https://github.com/techrote/DOOM2oo3/commit/0482001d01edefbcf39e75513f6157fa1786ba56).

## Independent corner check

The standalone C++ fixture builds the actual special-sprite transform with the production inline `Matrix3x4`: unstretch, 45-degree roll and restretch at pixel stretch 1.2. It transforms four separate 64×64 source corners, measures their distance from their center, and checks containment for all four horizontal/vertical UV mirror combinations. It also checks unchanged upright behavior.

The retained old formula yields radius **41.7297096252**; the corrected production helper yields **49.9229621887**. In the constructed non-edge-on range case, the old broad phase rejects the card even though a real transformed corner is only **355.112237176** units from a light with radius **360**. The corrected broad phase retains it. This is CPU geometric evidence, not an image of a native GPU failure.

## Adverse evidence and correction

| Attempt | Actual outcome |
| --- | --- |
| [448 cumulative Linux preflight](https://github.com/techrote/DOOM2oo3/actions/runs/48212518418/job/147992043692) | 98 discovered tests: 95 passed, two private-IWAD checks skipped, one standalone fixture link error. No engine build or native capture started. The original wrapper hid captured compiler diagnostics. |
| [943 isolated diagnostic](https://github.com/techrote/DOOM2oo3/actions/runs/48213019694/job/147993764974) | Exact hosted linker error retained: undefined reference to `c_sqrt`. The fixture's new `FVector3::Length`/matrix normalization calls reached the engine's external Cephes routine. |
| [fbc isolated production-helper check](https://github.com/techrote/DOOM2oo3/actions/runs/48213365903/job/147994953119) | **PASS, 68,811 assertions.** The exact production `sqrt.c`, `const.c` and `mtherr.c` are compiled as C and linked into the fixture. |

The Matrix3x4 operations themselves are inline; the failed assessment was overlooking their vector-math dependency. The fixture repair preserves renderer arithmetic instead of replacing it with a math stub. Compiler and execution failures now report their captured diagnostics.

[qualification.json](qualification.json) separates the workflow commit from the exact checked-out source for each isolated run. The three complete decoded job logs are preserved unchanged in this branch. The previous link failure is not rewritten as a passing result.

## Acceptance boundary

This receipt qualifies the standalone C++ helper only. The separate full flashlight native PASS on `1dd5a78` predates this culling correction. Cumulative `9b6d2b3` begins the next full build/native qualification; its outcome is not predicted by this receipt.

**The existing physical-GPU stop remains in force. No physical flashlight correction or owner acceptance is claimed.** The new test does not change gameplay, actors, light ownership, portal policy or unsupported geometry fallbacks.
