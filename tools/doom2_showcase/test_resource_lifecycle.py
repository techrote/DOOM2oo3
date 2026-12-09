from copy import deepcopy
import inspect
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from PIL import Image

from capture_resource_lifecycle import (FRAMES, MATERIAL, PHASES, compare_images,
                                        prepare, qualify, recording_command, native_demo_receipt)
from capture_vulkan_validation import ACTIVATION
from capture_save_load_lifecycle import run_native

SOURCE = "a" * 40


def example():
    nearest = {"available": True, "min_filter": 0, "mag_filter": 0, "mipmap_mode": 0,
               "max_lod": .25, "anisotropy": False, "max_anisotropy": 1}
    filtered = dict(nearest, min_filter=1, mipmap_mode=1, max_lod=100,
                    anisotropy=True, max_anisotropy=4)
    auxiliary = dict(filtered, mag_filter=1)
    camera = {"position": [0., -64., 41.], "angles": [90., 0., 0.],
              "hardware_angles": [180., 0., 0.], "fov": 30.}
    records = []
    ordinal = 0
    for phase, (name, filtering, mode, width, height) in enumerate(PHASES):
        owner_generation = min(phase + 1, 3)
        count = 8 if phase == 0 else 7
        for _ in range(count):
            ordinal += 1
            frame = {"map": "FLCSTILL", "hardware_renderer": True, "walls": 3, "flats": 2,
                     "level_tic": ordinal + 32, "gametic": ordinal + 32,
                     "camera": deepcopy(camera), "width": width, "height": height,
                     "settings": {"cl_capfps": True, "gl_texture_filter_anisotropic": 0,
                                  "gl_texture_filter": filtering},
                     "shadow_puppets": {"requested": mode, "active": mode}}
            resource = {"descriptor_failures": 0, "descriptor_invalid_frees": 0,
                        "lifetime": {"invalid_retires": 0, "duplicate_activations": 0},
                        "lightmap_state": {"map": "FLCSTILL"}, "texture_epoch": 1,
                        "lightmap_epoch": 3, "probe_epoch": 1, "async_upload_epoch": 1,
                        "descriptor_allocations": owner_generation * 3,
                        "descriptor_frees": (owner_generation - 1) * 3}
            material = {"name": MATERIAL, "shader": 4, "context": {"type": "main"},
                        "resource": {"available": True, "index": 259, "generation": owner_generation,
                                     "epoch": 2, "span": 9},
                        "layers": [{"semantic": "albedo", "requested_sampling": -1,
                                    "sampler": deepcopy(filtered if filtering else nearest)}] +
                        [{"semantic": kind, "sampler": deepcopy(auxiliary), "requested_sampling": 1,
                          "role": "authored-layer"}
                         for kind in ("normal", "metallic", "roughness", "ambient-occlusion", "height",
                                      "brightmap-emissive")]}
            pose = {"head_offset": [0., 16., 12.], "head_direction": [1., 0., 0.],
                    "position": [-16., -64., 53.], "direction": [0., 1., 0.], "up": [0., 0., 1.]}
            for kind, data in (("frame", frame), ("resource", resource), ("material", material),
                               ("flashlight-pose", pose)):
                records.append({"kind": kind, "frame": ordinal, "data": data})
            if mode:
                records.append({"kind": "flashlight-shadow", "frame": ordinal, "data": {"casters": 1}})
    assert ordinal == FRAMES
    raw = {"mode": "state", "status": "COLLECTED_PENDING_VALIDATION", "observed_frames": FRAMES,
           "dropped_records": 0, "records": records,
           "build": {"commit": SOURCE, "working_tree": "clean", "backend": "vulkan", "device": "llvmpipe",
                     "vulkan": {"device_type": 4, "ray_query_enabled": False}}}
    messages = ACTIVATION + "\n" + "\n".join("D2R_PHASE " + phase[0] for phase in PHASES)
    messages += "\nSDVK_OBSERVATION_COLLECTED: test.renderer.json\nD2R_CLEANUP_BEGIN\nD2R_CLEANUP_DONE\n"
    return raw, messages


