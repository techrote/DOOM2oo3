"""Small binary controls for the read-only production SPIR-V inspector."""

import hashlib
import json
from pathlib import Path
import struct
from tempfile import TemporaryDirectory
import unittest

from inspect_shadow_aperture_spirv import SHADER_LUMP, cache_entries, inspect, spirv_functions


def instruction(opcode, *words):
    return [((len(words) + 1) << 16) | opcode, *words]


def literal(text):
    value = text.encode() + b"\0"
    value += b"\0" * (-len(value) % 4)
    return list(struct.unpack("<" + "I" * (len(value) // 4), value))


def module(transcendentals=True):
    # These are parser fixtures, not claimed compilable or native shader code.
    words = [0x07230203, 0x10400, 0, 32, 0]
    words += instruction(11, 1, *literal("GLSL.std.450"))
    words += instruction(5, 10, *literal("ShadowPuppetDepthVisibility(struct-DynLightInfo;"))
    words += instruction(5, 11, *literal("PuppetDiskVisibility(i1;vf2;vf2;f1;"))
    words += instruction(54, 2, 10, 0, 3)
    words += instruction(246, 20, 21, 0)
    if transcendentals:
        for index, op in enumerate((13, 14, 31)):
            words += instruction(12, 2, 4 + index, 1, op, 7)
    words += instruction(57, 2, 8, 11)
    words += instruction(56)
    words += instruction(54, 2, 11, 0, 3)
    words += instruction(96, 2, 9, 15, 16, 17)
    words += instruction(56)
    return struct.pack("<" + "I" * len(words), *words)


def cache(code, shader_hash):
    integer = lambda value: struct.pack("<I", value)
    string = lambda value: integer(len(value.encode())) + value.encode()
    return (b"shadercache" + integer(2) + integer(1) + string("4-synthetic-parser-fixture") +
            struct.pack("<Q", 0) + integer(len(code) // 4) + code + integer(1) +
            string(SHADER_LUMP) + b"\x01" + string(shader_hash))


class ShadowApertureSpirvTests(unittest.TestCase):
    def test_counts_only_named_helper_functions(self):
        functions = spirv_functions(module())
        target = functions["ShadowPuppetDepthVisibility"]
        self.assertEqual(target["transcendentals"], {"Sin": 1, "Cos": 1, "Sqrt": 1})
        self.assertEqual(target["loop_merges"], 1)
        self.assertEqual(target["image_gathers"], 0)
        self.assertEqual(target["helper_call_sites"]["PuppetDiskVisibility"], 1)
        self.assertEqual(functions["PuppetDiskVisibility"]["image_gathers"], 1)
        self.assertEqual(spirv_functions(module(False))["ShadowPuppetDepthVisibility"]["transcendentals"],
                         {"Sin": 0, "Cos": 0, "Sqrt": 0})

    def test_truncated_cache_and_spirv_are_rejected(self):
        original = cache(module(), "a" * 40)
        for value in (original[:-1], original + b"extra", original[:14]):
            with self.subTest(size=len(value)), self.assertRaises(ValueError):
                list(cache_entries(value))
        for value in (module()[:-1], module()[:20] + struct.pack("<I", 0), module()[:-4]):
            with self.subTest(size=len(value)), self.assertRaises(ValueError):
                spirv_functions(value)

    def test_native_identity_cache_path_and_include_hash_are_bound(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            path = root / "shadercache.zdsc"
            shader = root / "source.glsl"
            observation = root / "observation.renderer.json"
            shader.write_bytes(b"// synthetic parser fixture\n")
            digest = hashlib.sha1(shader.read_bytes()).hexdigest()
            path.write_bytes(cache(module(), digest))
            source = "a" * 40
            raw = {"status": "COLLECTED_PENDING_VALIDATION", "observed_frames": 1, "dropped_records": 0,
                   "build": {"commit": source, "working_tree": "clean", "backend": "vulkan",
                             "vulkan": {"device_type": 4, "ray_query_enabled": False},
                             "application_cache": {"available": True, "path": str(root)}}}
            observation.write_text(json.dumps(raw))
            result = inspect(path, shader, observation, source)
            self.assertEqual(result["modules_with_compiled_helper"], 1)
            self.assertEqual(result["production_shader_sha1"], digest)
            with self.assertRaisesRegex(ValueError, "exact-source"):
                inspect(path, shader, observation, "b" * 40)
            raw["build"]["application_cache"]["path"] = str(root / "foreign")
            observation.write_text(json.dumps(raw))
            with self.assertRaisesRegex(ValueError, "isolated native observation"):
                inspect(path, shader, observation, source)
            raw["build"]["application_cache"]["path"] = str(root)
            observation.write_text(json.dumps(raw))
            shader.write_bytes(b"// different source\n")
            with self.assertRaisesRegex(ValueError, "production GLSL"):
                inspect(path, shader, observation, source)


if __name__ == "__main__":
    unittest.main()
