"""Bounded, CPU-Vulkan-only continuity and ownership checks for the local flashlight.

This renders a copyright-free fixture. It never qualifies physical GPU acceptance.
Every subprocess is bounded to 110 seconds plus at most 7 seconds to retire it.
"""

import argparse
from collections import defaultdict
import hashlib
import io
import json
import math
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import time

import numpy as np
from PIL import Image, ImageChops, ImageFilter

from capture_relief import fixed_pose
from capture_shadow_silhouette import camera_rays, filter_mask, sprite_hit
import flashlight_continuity_scene as fixture


SIZE = (320, 240)
MOUNT = (0.0, 16.0, 12.0)  # head coordinates: forward, left, up
ACTOR = (-20.0, -32.0, 0.0)


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def software_environment():
    """Select a CPU ICD before launching, then verify the actual device afterwards."""
    require(os.name == "posix", "This automated harness requires Linux lavapipe")
    environment = os.environ.copy()
    declared = environment.get("VK_DRIVER_FILES") or environment.get("VK_ICD_FILENAMES")
    paths = [Path(p) for p in declared.split(os.pathsep)] if declared else list(
        Path("/usr/share/vulkan/icd.d").glob("lvp_icd*.json")
    )
    require(len(paths) == 1 and paths[0].is_file(), "Exactly one explicit lavapipe ICD is required before launch")
    driver = json.loads(paths[0].read_text(encoding="utf-8"))
    library = driver.get("ICD", {}).get("library_path", "").lower()
    require("lvp" in paths[0].name.lower() and "vulkan_lvp" in library,
            "The capture harness refuses any non-lavapipe ICD")
    environment["VK_DRIVER_FILES"] = str(paths[0].resolve())
    environment["VK_ICD_FILENAMES"] = str(paths[0].resolve())
    environment.setdefault("LP_NUM_THREADS", "2")
    environment["SDL_AUDIODRIVER"] = "dummy"
    return environment, {"icd": str(paths[0].resolve()), "library": library,
                         "icd_sha256": sha256(paths[0]), "threads": environment["LP_NUM_THREADS"]}


def bounded_run(command, cwd, log, environment):
    if not environment.get("DISPLAY"):
        xvfb = shutil.which("xvfb-run")
        require(xvfb is not None, "DISPLAY or xvfb-run is required")
        command = [xvfb, "-a", "-s", "-screen 0 640x480x24 -nolisten tcp", *command]
    start = time.monotonic()
    with log.open("wb") as stream:
        process = subprocess.Popen(command, cwd=cwd, env=environment, stdout=stream,
                                   stderr=subprocess.STDOUT, start_new_session=True)
        try:
            code = process.wait(timeout=110)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGTERM)
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait(timeout=2)
            raise RuntimeError(f"Native subrun timed out; adverse log retained at {log}")
    require(code == 0, f"Native subrun exited {code}; adverse log retained at {log}")
    return time.monotonic() - start


