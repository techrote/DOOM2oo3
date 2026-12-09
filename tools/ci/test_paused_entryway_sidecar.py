from copy import deepcopy
import json
import math
import unittest

from capture_paused_entryway_sidecar import flashlight_signature, light_signature, qualify, same_scene

SOURCE = "a" * 40


def example():
    camera = {"position": [-103., 1050., 57.],
              "angles": [90., 71582788 * (360.0 / 4294967296.0), 0.],
              "hardware_angles": [180., 7.18848, 0.], "fov": 90.}
    records = []
    for index in (1, 2):
        frame = {"map": "MAP01", "width": 640, "height": 480, "level_tic": 18,
                 "gametic": 90 + index, "camera": deepcopy(camera),
                 "shadow_puppets": {"requested": 0, "active": 0, "depth_softness": 1},
                 "settings": {"cl_capfps": False, "r_nointerpolate": True},
                 "stage_b": {"requested": True, "ambient": .65, "intensity": 1},
                 "authored_lights": 55, "active_lights": 55, "spot_lights": 3,
                 "relief_flashlight_lights": 3, "subtractive_lights": 0, "additive_lights": 0}
        records.append({"kind": "frame", "frame": index, "data": frame})
        records.append({"kind": "material", "frame": index, "data": {"shader": 4}})
        # Three distinct native beam actors intentionally have identical reduced
        # LightJson properties; their accepted optical directions are separate.
        for ordinal, (spot, emitter, kind) in enumerate(
                ((True, 0, 0), (True, 0, 0), (True, 0, 0), (False, 1, 0), (False, 0, 1))):
            light = {"map": "MAP01", "actor_tid": 0, "position": [0., 64., 24.],
                     "radius": 128., "strength": 1., "spot": spot, "stage_b_kind": emitter,
                     "type": kind, "semantic_key": f"MAP01:light:{ordinal}",
                     "level_list_ordinal": ordinal}
            for _ in range(2):
                records.append({"kind": "light-query", "frame": index,
                                "data": {"light": deepcopy(light)}})
        for ordinal in range(3):
            pose = {"beam_ordinal": ordinal, "owner_tid": 0, "map": "MAP01", "portal_group": 0,
                    "light_actor_tid": 0, "light_actor_class": "SDVKLocalFlashlightBeam",
                    "position": [-103., 1067., 67.], "direction": [(ordinal - 1) * .1, 1., -.1],
                    "up": [0., .1, 1.], "head_offset": [16., 0., 12.],
                    "head_direction": [1., (ordinal - 1) * .1, 0.], "view_fraction": 1.}
            records.append({"kind": "flashlight-pose", "frame": index, "data": pose})
    return {"build": {"commit": SOURCE, "working_tree": "clean", "backend": "vulkan",
                      "device": "llvmpipe", "vulkan": {"device_type": 4, "ray_query_enabled": False}},
            "mode": "state", "status": "COLLECTED_PENDING_VALIDATION",
            "observed_frames": 2, "dropped_records": 0, "records": records}


class PausedEntrywayTests(unittest.TestCase):
    def test_exact_paused_clock_and_all_light_properties(self):
        result = qualify(example(), "off", "state", SOURCE)
        self.assertEqual(result["level_tic"], 18)
        self.assertEqual(result["submitted_lights"]["count"], 5)
        self.assertEqual(result["accepted_flashlight_poses"]["count"], 3)
        self.assertEqual(result["native_light_census"]["active_lights"], 55)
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
        for row in raw["records"]:
            if (row["kind"] == "light-query" and row["frame"] == 2
                    and row["data"]["light"]["semantic_key"] == "MAP01:light:0"):
                light = row["data"]["light"]
                light["radius"] = math.nextafter(light["radius"], math.inf)
        with self.assertRaisesRegex(RuntimeError, "Submitted light state changed"):
            qualify(raw, "off", "state", SOURCE)

    def test_disappearance_of_one_identical_physical_light_is_rejected(self):
        raw = example()
        raw["records"] = [row for row in raw["records"] if not
                          (row["kind"] == "light-query" and row["frame"] == 2
                           and row["data"]["light"]["semantic_key"] == "MAP01:light:1")]
        self.assertEqual(light_signature(raw, 1)["count"], 5)
        self.assertEqual(light_signature(raw, 2)["count"], 4)
        with self.assertRaisesRegex(RuntimeError, "Submitted light state changed"):
            qualify(raw, "off", "state", SOURCE)

    def test_query_reuse_requires_identical_properties_for_one_native_key(self):
        raw = example()
        light = next(row["data"]["light"] for row in raw["records"]
                     if row["kind"] == "light-query" and row["frame"] == 1)
        light["radius"] += 1
        with self.assertRaisesRegex(RuntimeError, "between receiver queries"):
            light_signature(raw, 1)

    def test_missing_or_changed_accepted_optical_pose_is_rejected(self):
        raw = example()
        row = next(row for row in raw["records"]
                   if row["kind"] == "flashlight-pose" and row["frame"] == 2)
        row["data"]["direction"][0] += .01
        with self.assertRaisesRegex(RuntimeError, "Accepted flashlight poses changed"):
            qualify(raw, "off", "state", SOURCE)
        raw["records"].remove(row)
        with self.assertRaisesRegex(RuntimeError, "incomplete or duplicated"):
            flashlight_signature(raw, 2)

    def test_native_census_is_bound_separately_from_queried_subset(self):
        raw = example()
        frame = next(row["data"] for row in raw["records"] if row["kind"] == "frame" and row["frame"] == 2)
        frame["active_lights"] -= 1
        with self.assertRaisesRegex(RuntimeError, "Native light census changed"):
            qualify(raw, "off", "state", SOURCE)

    def test_fov_compares_exact_api_binary32_and_retains_raw_values(self):
        raw = example()
        frame = next(row["data"] for row in raw["records"] if row["kind"] == "frame" and row["frame"] == 2)
        frame["camera"]["fov"] = math.nextafter(90., -math.inf)
        result = qualify(raw, "off", "state", SOURCE)
        self.assertEqual(result["camera"]["fov"], 90.)
        self.assertEqual(result["raw_fov_bounds"], [89.99999999999999, 90.])
        self.assertEqual(result["raw_fov_variation_frames"], 1)
        frame["camera"]["fov"] = 90. + 2. ** -17
        with self.assertRaisesRegex(RuntimeError, "Paused pose"):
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
