from copy import deepcopy
import json
import math
from pathlib import Path
import struct
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from aperture_variant import LUMP, numerical_receipt, replace_private_shader, strata, variant
from capture_aperture_experiment import qualify_static_camera

SOURCE = Path(__file__).resolve().parents[2] / "wadsrc/static/shaders/scene/shadowpuppet_depth.glsl"


class ApertureVariantTests(unittest.TestCase):
    def test_binary32_table_preserves_original_offset_order(self):
        receipt = numerical_receipt(4097)
        self.assertEqual(receipt["max_absolute_delta"], 0)
        self.assertEqual(receipt["binary32_offset_components"], 16 * 4097 * 7 * 2)
        self.assertEqual(len(strata()), 16)

    def test_private_archive_changes_one_member_and_rejects_wrong_source(self):
        source = SOURCE.read_bytes()
        candidate = variant(source)
        with TemporaryDirectory() as directory:
            archive = Path(directory) / "vkdoom.pk3"
            with ZipFile(archive, "w") as target:
                target.writestr(LUMP, source)
                target.writestr("engine-resource", b"must stay identical")
            receipt = replace_private_shader(archive, source, candidate)
            self.assertEqual(receipt["changed_members"], [LUMP])
            self.assertEqual(receipt["unchanged_decompressed_members"], 1)
            with ZipFile(archive) as target:
                self.assertEqual(target.read("engine-resource"), b"must stay identical")
            with self.assertRaisesRegex(ValueError, "differs from"):
                replace_private_shader(archive, source, candidate)

    def test_source_drift_and_noop_variants_are_rejected(self):
        source = SOURCE.read_bytes()
        with self.assertRaisesRegex(ValueError, "implementation changed"):
            variant(source.replace(b"2.39996323", b"2.0"))
        with TemporaryDirectory() as directory:
            archive = Path(directory) / "vkdoom.pk3"
            with ZipFile(archive, "w") as target:
                target.writestr(LUMP, source)
            with self.assertRaisesRegex(ValueError, "besides"):
                replace_private_shader(archive, source, source)


    def test_exact_gpu_input_precision_keeps_raw_roundoff_evidence(self):
        first = {"camera": {"position": [0., -64., 41.], "angles": [90., 0., 0.],
                            "hardware_angles": [180., 0., 0.], "fov": 90.}}
        second = deepcopy(first)
        second["camera"]["position"][2] = math.nextafter(41., math.inf)
        second["camera"]["fov"] = math.nextafter(90., -math.inf)
        receipt = qualify_static_camera([first, second], 90)
        self.assertEqual(receipt["effective"]["position"], [0., -64., 41.])
        self.assertEqual(receipt["raw_variation_frames"], 1)
        self.assertNotEqual(*receipt["raw_fov_bounds"])
        json.dumps(receipt, allow_nan=False)

    def test_one_binary32_unit_or_angle_change_is_rejected(self):
        first = {"camera": {"position": [0., -64., 41.], "angles": [90., 0., 0.],
                            "hardware_angles": [180., 0., 0.], "fov": 90.}}
        for fault in ("position", "fov", "angles"):
            changed = deepcopy(first)
            if fault == "angles":
                changed["camera"]["angles"][0] = math.nextafter(90., math.inf)
            else:
                value = 41. if fault == "position" else 90.
                bits = struct.unpack("<I", struct.pack("<f", value))[0]
                value = struct.unpack("<f", struct.pack("<I", bits + 1))[0]
                if fault == "position":
                    changed["camera"]["position"][2] = value
                else:
                    changed["camera"]["fov"] = value
            with self.assertRaisesRegex(RuntimeError, "exact binary32"):
                qualify_static_camera([first, changed], 90)
        first["camera"]["fov"] = math.nan
        with self.assertRaisesRegex(RuntimeError, "Invalid native"):
            qualify_static_camera([first], 90)

if __name__ == "__main__":
    unittest.main()