def capture(args, label, mode, offscreen, *, map_name="FLCSTILL", fov=30, beam=True, motion=False, sequence_frames=0, camera_moves=False, observer_mode="state"):
    require(observer_mode in ("state", "frames"), "Expected state or bounded frame observation")
    folder = args.out / label
    folder.mkdir()
    prefix = folder / "frame"
    ini = folder / "clean.ini"
    # A leading negative console value is parsed as a command-line switch by
    # the inherited argument parser; save the lateral mount in the fresh INI.
    ini.write_text("[GlobalSettings]\nvk_rayquery=false\nvid_fullscreen=false\n"
                   f"vk_debug={str(getattr(args, 'validation', False)).lower()}\n"
                   "gl_texture_filter=0\ngl_texture_filter_anisotropic=0\n"
                   "\n[Doom.Player.Mod]\nsdvk_fl_offset_y=-16\n", encoding="ascii")
    samples = sequence_frames or (args.motion_frames if motion else 1)
    argv = [
        str(args.engine), "-iwad", str(args.iwad), "-file", str(args.flashlight), str(args.fixture),
        "-stdout", "-nostartup", "-noautoload", "-noautoexec", "-nosound", "-nojoy", "-rngseed", "2002",
        "-config", str(ini), "-savedir", str(folder), "-window", "-width", str(SIZE[0]), "-height", str(SIZE[1]),
        "-sdvkobserve", str(prefix), "-sdvkobservemode", observer_mode, "-sdvkobservewarmup", "42",
        "-sdvkobserveframes", str(samples), "-sdvkobservequit",
        "+vid_rendermode", "4", "+vid_setsize", str(SIZE[0]), str(SIZE[1]),
        "+gl_levelmesh", "false", "+gl_raytrace", "false", "+lm_dynlights", "false",
        "+gl_ubershaders", "false", "+gl_lights", "true", "+gl_light_shadows", "0",
        "+gl_lightprobe", "false", "+gl_ssao", "0", "+gl_bloom", "false", "+gl_multisample", "0",
        "+gl_emitter_lighting", "false", "+gl_world_relief", "false", "+gl_sprite_lighting_relief", "false",
        "+gl_spritelight", "2", "+gl_light_sprites", "true", "+gl_spriteclip", "0",
        "+r_actorspriteshadow", "0", "+r_drawplayersprites", "false", "+screenblocks", "12",
        "+gl_shadow_puppets", str(mode), "+gl_shadow_puppet_softness", "0",
        "+gl_shadow_puppet_offscreen", str(offscreen).lower(), "+flc_beam", str(beam).lower(),
        "+sdvk_fl_offset_x", "0", "+sdvk_fl_offset_z", "12", "+sdvk_fl_aim_yaw", "0",
        "+sdvk_fl_aim_pitch", "0", "+sdvk_fl_power", "100", "+sdvk_fl_range", "360",
        "+sdvk_fl_horizontal", "56", "+sdvk_fl_vertical", "56",
        "+fov", str(fov), "+crosshair", "0", "+con_notifylines", "0", "+show_messages", "false",
        "+use_mouse", "false", "+cl_capfps", str(not motion).lower(), "+vid_vsync", "false",
        "+vid_maxfps", "0", "+gl_precache", "true", "+screenshot_type", "png",
        "+screenshot_quiet", "true", "+map", map_name,
    ]
    if motion or sequence_frames:
        argv.insert(argv.index("+vid_rendermode"), "-sdvkobservepngs")
    if getattr(args, "observer_cache", None) is not None:
        argv[argv.index("+vid_rendermode"):argv.index("+vid_rendermode")] = [
            "-sdvkobservecache", str(args.observer_cache)]
    log = folder / "engine.log"
    elapsed = bounded_run(argv, args.engine.parent, log, args.environment)
    messages = log.read_text(encoding="utf-8", errors="replace")
    require("Unknown command" not in messages and "SDVK_OBSERVATION_REJECTED" not in messages,
            f"Unsupported command or rejected observation in {log}")
    raw = json.loads(prefix.with_suffix(".renderer.json").read_text(encoding="utf-8"))
    build = raw["build"]
    vulkan = build["vulkan"]
    require(build["commit"] == args.source_sha and build["working_tree"] == "clean", "Runtime source mismatch")
    require(build["backend"] == "vulkan" and vulkan["device_type"] == 4
            and "llvmpipe" in build["device"].lower() and not vulkan["ray_query_enabled"],
            "The actual renderer was not CPU lavapipe with ray queries disabled")
    require(raw["mode"] == observer_mode and (observer_mode != "frames" or
            raw["availability"]["frame_capture"]["available"]), "Requested observation mode was not active")
    require(raw["status"] == "COLLECTED_PENDING_VALIDATION" and raw["dropped_records"] == 0
            and raw["observed_frames"] == samples, f"Incomplete capture in {folder}")
    frames = [row for row in raw["records"] if row["kind"] == "frame"]
    require(len(frames) == samples and raw["screenshot"]["available"], f"Missing completed frames in {folder}")
    for row in frames:
        frame = row["data"]
        require(frame["map"] == map_name and frame["hardware_renderer"] and frame["walls"] > 0 and frame["flats"] > 0,
                f"Missing native fixture geometry in {folder}")
        require((frame["width"], frame["height"]) == SIZE and frame["settings"]["cl_capfps"] == (not motion),
                f"Wrong resolution or cadence in {folder}")
        require(frame["shadow_puppets"]["requested"] == mode, f"Wrong requested shadow mode in {folder}")
    camera = fixed_pose(frames[-1]["data"])
    if not (motion or camera_moves):
        require(all(fixed_pose(row["data"]) == camera for row in frames), f"Static pose changed in {folder}")
        require(camera["position"][:2] == [0.0, -64.0] and camera["angles"][:2] == [90.0, 0.0]
                and abs(camera["fov"] - fov) < 1e-5, f"Wrong static fixture pose in {folder}")
    with Image.open(prefix.with_suffix(".png")) as image:
        require(image.size == SIZE, f"Wrong screenshot dimensions in {folder}")
        pixels = image.convert("RGB")
    shadows = [row["data"] for row in raw["records"] if row["kind"] == "flashlight-shadow"]
    active = sorted({row["data"]["shadow_puppets"]["active"] for row in frames})
    state = {"argv": argv, "map": map_name, "camera": camera, "requested_mode": mode,
             "active_modes": active, "offscreen": offscreen, "beam": beam, "shadow_records": shadows,
             "wall_seconds": elapsed, "build": build, "frames": samples, "observer_mode": observer_mode,
             "screenshot": prefix.with_suffix(".png").relative_to(args.out).as_posix()}
    return pixels, state, raw, messages


def unchanged(first, second, label):
    delta = np.abs(np.asarray(first, dtype=np.int16) - np.asarray(second, dtype=np.int16))
    maximum = int(delta.max())
    require(maximum <= 1, f"{label} changed by {maximum} RGB codes")
    return {"pixels": int(delta.shape[0] * delta.shape[1]), "max_channel_delta": maximum}


