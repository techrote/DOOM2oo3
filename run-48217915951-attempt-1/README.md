# Retained Underhalls Off/Depth review

Renderer/generator: 9b6d2b3fad3af63a522fbefee589c1ef1942d6ab. Input capture harness: 856fb2c79543bc73674183e87a3d30cf0385234a. Postprocessor: 1907d77e5410e4587d96ef27d2f6510af3e08ff1.

This job executes no renderer. It checks the exact published source report Git blob and each retained PNG/raw-record SHA-256, then pairs only equal level game tics, equal actual camera poses and accepted native Depth frames. Native image panes are unmodified before ordinary video encoding; labels are outside them. The preview uses a fixed 5 fps, not real-time gameplay cadence.

The parent supplemental report remains FAIL because the Factory viewpoint faced an intervening wall and submitted no caster. Underhalls passed its own static/moving-light checks. Physical GPU acceptance remains false. Read paired-review.json for the actual derived result, including rejected pairing candidates.
