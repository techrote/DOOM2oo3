"""Reject confounded ambient comparisons without running a renderer."""

from copy import deepcopy
from pathlib import Path
import tempfile
import unittest

from PIL import Image

from capture_material_ambient import (AMBIENTS, compare_rows, pixel_regions,
                                     submitted_signature, validate_ambient)


class AmbientComparisonTests(unittest.TestCase):
    def observation(self):
        return {"records": [
            {"kind": "material", "data": {"context": {"gametic": 70}, "name": "COMPSTA1",
                "shader": 4, "resource": {"address": 30}, "layers": [{"binding": 0,
                "semantic": "albedo", "source": {"lump": 20}, "sampler": {"min_filter": 0}}]}},
            {"kind": "pipeline", "data": {"context": {"gametic": 70}, "material": "COMPSTA1",
                "key": {"shader": {"EffectState": 4}}, "draw_count": 6}},
            {"kind": "sprite-basis", "data": {"context": {"gametic": 70}, "material": "POSSA1",
                "surface": {"actor_sprite": 4, "actor_frame": 0}, "light_index": 40}},
            {"kind": "light-query", "data": {"actor_class": "ZombieMan", "actor_tid": 0,
                "query_position": [12, 24, 8], "portal_group": 0,
                "light": {"semantic_key": "MAP01:light:3", "level_list_ordinal": 3,
                          "position": [0, 4, 80], "strength": 100}}},
        ]}

    def rows(self):
        signature = submitted_signature(self.observation())
        return [{"source_sha": "a" * 40, "camera_first": [0, 1, 2], "camera_last": [0, 1, 2],
                 "settings": {"gl_texture_filter": 0}, "submitted_signature": signature,
                 "resolution": [640, 480], "observed_frames": 1, "shadow_requested": [0],
                 "shadow_active": [0], "stage_b": {"requested": True, "ambient": ambient,
                    "intensity": 1, "ambient_specular": .35}, "image": f"{ambient}.png",
                 "pixel_regions": {"corner": {"mean_encoded_rgb": [1, 2, 3]}}}
                for ambient in AMBIENTS]

    def test_process_identity_and_repeated_queries_do_not_fake_a_scene_change(self):
        first = self.observation()
        second = deepcopy(first)
        second["records"][0]["data"]["context"]["gametic"] = 95
        second["records"][0]["data"]["resource"]["address"] = 900
        second["records"][2]["data"]["light_index"] = 88
        second["records"][3]["data"]["light"]["semantic_key"] = "MAP01:light:9"
        second["records"][3]["data"]["light"]["level_list_ordinal"] = 9
        second["records"].append(deepcopy(second["records"][3]))
        second["records"].append({"kind": "light-query", "data": {
            "actor_class": "ZombieMan", "actor_tid": 0, "query_position": [12, 24, 8],
            "decision": "query-summary", "considered": 1, "selected": 1}})
        self.assertEqual(submitted_signature(first), submitted_signature(second))

    def test_actual_art_shader_actor_light_or_draw_changes_are_detected(self):
        original = submitted_signature(self.observation())
        for defect in ("sampler", "shader", "actor_frame", "actor_position", "light", "draws", "missing"):
            data = self.observation()
            if defect == "sampler":
                data["records"][0]["data"]["layers"][0]["sampler"]["min_filter"] = 1
            elif defect == "shader":
                data["records"][1]["data"]["key"]["shader"]["EffectState"] = 0
            elif defect == "actor_frame":
                data["records"][2]["data"]["surface"]["actor_frame"] = 1
            elif defect == "actor_position":
                data["records"][3]["data"]["query_position"][0] += 1
            elif defect == "light":
                data["records"][3]["data"]["light"]["strength"] += 1
            elif defect == "draws":
                data["records"].append(deepcopy(data["records"][1]))
            else:
                data["records"].pop(2)
            with self.subTest(defect=defect):
                if defect == "missing":
                    with self.assertRaises(RuntimeError):
                        submitted_signature(data)
                else:
                    self.assertNotEqual(original, submitted_signature(data))

    def test_requested_ambient_alone_cannot_pass_a_confounded_comparison(self):
        self.assertEqual(compare_rows(self.rows())["ambient_values"], list(AMBIENTS))
        for defect in ("ambient", "specular", "intensity", "shadow", "camera", "sampler", "source", "actor", "missing"):
            rows = self.rows()
            if defect in ("ambient", "specular", "intensity"):
                key = "ambient_specular" if defect == "specular" else defect
                rows[1]["stage_b"][key] = .99
            elif defect == "shadow":
                rows[1]["shadow_active"] = [2]
            elif defect == "camera":
                rows[1]["camera_first"] = [1, 1, 2]
            elif defect == "sampler":
                rows[1]["settings"]["gl_texture_filter"] = 6
            elif defect == "source":
                rows[1]["source_sha"] = "b" * 40
            elif defect == "actor":
                rows[1]["submitted_signature"] = {"actors": {"sha256": "changed"}}
            else:
                rows.pop()
            with self.subTest(defect=defect), self.assertRaises(RuntimeError):
                compare_rows(rows)

    def test_pixel_statistics_name_their_encoded_threshold_and_bounds(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "native.png"
            Image.new("RGB", (640, 480), (8, 16, 8)).save(path)
            result = pixel_regions(path, {"sample": (1, 2, 11, 12)})["sample"]
            self.assertEqual(result["pixels"], 100)
            self.assertEqual(result["mean_encoded_rgb"], [8, 16, 8])
            self.assertEqual(result["fraction_max_rgb_at_most_8"], 0)
            self.assertEqual(result["fraction_max_rgb_at_most_16"], 1)
            with self.assertRaises(RuntimeError):
                pixel_regions(path, {"invalid": (0, 0, 641, 480)})


if __name__ == "__main__":
    unittest.main()