def rotate(vector, angles):
    yaw, pitch, roll = map(math.radians, angles)
    x, y, z = vector
    y, z = math.cos(roll) * y - math.sin(roll) * z, math.sin(roll) * y + math.cos(roll) * z
    x, z = math.cos(pitch) * x + math.sin(pitch) * z, -math.sin(pitch) * x + math.cos(pitch) * z
    return np.asarray((math.cos(yaw) * x - math.sin(yaw) * y,
                       math.sin(yaw) * x + math.cos(yaw) * y, z))


def verify_presented_poses(raw):
    frames = {row["frame"]: row["data"] for row in raw["records"] if row["kind"] == "frame"}
    poses = defaultdict(list)
    for row in raw["records"]:
        if row["kind"] == "flashlight-pose":
            poses[row["frame"]].append(row["data"])
    maximum_position = maximum_direction = maximum_up = 0.0
    for index, frame in frames.items():
        require(poses[index], f"No presented flashlight pose for completed frame {index}")
        camera = frame["camera"]
        origin = np.asarray(camera["position"]) + rotate(MOUNT, camera["angles"])
        direction = rotate((1, 0, 0), camera["angles"])
        up = rotate((0, 0, 1), camera["angles"])
        for pose in poses[index]:
            require(np.allclose(pose["head_offset"], MOUNT, rtol=0, atol=1e-8)
                    and np.allclose(pose["head_direction"], (1, 0, 0), rtol=0, atol=1e-8),
                    "The production flashlight did not use the fixture's declared optical mount and aim")
            maximum_position = max(maximum_position, float(np.linalg.norm(np.asarray(pose["position"]) - origin)))
            maximum_direction = max(maximum_direction, float(np.linalg.norm(np.asarray(pose["direction"]) - direction)))
            maximum_up = max(maximum_up, float(np.linalg.norm(np.asarray(pose["up"]) - up)))
    require(maximum_position < .002 and maximum_direction < .0002 and maximum_up < .0002,
            f"Light/view optical frame mismatch: position={maximum_position}, direction={maximum_direction}, up={maximum_up}")
    return {"frames_with_presented_pose": len(poses), "max_position_error": maximum_position,
            "max_direction_error": maximum_direction, "max_up_error": maximum_up}


def receiver_rays(camera):
    """Intersect native camera rays with the fixture's six rectangular room faces."""
    eye = camera["position"]
    rays = camera_rays(camera, SIZE)
    distance = np.full((SIZE[1], SIZE[0]), np.inf)
    rear = np.zeros(distance.shape, dtype=bool)
    bounds = ((-128, 128), (-80, 224), (0, 160))
    for axis, (low, high) in enumerate(bounds):
        for plane in (low, high):
            t = np.divide(plane - eye[axis], rays[axis], out=np.full_like(distance, np.inf),
                          where=np.abs(rays[axis]) > 1e-10)
            hit = (t > 0) & (t < distance)
            for other, (minimum, maximum) in enumerate(bounds):
                if other != axis:
                    coordinate = eye[other] + t * rays[other]
                    hit &= (coordinate >= minimum) & (coordinate <= maximum)
            distance[hit] = t[hit]
            rear[hit] = axis == 1 and plane == 224
    require(np.all(np.isfinite(distance)), "The reference camera has rays outside the closed fixture")
    return tuple(eye[i] + distance * rays[i] for i in range(3)), rear


def verify_silhouette(baseline, shadow, ambient, camera, destination):
    lamp = np.asarray(camera["position"]) + rotate(MOUNT, camera["angles"])
    receiver, rear = receiver_rays(camera)
    with Image.open(io.BytesIO(fixture.blocker())) as source:
        alpha = np.asarray(source.convert("RGBA"))[:, :, 3] >= 128
    forward = np.asarray(ACTOR[:2]) - lamp[:2]
    forward /= np.linalg.norm(forward)
    expected = sprite_hit(lamp, receiver, ACTOR, (alpha, 4, 64, False), forward)
    visible_card = sprite_hit(camera["position"], receiver, ACTOR, (alpha, 4, 64, False), (0, 1))
    require(not np.any(visible_card), "The off-screen witness is visible; this does not test frustum independence")
    base, blocked, fill = (np.asarray(image, dtype=np.int16) for image in (baseline, shadow, ambient))
    direct = np.max(base - fill, axis=2)
    opaque = rear & (direct >= 8) & filter_mask(expected, ImageFilter.MinFilter(5))
    clear = rear & (direct >= 8) & ~filter_mask(expected, ImageFilter.MaxFilter(5))
    blue = opaque & (fill[:, :, 2] > fill[:, :, 0] + 6)
    fill_matches = np.max(np.abs(blocked - fill), axis=2) <= 2
    light_matches = np.max(np.abs(blocked - base), axis=2) <= 2
    metrics = {}
    for name, mask, matches in (("source_opaque", opaque, fill_matches),
                                ("source_clear", clear, light_matches),
                                ("independent_blue_fill", blue, fill_matches)):
        total, correct = int(mask.sum()), int((mask & matches).sum())
        require(total >= 24 and correct >= total * .99,
                f"{name} agreed at {correct}/{total} independent native receiver samples")
        metrics[name] = {"samples": total, "matched": correct}
    Image.fromarray(np.uint8(expected) * 255).save(destination / "expected-alpha-shadow.png")
    loss = np.max(base - blocked, axis=2)
    metrics["darkened_pixels_over_2"] = int((loss > 2).sum())
    require(metrics["darkened_pixels_over_2"] >= 24, "No observable off-screen flashlight shadow")
    ImageChops.difference(baseline, shadow).save(destination / "shadow-difference.png")
    return metrics


