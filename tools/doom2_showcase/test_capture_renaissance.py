"""Focused rejection tests for the capture reader and input transport."""
import json
import struct
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
from PIL import Image
from capture_renaissance import (wad_directory, input_demo, validate_observation, gameplay_records,
                                probe_records, compare_factory_sky, completed_view_wall_summary,
                                validate_submitted_art)


class FactorySkyPipelineTests(unittest.TestCase):
    def observation(self):
        material = {"name": "SKY2", "shader": 0, "layers": [
            {"semantic": "albedo", "source": {"lump": 6449, "width": 256, "height": 128},
             "sampler": {"available": True, "min_filter": 0, "mag_filter": 0,
                         "mipmap_mode": 0, "max_lod": .25, "anisotropy": False}}]}
        rows = [{"kind": "material", "data": material}]
        # Production DoRenderDome emits untextured fan caps and textured
        # strips; later stencil operations retain SKY2 as the bound material.
        for primitive, effect, special, count in ((3, 6, -1, 128), (4, 0, -1, 258),
                                                   (3, 0, 3, 4)):
            rows.append({"kind": "pipeline", "data": {"material": "SKY2", "draw_count": count,
                "key": {"DrawType": primitive, "shader": {"EffectState": effect,
                                                            "SpecialEffect": special}}}})
        return {"records": rows}

    def test_original_textured_strips_caps_and_stencil_are_distinguished(self):
        sky = validate_submitted_art(self.observation(), "MAP12")["sky"]
        self.assertEqual(sky["pipeline_effects"], [0, 6])
        self.assertEqual(sky["draw_roles"], {"textured_strips": 1, "untextured_caps": 1,
                                           "stencil_helpers": 1})

    def test_lit_sky_missing_geometry_and_unexpected_paths_are_rejected(self):
        for defect in ("material_pbr", "normal_layer", "strip_pbr", "strip_specular",
                       "textured_cap", "lit_cap", "missing_caps", "missing_strips",
                       "special", "primitive", "empty"):
            data = self.observation()
            material, cap, strip = [row["data"] for row in data["records"][:3]]
            if defect == "material_pbr":
                material["shader"] = 4
            elif defect == "normal_layer":
                material["layers"].append({"semantic": "normal"})
            elif defect in ("strip_pbr", "strip_specular"):
                strip["key"]["shader"]["EffectState"] = 4 if defect == "strip_pbr" else 3
            elif defect in ("textured_cap", "lit_cap"):
                cap["key"]["shader"]["EffectState"] = 0 if defect == "textured_cap" else 4
            elif defect == "missing_caps":
                del data["records"][1]
            elif defect == "missing_strips":
                del data["records"][2]
            elif defect == "special":
                cap["key"]["shader"]["SpecialEffect"] = 4
            elif defect == "primitive":
                strip["key"]["DrawType"] = 2
            else:
                strip["draw_count"] = 0
            with self.subTest(defect=defect), self.assertRaises(RuntimeError):
                validate_submitted_art(data, "MAP12")


class CompletedViewTimingTests(unittest.TestCase):
    def observation(self):
        rows = []
        for index, duration in enumerate((5.0, 8.0, 6.0), 1):
            identity = {"map": "MAP01", "gametic": index + 10, "level_tic": index + 5}
            rows.append({"kind": "frame", "frame": index,
                         "data": dict(identity, cpu_render_view_ms=2.0)})
            rows.append({"kind": "completed-view", "frame": index,
                         "data": dict(identity, wall_ms=duration,
                                      endpoint="normal-vulkan-update-return-after-graphics-fences")})
        return {"mode": "timing", "build": {"backend": "vulkan"}, "records": rows,
                "availability": {"completed_view_wall": {"available": True, "frames": 3,
                    "scope": "CPU wall interval through graphics-fence completion, not GPU time or game FPS"}}}

    def test_completed_wall_is_separate_and_paired_by_native_frame(self):
        result = completed_view_wall_summary(self.observation())
        self.assertEqual(result["samples"], [5, 8, 6])
        self.assertEqual((result["median"], result["p95"]), (6, 8))
        self.assertIn("not GPU time", result["measurement"])

    def test_missing_duplicate_stale_or_wrong_mode_endpoints_fail(self):
        for defect in ("missing", "duplicate", "map", "tic", "mode", "unavailable", "endpoint"):
            data = deepcopy(self.observation())
            if defect == "missing":
                data["records"].pop()
            elif defect == "duplicate":
                data["records"].append(deepcopy(data["records"][1]))
            elif defect == "map":
                data["records"][1]["data"]["map"] = "MAP02"
            elif defect == "tic":
                data["records"][1]["data"]["gametic"] += 1
            elif defect == "mode":
                data["mode"] = "frames"
            elif defect == "unavailable":
                data["availability"]["completed_view_wall"]["available"] = False
            else:
                data["records"][1]["data"]["endpoint"] = "before-submit"
            with self.subTest(defect=defect), self.assertRaises(RuntimeError):
                completed_view_wall_summary(data)

    def test_negative_nonfinite_or_truncated_wall_duration_fails(self):
        for duration in (-1.0, 1.9, float("nan"), float("inf")):
            data = self.observation()
            data["records"][1]["data"]["wall_ms"] = duration
            with self.subTest(duration=duration), self.assertRaises(RuntimeError):
                completed_view_wall_summary(data)


