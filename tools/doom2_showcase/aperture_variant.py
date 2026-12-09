"""Build an explicitly experimental resource variant; never edit production GLSL."""
from __future__ import annotations
import hashlib
import math
from pathlib import Path
import struct
from zipfile import ZipFile

import numpy as np

LUMP = "shaders/scene/shadowpuppet_depth.glsl"
ANGLE_LINE = "\tconst float goldenAngle = 2.39996323;"
RUNTIME_TERMS = ("\t\tfloat angle = float(i) * goldenAngle;\n"
                 "\t\tvec2 direction = vec2(cos(angle), sin(angle));\n"
                 "\t\tfloat distance = sqrt((float(i) + 0.5) / float(pairs)) * radius;")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def f32(value):
    return struct.unpack("<f", struct.pack("<f", value))[0]


def strata():
    golden = f32(2.39996323)
    return [(f32(math.cos(f32(i * golden))), f32(math.sin(f32(i * golden))),
             f32(math.sqrt(f32(f32(i + .5) / 16)))) for i in range(16)]


def variant(source: bytes) -> bytes:
    text = source.decode("utf-8")
    require(text.count(ANGLE_LINE) == text.count(RUNTIME_TERMS) == 1,
            "Production aperture implementation changed; review the experiment")
    values = ["\t\tvec3(" + ", ".join(format(v, ".9g") if v != int(v) else f"{int(v)}.0"
                                     for v in row) + ")" for row in strata()]
    table = ("\t// Experiment: binary32 direction and equal-area radial strata.\n"
             "\t// Retain distance=scale*radius, then direction*distance/size order.\n"
             "\tconst vec3 apertureStrata[16] = vec3[16](\n" + ",\n".join(values) + ");")
    return text.replace(ANGLE_LINE, table).replace(
        RUNTIME_TERMS, "\t\tvec3 stratum = apertureStrata[i];\n"
        "\t\tvec2 direction = stratum.xy;\n"
        "\t\tfloat distance = stratum.z * radius;").encode("utf-8")


def numerical_receipt(samples=65537):
    """Check table serialization and the original binary32 multiplication order.

    Host sin/cos are rounded to binary32; this is not a GPU intrinsic guarantee.
    The independently rendered pixel comparison remains necessary.
    """
    require(samples >= 2, "Aperture numerical sweep needs multiple radii")
    radius = np.linspace(0, 24, samples, dtype=np.float32)
    offsets = 0
    maximum = 0.0
    for row in strata():
        reference = np.asarray(row, dtype=np.float32)
        encoded = np.asarray([float(format(v, ".9g")) for v in row], dtype=np.float32)
        require(np.array_equal(reference, encoded), "Table decimal did not preserve binary32 strata")
        for size in (64, 128, 256, 512, 1024, 2048, 4096):
            original = (reference[:2] * (reference[2] * radius[:, None])) / np.float32(size)
            table = (encoded[:2] * (encoded[2] * radius[:, None])) / np.float32(size)
            maximum = max(maximum, float(np.max(np.abs(original - table))))
            offsets += original.size
            require(np.array_equal(original, table), "Aperture offset arithmetic changed")
    return {"binary32_offset_components": offsets, "radii": samples, "radius_range": [0, 24],
            "texture_sizes": [64, 128, 256, 512, 1024, 2048, 4096], "max_absolute_delta": maximum,
            "scope": "Host sin/cos rounded to binary32 at binary32 input angles; preserves multiplication order. GPU intrinsic approximations require native pixel checks."}


def members(path: Path):
    with ZipFile(path) as archive:
        names = archive.namelist()
        require(len(names) == len(set(names)), "Duplicate base-archive members")
        return {name: hashlib.sha256(archive.read(name)).hexdigest() for name in names}


def replace_private_shader(archive: Path, source: bytes, replacement: bytes):
    before = members(archive)
    require(LUMP in before and before[LUMP] == hashlib.sha256(source).hexdigest(),
            "Native base-archive shader differs from the exact checked-out source")
    staged = archive.with_suffix(".experiment.tmp")
    require(not staged.exists(), "Experimental archive staging path already exists")
    with ZipFile(archive) as old, ZipFile(staged, "w") as new:
        for entry in old.infolist():
            new.writestr(entry, replacement if entry.filename == LUMP else old.read(entry.filename))
    after = members(staged)
    require(before.keys() == after.keys(), "Experiment added or removed archive members")
    changed = sorted(name for name in before if before[name] != after[name])
    require(changed == [LUMP], "Experiment changed something besides the private shadow helper")
    staged.replace(archive)
    return {"unchanged_decompressed_members": len(before) - 1, "changed_members": changed,
            "original_shader_sha256": before[LUMP], "variant_shader_sha256": after[LUMP]}