def verify_motion(args, capture_result):
    image, state, raw, messages = capture_result
    poses = verify_presented_poses(raw)
    frames = [row for row in raw["records"] if row["kind"] == "frame"]
    by_tic = defaultdict(set)
    caster_by_tic = defaultdict(set)
    all_poses = set()
    actor_frames = defaultdict(set)
    caster_frames = defaultdict(list)
    lamp_frames = defaultdict(list)
    tick_positions = {int(tic): np.asarray(tuple(map(float, pose.split(","))))
                      for tic, pose in re.findall(r"FLC_MOTION tic=(\d+) actor=\(([^)]+)\)", messages)}
    maximum_caster_error = maximum_basis_error = 0.0
    for row in raw["records"]:
        if row["kind"] == "light-query" and row["data"].get("actor_tid") == 101 \
                and row["data"].get("actor_class") == "SDVKContinuityBlocker":
            actor_frames[row["frame"]].add(tuple(round(float(v), 6) for v in row["data"]["query_position"]))
        elif row["kind"] == "flashlight-pose":
            lamp_frames[row["frame"]].append(row["data"]["position"])
        elif row["kind"] == "flashlight-shadow":
            require(row["data"].get("caster_snapshot_complete") and row["data"].get("caster_coordinates") == "doom-xyz",
                    "Motion needs complete native light-card snapshots")
            caster_frames[row["frame"]].extend(row["data"]["caster_snapshot"])
    for row in frames:
        frame = row["data"]
        pose = tuple(round(float(v), 6) for v in (*frame["camera"]["position"], *frame["camera"]["angles"]))
        all_poses.add(pose)
        by_tic[frame["level_tic"]].add(pose)
        index, tic = row["frame"], frame["level_tic"]
        require(len(actor_frames[index]) == 1, f"No unique simulation actor light-query origin for motion frame {index}")
        require(len(caster_frames[index]) == 1 and len(lamp_frames[index]) == 1 and tic - 1 in tick_positions,
                f"Missing actual card, lamp or previous actor tick position for motion frame {index}")
        card = caster_frames[index][0]
        require(card["tid"] == 101 and card["class"] == "SDVKContinuityBlocker", "Motion card belongs to the wrong actor")
        across, down = (np.asarray(card[name]) for name in ("across", "down"))
        center = np.asarray(card["top_left"]) + .5 * (across + down)
        require(abs(np.linalg.norm(across) - 8) < .002 and np.linalg.norm(down - (0, 0, -64)) < .002,
                "Motion card lost its source dimensions or gravity-aligned vertical axis")
        simulation = np.asarray(next(iter(actor_frames[index])))
        previous = tick_positions[tic - 1] + (0, 0, 32)
        expected = previous + (simulation - previous) * frame["camera"]["fraction"]
        maximum_caster_error = max(maximum_caster_error, float(np.linalg.norm(center - expected)))
        relative = center[:2] - np.asarray(lamp_frames[index][0])[:2]
        reference_right = np.asarray((relative[1], -relative[0], 0)) / np.linalg.norm(relative)
        maximum_basis_error = max(maximum_basis_error, float(np.linalg.norm(across / 8 - reference_right)))
        caster_by_tic[tic].add(tuple(round(float(v), 6) for v in center))
    require(len(all_poses) > 1, "The uncapped native camera did not actually move")
    actor_poses = set().union(*actor_frames.values())
    require(len(actor_poses) > 1, "The native actor simulation center did not move during captured frames")
    require(maximum_caster_error < .0002 and maximum_basis_error < .0002,
            f"Submitted caster interpolation/basis mismatch: center={maximum_caster_error}, right={maximum_basis_error}")
    observed_tics = {row["data"]["level_tic"] for row in frames}
    actor_tick_poses = {pose for tic, pose in re.findall(r"FLC_MOTION tic=(\d+) actor=\(([^)]+)\)", messages)
                       if int(tic) + 1 in observed_tics}
    pngs = sorted((args.out / "motion").glob("frame.frame-*.png"),
                  key=lambda path: int(path.stem.rsplit("-", 1)[1]))
    require(len(pngs) == args.motion_frames, "Missing completed-frame motion images")
    with_images = [Image.open(path).convert("RGB") for path in pngs]
    try:
        with_images[0].save(args.out / "motion" / "motion-preview.gif", save_all=True,
                            append_images=with_images[1:], duration=100, loop=0)
    finally:
        for picture in with_images:
            picture.close()
    same_tic = sum(len(group) > 1 for group in by_tic.values())
    caster_same_tic = sum(len(group) > 1 for group in caster_by_tic.values())
    require(not same_tic or caster_same_tic, "Presented view interpolated, but no captured caster center did")
    return {**poses, "distinct_camera_poses": len(all_poses), "distinct_actor_light_query_centers": len(actor_poses),
            "actor_light_query_space": "simulation center sampled during each completed rendered frame",
            "frames_with_actor_light_query": len(actor_frames), "distinct_actor_tick_poses": len(actor_tick_poses),
            "distinct_submitted_caster_centers": len(set().union(*caster_by_tic.values())),
            "max_submitted_caster_center_error": maximum_caster_error,
            "max_light_relative_card_basis_error": maximum_basis_error,
            "game_tics_with_multiple_submitted_caster_centers": caster_same_tic,
            "game_tics_with_multiple_presented_poses": same_tic,
            "between_tic_coverage": "PASS" if same_tic else "UNAVAILABLE_SOFTWARE_CADENCE",
            "preview": "motion/motion-preview.gif", "preview_frame_duration_ms": 100,
            "preview_is_realtime": False}


