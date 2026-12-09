"""Adverse controls for the native emission fixture's image oracle."""

import json
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from PIL import Image

from capture_material_emission import (CONTROL, MATERIAL, SIZE, compare, prepare, software_driver,
                                       validate_albedo_sampling, validate_build)


class EmissionCaptureTests(unittest.TestCase):
    def test_actual_albedo_sampler_must_match_nearest_request(self):
        sampler = {"available": True, "min_filter": 0, "mag_filter": 0,
                   "mipmap_mode": 0, "max_lod": 0.25, "anisotropy": False}
        material = {"layers": [{"semantic": "albedo", "sampler": sampler},
                               {"semantic": "normal", "sampler": {"min_filter": 1, "mag_filter": 1}}]}
        submitted = {MATERIAL: [deepcopy(material)], CONTROL: [deepcopy(material)]}
        self.assertEqual(validate_albedo_sampling(submitted), 2)
        # A requested CVAR value alone does not establish the selected sampler.
        # Preserve explicit smooth auxiliary layers while rejecting stale albedo.
        for key, value in (("min_filter", 1), ("mag_filter", 1), ("mipmap_mode", 1),
                           ("max_lod", 100), ("anisotropy", True), ("available", False)):
            candidate = deepcopy(submitted)
            candidate[MATERIAL][0]["layers"][0]["sampler"][key] = value
            with self.subTest(key=key), self.assertRaisesRegex(RuntimeError, "nearest sampler"):
                validate_albedo_sampling(candidate)

    def example(self, root, *, off_changes=True, restored_matches=True, floor_changes=False):
        default = root / "default"
        sequence = root / "sequence"
        default.mkdir()
        sequence.mkdir()
        reference = Image.new("RGB", SIZE, (72, 72, 72))
        reference.paste((24, 90, 184), (260, 130, 380, 210))
        reference.save(default / "default.png")
        pose = {"position": [0, -96, 41], "angles": [90, -10, 0],
                "hardware_angles": [90, -10, 0], "fov": 90}
        original = {"folder": default, "build": {"commit": "test-image-oracle"},
                    "observed": [{"image": "default.png", "strength": 1, "master_enabled": True, "camera": pose}]}
        series = {"folder": sequence, "build": original["build"], "observed": []}
        for index, strength in enumerate((1, 1, 0, 0, 1, 1, 0, 0, 1, 1)):
            image = reference.copy()
            if strength == 0 and off_changes:
                image.paste((6, 22, 46), (260, 130, 380, 210))
            if strength == 0 and floor_changes:
                image.putpixel((5, SIZE[1] - 5), (0, 0, 0))
            if index >= 4 and strength == 1 and not restored_matches:
                image.putpixel((300, 160), (0, 0, 0))
            name = f"frame{index}.png"
            image.save(sequence / name)
            series["observed"].append({"image": name, "strength": strength,
                                       "master_enabled": index not in (6, 7), "camera": pose})
        return original, series

    def test_bounded_toggle_and_exact_restoration(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            result = compare(root, *self.example(root))
            self.assertEqual(result["off_vs_default"]["pixels_over_2"], 120 * 80)
            self.assertEqual(result["restore_vs_default"]["changed_pixels"], 0)
            self.assertEqual([phase["strength"] for phase in result["phases"]], [1, 0, 1, 0, 1])
            self.assertEqual(result["master_restore_vs_default"]["changed_pixels"], 0)
            self.assertEqual(result["master_vs_selected_off_changed_pixels"], 0)

    def test_global_leakage_or_absent_master_toggle_is_rejected(self):
        for altered_frames in ((2, 3), (6, 7)):
            with self.subTest(frames=altered_frames), TemporaryDirectory() as temporary:
                root = Path(temporary)
                default, sequence = self.example(root)
                for index in altered_frames:
                    sequence["observed"][index]["master_enabled"] = not sequence["observed"][index]["master_enabled"]
                with self.assertRaisesRegex(RuntimeError, "leaked material ownership"):
                    compare(root, default, sequence)

    def test_missing_initial_on_phase_remains_incomplete(self):
        # The 193173d native run captured all 128 frames, but map setup hid
        # its initial ON hold. Retain the strict same-process five-phase gate.
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            default, sequence = self.example(root)
            sequence["observed"] = sequence["observed"][2:]
            with self.assertRaisesRegex(RuntimeError, "Missing selected and master"):
                compare(root, default, sequence)

    def test_absent_effect_restore_drift_and_unrelated_floor_change_are_rejected(self):
        for arguments, reason in (({"off_changes": False}, "no bounded visible effect"),
                                  ({"restored_matches": False}, "exactly preserve default"),
                                  ({"floor_changes": True}, "unrelated foreground floor")):
            with self.subTest(arguments=arguments), TemporaryDirectory() as temporary:
                root = Path(temporary)
                with self.assertRaisesRegex(RuntimeError, reason):
                    compare(root, *self.example(root, **arguments))

    def test_fixture_references_source_art_and_contains_only_synthetic_images(self):
        with TemporaryDirectory() as temporary:
            path = Path(temporary) / "fixture.pk3"
            prepare(path)
            with ZipFile(path) as package:
                self.assertEqual(package.testzip(), None)
                names = package.namelist()
                self.assertIn("maps/EM003000.wad", names)
                self.assertIn(b'texturemiddle="COMPSTA1"', package.read("maps/EM003000.wad"))
                self.assertEqual(sum(name.endswith(".png") for name in names), 8)
                self.assertFalse(any("compsta1" in name.lower() for name in names))

    def test_missing_or_physical_icd_is_rejected_before_renderer_execution(self):
        with patch.dict("os.environ", {}, clear=True):
            with self.assertRaisesRegex(RuntimeError, "Select one software Vulkan ICD"):
                software_driver()
        with TemporaryDirectory() as temporary:
            path = Path(temporary) / "physical.json"
            path.write_text(json.dumps({"ICD": {"library_path": "libvulkan_radeon.so"}}))
            with patch.dict("os.environ", {"VK_ICD_FILENAMES": str(path)}, clear=True):
                with self.assertRaisesRegex(RuntimeError, "explicit Lavapipe or SwiftShader"):
                    software_driver()

    def test_stale_dirty_or_physical_runtime_cannot_validate_as_software_evidence(self):
        identity = "a" * 40
        raw = {"status": "COLLECTED_PENDING_VALIDATION", "observed_frames": 128, "dropped_records": 0,
               "build": {"commit": identity, "working_tree": "clean", "backend": "vulkan",
                         "device": "llvmpipe (LLVM)", "vulkan": {"device_type": 4, "ray_query_enabled": False}}}
        self.assertEqual(validate_build(raw, identity, 128), raw["build"])
        for key, value in (("commit", "b" * 40), ("working_tree", "dirty"), ("backend", "other"),
                           ("device", "Discrete GPU"), ("device_type", 2), ("ray_query_enabled", True)):
            candidate = deepcopy(raw)
            owner = candidate["build"]["vulkan"] if key in ("device_type", "ray_query_enabled") else candidate["build"]
            owner[key] = value
            with self.subTest(key=key), self.assertRaises(RuntimeError):
                validate_build(candidate, identity, 128)


if __name__ == "__main__":
    unittest.main()
