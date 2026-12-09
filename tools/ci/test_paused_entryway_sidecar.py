from copy import deepcopy
import json
import math
import unittest

from capture_paused_entryway_sidecar import light_signature, qualify, same_scene

SOURCE = "a" * 40


def example():
    camera = {"position": [-103., 1050., 57.], "angles": [90., 6., 0.],
              "hardware_angles": [180., 7.18848, 0.], "fov": 90.}
    records = []
    for index in (1, 2):
        frame = {"map": "MAP01", "width": 640, "height": 480, "level_tic": 18,
                 "gametic": 90 + index, "camera": deepcopy(camera),
                 "shadow_puppets": {"requested": 0, "active": 0, "depth_softness": 1},
                 "settings": {"cl_capfps": False, "r_nointerpolate": True},
                 "stage_b": {"requested": True, "ambient": .65, "intensity": 1}}
        records.append({"kind": "frame", "frame": index, "data": frame})
        records.append({"kind": "material", "frame": index, "data": {"shader": 4}})
        for spot, emitter, kind in ((True, 0, 0), (False, 1, 0), (False, 0, 1)):
            light = {"map": "MAP01", "actor_tid": 0, "position": [0., 64., 24.],
                     "radius": 128., "strength": 1., "spot": spot, "stage_b_kind": emitter,
                     "type": kind, "semantic_key": f"MAP01:light:{index}",
                     "level_list_ordinal": index}
            records.append({"kind": "light-query", "frame": index, "data": {"light": light}})
    return {"build": {"commit": SOURCE, "working_tree": "clean", "backend": "vulkan",
                      "device": "llvmpipe", "vulkan": {"device_type": 4, "ray_query_enabled": False}},
            "mode": "state", "status": "COLLECTED_PENDING_VALIDATION",
            "observed_frames": 2, "dropped_records": 0, "records": records}


class PausedEntrywayTests(unittest.TestCase):
    def test_exact_paused_clock_and_all_light_properties(self):
        result = qualify(example(), "off", "state", SOURCE)
        self.assertEqual(result["level_tic"], 18)
        self.assertEqual(result["submitted_lights"]["count"], 3)
        json.dumps(result, allow_nan=False)

    def test_advancing_level_or_wrong_cadence_is_rejected(self):
        for fault in ("level", "cadence", "game"):
            raw = example()
            frames = [row["data"] for row in raw["records"] if row["kind"] == "frame"]
            if fault == "level":
                frames[1]["level_tic"] += 1
            elif fault == "game":
                frames[1]["gametic"] = frames[0]["gametic"]
            else:
                frames[1]["settings"]["r_nointerpolate"] = False
            with self.assertRaises(RuntimeError):
                qualify(raw, "off", "state", SOURCE)

    def test_light_radius_one_double_unit_is_not_hidden_by_rounding(self):
        raw = example()
        light = next(row["data"]["light"] for row in raw["records"]
                     if row["kind"] == "light-query" and row["frame"] == 2)
        light["radius"] = math.nextafter(light["radius"], math.inf)
        with self.assertRaisesRegex(RuntimeError, "Submitted light state changed"):
            qualify(raw, "off", "state", SOURCE)

    def test_independent_probe_requires_the_same_actual_paused_tic(self):
        first = qualify(example(), "off", "state", SOURCE)
        other = deepcopy(first)
        other["level_tic"] += 1
        with self.assertRaisesRegex(RuntimeError, "level_tic"):
            same_scene(first, other)

    def test_missing_emitter_or_flashlight_sample_is_rejected(self):
        raw = example()
        for row in raw["records"]:
            if row["kind"] == "light-query":
                row["data"]["light"]["stage_b_kind"] = 0
        with self.assertRaisesRegex(RuntimeError, "authored emitter"):
            light_signature(raw, 1)


if __name__ == "__main__":
    unittest.main()
