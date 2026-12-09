"""Restrained self-emission from reviewed source lamps, displays and switches.

The returned map is a native-resolution lighting mask. Original WAD pixels
still provide every visible colour and the complete silhouette. It creates no
dynamic light, changes no game state, and never treats arbitrary bright paint
or metal as an emitter.
"""

from __future__ import annotations

import numpy as np


# Native source extents and display windows, reviewed against the stock art.
# COMPWERD/TEKWALL circuit boards, GRNLITE1 plastic, SPACEW3's inactive dark
# panels and generic blue paint are absent. Black bezels and grey housings
# remain ordinary material.
DISPLAYS = {
    "COMPSTA1": ((128, 128), ((3, 3, 61, 46), (65, 3, 124, 46))),
    "COMPSTA2": ((128, 128), ((3, 3, 61, 46), (65, 3, 124, 46))),
    # The upper CRT and blue indicator windows only. The yellow hazard stripe
    # at x112..145/y10..23 and the orange/grey keys are reflective source paint.
    "COMPTALL": ((256, 128), ((208, 8, 244, 33), (209, 67, 228, 73),
                             (160, 96, 177, 110))),
}

# The original ANIMATED ranges resolve a separate texture for every frame.
# Complete only the reviewed source-fire families that already had masks:
# LAVA1..4, FIREWALA/B/L, FIREMAG1..3 and FIREBLU1/2. FIRELAV3/A is already
# complete. These aliases reuse the reviewed luminous region and thresholds;
# they do not add entries to the independent room-light emitter catalogue.
ANIMATED_SOURCE_FRAMES = {
    ("flat", "LAVA1"): ("LAVA3", (64, 64)),
    ("flat", "LAVA2"): ("LAVA3", (64, 64)),
    ("wall", "FIREWALA"): ("FIREWALL", (128, 112)),
    ("wall", "FIREWALB"): ("FIREWALL", (128, 112)),
    ("wall", "FIREMAG1"): ("FIREMAG2", (128, 128)),
    ("wall", "FIREBLU1"): ("FIREBLU2", (128, 128)),
}


def animation_fixture(row, fixtures):
    """Return the existing family geometry for a reviewed native frame only."""
    profile = ANIMATED_SOURCE_FRAMES.get((row["kind"], row["name"]))
    if profile is None or row.get("pattern_changed"):
        return None
    source, (width, height) = profile
    if row["pixels"].shape != (height, width, 4):
        return None
    return fixtures.get(source)


# These are electrical buttons in the original art. Carved faces, skulls,
# skin, mechanical lever switches and their decorative backing are excluded.
ELECTRICAL_SWITCHES = frozenset(
    "BRCOM BRIK BRN1 BRN2 BRNGN COMM COMP DIRT EXIT GRAY GRAY1 MET2 METAL "
    "MOD1 STARG STON1 STON2 STON6 STONE STRTN TEK VINE".split()
)


def _smooth(values, low, high):
    ramp = np.clip((values - low) / (high - low), 0.0, 1.0)
    return ramp * ramp * (3.0 - 2.0 * ramp)


def build_mask(row, context=None, fixture_mask=None):
    """Return a native mask plus attribution, or an explicit no-profile result.

    fixture_mask is the retained source-fixture interpretation used by the
    existing room emitters. The display/switch interpretation only extends it.
    Replaced DBP50 art must receive its own reviewed profile: borrowing a
    stock name alone never admits the stock window geometry.
    """
    context = context or {}
    pixels = np.asarray(row["pixels"])
    if pixels.ndim != 3 or pixels.shape[2] != 4 or pixels.dtype != np.uint8:
        raise ValueError("Emission input must be native uint8 RGBA source pixels")
    if context.get("pattern_changed") or row.get("pattern_changed"):
        return None, {"reason": "replacement art has no reviewed emissive profile"}
    name, kind = row["name"].upper(), row["kind"]
    height, width = pixels.shape[:2]
    mask = np.zeros((height, width), dtype=np.float32)
    sources = []
    if fixture_mask is not None:
        if fixture_mask.shape != mask.shape:
            raise ValueError("Fixture emission mask must match the source extent")
        mask = np.asarray(fixture_mask, dtype=np.float32).copy()
        sources.append("reviewed animation-frame lamp region" if (kind, name) in ANIMATED_SOURCE_FRAMES
                       else "reviewed source lamp region")

    rgb = pixels[:, :, :3].astype(np.float32)
    peak = rgb.max(axis=2)
    minimum = rgb.min(axis=2)
    saturation = (peak - minimum) / np.maximum(peak, 1.0)
    if kind == "wall" and name in DISPLAYS:
        extent, windows = DISPLAYS[name]
        if (width, height) == extent:
            window = np.zeros_like(mask)
            for x0, y0, x1, y1 in windows:
                window[y0:y1, x0:x1] = 1.0
            # Identical source thresholds across frames; no random flicker,
            # new colour, texture resampling or pulse driven by real time.
            signal = _smooth(saturation, 0.28, 0.60) * _smooth(peak, 32.0, 112.0)
            mask = np.maximum(mask, 112.0 * signal * window)
            sources.append("reviewed display window; source colour coverage")

    if (kind == "wall" and name.startswith(("SW1", "SW2")) and
            name[3:] in ELECTRICAL_SWITCHES):
        paired = context.get("paired_pixels")
        device = context.get("switch_mask")
        if (paired is not None and device is not None and
                paired.shape == pixels.shape and device.shape == mask.shape):
            pair_rgb = paired[:, :, :3].astype(np.float32)
            changed = np.any(pixels != paired, axis=2)
            # Only a brighter, saturated actuator belonging to the actual
            # composited switch device emits. The inactive lens and housing
            # stay reflective, and both source switch states remain intact.
            lit_state = _smooth(peak - pair_rgb.max(axis=2), 12.0, 56.0)
            signal = _smooth(saturation, 0.30, 0.62) * _smooth(peak, 72.0, 160.0)
            actuator = signal * lit_state * changed * np.clip(device, 0.0, 1.0)
            mask = np.maximum(mask, 148.0 * actuator)
            sources.append("paired switch state within source device alpha")

    mask[pixels[:, :, 3] != 255] = 0.0
    result = np.uint8(np.rint(np.clip(mask, 0.0, 190.0)))
    if not result.any():
        return None, {"reason": "no reviewed luminous source pixels"}
    return result, {
        "profile": "; ".join(sources),
        "extent": [width, height],
        "luminous_pixels": int(np.count_nonzero(result)),
        "coverage": round(float(np.count_nonzero(result) / result.size), 6),
        "maximum_mask": int(result.max()),
        "light_transport": "self-emission only; room illumination is independent",
    }
