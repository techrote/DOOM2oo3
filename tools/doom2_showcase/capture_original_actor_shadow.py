"""Bounded original-map shadow review using an unchanged source-pinned runtime.

This sidecar changes no renderer, map or actor definitions. It calls the 9b
original-map capture helper with its real Off and Depth modes. Reader changes
are explicit: permit an observed later pause tic and do not require a skyline
at an interior staircase viewpoint.
"""
import argparse
from collections import defaultdict
import hashlib
import importlib
import json
import math
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys

import numpy as np
from PIL import Image, ImageChops, ImageDraw

RENDERER = "9b6d2b3fad3af63a522fbefee589c1ef1942d6ab"
ENGINE_SHA256 = "19c275c99cb4766fc369de7ff628f79bf05e00fe8112a434153ed5b739164579"
POSES = {
    "factory-stairs": ("MAP12", (1232.0134, 2713.8416, 198, -10)),
    "underhalls": ("MAP02", (1800, 1160, 225, -10)),
}

def require(value, message):
    if not value:
        raise RuntimeError(message)

def sha256(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()

def pause_clock(frames):
    require(len(frames) == 2, "Need two paused native frames")
    level = [frame["level_tic"] for frame in frames]
    game = [frame["gametic"] for frame in frames]
    require(all(isinstance(t, int) and not isinstance(t, bool) for t in level + game),
            "Invalid pause clock values")
    require(level[0] >= 3 and level[0] == level[1] and game[1] > game[0],
            "The actual level clock did not pause while native game tics advanced")
    return {"method": "ordinary-console-pause", "delay_console_ticks": 8,
            "level_tic": level[0], "retained_frames": 2}

def submitted_albedo(raw, map_name):
    # The shared original-map helper's MAP12 skyline ROI is specific to spawn.
    # This original stair viewpoint need not see the sky. Keep the sampler gate.
    materials = [r["data"] for r in raw["records"] if r["kind"] == "material"]
    albedos = [layer for material in materials for layer in material["layers"]
               if layer["semantic"] == "albedo"]
    require(albedos, "No native source-albedo bindings")
    for layer in albedos:
        sampler = layer["sampler"]
        require(sampler["available"] and sampler["min_filter"] == 0
                and sampler["mag_filter"] == 0 and sampler["mipmap_mode"] == 0
                and sampler["max_lod"] <= .25 and not sampler["anisotropy"],
                "Source albedo did not use requested nearest sampling")
    return {"verified_nearest_albedo_draws": len(albedos),
            "map": map_name, "scope": "original source bindings; no spawn-specific skyline requirement"}

def yaw_input(path, map_name, action, count=4096):
    # Current-engine classic input, no shooting or actor/map manipulation.
    # A continuously repeated +/-11.25 degree sweep keeps the target in view.
    data = bytearray((109, 2, 1, int(map_name[3:]), 0, 0, 0, 0, 0, 1, 0, 0, 0))
    for tic in range(count):
        phase = tic % 64
        yaw = 1 if phase < 8 or phase >= 56 else -1 if 24 <= phase < 40 else 0
        data.extend((0, 0, yaw & 255, 0))
    data.append(0x80)
    path.write_bytes(data)

def read_raw(out, label):
    return json.loads((out / "work" / label / "view.renderer.json").read_text())

def optical(raw, rotate):
    frames = {r["frame"]: r["data"] for r in raw["records"] if r["kind"] == "frame"}
    poses = defaultdict(list)
    shadows = defaultdict(list)
    for row in raw["records"]:
        if row["kind"] == "flashlight-pose":
            poses[row["frame"]].append(row["data"])
        elif row["kind"] == "flashlight-shadow":
            shadows[row["frame"]].append(row["data"])
    errors = dict(position=0.0, direction=0.0, up=0.0)
    origins, directions, cameras, actor_classes = set(), set(), set(), set()
    accepted = 0
    for number, frame in frames.items():
        require(poses[number], "Missing actual owning flashlight pose")
        camera = frame["camera"]
        cameras.add(json.dumps(camera, sort_keys=True))
        for pose in poses[number]:
            require(pose["map"] == frame["map"] and pose["owner_tid"] == 0
                    and pose["portal_group"] == 0
                    and pose["light_actor_class"].startswith("SDVKLocalFlashlight"),
                    "Unexpected flashlight owner, class, map or portal group")
            require(np.allclose(pose["head_offset"], (16, 0, 12), rtol=0, atol=1e-8),
                    "Changed declared flashlight mount")
            expected = {
                "position": np.asarray(camera["position"]) + rotate(pose["head_offset"], camera["angles"]),
                "direction": rotate(pose["head_direction"], camera["angles"]),
                "up": rotate((0, 0, 1), camera["angles"]),
            }
            for key in errors:
                errors[key] = max(errors[key], float(np.linalg.norm(np.asarray(pose[key]) - expected[key])))
            if pose["beam_ordinal"] == 0:
                origins.add(tuple(round(float(x), 6) for x in pose["position"]))
                directions.add(tuple(round(float(x), 6) for x in pose["direction"]))
        if frame["shadow_puppets"]["active"] == 2:
            require(len(shadows[number]) == 1 and shadows[number][0]["mode"] == 2,
                    "Active Depth did not have one actual submitted scene")
            scene = shadows[number][0]
            require(scene["casters"] > 0 and scene["caster_snapshot_complete"],
                    "Accepted scene lacks a complete caster snapshot")
            actor_classes.update(c["class"] for c in scene["caster_snapshot"])
            accepted += 1
    require(errors["position"] < .002 and errors["direction"] < .0002 and errors["up"] < .0002,
            "Actual owning light differs from presented view")
    return {"frames": len(frames), "accepted_depth_frames": accepted,
            "distinct_camera_poses": len(cameras), "distinct_light_origins": len(origins),
            "distinct_light_directions": len(directions), "maximum_error": errors,
            "submitted_caster_classes": sorted(actor_classes)}

def compare_static(out, label, off, depth, ambient, rotate):
    raw_off, raw_depth = read_raw(out, label + "-off"), read_raw(out, label + "-depth")
    for field in ("camera_first", "camera_last", "resolution", "settings", "stage_b",
                  "level_tics", "static_clock"):
        require(off[field] == depth[field], "Static Off/Depth changed " + field)
    require(off["shadow_requested"] == [0] and off["shadow_active"] == [0]
            and depth["shadow_requested"] == [2] and depth["shadow_active"] == [2],
            "Static pair did not exercise Off and accepted Depth")
    signatures = [ambient.paused_submitted_signature(raw) for raw in (raw_off, raw_depth)]
    # Receiver pipelines can differ by selected shadow mode; preserve the full
    # actor and light values and native sprite state instead of hiding differences.
    for group in ("actors", "lights", "sprites"):
        require(signatures[0][group] == signatures[1][group],
                "Static Off/Depth changed submitted " + group)
    optical_off, optical_depth = optical(raw_off, rotate), optical(raw_depth, rotate)
    if label == "factory-stairs":
        require("ShotgunGuy" in optical_depth["submitted_caster_classes"],
                "Original Factory stair shotgunner was not an accepted caster")
    with Image.open(out / off["image"]) as image:
        a = np.asarray(image.convert("RGB"), dtype=np.int16)
    with Image.open(out / depth["image"]) as image:
        b = np.asarray(image.convert("RGB"), dtype=np.int16)
    delta = a - b
    dark = int(np.sum(np.max(delta, axis=2) > 2))
    bright = int(np.sum(np.min(delta, axis=2) < -2))
    difference = Image.fromarray(np.uint8(np.clip(np.abs(delta) * 4, 0, 255)))
    difference.save(out / "stills" / (label + "-difference-x4.png"))
    sheet = Image.new("RGB", (1920, 508), "#10151b")
    draw = ImageDraw.Draw(sheet)
    for index, (caption, array) in enumerate((("Enhanced / shadows Off", a),
                                             ("Enhanced / Depth", b),
                                             ("absolute difference x4 (diagnostic)", np.asarray(difference)))):
        draw.text((index * 640 + 8, 8), label + " / " + caption, fill="white")
        sheet.paste(Image.fromarray(np.uint8(array)), (index * 640, 28))
    sheet.save(out / "stills" / (label + "-comparison.png"))
    require(dark >= 32, "Accepted Depth has no substantial visible darkening")
    require(bright <= max(8, dark // 100), "Static pair has unexplained brightening")
    return {"status": "PASS_STATIC_PAIR", "darkened_pixels_over_2": dark,
            "brightened_pixels_over_2": bright, "submitted_signatures": signatures,
            "optical_off": optical_off, "optical_depth": optical_depth,
            "scope": "Original-map controlled visual comparison; inspect raw images for receiver location",
            "comparison": "stills/" + label + "-comparison.png"}

def compare_motion(out, label, off, depth, rotate):
    common = sorted(set(off["gameplay_state"]) & set(depth["gameplay_state"]), key=int)
    require(off["input_sha256"] == depth["input_sha256"] and len(common) >= 8,
            "Motion lacks common current-rule input tics")
    mismatch = [tic for tic in common if off["gameplay_state"][tic] != depth["gameplay_state"][tic]
                or off["gameplay_actor_sha256"][tic] != depth["gameplay_actor_sha256"][tic]]
    require(not mismatch, "Off/Depth changed original gameplay on tics " + str(mismatch[:8]))
    sides = [optical(read_raw(out, label + "-" + mode), rotate) for mode in ("off", "depth")]
    require(all(s["distinct_light_directions"] >= 4 and s["distinct_light_origins"] >= 4 for s in sides),
            "The retained motion did not move the owning light")
    require(sides[0]["accepted_depth_frames"] == 0 and sides[1]["accepted_depth_frames"] >= 4,
            "Motion did not retain enough real original actor shadows")
    return {"status": "PASS_BOUNDED_MOTION", "common_game_tics": len(common),
            "mismatch_tics": mismatch, "off": sides[0], "depth": sides[1],
            "input_sha256": off["input_sha256"],
            "scope": "32 tic-capped native frames per mode; yaw input only; original actors live; no between-tic or hardware acceptance claim"}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("engine", "iwad", "addons", "out", "source_root"):
        parser.add_argument("--" + key.replace("_", "-"), type=Path, required=True)
    parser.add_argument("--source-sha", required=True)
    parser.add_argument("--harness-sha", required=True)
    parser.add_argument("--require-software", action="store_true", required=True)
    args = parser.parse_args()
    require(args.source_sha == RENDERER and re.fullmatch(r"[0-9a-f]{40}", args.harness_sha),
            "Unexpected renderer or harness identity")
    for key in ("engine", "iwad", "addons", "out", "source_root"):
        setattr(args, key, getattr(args, key).resolve())
    sys.path.insert(0, str(args.source_root / "tools/doom2_showcase"))
    cap = importlib.import_module("capture_renaissance")
    ambient = importlib.import_module("capture_material_ambient")
    continuity = importlib.import_module("capture_flashlight_continuity")
    require(subprocess.check_output(["git", "-C", str(args.source_root), "rev-parse", "HEAD"],
                                    text=True).strip() == RENDERER, "Helper/generator checkout mismatch")
    require(sha256(args.engine) == ENGINE_SHA256 and sha256(args.iwad) == cap.IWAD_SHA256,
            "Runtime or original IWAD bytes differ from qualified 9b")
    continuity.software_environment()
    args.out.mkdir(parents=True, exist_ok=False)
    for folder in ("work", "logs", "stills", "motion", "timings"):
        (args.out / folder).mkdir()
    args.width, args.height, args.motion_frames, args.timing_frames = 640, 480, 32, 32
    cap.static_pause_clock = pause_clock
    cap.validate_submitted_art = submitted_albedo
    cap.input_demo = yaw_input
    rows = cap.wad_directory(args.iwad.read_bytes())
    factory = cap.map_lumps(rows, "MAP12")
    require(any(x == 1056 and y == 2656 and kind == 9
                for x, y, angle, kind, flags in struct.iter_unpack("<hhHHH", factory["THINGS"])),
            "Expected stock Factory stair actor absent")
    report = {
        "schema": 1, "status": "RUNNING", "renderer_source": RENDERER,
        "generator_source": RENDERER, "harness_source": args.harness_sha,
        "physical_gpu_acceptance": False, "software_vulkan": True,
        "input_sha256": {"engine": sha256(args.engine), "iwad": sha256(args.iwad),
                         "driver": sha256(Path(__file__)),
                         "capture_helper": sha256(Path(cap.__file__)),
                         **{p.name: sha256(p) for p in sorted(args.addons.glob("*.pk3"))}},
        "poses": POSES, "reader_adjustments": [
            "ordinary pause requires actual equal level tic >=3 and increasing game tics; no assumed upper deadline",
            "original albedo sampler check does not require MAP12 spawn skyline at the staircase",
            "continuous +/-11.25-degree yaw-only classic input; no shooting or translation input"],
        "captures": {}, "comparisons": {}, "failures": [],
        "scope": "Original MAP12/MAP02 geometry and actor population; only initial camera placement and static capture freeze. Enhanced Off versus Enhanced Depth, never Original versus Depth.",
    }
    def save():
        (args.out / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    def attempt(label, map_name, pose, mode, motion=False):
        try:
            record = cap.capture(args, label, map_name, pose, mode,
                                 motion="sweep" if motion else None, pause_static=not motion)
            report["captures"][label] = record
            print(label, "CAPTURED", flush=True)
            return record
        except Exception as error:
            report["failures"].append({"case": label, "error": str(error)})
            print(label, "FAIL:", str(error), flush=True)
            return None
        finally:
            save()
    save()
    for label, (map_name, pose) in POSES.items():
        pair = [attempt(label + "-" + mode, map_name, pose, mode) for mode in ("off", "depth")]
        qualified = False
        if all(pair):
            try:
                report["comparisons"][label] = compare_static(args.out, label, *pair, ambient, continuity.rotate)
                qualified = True
                print(label, "STATIC PASS", flush=True)
            except Exception as error:
                report["failures"].append({"case": label + "-comparison", "error": str(error)})
                print(label, "STATIC FAIL:", str(error), flush=True)
            finally:
                save()
        if not qualified:
            report["comparisons"].setdefault(label, {"status": "NOT_QUALIFIED"})
            report["comparisons"][label + "-motion"] = {"status": "NOT_RUN_STATIC_PAIR_FAILED"}
            save()
            continue
        motion_label = label + "-motion"
        moving = [attempt(motion_label + "-" + mode, map_name, pose, mode, True)
                  for mode in ("off", "depth")]
        if all(moving):
            try:
                report["comparisons"][motion_label] = compare_motion(args.out, motion_label, *moving, continuity.rotate)
                print(label, "MOTION PASS", flush=True)
            except Exception as error:
                report["failures"].append({"case": motion_label + "-comparison", "error": str(error)})
                print(label, "MOTION FAIL:", str(error), flush=True)
            finally:
                save()
    report["status"] = "PASS" if not report["failures"] and len(report["comparisons"]) == 4 else "FAIL"
    report["files"] = {p.relative_to(args.out).as_posix(): sha256(p)
                       for p in sorted(args.out.rglob("*")) if p.is_file()
                       and p.suffix in (".json", ".log", ".png", ".mp4", ".ini")
                       and p.name != "report.json"}
    save()
    print(json.dumps({"status": report["status"], "failures": report["failures"]}), flush=True)
    return 0 if report["status"] == "PASS" else 1

if __name__ == "__main__":
    sys.exit(main())
