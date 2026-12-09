"""One-off paused Entryway render-work comparison using an explicitly pinned runtime.

This sidecar never changes production source or resources. Renderer/generator and
sidecar source identities are separate. Ordinary pause also changes the engine's
interpolation/tic-wait policy: these are paused static work intervals, not
uncapped gameplay, GPU timestamps or display FPS.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import re
import statistics
import struct
import subprocess
import time
from zipfile import ZipFile

from PIL import Image

import capture_renaissance as base
from capture_aperture_experiment import run_process
from capture_flashlight_continuity import software_environment

ORDER = ("off", "stencil", "depth", "depth", "stencil", "off")
MODES = {"off": 0, "stencil": 1, "depth": 2}
PACKS = ("Local-Flashlight.pk3", "DoomII-NormalPBR.pk3",
         "DoomII-SpritePBR.pk3", "DoomII-Emitter-Lighting.pk3")
SCOPE = ("Paused static Entryway rendering through the normal graphics-fence endpoint. "
         "Ordinary pre-view tic pacing is outside the measured interval. Not uncapped "
         "gameplay, GPU timestamps, physical-GPU performance or display FPS.")
require = base.require


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def light_signature(raw, frame):
    by_key = {}
    for record in raw["records"]:
        if record["kind"] != "light-query" or record["frame"] != frame:
            continue
        light = record["data"].get("light", {})
        if "position" not in light or "map" not in light:
            continue
        key = light.get("semantic_key")
        require(isinstance(key, str) and key, "A queried light lacks its native semantic key")
        encoded = canonical(light)
        require(key not in by_key or by_key[key] == encoded,
                "One native light changed properties between receiver queries")
        by_key[key] = encoded
    # Query reuse is deduplicated only by actual native identity within this frame.
    # Distinct lights with identical properties remain distinct list entries.
    rows = [{key: value for key, value in json.loads(encoded).items()
             if key not in ("semantic_key", "level_list_ordinal")}
            for encoded in by_key.values()]
    encoded = sorted(canonical(row) for row in rows)
    require(encoded, "The State probe contains no submitted light samples")
    lights = [json.loads(row) for row in encoded]
    require(any(light["spot"] for light in lights)
            and any(light["stage_b_kind"] for light in lights),
            "The State probe did not exercise the flashlight and authored emitter lights")
    return {"count": len(encoded), "sha256": hashlib.sha256("\n".join(encoded).encode()).hexdigest(),
            "lights": lights, "scope": "Observed queried-light subset, not the full native census. "
            "Receiver query reuse deduplicated by semantic key within each frame; physical multiplicity "
            "retained across distinct keys. All observed properties except process-local semantic key "
            "and census ordinal retained without rounding; unobserved cone parameters are not inferred."}


def flashlight_signature(raw, frame):
    poses = [row["data"] for row in raw["records"]
             if row["kind"] == "flashlight-pose" and row["frame"] == frame]
    require(len(poses) == 3 and {row["beam_ordinal"] for row in poses} == {0, 1, 2},
            "The native accepted flashlight-pose census is incomplete or duplicated")
    required = {"owner_tid", "map", "portal_group", "light_actor_tid", "light_actor_class",
                "position", "direction", "up", "head_offset", "head_direction", "view_fraction"}
    require(all(required.issubset(row) and row["map"] == "MAP01"
                and row["light_actor_class"] == "SDVKLocalFlashlightBeam" for row in poses),
            "Native flashlight ownership or optical pose fields are missing")
    encoded = sorted(canonical({key: value for key, value in row.items() if key != "beam_ordinal"})
                     for row in poses)
    return {"count": len(encoded), "sha256": hashlib.sha256("\n".join(encoded).encode()).hexdigest(),
            "poses": [json.loads(row) for row in encoded],
            "scope": "All accepted native optical-pose and owner fields, without rounding. "
            "Only process-local beam ordinal excluded after verifying unique ordinals 0, 1 and 2."}


def light_census(frame):
    keys = ("authored_lights", "active_lights", "spot_lights", "relief_flashlight_lights",
            "subtractive_lights", "additive_lights")
    result = {key: frame[key] for key in keys}
    require(all(isinstance(value, int) and not isinstance(value, bool) and value >= 0
                for value in result.values()), "Native light census is unavailable")
    require(result["spot_lights"] == result["relief_flashlight_lights"] == 3,
            "The native census does not contain the expected three flashlight beams")
    return result

def camera_signature(camera):
    # RenderViewpoint's ordinary fov parameter is binary32. Preserve all other
    # raw camera components exactly; this is not a decimal tolerance.
    result = {key: camera[key] for key in ("position", "angles", "hardware_angles", "fov")}
    require(math.isfinite(result["fov"]), "Invalid native field of view")
    result["fov"] = struct.unpack("<f", struct.pack("<f", result["fov"]))[0]
    return result


def qualify(raw, mode, kind, source_sha):
    count = 2 if kind == "state" else 32
    frames = base.validate_observation(raw, source_sha, "MAP01", count, True)
    require(raw["mode"] == kind, "Wrong native observation mode")
    tics = [frame["level_tic"] for frame in frames]
    game = [frame["gametic"] for frame in frames]
    require(all(isinstance(value, int) and not isinstance(value, bool) for value in tics + game)
            and len(set(tics)) == 1 and tics[0] >= 3
            and all(b >= a for a, b in zip(game, game[1:])) and game[-1] > game[0],
            "The actual level clock was not paused while game tics advanced")
    keys = ("position", "angles", "hardware_angles", "fov")
    camera = camera_signature(frames[0]["camera"])
    # A_SetPitch(6) has this exact binary-angle value in the retained native 4f
    # Entryway capture. Cross-frame and cross-process checks below compare
    # the complete raw camera values, not a decimal tolerance.
    native_pitch = 71582788 * (360.0 / 4294967296.0)
    require(camera["position"][:2] == [-103., 1050.] and camera["angles"] == [90., native_pitch, 0.]
            and camera["fov"] == 90., "Wrong original Entryway viewpoint")
    for frame in frames:
        require((frame["width"], frame["height"]) == (640, 480)
                and frame["shadow_puppets"]["requested"] == MODES[mode]
                and frame["shadow_puppets"]["active"] == MODES[mode]
                and frame["shadow_puppets"]["depth_softness"] == 1
                and frame["settings"]["cl_capfps"] is False
                and frame["settings"]["r_nointerpolate"] is True
                and camera_signature(frame["camera"]) == camera,
                "Paused pose, resolution, effective shadow mode or cadence policy changed")
        require(frame["settings"] == frames[0]["settings"]
                and frame["stage_b"] == frames[0]["stage_b"],
                "Presentation settings changed during a paused interval")
    result = {"mode": mode, "observation_mode": kind, "frames": count,
              "level_tic": tics[0], "gametics": game, "camera": camera,
              "camera_raw_first": {key: frames[0]["camera"][key] for key in keys},
              "raw_fov_bounds": [min(frame["camera"]["fov"] for frame in frames),
                                 max(frame["camera"]["fov"] for frame in frames)],
              "raw_fov_variation_frames": sum(frame["camera"]["fov"] != frames[0]["camera"]["fov"]
                                                for frame in frames),
              "camera_scope": "Exact raw XYZ, yaw/pitch/roll and hardware angles; exact submitted binary32 FOV. "
                              "All raw camera values remain in native observations; no decimal tolerance.",
              "settings": frames[0]["settings"], "stage_b": frames[0]["stage_b"],
              "build": raw["build"], "performance_scope": SCOPE}
    if kind == "state":
        signatures = [light_signature(raw, index) for index in (1, 2)]
        require(signatures[0] == signatures[1],
                "Submitted light state changed between paused State probe frames")
        require(any(row["kind"] == "material" and row["data"].get("shader") == 4
                    for row in raw["records"]), "Native probe did not use source-derived PBR materials")
        result["submitted_lights"] = signatures[0]
        optical = [flashlight_signature(raw, index) for index in (1, 2)]
        require(optical[0] == optical[1], "Accepted flashlight poses changed between paused State frames")
        census = [light_census(frame) for frame in frames]
        require(census[0] == census[1] and census[0]["active_lights"] >= signatures[0]["count"],
                "Native light census changed or is smaller than the queried subset")
        result["accepted_flashlight_poses"] = optical[0]
        result["native_light_census"] = census[0]
        result["flashlight_casters"] = sorted({row["data"].get("casters", 0)
                                               for row in raw["records"]
                                               if row["kind"] == "flashlight-shadow"})
    else:
        require(not any(row["kind"] in ("material", "light-query", "draw")
                        for row in raw["records"]), "Per-draw State diagnostics leaked into timing")
        cpu = [frame["cpu_render_view_ms"] for frame in frames]
        require(all(math.isfinite(value) and value >= 0 for value in cpu), "Invalid RenderView intervals")
        result["cpu_render_view_ms"] = summary(cpu)
        result["completed_view_wall_ms"] = base.completed_view_wall_summary(raw)
    return result


def summary(values):
    ordered = sorted(values)
    return {"samples": list(values), "median": statistics.median(values),
            "p95": ordered[math.ceil(.95 * len(ordered)) - 1]}


def same_scene(first, other):
    for key in ("level_tic", "camera", "settings", "stage_b"):
        require(first[key] == other[key], "Paused scene mismatch: " + key)


def capture(args, ordinal, mode, kind):
    label = f"{ordinal:02d}-{mode}-{kind}"
    folder = args.out / label
    folder.mkdir()
    cache = folder / "application-cache"
    cache.mkdir()
    ini = folder / "clean.ini"
    ini.write_text("[GlobalSettings]\nvk_rayquery=false\nvk_debug=false\nvid_fullscreen=false\n"
                   "gl_texture_filter=0\ngl_texture_filter_anisotropic=0\n"
                   "[Doom.Player.Mod]\nsdvk_fl_aim_pitch=0\n", encoding="ascii")
    environment = args.environment.copy()
    environment["LD_LIBRARY_PATH"] = str(args.engine.parent / "lib")
    for variable, leaf in (("XDG_CACHE_HOME", "xdg-cache"), ("XDG_CONFIG_HOME", "xdg-config")):
        directory = folder / leaf
        directory.mkdir()
        environment[variable] = str(directory)
    count = 2 if kind == "state" else 32
    prefix = folder / "frame"
    command = [str(args.engine), "-iwad", str(args.iwad), "-file",
               *[str(args.addons / name) for name in PACKS], str(args.fixture),
               "-stdout", "-nostartup", "-noautoload", "-noautoexec", "-nosound", "-nojoy",
               "-rngseed", "2003", "-config", str(ini), "-savedir", str(folder),
               "-window", "-width", "640", "-height", "480",
               "-sdvkobserve", str(prefix), "-sdvkobservemode", kind,
               "-sdvkobservewarmup", "64", "-sdvkobserveframes", str(count),
               "-sdvkobservequit", "-sdvkobservecache", str(cache),
               "+vid_rendermode", "4", "+vid_setsize", "640", "480",
               "+gl_levelmesh", "false", "+gl_ubershaders", "false", "+gl_raytrace", "false",
               "+gl_multisample", "0", "+gl_light_shadows", "0", "+gl_ssao", "0", "+gl_bloom", "false",
               "+gl_lights", "true", "+gl_pbr_emission", "true", "+gl_spritelight", "2",
               "+r_actorspriteshadow", "0", "+gl_world_relief", "true", "+gl_sprite_lighting_relief", "true",
               "+gl_emitter_lighting", "true", "+gl_emitter_ambient", "0.65",
               "+gl_emitter_ambient_specular", "0.35", "+gl_shadow_puppets", str(MODES[mode]),
               "+gl_shadow_puppet_softness", "1", "+sdvk_fl_offset_x", "16", "+sdvk_fl_offset_y", "0",
               "+sdvk_fl_offset_z", "12", "+sdvk_fl_horizontal", "68", "+sdvk_fl_vertical", "56",
               "+sdvk_fl_range", "540", "+cl_capfps", "false", "+vid_maxfps", "0", "+vid_vsync", "false",
               "+r_drawplayersprites", "false", "+crosshair", "0", "+screenblocks", "12",
               "+con_notifylines", "0", "+show_messages", "false", "+use_mouse", "false",
               "+fov", "90", "+wipetype", "0", "+hud_toggled", "true",
               "+screenshot_type", "png", "+screenshot_quiet", "true",
               "+map", "MAP01", "+exec", str(args.pause_script)]
    if kind == "state":
        command.insert(1, "-sdvkobservepngs")
    process = run_process(command, folder, environment, args.deadline)
    messages = (folder / "engine.log").read_text(errors="replace")
    require(not any(word in messages for word in ("Unknown command", "Script error", "VUID-",
                "Validation Error", "[vulkan error]", "SDVK_OBSERVATION_FAILED")),
            "Unsupported native command or rendering diagnostic")
    raw_path = prefix.with_suffix(".renderer.json")
    raw = json.loads(raw_path.read_text())
    result = qualify(raw, mode, kind, args.source_sha)
    result.update(label=label, process=process, raw_observation_sha256=base.digest(raw_path),
                  actual_invocation_sha256=base.digest(folder / "invocation.json"))
    if kind == "state":
        pictures = [folder / f"frame.frame-{index}.png" for index in (1, 2)]
        with Image.open(pictures[0]) as first, Image.open(pictures[1]) as second:
            require(first.size == second.size == (640, 480)
                    and first.convert("RGB").tobytes() == second.convert("RGB").tobytes(),
                    "Paused State probe images are not identical")
        result["images"] = {path.relative_to(args.out).as_posix(): base.digest(path) for path in pictures}
    (folder / "case.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("engine", "iwad", "addons", "out", "work", "source-tree"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--harness-sha", required=True)
    parser.add_argument("--source-sha", required=True)
    args = parser.parse_args()
    for name in ("engine", "iwad", "addons", "out", "work", "source_tree"):
        setattr(args, name, getattr(args, name).resolve())
    require(re.fullmatch(r"[0-9a-f]{40}", args.harness_sha)
            and re.fullmatch(r"[0-9a-f]{40}", args.source_sha), "Full renderer and sidecar source SHAs required")
    require(not args.out.exists() and not args.work.exists(), "Use fresh evidence and private work paths")
    require(not args.work.is_relative_to(args.out) and not args.out.is_relative_to(args.work),
            "Private fixtures must be outside retained evidence")
    args.out.mkdir(parents=True)
    args.work.mkdir(parents=True)
    report = {"schema": "doom2oo3-paused-entryway-sidecar/v1", "status": "INCOMPLETE",
              "engine_source_sha": args.source_sha, "generator_source_sha": args.source_sha,
              "harness_source_sha": args.harness_sha, "harness_sha256": base.digest(Path(__file__)),
              "physical_gpu_acceptance": False, "production_source_or_shader_modified": False,
              "scope": SCOPE, "order": list(ORDER), "cases": []}
    args.deadline = time.monotonic() + 420
    try:
        source = subprocess.check_output(["git", "-C", str(args.source_tree), "rev-parse", "HEAD"], text=True).strip()
        require(source == args.source_sha and
                subprocess.run(["git", "-C", str(args.source_tree), "diff", "--quiet", "HEAD"]).returncode == 0,
                "Generator/helper checkout differs from the pinned unchanged source")
        require(Path(base.__file__).resolve().is_relative_to(args.source_tree),
                "Imported generation/capture helpers came from a different checkout")
        harness_root = Path(__file__).resolve().parents[2]
        require(subprocess.check_output(["git", "-C", str(harness_root), "rev-parse", "HEAD"], text=True).strip()
                == args.harness_sha, "Sidecar source identity differs")
        require((args.engine.parent / "source-sha").read_text().strip() == args.source_sha,
                "Runtime artifact source identity differs")
        require(os.environ.get("DISPLAY"), "Run inside one explicit Xvfb display")
        args.environment, report["software_preflight"] = software_environment()
        require(not args.environment.get("VK_INSTANCE_LAYERS") and not args.environment.get("VK_LAYER_PATH"),
                "Performance work must not include forced validation layers")
        require(base.digest(args.iwad) == base.IWAD_SHA256, "Original IWAD identity differs")
        files = [args.engine, args.engine.parent / "vkdoom.pk3", args.iwad,
                 *[args.addons / name for name in PACKS]]
        require(all(path.is_file() for path in files), "Missing exact-source native inputs")
        report["inputs"] = {path.name: base.digest(path) for path in files}
        shader = args.source_tree / "wadsrc/static/shaders/scene/shadowpuppet_depth.glsl"
        with ZipFile(args.engine.parent / "vkdoom.pk3") as archive:
            require(archive.read("shaders/scene/shadowpuppet_depth.glsl") == shader.read_bytes(),
                    "Runtime contains an experimental or mismatched aperture resource")
        report["production_shader_sha256"] = base.digest(shader)
        report["capture_helper_sha256"] = base.digest(Path(base.__file__))
        args.fixture = args.work / "entryway-input.pk3"
        base.fixture(args.fixture, base.VIEWS["entryway"][1], flashlight=True, freeze=True)
        args.pause_script = args.work / "pause.cfg"
        args.pause_script.write_text("wait 8; pause\n", encoding="ascii")
        report["private_fixture_sha256"] = base.digest(args.fixture)
        report["console_commands"] = args.pause_script.read_text()
        reference = None
        for ordinal, mode in enumerate(ORDER):
            probe = capture(args, ordinal, mode, "state")
            report["cases"].append(probe)
            if reference is None:
                reference = probe
            else:
                same_scene(reference, probe)
                for field in ("submitted_lights", "accepted_flashlight_poses", "native_light_census"):
                    require(probe[field] == reference[field],
                            "Observed light state differs between modes or repeats: " + field)
            timed = capture(args, ordinal, mode, "timing")
            report["cases"].append(timed)
            same_scene(probe, timed)
        report["summary"] = {}
        for mode in MODES:
            rows = [case for case in report["cases"] if case["mode"] == mode and case["observation_mode"] == "timing"]
            require(len(rows) == 2, "Missing reversed-order repeat")
            report["summary"][mode] = {
                metric: summary([value for row in rows for value in row[metric]["samples"]])
                for metric in ("cpu_render_view_ms", "completed_view_wall_ms")}
        report["controlled_level_tic"] = reference["level_tic"]
        report["submitted_light_signature"] = reference["submitted_lights"]
        report["accepted_flashlight_poses"] = reference["accepted_flashlight_poses"]
        report["native_light_census"] = reference["native_light_census"]
        report["sampling"] = ("Two State frames precede each separate 32-frame timing process. "
                              "Exact paused tic, pose, source, addons and settings bind their state. "
                              "Timing mode itself does not record per-light state. Application caches are fresh; "
                              "driver-global cache and hosted scheduling are uncontrolled.")
        report["status"] = "PASS_PAUSED_STATIC_SOFTWARE_ONLY"
    except Exception as error:
        report["status"] = "FAIL"
        report["error"] = str(error)
        raise
    finally:
        (args.out / "report.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
