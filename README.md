# Native material-animation preview

[Watch or download the MP4](https://raw.githubusercontent.com/techrote/DOOM2oo3/evidence/dynamic-lighting-003-animation-preview/08d53a2dfa401cc34306774b61361c7d378fbe7f/animation-native-preview.mp4) · [Frame and source receipt](animation-native-preview.json)

This video contains all 128 retained native frames from clean candidate `08d53a2dfa401cc34306774b61361c7d378fbe7f`, captured on software Vulkan. It shows the original LAVA1–4 floor and FIREBLU1–2 wall textures in the synthetic EM003ANM material fixture, with self-emission ON, OFF and restored ON.

The 640 × 480 recording is presented at a fixed **20 frames per second** for a 6.4-second preview. Its playback rate is not the renderer's measured frame rate. No new native run was used to make this preview. H.264 is a viewing copy; the original lossless PNGs and renderer observations remain the qualification evidence.

The [native report](https://github.com/techrote/DOOM2oo3/blob/evidence/dynamic-lighting-003-focused/08d53a2dfa401cc34306774b61361c7d378fbe7f/run-48203775196-attempt-1/animation/animation-qualification.json) records all six source frames in every phase, independently visible floor and wall OFF effects, unchanged unrelated ceiling pixels, and exact restoration of each matching animation state. The receipt binds this MP4 to that report, the original frame order and the source build.

- MP4 SHA-256: `13d3548b4e9c214c2abdf9fcb8373d71fefe16bc776fdc43cf82186398d4e6a0`
- MP4 size: 606,444 bytes.
- MP4 Git blob: `9ec00c31bf6031a9ff07ee740e1d770016182971`.
- Receipt SHA-256: `8ddda070c55632fe08b6f0fdde426f6799c3ed08e4b35339c0803f9ebec743b6`.

This is a material fixture, not original-map gameplay. It does not establish physical-GPU flashlight correction or owner acceptance. PR #215's adverse evidence and the physical-GPU stop remain in force.