class EvidenceInputTests(unittest.TestCase):
    def test_black_sky_cannot_pass_a_matched_original_reference(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            image = Image.new("RGB", (640, 480), (149, 128, 114))
            image.save(root / "original.png")
            image.save(root / "enhanced.png")
            row = {"camera_first": {"position": [1824, 2848, 41]},
                   "submitted_art": {"sky": {"name": "SKY2", "pipeline_effects": [0]}},
                   "image": "original.png"}
            other = dict(row, image="enhanced.png")
            self.assertEqual(compare_factory_sky(root, row, other)["mean_absolute_rgb_delta"], [0, 0, 0])
            # The retained bad capture had a few nonblack pixels, so checking
            # only for a nonblank image or any visible sky would miss it.
            image.paste((1, 1, 1), (420, 8, 600, 48))
            image.putpixel((421, 9), (22, 22, 22))
            image.save(root / "enhanced.png")
            with self.assertRaisesRegex(RuntimeError, "sky pixels"):
                compare_factory_sky(root, row, other)

    def test_wad_bounds_rejected_before_native_execution(self):
        for data in (b"", b"IWAD" + struct.pack("<II", 1, 12),
                     b"IWAD" + struct.pack("<II", 100001, 12),
                     b"IWAD" + struct.pack("<II", 1, 12) + struct.pack("<II8s", 200, 1, b"TEST")):
            with self.assertRaises(RuntimeError):
                wad_directory(data)

    def test_valid_empty_lump_and_duplicate_names_retained(self):
        data = b"IWAD" + struct.pack("<II", 2, 12)
        data += struct.pack("<II8s", 12, 0, b"TEST") * 2
        self.assertEqual(wad_directory(data), [("TEST", b""), ("TEST", b"")])

    def test_input_transport_is_deterministic_and_bounded(self):
        with tempfile.TemporaryDirectory() as folder:
            a, b = Path(folder) / "a.lmp", Path(folder) / "b.lmp"
            input_demo(a, "MAP02", "door", 96)
            input_demo(b, "MAP02", "door", 96)
            raw = a.read_bytes()
            self.assertEqual(raw, b.read_bytes())
            self.assertEqual(len(raw), 13 + 96 * 4 + 1)
            self.assertEqual(raw[:4], bytes((109, 2, 1, 2)))
            self.assertEqual(raw[-1], 0x80)
            self.assertEqual([i for i in range(96) if raw[13 + 4 * i + 3] == 2], [24, 60])

    def observation(self):
        return {"build": {"commit": "a" * 40, "working_tree": "clean", "backend": "vulkan",
                          "device": "llvmpipe", "vulkan": {"device_type": 4, "ray_query_enabled": False}},
                "status": "COLLECTED_PENDING_VALIDATION", "observed_frames": 1,
                "dropped_records": 0, "records": [{"kind": "frame", "data": {"map": "MAP01"}}]}

    def test_source_and_physical_substitutions_rejected(self):
        for change in ("source", "dirty", "gpu", "dropped", "map", "incomplete"):
            data = self.observation()
            if change == "source":
                data["build"]["commit"] = "b" * 40
            elif change == "dirty":
                data["build"]["working_tree"] = "dirty"
            elif change == "gpu":
                data["build"]["vulkan"]["device_type"] = 2
            elif change == "dropped":
                data["dropped_records"] = 1
            elif change == "map":
                data["records"][0]["data"]["map"] = "MAP02"
            else:
                data["status"] = "FAIL"
            with self.subTest(change=change), self.assertRaises(RuntimeError):
                validate_observation(data, "a" * 40, "MAP01", 1, True)

    def test_exact_cpu_observation_is_accepted(self):
        self.assertEqual(len(validate_observation(self.observation(), "a" * 40, "MAP01", 1, True)), 1)

    def test_gameplay_actor_order_is_not_identity_and_incomplete_lists_fail(self):
        player = "D2K3_STATE 10 1.000000 2.000000 3.000000 97 42 0 Pistol\n"
        a = "D2K3_ACTOR 10 ZombieMan 12 4 0 20 1 7\n"
        b = "D2K3_ACTOR 10 DoomImp 4 8 0 60 3 2\n"
        end = "D2K3_ACTOR_END 10 2\n"
        self.assertEqual(gameplay_records(player + a + b + end), gameplay_records(player + b + a + end))
        self.assertNotEqual(gameplay_records(player + a + b + end),
                            gameplay_records(player.replace("97 42", "97 41") + a + b + end))
        self.assertNotEqual(gameplay_records(player + a + b + end),
                            gameplay_records(player + a + b.replace("60 3 2", "59 3 2") + end))
        for missing in (player + a + end, player + a + b, a + b + end):
            with self.assertRaises(RuntimeError):
                gameplay_records(missing)

    def test_actual_switch_probe_preserves_empty_upper_and_lower_textures(self):
        rows = probe_records("D2K3_PROBE 23 104.000000 [] [SW1COMM] []\n"
                             "D2K3_PROBE 24 104.000000 [] [SW2COMM] []\n")
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0][2:], ("", "SW1COMM", ""))
        self.assertEqual(rows[1][2:], ("", "SW2COMM", ""))


if __name__ == "__main__":
    unittest.main()
