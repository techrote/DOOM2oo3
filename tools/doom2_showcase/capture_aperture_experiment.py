"""Bounded software-Vulkan A/B using one executable and two explicit base archives.

The table is experimental. This never modifies the production source/runtime.
All runtime copies and fixture archives stay outside the evidence directory.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import signal
import statistics
import struct
import subprocess
import time

import numpy as np
from PIL import Image

from aperture_variant import LUMP, numerical_receipt, replace_private_shader, variant
from capture_flashlight_continuity import require, sha256, software_environment
from capture_renaissance import IWAD_SHA256, completed_view_wall_summary
import flashlight_continuity_scene as fixture
from inspect_shadow_aperture_spirv import inspect

SIZE = (320, 240)
STATIC = ((0, 30), (1, 30), (1, 90), (2, 90))
ORDER = ("original", "table", "table", "original")


def effective_camera(camera):
    """Compare the exact binary32 inputs accepted by the ordinary HW view API.

    RenderViewpoint takes float fov; SetupView/SetViewMatrix take float XYZ
    and FRotator hardware angles. Preserve raw binary64 values separately.
    This does not assert that every internal double or GPU matrix was observed.
    """
    position = camera["position"]
    angles = camera["angles"]
    hardware = camera["hardware_angles"]
    require(len(position) == len(angles) == len(hardware) == 3
            and all(math.isfinite(value) for value in [*position, *angles, *hardware, camera["fov"]]),
            "Invalid native camera inputs")
    packed = struct.pack("<7f", *position, *hardware, camera["fov"])
    values = struct.unpack("<7f", packed)
    return {"position": list(values[:3]), "hardware_angles": list(values[3:6]),
            "angles": list(angles), "fov": values[6], "binary32_inputs_hex": packed.hex()}


def qualify_static_camera(frames, fov):
    require(bool(frames), "Missing static native camera samples")
    expected = effective_camera({"position": [0., -64., 41.], "angles": [90., 0., 0.],
                                 "hardware_angles": [180., 0., 0.], "fov": float(fov)})
    cameras = [{key: frame["camera"][key] for key in
                ("position", "angles", "hardware_angles", "fov")} for frame in frames]
    require(all(effective_camera(camera) == expected for camera in cameras),
            "The exact binary32 view inputs or raw camera angles changed")
    return {"effective": expected, "raw_first": cameras[0],
            "raw_variation_frames": sum(camera != cameras[0] for camera in cameras),
            "raw_position_bounds": [[min(camera["position"][axis] for camera in cameras),
                                     max(camera["position"][axis] for camera in cameras)]
                                    for axis in range(3)],
            "raw_fov_bounds": [min(camera["fov"] for camera in cameras),
                               max(camera["fov"] for camera in cameras)],
            "scope": "Exact binary32 XYZ/hardware-angle/FOV inputs and exact raw yaw/pitch/roll; "
                     "raw doubles retained, no decimal epsilon, no interpolation or cadence override"}


def run_process(command, folder, environment, deadline):
    require(time.monotonic() < deadline, "The bounded experiment deadline expired")
    command = [shutil.which("stdbuf") or "/usr/bin/stdbuf", "-oL", "-eL", *command]
    (folder / "invocation.json").write_text(json.dumps({"argv": command, "cwd": str(folder)}, indent=2) + "\n")
    started = time.monotonic()
    timed_out = False
    with (folder / "engine.log").open("wb") as log:
        process = subprocess.Popen(command, cwd=folder, env=environment, stdout=log,
                                   stderr=subprocess.STDOUT, start_new_session=True)
        try:
            process.wait(timeout=min(60, max(1, deadline - started)))
        except subprocess.TimeoutExpired:
            timed_out = True
        finally:
            for sig, timeout in ((signal.SIGTERM, 5), (signal.SIGKILL, 2)):
                try:
                    os.killpg(process.pid, sig)
                except ProcessLookupError:
                    pass
                if process.poll() is None:
                    try:
                        process.wait(timeout=timeout)
                    except subprocess.TimeoutExpired:
                        pass
    receipt = {"returncode": process.returncode, "timed_out": timed_out,
               "wall_seconds": time.monotonic() - started}
    (folder / "process.json").write_text(json.dumps(receipt, indent=2) + "\n")
    require(not timed_out and process.returncode == 0, "Native experiment failed; raw evidence retained")
    return receipt


def capture(args, name, resource_variant, softness, fov, *, timing=False):
    folder = args.out / name
    folder.mkdir()
    prefix = folder / "frame"
    cache = folder / "application-cache"
    cache.mkdir()
    config = folder / "clean.ini"
    config.write_text("[GlobalSettings]\nvk_rayquery=false\nvk_debug=false\nvid_fullscreen=false\n"
                      "gl_texture_filter=0\ngl_texture_filter_anisotropic=0\n"
                      "\n[Doom.Player.Mod]\nsdvk_fl_offset_y=-16\n", encoding="ascii")
    count = 32 if timing else 1
    environment = args.environment.copy()
    environment["LD_LIBRARY_PATH"] = str(args.work / resource_variant / "lib")
    for variable, leaf in (("XDG_CACHE_HOME", "xdg-cache"), ("XDG_CONFIG_HOME", "xdg-config")):
        target = folder / leaf
        target.mkdir()
        environment[variable] = str(target)
    command = [str(args.work / resource_variant / args.engine.name), "-iwad", str(args.iwad),
               "-file", str(args.addons / "Local-Flashlight.pk3"), str(args.fixture),
               "-stdout", "-nostartup", "-noautoload", "-noautoexec", "-noextras", "-nosound", "-nojoy",
               "-rngseed", "2002", "-config", str(config), "-savedir", str(folder),
               "-window", "-width", "320", "-height", "240", "-sdvkobserve", str(prefix),
               "-sdvkobservemode", "timing" if timing else "state", "-sdvkobservewarmup", "42",
               "-sdvkobserveframes", str(count), "-sdvkobservequit", "-sdvkobservecache", str(cache),
               "+vid_rendermode", "4", "+vid_setsize", "320", "240", "+gl_levelmesh", "false",
               "+gl_raytrace", "false", "+lm_dynlights", "false", "+gl_ubershaders", "false",
               "+gl_lights", "true", "+gl_light_shadows", "0", "+gl_lightprobe", "false",
               "+gl_ssao", "0", "+gl_bloom", "false", "+gl_multisample", "0",
               "+gl_emitter_lighting", "false", "+gl_world_relief", "false", "+gl_sprite_lighting_relief", "false",
               "+gl_spritelight", "2", "+gl_light_sprites", "true", "+gl_spriteclip", "0",
               "+r_actorspriteshadow", "0", "+r_drawplayersprites", "false", "+screenblocks", "12",
               "+gl_shadow_puppets", "2", "+gl_shadow_puppet_softness", str(softness),
               "+gl_shadow_puppet_offscreen", "true", "+flc_beam", "true",
               "+sdvk_fl_offset_x", "0", "+sdvk_fl_offset_z", "12", "+sdvk_fl_aim_yaw", "0",
               "+sdvk_fl_aim_pitch", "0", "+sdvk_fl_power", "100", "+sdvk_fl_range", "360",
               "+sdvk_fl_horizontal", "56", "+sdvk_fl_vertical", "56", "+fov", str(fov),
               "+crosshair", "0", "+con_notifylines", "0", "+show_messages", "false", "+use_mouse", "false",
               "+cl_capfps", "false" if timing else "true", "+vid_vsync", "false", "+vid_maxfps", "0",
               "+gl_precache", "true", "+screenshot_type", "png", "+screenshot_quiet", "true", "+map", "FLCSTILL"]
    process = run_process(command, folder, environment, args.deadline)
    messages = (folder / "engine.log").read_text(errors="replace")
    require(not any(x in messages for x in ("Unknown command", "Script error", "SDVK_OBSERVATION_FAILED",
                                            "VUID-", "Validation Error", "[vulkan error]")),
            "Unsupported input or native diagnostic error")
    raw_path = prefix.with_suffix(".renderer.json")
    raw = json.loads(raw_path.read_text())
    build = raw["build"]
    require(build["commit"] == args.source_sha and build["working_tree"] == "clean"
            and build["backend"] == "vulkan" and build["vulkan"]["device_type"] == 4
            and "llvmpipe" in build["device"].lower() and not build["vulkan"]["ray_query_enabled"],
            "Native executable/software device identity mismatch")
    require(raw["status"] == "COLLECTED_PENDING_VALIDATION" and raw["observed_frames"] == count
            and raw["dropped_records"] == 0 and raw["mode"] == ("timing" if timing else "state"),
            "Incomplete native experiment observation")
    frames = [r["data"] for r in raw["records"] if r["kind"] == "frame"]
    require(len(frames) == count, "Wrong native frame count")
    camera_receipt = qualify_static_camera(frames, fov)
    camera = camera_receipt["effective"]
    for frame in frames:
        require(frame["map"] == "FLCSTILL" and (frame["width"], frame["height"]) == SIZE
                and frame["shadow_puppets"]["active"] == 2
                and frame["shadow_puppets"]["depth_softness"] == softness
                and frame["settings"]["cl_capfps"] == (not timing)
                and not frame["settings"]["r_nointerpolate"],
                "Aperture mode, pose, resolution, or timing cadence changed")
    compiled = inspect(cache / "shadercache.zdsc", args.work / f"{resource_variant}.glsl", raw_path, args.source_sha)
    counts = [m["functions"]["ShadowPuppetDepthVisibility"]["transcendentals"] for m in compiled["modules"]]
    expected = {"Sin": 0, "Cos": 0, "Sqrt": 0} if resource_variant == "table" else {"Sin": 1, "Cos": 1, "Sqrt": 1}
    require(all(row == expected for row in counts), "The actual compiled helper differs from the A/B operation contract")
    # Resource bytes are independently identified: the executable's clean build
    # identity does not turn the experimental base archive into production.
    result = {"variant": resource_variant, "base_archive_sha256": args.variants[resource_variant]["base_archive_sha256"],
              "shader_sha1": compiled["production_shader_sha1"], "camera": camera,
              "softness": softness, "frames": count, "process": process, "build": build,
              "pose_interpolation_disabled": False, "uncapped": timing, "camera_precision": camera_receipt,
              "compiler": compiled, "compiler_scope": "Actual resource-variant compiler output; engine compile identity is shared"}
    if timing:
        values = [row["cpu_render_view_ms"] for row in frames]
        require(all(math.isfinite(v) and v >= 0 for v in values), "Invalid CPU RenderView interval")
        result["cpu_render_view_ms"] = {"samples": values, "median": statistics.median(values),
                                        "p95": sorted(values)[math.ceil(.95 * len(values)) - 1]}
        result["completed_view_wall_ms"] = completed_view_wall_summary(raw)
    else:
        image_path = prefix.with_suffix(".png")
        with Image.open(image_path) as image:
            require(image.size == SIZE, "Wrong actual native image size")
        result["image"] = image_path.relative_to(args.out).as_posix()
        result["image_sha256"] = sha256(image_path)
    (folder / "case.json").write_text(json.dumps(result, indent=2) + "\n")
    return result


def pixel_delta(first, second):
    with Image.open(first) as a, Image.open(second) as b:
        require(a.size == b.size == SIZE, "Different native comparison extents")
        delta = np.abs(np.asarray(a.convert("RGB"), dtype=np.int16) - np.asarray(b.convert("RGB"), dtype=np.int16))
    return {"changed_pixels": int(np.any(delta != 0, axis=2).sum()), "max_channel_delta": int(delta.max())}


def run(args):
    require(re.fullmatch(r"[0-9a-f]{40}", args.source_sha), "A full exact source SHA is required")
    require(not args.out.exists() and not args.work.exists(), "Use new evidence and work directories")
    require(not args.work.is_relative_to(args.out) and not args.out.is_relative_to(args.work),
            "Private runtime/fixture work must be separate from evidence")
    require(not args.work.is_relative_to(args.engine.parent) and not args.out.is_relative_to(args.engine.parent),
            "Experiment directories must be outside the untouched runtime payload")
    args.out.mkdir(parents=True)
    args.work.mkdir(parents=True)
    report = {"schema": "doom2oo3/aperture-resource-experiment/v1", "status": "INCOMPLETE",
              "engine_source_sha": args.source_sha, "production_shader_modified": False,
              "physical_gpu_acceptance": False, "scope": "Same executable, explicit experimental base-archive A/B on CPU Vulkan"}
    args.deadline = time.monotonic() + 300
    try:
        require(os.environ.get("DISPLAY"), "Run the bounded experiment inside xvfb-run")
        args.environment, report["software"] = software_environment()
        require(not args.environment.get("VK_INSTANCE_LAYERS") and not args.environment.get("VK_LAYER_PATH"),
                "Matched timing must run without forced validation layers")
        require(sha256(args.iwad) == IWAD_SHA256, "Original IWAD identity mismatch")
        require((args.engine.parent / "source-sha").read_text().strip() == args.source_sha,
                "Runtime artifact source receipt differs")
        original = args.shader.read_bytes()
        table = variant(original)
        report["numerical_reference"] = numerical_receipt()
        report["engine_sha256"] = sha256(args.engine)
        payload = {p.relative_to(args.engine.parent).as_posix(): sha256(p)
                   for p in args.engine.parent.rglob("*") if p.is_file() and p.name != "vkdoom.pk3"}
        report["unchanged_runtime_files"] = payload
        report["iwad_sha256"] = sha256(args.iwad)
        report["flashlight_sha256"] = sha256(args.addons / "Local-Flashlight.pk3")
        args.variants = {}
        for label, source in (("original", original), ("table", table)):
            destination = args.work / label
            shutil.copytree(args.engine.parent, destination, copy_function=shutil.copy2)
            require(sha256(destination / args.engine.name) == report["engine_sha256"], "Runtime executable changed")
            require(all(sha256(destination / path) == digest for path, digest in payload.items()),
                    "Runtime library or support payload changed")
            archive = destination / "vkdoom.pk3"
            if label == "table":
                report["archive_difference"] = replace_private_shader(archive, original, source)
            else:
                from zipfile import ZipFile
                with ZipFile(archive) as check:
                    require(check.read(LUMP) == original, "Native original shader differs from checkout")
            (args.work / f"{label}.glsl").write_bytes(source)
            args.variants[label] = {"base_archive_sha256": sha256(archive),
                                    "shader_sha1": hashlib.sha1(source).hexdigest(),
                                    "shader_sha256": hashlib.sha256(source).hexdigest()}
        report["variants"] = args.variants
        args.fixture = args.work / "aperture-fixture.pk3"
        fixture.build(args.fixture)
        report["fixture_sha256"] = sha256(args.fixture)
        report["pixels"] = []
        for softness, fov in STATIC:
            pair = [capture(args, f"image-{label}-s{softness}-f{fov}", label, softness, fov) for label in ORDER[:2]]
            require(pair[0]["camera"] == pair[1]["camera"], "A/B camera mismatch")
            delta = pixel_delta(args.out / pair[0]["image"], args.out / pair[1]["image"])
            report["pixels"].append({"softness": softness, "fov": fov, "cases": pair, **delta})
            require(delta["changed_pixels"] == 0, "Experimental aperture changed native output pixels")
        control = pixel_delta(args.out / "image-original-s0-f30/frame.png", args.out / "image-original-s1-f30/frame.png")
        require(control["changed_pixels"] > 20 and control["max_channel_delta"] > 2,
                "Positive control did not visibly exercise soft aperture filtering")
        report["softness_positive_control"] = control
        report["timings"] = []
        for index, label in enumerate(ORDER):
            report["timings"].append(capture(args, f"timing-{index}-{label}", label, 1, 90, timing=True))
        require(all(row["camera"] == report["timings"][0]["camera"] for row in report["timings"]),
                "Timing camera mismatch")
        report["timing_summary"] = {}
        for label in ORDER[:2]:
            rows = [r for r in report["timings"] if r["variant"] == label]
            summary = {}
            for metric in ("cpu_render_view_ms", "completed_view_wall_ms"):
                values = [v for row in rows for v in row[metric]["samples"]]
                summary[metric] = {"samples": len(values), "median": statistics.median(values),
                                   "p95": sorted(values)[math.ceil(.95 * len(values)) - 1]}
            report["timing_summary"][label] = summary
        report["timing_scope"] = ("ABBA order, 42 warmup and 32 uncapped observed frames each; same device/executable/pose. "
                                  "CPU RenderView and separate completed-view wall through normal graphics fences, not GPU time or game FPS. "
                                  "Fresh application caches per process; driver-global cache uncontrolled. Static operation counts alone imply no speedup.")
        report["status"] = "PASS_EXPERIMENT_SOFTWARE_ONLY"
    except Exception as error:
        report["status"] = "FAIL"
        report["error"] = str(error)
        raise
    finally:
        (args.out / "aperture-experiment.json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("engine", "iwad", "addons", "out", "work", "shader"):
        parser.add_argument("--" + name, required=True, type=Path)
    parser.add_argument("--source-sha", required=True)
    args = parser.parse_args()
    for name in ("engine", "iwad", "addons", "out", "work", "shader"):
        setattr(args, name, getattr(args, name).resolve())
    run(args)