class ResourceLifecycleTests(unittest.TestCase):
    def test_resource_launcher_accepts_the_larger_xvfb_screen(self):
        # The 9b integrated helper lost this optional keyword and failed before
        # launching the native lifecycle fixture. Exercise the actual imported API.
        bound = inspect.signature(run_native).bind(
            ["vkdoom"], Path("."), {}, screen_size=(1024, 768))
        self.assertEqual(bound.arguments["screen_size"], (1024, 768))

    def test_real_owner_sampler_phase_and_validation_gate(self):
        result = qualify(*example(), SOURCE)
        self.assertEqual([g["phase"] for g in result["phases"]], [p[0] for p in PHASES])
        self.assertEqual([g["owners"][0][1] for g in result["phases"][:3]], [1, 2, 3])
        json.dumps(result, allow_nan=False)

    def test_stale_sampler_owner_or_missed_size_is_rejected(self):
        for fault, reason in (("sampler", "stale nearest"), ("owner", "stale material owner"),
                              ("size", "command sequence")):
            raw, messages = example()
            for row in raw["records"]:
                data = row["data"]
                if fault == "sampler" and row["kind"] == "material" and data["resource"]["generation"] == 2:
                    data["layers"][0]["sampler"]["min_filter"] = 0
                elif fault == "owner" and row["kind"] == "material":
                    data["resource"]["generation"] = 1
                elif fault == "size" and row["kind"] == "frame" and data["width"] == 800:
                    data["height"] = 480
            with self.assertRaisesRegex(RuntimeError, reason):
                qualify(raw, messages, SOURCE)

    def test_unchanged_counter_or_foreign_resource_is_rejected(self):
        for fault, reason in (("counts", "retire and allocate"), ("map", "different map")):
            raw, messages = example()
            for row in raw["records"]:
                if row["kind"] == "resource":
                    if fault == "counts":
                        row["data"]["descriptor_allocations"] = 3
                        row["data"]["descriptor_frees"] = 0
                    else:
                        row["data"]["lightmap_state"]["map"] = "OLDMAP"
            with self.assertRaisesRegex(RuntimeError, reason):
                qualify(raw, messages, SOURCE)

    def test_failed_inactive_layer_or_partial_capture_is_rejected(self):
        raw, messages = example()
        with self.assertRaisesRegex(ValueError, "did not confirm"):
            qualify(raw, messages.replace(ACTIVATION, ""), SOURCE)
        with self.assertRaisesRegex(ValueError, "validation reported"):
            qualify(raw, messages + "\nVUID-vkDestroySampler-sampler-01082 stale owner", SOURCE)
        raw["dropped_records"] = 1
        with self.assertRaisesRegex(RuntimeError, "Incomplete bounded"):
            qualify(raw, messages, SOURCE)

    def test_explicit_emission_sampler_is_not_replaced_by_global_policy(self):
        raw, messages = example()
        for row in raw["records"]:
            if row["kind"] == "material" and row["data"]["resource"]["generation"] == 2:
                row["data"]["layers"][-1]["sampler"]["max_lod"] = .25
        with self.assertRaisesRegex(RuntimeError, "explicit auxiliary sampling"):
            qualify(raw, messages, SOURCE)

    def test_exact_restore_and_visible_effect_image_controls(self):
        groups = [{"phase": p[0], "settings": list(p[1:]), "frames": [index + 1]}
                  for index, p in enumerate(PHASES)]
        values = {"initial": 40, "filtered": 50, "filter-restored": 40, "stencil": 70,
                  "depth": 80, "resized": 80, "size-restored": 80,
                  "stencil-restored": 70, "off-restored": 40}
        with TemporaryDirectory() as directory:
            folder = Path(directory)
            for group in groups:
                Image.new("RGB", tuple(group["settings"][2:]), (values[group["phase"]],) * 3).save(
                    folder / f"frame.frame-{group['frames'][0]}.png")
            result = compare_images({"phases": groups}, folder)
            self.assertEqual(result["restoration"]["off-restored"]["changed_pixels"], 0)
            Image.new("RGB", (640, 480), (41,) * 3).save(folder / "frame.frame-9.png")
            with self.assertRaisesRegex(RuntimeError, "restore exact"):
                compare_images({"phases": groups}, folder)

    def test_fixture_contains_original_wall_name_and_ordinary_commands(self):
        with TemporaryDirectory() as directory:
            scene, commands = prepare(Path(directory))
            with ZipFile(scene) as archive:
                room = archive.read("maps/FLCSTILL.wad")
                self.assertIn(b'"COMPSTA1"', room)
                self.assertNotIn(b'"FCLWALL"', room)
                self.assertIn(b"scalex_mid=8", room)
            text = commands.read_text()
            self.assertEqual(text.count("vid_setsize"), 2)
            self.assertEqual(text.count("gl_texture_filter"), 2)
            self.assertEqual(text.count("D2R_PHASE"), len(PHASES))


    def test_timedemo_clock_and_cleanup_must_be_observed(self):
        raw, messages = example()
        frames = [row["data"] for row in raw["records"] if row["kind"] == "frame"]
        frames[3]["level_tic"] += 2
        with self.assertRaisesRegex(RuntimeError, "exactly one tic"):
            qualify(raw, messages, SOURCE)
        raw, messages = example()
        with self.assertRaisesRegex(RuntimeError, "before ordinary replay cleanup"):
            qualify(raw, messages.replace("SDVK_OBSERVATION_COLLECTED:", "MISSING:"), SOURCE)
        with self.assertRaisesRegex(RuntimeError, "benchmark-summary error"):
            qualify(raw, messages + "This is not really an error.", SOURCE)

    def test_native_recorder_argv_does_not_replay_or_observe(self):
        replay = ["vkdoom", "-timedemo", "input.lmp", "-iwad", "owner.wad",
                  "-config", "main.ini", "-savedir", "main", "-sdvkobserve", "frame",
                  "-sdvkobservemode", "state", "-sdvkobservewarmup", "32",
                  "-sdvkobserveframes", "64", "-sdvkobservepngs",
                  "+map", "FLCSTILL", "+exec", "phase.cfg"]
        command = recording_command(replay, Path("native.lmp"), Path("record.cfg"), Path("producer"))
        self.assertEqual(command[:3], ["vkdoom", "-record", "native.lmp"])
        self.assertNotIn("-timedemo", command)
        self.assertFalse(any(word.startswith("-sdvkobserve") for word in command))
        self.assertEqual(command[command.index("+exec") + 1], "record.cfg")
        self.assertEqual(command[command.index("-config") + 1], "producer/clean.ini")
        with TemporaryDirectory() as directory:
            path = Path(directory) / "native.lmp"
            path.write_bytes(b"FORM" + (13).to_bytes(4, "little") + b"ZDEM" + b"FLCSTILL\0")
            self.assertEqual(native_demo_receipt(path)["format"], "native FORM/ZDEM")
            path.write_bytes(bytes([109]) + bytes(32))
            with self.assertRaisesRegex(RuntimeError, "FLCSTILL ZDEM"):
                native_demo_receipt(path)

if __name__ == "__main__":
    unittest.main()
