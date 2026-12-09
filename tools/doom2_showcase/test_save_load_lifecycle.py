import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from capture_save_load_lifecycle import FRAMES, qualify, read_save

SOURCE = "a" * 40


def example():
    worlds = "D2L_WORLD 1 MAP01 0 0\nD2L_WORLD 2 MAP01 1 72\nD2L_WORLD 3 MAP02 0 0\n"
    states = []
    records = []
    times = {1: range(35, 96), 2: range(73, 89), 3: range(51)}
    for generation, tics in ((1, range(1, 97)), (2, range(73, 89)), (3, range(51))):
        name = "MAP02" if generation == 3 else "MAP01"
        for tic in tics:
            enabled = generation == 2 or (generation == 1 and 48 <= tic < 84) or (generation == 3 and tic >= 12)
            value = int(enabled)
            states.append(f"D2L_STATE {generation} {name} {tic} 0.0 0.0 0.0 100 50 DoomPlayer 0 {value} {value} {value}\n")
    ordinal = 0
    for generation, tics in times.items():
        name = "MAP02" if generation == 3 else "MAP01"
        for tic in tics:
            ordinal += 1
            frame = {"map": name, "level_tic": tic, "width": 320, "height": 240, "hardware_renderer": True,
                     "stage_b": {"requested": True}, "shadow_puppets": {"requested": 2}}
            resource = {"levelmesh": {"owner": 100 + generation}, "descriptor_failures": 0,
                        "descriptor_invalid_frees": 0, "lifetime": {"invalid_retires": 0, "duplicate_activations": 0},
                        "lightmap_state": {"map": name}}
            records += [{"kind": "frame", "frame": ordinal, "data": frame},
                        {"kind": "resource", "frame": ordinal, "data": resource}]
            enabled = generation == 2 or (generation == 1 and 48 <= tic < 84) or (generation == 3 and tic >= 12)
            if enabled:
                records.append({"kind": "flashlight-pose", "frame": ordinal,
                                "data": {"owner_tid": 0, "beam_ordinal": 0, "map": name,
                                         "light_actor_class": "SDVKLocalFlashlightBeam", "light_actor_tid": 0,
                                         "portal_group": 0}})
    assert ordinal == FRAMES
    raw = {"mode": "frames", "status": "COLLECTED_PENDING_VALIDATION", "observed_frames": FRAMES,
           "dropped_records": 0, "records": records,
           "build": {"commit": SOURCE, "working_tree": "clean", "backend": "vulkan", "device": "llvmpipe",
                     "vulkan": {"device_type": 4, "ray_query_enabled": False}}}
    return raw, worlds + "".join(states), {"level_tic": 72}


class LifecycleTests(unittest.TestCase):
    def test_completed_save_restore_map_and_ownership(self):
        result = qualify(*example(), SOURCE)
        self.assertEqual([r["owner"] for r in result["mesh_lifetimes"]], [101, 102, 103])
        self.assertEqual(result["matched_restored_player_tics"], 4)

    def test_missing_load_or_wrong_saved_time_is_rejected(self):
        raw, messages, save = example()
        with self.assertRaisesRegex(RuntimeError, "did not complete"):
            qualify(raw, messages.replace("D2L_WORLD 2 MAP01 1", "D2L_WORLD 2 MAP01 0"), save, SOURCE)
        with self.assertRaisesRegex(RuntimeError, "written save's level time"):
            qualify(raw, messages, {"level_tic": 71}, SOURCE)

    def test_stale_mesh_or_resource_map_is_rejected(self):
        for change, reason in (("owner", "retire each previous"), ("map", "stale map")):
            raw, messages, save = example()
            for row in raw["records"]:
                if row["kind"] == "resource" and row["data"]["levelmesh"]["owner"] == 102:
                    if change == "owner":
                        row["data"]["levelmesh"]["owner"] = 101
                    else:
                        row["data"]["lightmap_state"]["map"] = "MAP02"
            with self.assertRaisesRegex(RuntimeError, reason):
                qualify(raw, messages, save, SOURCE)

    def test_foreign_beam_or_restored_gameplay_drift_is_rejected(self):
        raw, messages, save = example()
        with self.assertRaisesRegex(RuntimeError, "foreign player"):
            qualify(raw, messages.replace("0 1 1 1\n", "0 1 1 0\n", 1), save, SOURCE)
        with self.assertRaisesRegex(RuntimeError, "Restored player"):
            qualify(raw, messages.replace("D2L_STATE 2 MAP01 73 0.0 0.0 0.0 100", "D2L_STATE 2 MAP01 73 0.0 0.0 0.0 99"), save, SOURCE)
        next(row for row in raw["records"] if row["kind"] == "flashlight-pose")["data"]["map"] = "FOREIGN"
        with self.assertRaisesRegex(RuntimeError, "stale map or unexpected actor"):
            qualify(raw, messages, save, SOURCE)

    def test_dirty_hardware_or_dropped_observation_is_rejected(self):
        for field in ("dirty", "hardware", "dropped"):
            raw, messages, save = example()
            if field == "dirty":
                raw["build"]["working_tree"] = "dirty"
            elif field == "hardware":
                raw["build"]["vulkan"]["device_type"] = 2
            else:
                raw["dropped_records"] = 1
            with self.assertRaises(RuntimeError):
                qualify(raw, messages, save, SOURCE)

    def test_saved_content_gate_checks_actual_map_and_clock(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "save.zds"
            def write(name):
                with ZipFile(path, "w") as archive:
                    archive.writestr("info.json", json.dumps({"Current Map": name, "Save Version": 100}))
                    archive.writestr("globals.json", json.dumps({"ticrate": 35, "leveltime": 72}))
            write("MAP01")
            self.assertEqual(read_save(path)["level_tic"], 72)
            write("MAP02")
            with self.assertRaisesRegex(RuntimeError, "original MAP01"):
                read_save(path)


if __name__ == "__main__":
    unittest.main()