def verify_lifecycle(args, capture_result, unshadowed, shadowed):
    _, state, raw, messages = capture_result
    poses = verify_presented_poses(raw)
    pattern = (r"FLC_LIFE render_tic=(\d+) phase=(\d+) generation=(\d+) tid=(\d+) "
               r"exists=(\d+) solid=(\d+) health=(\d+)")
    tick_states = {}
    for match in re.finditer(pattern, messages):
        tic, phase, generation, tid, exists, solid, health = map(int, match.groups())
        require(tic not in tick_states, f"Duplicate lifecycle state for completed tic {tic}")
        tick_states[tic] = dict(phase=phase, generation=generation, tid=tid,
                                exists=exists, solid=solid, health=health)
    shadow_rows = defaultdict(list)
    png_rows = {}
    for row in raw["records"]:
        if row["kind"] == "flashlight-shadow":
            shadow_rows[row["frame"]].append(row["data"])
        elif row["kind"] == "frame-sequence":
            require(row["frame"] not in png_rows, "Duplicate lifecycle completed-frame image")
            png_rows[row["frame"]] = row["data"]
    frames = [row for row in raw["records"] if row["kind"] == "frame"]
    require(len(png_rows) == len(frames), "Missing lifecycle completed-frame images")
    phases = defaultdict(int)
    generations = set()
    rows = []
    for row in frames:
        index, frame = row["frame"], row["data"]
        tic = frame["level_tic"]
        require(tic in tick_states, f"No actual lifecycle state for rendered tic {tic}")
        actor = tick_states[tic]
        phase, generation = actor["phase"], actor["generation"]
        require(generation >= 1 and phase in (0, 1, 2, 3), "Malformed lifecycle phase")
        casts = phase in (0, 3)
        require(bool(actor["exists"]) == (phase != 2) and bool(actor["solid"]) == casts
                and actor["health"] == (1000000 if casts else 0)
                and actor["tid"] == (1000 + generation if phase != 2 else 0),
                f"Fixture did not enter its declared lifecycle phase at tic {tic}")
        require(frame["shadow_puppets"]["active"] == (2 if casts else 0),
                f"Stale or missing native shadow ownership at lifecycle tic {tic}")
        actual = [record for record in shadow_rows[index] if record.get("mode", 0) > 0]
        if casts:
            require(len(actual) == 1 and actual[0]["casters"] == 1 and actual[0]["offscreen_casters"] == 1,
                    f"Wrong native caster set at lifecycle tic {tic}")
            sample = actual[0]
            require(sample["caster_snapshot_complete"] and len(sample["caster_snapshot"]) == 1,
                    f"Missing semantic caster snapshot at lifecycle tic {tic}")
            caster = sample["caster_snapshot"][0]
            require(caster["tid"] == actor["tid"] and caster["class"] == "SDVKContinuityBlocker"
                    and caster["solid"] and caster["health"] == actor["health"],
                    f"Wrong actor generation owns the native shadow at lifecycle tic {tic}")
            generations.add(generation)
        else:
            require(not actual, f"Retired actor still submitted native shadow geometry at tic {tic}")
        png = png_rows[index]
        require(png["level_tic"] == tic and png["map"] == "FLCLIFE",
                f"Lifecycle image did not belong to completed frame {index}")
        path = args.out / "lifecycle" / png["image"]
        with Image.open(path) as image:
            metric = unchanged(image.convert("RGB"), shadowed if casts else unshadowed,
                               f"Lifecycle phase {phase} tic {tic}")
        phases[phase] += 1
        rows.append({"frame": index, "level_tic": tic, **actor, "native_mode": 2 if casts else 0,
                     "image": path.relative_to(args.out).as_posix(), **metric})
    # Require a real sampled destruction followed by a later new generation.
    retired = None
    recreated = 0
    for row in rows:
        if row["phase"] == 2:
            retired = row["generation"]
        if row["phase"] == 3 and retired is not None and row["generation"] > retired:
            recreated += 1
            retired = None
    require(set(phases) == {0, 1, 2, 3} and recreated > 0,
            f"Lifecycle coverage unavailable: phase samples={dict(phases)}, sampled recreations={recreated}")
    return {**poses, "status": "PASS", "phase_samples": dict(phases), "actor_generations": sorted(generations),
            "sampled_destroy_recreate_transitions": recreated, "frames": rows,
            "identity_basis": "fixture generation and actual submitted caster TID; no pointer reuse assumption"}


