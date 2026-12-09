"""Reject confounded ambient comparisons without running a renderer."""

from copy import deepcopy
from pathlib import Path
import tempfile
import unittest

from PIL import Image

from capture_material_ambient import (AMBIENTS, compare_rows, pixel_regions,
                                     paused_submitted_signature, submitted_signature, validate_ambient)
from capture_renaissance import static_pause_clock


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
                 "resolution": [640, 480], "observed_frames": 2, "shadow_requested": [0],
                 "level_tics": [8, 8], "static_clock": {"method": "ordinary-console-pause",
                    "delay_console_ticks": 8, "level_tic": 8, "retained_frames": 2},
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
        for defect in ("ambient", "specular", "intensity", "shadow", "camera", "sampler", "source", "actor", "level_clock", "missing"):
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
            elif defect == "level_clock":
                rows[1]["level_tics"] = [9, 9]
                rows[1]["static_clock"]["level_tic"] = 9
            else:
                rows.pop()
            with self.subTest(defect=defect), self.assertRaises(RuntimeError):
                compare_rows(rows)


    def test_pause_stops_level_time_but_keeps_the_native_frame_clock_running(self):
        # Observed 9b6 Entryway values: transport is deliberately not
        # interpreted as a wait-8 -> level-tic-8 deadline.
        frames = [{"level_tic": 18, "gametic": 65}, {"level_tic": 18, "gametic": 69}]
        self.assertEqual(static_pause_clock(frames), {"method": "ordinary-console-pause",
            "delay_console_ticks": 8, "level_tic": 18, "retained_frames": 2})
        for tic in (3, 8, 56):
            actual = [{"level_tic": tic, "gametic": tic + 20},
                      {"level_tic": tic, "gametic": tic + 24}]
            self.assertEqual(static_pause_clock(actual)["level_tic"], tic)
        for defect in ("unpaused", "duplicate", "backwards", "before_camera", "noninteger", "missing"):
            actual = deepcopy(frames)
            if defect == "unpaused":
                actual[1]["level_tic"] += 1
            elif defect == "duplicate":
                actual[1]["gametic"] = actual[0]["gametic"]
            elif defect == "backwards":
                actual[1]["gametic"] = actual[0]["gametic"] - 1
            elif defect == "before_camera":
                for frame in actual:
                    frame["level_tic"] = 2
            elif defect == "noninteger":
                actual[1]["level_tic"] = 18.0
            else:
                actual.pop()
            with self.subTest(defect=defect), self.assertRaises(RuntimeError):
                static_pause_clock(actual)

    def test_paused_packet_still_rejects_any_light_pulse_or_material_drift(self):
        packet = {"records": [dict(deepcopy(row), frame=frame) for frame in (1, 2)
                              for row in self.observation()["records"]]}
        self.assertEqual(paused_submitted_signature(packet),
                         submitted_signature(self.observation()))
        for defect in ("pulse", "art", "missing"):
            actual = deepcopy(packet)
            if defect == "pulse":
                # Retained 1dd Entryway changed only pulse radius/strength at
                # adjacent tics; neither light field may be dropped by the fix.
                actual["records"][-1]["data"]["light"]["strength"] += .41
            elif defect == "art":
                actual["records"][4]["data"]["shader"] = 0
            else:
                actual["records"] = actual["records"][:4]
            with self.subTest(defect=defect), self.assertRaises(RuntimeError):
                paused_submitted_signature(actual)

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
