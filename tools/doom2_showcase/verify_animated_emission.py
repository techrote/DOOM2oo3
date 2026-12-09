"""Review source-fire masks without writing any WAD pixels or derived images."""

import argparse
import hashlib
import json
from pathlib import Path
import struct

import numpy as np

from build import fixture_brightmap
from dbp50_effective import IWAD_SHA256
from emissive_surfaces import build_mask
from material_generator import Wad
from wall_materials import definitions


FAMILIES = (
    ("flat", ("LAVA1", "LAVA2", "LAVA3", "LAVA4")),
    ("wall", ("FIREWALA", "FIREWALB", "FIREWALL")),
    ("wall", ("FIRELAV3", "FIRELAVA")),
    ("wall", ("FIREMAG1", "FIREMAG2", "FIREMAG3")),
    ("wall", ("FIREBLU1", "FIREBLU2")),
)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def source_rows(wad):
    """Decode only the fourteen reviewed original frames, using native art."""
    lookup = {name: wad.lump(name) for name in ("PNAMES", "TEXTURE1", "TEXTURE2") if name in wad.by_name}
    table = definitions(lookup)
    for kind, names in FAMILIES:
        for name in names:
            if kind == "flat":
                indices = np.frombuffer(wad.lump(name), dtype=np.uint8).reshape(64, 64)
                pixels = np.zeros((64, 64, 4), dtype=np.uint8)
                pixels[:, :, :3] = wad.palette[indices]
                pixels[:, :, 3] = 255
            else:
                width, height, parts = table[name]
                pixels = np.zeros((height, width, 4), dtype=np.uint8)
                for x, y, patch_name in parts:
                    patch = wad.patch(patch_name)
                    ph, pw = patch.shape[:2]
                    x0, y0 = max(0, x), max(0, y)
                    x1, y1 = min(width, x + pw), min(height, y + ph)
                    if x1 <= x0 or y1 <= y0:
                        continue
                    source = patch[y0 - y:y1 - y, x0 - x:x1 - x]
                    target = pixels[y0:y1, x0:x1]
                    visible = source[:, :, 3] != 0
                    target[visible] = source[visible]
            yield {"kind": kind, "name": name, "pixels": pixels}


def mask_info(mask):
    if mask is None:
        return {"present": False, "luminous_pixels": 0}
    return {"present": True, "luminous_pixels": int(np.count_nonzero(mask)),
            "maximum_mask": int(mask.max()), "mask_sha256": digest(mask.tobytes())}


def review(iwad, animated):
    wad = Wad(iwad)
    if digest(wad.data) != IWAD_SHA256:
        raise ValueError("Expected the supported owner-supplied Doom II IWAD")
    raw_animated = animated.read_bytes()
    ranges = {}
    for at in range(0, len(raw_animated), 23):
        if raw_animated[at] == 255:
            break
        flags, last, first, ticks = struct.unpack_from("<B9s9sI", raw_animated, at)
        key = ("wall" if flags & 1 else "flat", first.rstrip(b"\0").decode(), last.rstrip(b"\0").decode())
        ranges[key] = ticks
    animation = []
    for kind, names in FAMILIES:
        ticks = ranges.get((kind, names[0], names[-1]))
        if ticks != 8:
            raise ValueError(f"Original animation range changed for {names}")
        animation.append({"kind": kind, "frames": names, "ticks_per_frame": ticks})
    frames = []
    for row in source_rows(wad):
        pixels = row["pixels"]
        before_hash = digest(pixels.tobytes())
        before = fixture_brightmap(row)
        candidate = fixture_brightmap(row, complete_animation=True)
        after, profile = build_mask(row, fixture_mask=candidate)
        if after is None or before_hash != digest(pixels.tobytes()):
            raise ValueError(f"Missing mask or modified source art for {row['name']}")
        if before is not None and not np.array_equal(before, after):
            raise ValueError(f"Existing reviewed mask changed for {row['name']}")
        frames.append({"kind": row["kind"], "name": row["name"],
                       "extent": [pixels.shape[1], pixels.shape[0]], "source_rgba_sha256": before_hash,
                       "before": mask_info(before), "after": mask_info(after),
                       "source_unchanged": True, "profile": profile})
    cmap = np.frombuffer(wad.lump("COLORMAP")[:32 * 256], dtype=np.uint8).reshape(32, 256)
    # Same rule as PaletteContainer::GenerateGlobalBrightmapFromColormap:
    # every level must retain its base remap, excluding near-black colours.
    fullbright = np.all(cmap == cmap[0], axis=0) & np.any(wad.palette[cmap[0]] >= 10, axis=1)
    return {"schema": "doom2oo3-animated-source-emission-003-v1", "status": "PASS_SOURCE_MASKS_ONLY",
            "iwad_sha256": IWAD_SHA256, "animated_lump_sha256": digest(raw_animated),
            "implementation_sha256": {name: digest((Path(__file__).resolve().parent / name).read_bytes())
                                       for name in ("build.py", "emissive_surfaces.py", "stageb_layout.py",
                                                    "material_generator.py", "wall_materials.py")},
            "scope": "Fourteen native source frames; no artwork files are written. This is not a rendered animation qualification.",
            "families": animation, "frames": frames,
            "previous_mask_count": sum(frame["before"]["present"] for frame in frames),
            "completed_mask_count": len(frames),
            "new_mask_names": [frame["name"] for frame in frames if not frame["before"]["present"]],
            "palette_fullbright_indices": np.flatnonzero(fullbright).tolist(),
            "fallback_scope": "Source COLORMAP only, without extra brightmap packs; a translated frame has its own FGameTexture brightmap.",
            "unchanged": ["All source RGBA bytes", "All eight existing reviewed masks", "Native ANIMATED timing", "Room-light emitter catalogue", "Original and emitter-only generator paths"],
            "pending": "Native resolved-frame binding and ON/OFF/restored pixel qualification; no physical-GPU acceptance."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--iwad", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.out.exists():
        parser.error("--out must name a new report")
    animated = Path(__file__).resolve().parents[2] / "wadsrc/static/filter/game-doomchex/animated.lmp"
    report = review(args.iwad, animated)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: report[key] for key in ("status", "previous_mask_count", "completed_mask_count", "new_mask_names", "palette_fullbright_indices")}, indent=2))


if __name__ == "__main__":
    main()