def verify_steep(args, baseline, candidate):
    """Read the accepted native matrix; the Euler reference never calls its helper."""
    verify_presented_poses(baseline[2])
    optical = verify_presented_poses(candidate[2])

    def sequence(result, label):
        phases = {int(tic): int(phase) for tic, phase in re.findall(
            r"FLC_STEEP render_tic=(\d+) phase=(\d+) pitch=", result[3])}
        images = {row["frame"]: row["data"] for row in result[2]["records"]
                  if row["kind"] == "frame-sequence"}
        rows = []
        for row in result[2]["records"]:
            if row["kind"] != "frame":
                continue
            index, frame = row["frame"], row["data"]
            tic = frame["level_tic"]
            require(tic in phases and index in images, f"Missing steep phase/image for frame {index}")
            expected = -(78.5 + 7 * math.sin(math.radians(phases[tic] * 11.25)))
            camera = frame["camera"]
            require(abs(camera["angles"][1] - expected) < .0002 and camera["fraction"] == 1,
                    f"Steep trajectory was not presented at completed tic {tic}")
            require(images[index]["map"] == "FLCSTEEP" and images[index]["level_tic"] == tic,
                    f"Steep image did not belong to completed frame {index}")
            with Image.open(args.out / label / images[index]["image"]) as image:
                pixels = np.asarray(image.convert("RGB"), dtype=np.int16)
            rows.append((index, frame, phases[tic], pixels, images[index]["image"]))
        require(len(rows) == 48, "Incomplete steep trajectory")
        return rows

    controls = sequence(baseline, "steep-off")
    frames = sequence(candidate, "steep-depth")
    shadows, poses = defaultdict(list), defaultdict(list)
    for row in candidate[2]["records"]:
        if row["kind"] == "flashlight-shadow":
            shadows[row["frame"]].append(row["data"])
        elif row["kind"] == "flashlight-pose":
            poses[row["frame"]].append(row["data"])
    rows, native_ups, donor_ups, sides = [], {}, [], []
    maximum_up = maximum_right = maximum_forward = maximum_origin = 0.0
    visible_sides = set()
    for index, frame, phase, pixels, image_name in frames:
        camera = frame["camera"]
        forward = rotate((1, 0, 0), camera["angles"])[[0, 2, 1]]
        head_up = rotate((0, 0, 1), camera["angles"])[[0, 2, 1]]
        expected_up = head_up - forward * np.dot(head_up, forward)
        expected_up /= np.linalg.norm(expected_up)
        expected_right = np.cross(forward, expected_up)
        expected_right /= np.linalg.norm(expected_right)
        # Keep report counters in Python's JSON types. A NumPy bool here makes
        # sum(a != b ...) a numpy.int64 even though each frame field is cast.
        side = bool(abs(forward[1]) > .98)
        sides.append(side)
        # Retain the removed donor rule as a negative on the actual sampled
        # camera trajectory. This establishes that the native frames crossed it.
        donor_axis = np.asarray((0, 0, 1) if side else (0, 1, 0))
        donor_right = np.cross(forward, donor_axis)
        donor_right /= np.linalg.norm(donor_right)
        donor_up = np.cross(donor_right, forward)
        donor_ups.append(donor_up / np.linalg.norm(donor_up))
        active = [value for value in shadows[index] if value.get("mode", 0) > 0]
        metric = {"frame": index, "level_tic": frame["level_tic"], "phase": phase,
                  "pitch": camera["angles"][1], "above_old_axis_threshold": bool(side),
                  "image": "steep-depth/" + image_name, "native_mode": frame["shadow_puppets"]["active"]}
        if not active:
            require(metric["native_mode"] == 0, "Active steep shadow has no accepted projection record")
            metric["projection_coverage"] = "NO_ACCEPTED_CASTER"
        else:
            require(len(active) == 1 and active[0]["mode"] == metric["native_mode"] == 2
                    and len(poses[index]) == 1, "Ambiguous accepted steep projection")
            record = active[0]
            require(record["caster_snapshot_complete"] and len(record["caster_snapshot"]) == 1
                    and record["caster_snapshot"][0]["tid"] == 101
                    and record["caster_snapshot"][0]["class"] == "SDVKContinuityBlocker",
                    "Steep projection belongs to an unexpected or incompletely observed caster")
            require(record["light_projection_layout"] == "column-major-renderer-xzy"
                    and len(record["light_projection"]) == 16, "Unknown native projection layout")
            matrix = np.asarray(record["light_projection"]).reshape((4, 4), order="F")
            require(np.all(np.isfinite(matrix)), "Nonfinite accepted steep projection")
            require(np.all(np.linalg.norm(matrix[[0, 1, 3], :3], axis=1) > 1e-8),
                    "Degenerate accepted steep projection axes")
            right, up, direction = (matrix[axis, :3] / np.linalg.norm(matrix[axis, :3])
                                     for axis in (0, 1, 3))
            maximum_up = max(maximum_up, float(np.linalg.norm(up - expected_up)))
            maximum_right = max(maximum_right, float(np.linalg.norm(right - expected_right)))
            maximum_forward = max(maximum_forward, float(np.linalg.norm(direction - forward)))
            origin = np.asarray(poses[index][0]["position"])[[0, 2, 1]]
            projected_origin = matrix @ np.append(origin, 1)
            maximum_origin = max(maximum_origin, float(np.linalg.norm(projected_origin[[0, 1, 3]])))
            native_ups[index] = up
            metric.update(projection_coverage="ACCEPTED", projection_up_doom=up[[0, 2, 1]].tolist(),
                          casters=record["casters"], mask_pieces=record["mask_pieces"])
        # Match actual cameras across processes, not frame ordinals or warm-up
        # assumptions. A missed pose remains unavailable rather than passing.
        matches = [entry for entry in controls if fixed_pose(entry[1]) == fixed_pose(frame)]
        if not matches:
            metric["receiver_coverage"] = "NO_MATCHED_OFF_POSE"
        else:
            delta = matches[0][3] - pixels
            darkened = int(np.count_nonzero(np.any(delta > 2, axis=2)))
            brightened = int(np.count_nonzero(np.any(delta < -2, axis=2)))
            require(brightened == 0, f"Depth shadow brightened the steep control at frame {index}")
            metric.update(matched_off_frame=matches[0][0], darkened_pixels_over_2=darkened,
                          brightened_pixels_over_2=brightened,
                          receiver_coverage="VISIBLE_SHADOW" if darkened else "NO_DARKENED_RECEIVER_PIXELS")
            if darkened:
                visible_sides.add(bool(side))
        rows.append(metric)
    require(maximum_up < .0002 and maximum_right < .0002 and maximum_forward < .0002
            and maximum_origin < .002,
            f"Native steep projection differs from presented optics: up={maximum_up}, right={maximum_right}, "
            f"forward={maximum_forward}, origin={maximum_origin}")
    crossings = sum(a != b for a, b in zip(sides, sides[1:]))
    donor_minimum = min(float(np.dot(a, b)) for a, b in zip(donor_ups, donor_ups[1:]))
    require(crossings >= 2 and donor_minimum < .90, "Captured steep path did not exercise the old axis discontinuity")
    adjacent = [float(np.dot(native_ups[i], native_ups[i + 1])) for i in native_ups if i + 1 in native_ups]
    native_minimum = min(adjacent) if adjacent else None
    require(native_minimum is None or native_minimum > .995, "Accepted native projection up axis jumped")
    complete = len(native_ups) == len(rows) and visible_sides == {False, True}
    complete = complete and all(row["receiver_coverage"] != "NO_MATCHED_OFF_POSE" for row in rows)
    return {**optical, "status": "PASS" if complete else "PARTIAL_CASTER_OR_RECEIVER_COVERAGE",
            "scope": "48 capped native frames across the former 78.52-degree axis switch; no subtic cadence claim",
            "old_axis_threshold_degrees": math.degrees(math.asin(.98)), "threshold_crossings": crossings,
            "frames_with_accepted_projection": len(native_ups), "min_adjacent_native_up_dot": native_minimum,
            "retained_donor_min_adjacent_up_dot": donor_minimum,
            "max_projection_up_error": maximum_up, "max_projection_right_error": maximum_right,
            "max_projection_forward_error": maximum_forward, "max_projection_origin_error": maximum_origin,
            "receiver_shadow_observed_below_and_above_threshold": visible_sides == {False, True}, "frames": rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", type=Path, required=True)
    parser.add_argument("--iwad", type=Path, required=True)
    parser.add_argument("--addons", type=Path, required=True, help="directory containing Local-Flashlight.pk3")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--source-sha", required=True)
    parser.add_argument("--require-software", action="store_true")
    parser.add_argument("--motion-frames", type=int, default=32)
    args = parser.parse_args()
    if not args.require_software:
        parser.error("Automated capture requires --require-software; physical acceptance remains separately stopped")
    if not re.fullmatch(r"[0-9a-fA-F]{40}", args.source_sha) or not 8 <= args.motion_frames <= 96:
        parser.error("Expected an exact 40-digit source SHA and 8..96 motion frames")
    for name in ("engine", "iwad", "addons", "out"):
        setattr(args, name, getattr(args, name).resolve())
    args.flashlight = args.addons / "Local-Flashlight.pk3"
    require(all(path.is_file() for path in (args.engine, args.iwad, args.flashlight)), "Missing native inputs")
    require(not args.out.exists(), "Use a fresh output directory; failed evidence must be retained")
    args.environment, software = software_environment()
    args.out.mkdir(parents=True)
    args.fixture = args.out / "continuity-fixture.pk3"
    report = {"status": "INCOMPLETE", "physical_gpu_acceptance": False, "source_sha": args.source_sha,
              "software_preflight": software, "size": SIZE, "captures": {}, "comparisons": {}}
    try:
        fixture.build(args.fixture)
        report["input_sha256"] = {"engine": sha256(args.engine), "iwad": sha256(args.iwad),
                                  "flashlight": sha256(args.flashlight), "fixture": sha256(args.fixture),
                                  "harness": sha256(Path(__file__)), "fixture_source": sha256(Path(fixture.__file__))}
        results = {}
        cases = (
            ("narrow-off", 0, False, {}), ("narrow-legacy", 2, False, {}),
            ("narrow-stencil", 1, True, {}), ("narrow-depth", 2, True, {}),
            ("wide-legacy", 2, False, {"fov": 90}), ("wide-on", 2, True, {"fov": 90}),
            ("door-legacy", 2, False, {"map_name": "FLCDOOR"}),
            ("door-on", 2, True, {"map_name": "FLCDOOR"}),
            ("beam-off", 0, False, {"beam": False}), ("beam-off-depth", 2, True, {"beam": False}),
        )
        for label, mode, offscreen, settings in cases:
            result = capture(args, label, mode, offscreen, **settings)
            results[label] = result
            report["captures"][label] = result[1]
            if settings.get("beam", True):
                report["captures"][label]["optical_frame"] = verify_presented_poses(result[2])
            print(f"Captured {label} on CPU Vulkan", flush=True)
        report["comparisons"]["offscreen_negative"] = unchanged(results["narrow-off"][0], results["narrow-legacy"][0],
                                                                  "Off-screen-disabled negative")
        for mode in ("stencil", "depth"):
            result = results[f"narrow-{mode}"]
            require(result[1]["shadow_records"] and any(row.get("offscreen_casters", 0) > 0
                    for row in result[1]["shadow_records"]), f"{mode} did not execute the off-screen caster path")
            report["comparisons"][mode] = verify_silhouette(results["narrow-off"][0], result[0], results["beam-off"][0],
                                                           result[1]["camera"], args.out / f"narrow-{mode}")
        for label, left, right in (("visible_caster_control", "wide-legacy", "wide-on"),
                                   ("closed_door_negative", "door-legacy", "door-on"),
                                   ("independent_fill_negative", "beam-off", "beam-off-depth")):
            report["comparisons"][label] = unchanged(results[left][0], results[right][0], label)
        require(results["wide-on"][1]["active_modes"] == [2], "Wide control never projected the visible caster")
        require(results["door-on"][1]["active_modes"] == [0], "Closed door did not reject the caster")
        require(results["beam-off-depth"][1]["active_modes"] == [0], "A disabled flashlight retained shadow ownership")
        result = capture(args, "lifecycle", 2, True, map_name="FLCLIFE", sequence_frames=48)
        report["captures"]["lifecycle"] = result[1]
        report["lifecycle"] = verify_lifecycle(args, result, results["narrow-off"][0], results["narrow-depth"][0])
        result = capture(args, "motion", 2, True, map_name="FLCMOVE", fov=90, motion=True)
        report["captures"]["motion"] = result[1]
        report["motion"] = verify_motion(args, result)
        # High aim exposes more surfaces per frame; retain the accepted optical
        # and caster snapshots without duplicating full per-draw state into the
        # 16 MiB observer budget. The static and uncapped suites still use state.
        steep_off = capture(args, "steep-off", 0, True, map_name="FLCSTEEP", fov=90,
                            sequence_frames=48, camera_moves=True, observer_mode="frames")
        report["captures"]["steep-off"] = steep_off[1]
        steep_depth = capture(args, "steep-depth", 2, True, map_name="FLCSTEEP", fov=90,
                              sequence_frames=48, camera_moves=True, observer_mode="frames")
        report["captures"]["steep-depth"] = steep_depth[1]
        report["steep"] = verify_steep(args, steep_off, steep_depth)
        report["status"] = ("PARTIAL_SUBTIC_UNAVAILABLE" if report["motion"]["between_tic_coverage"] != "PASS"
                            else "PASS" if report["steep"]["status"] == "PASS" else report["steep"]["status"])
        print(json.dumps({"status": report["status"], "motion": report["motion"],
                          "steep": {key: value for key, value in report["steep"].items() if key != "frames"}}, indent=2), flush=True)
    except Exception as error:
        report["status"] = "FAIL"
        report["error"] = str(error)
        raise
    finally:
        report["files"] = {path.relative_to(args.out).as_posix(): sha256(path)
                           for path in sorted(args.out.rglob("*")) if path.is_file()}
        (args.out / "manifest.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    require(report["status"] == "PASS", f"Flashlight coverage was not complete: {report['status']}")


if __name__ == "__main__":
    main()
