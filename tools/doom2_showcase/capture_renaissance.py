"""Bounded original-map captures and current-rules input replays for Renaissance 003.

No WAD or derived material pack is copied into the public evidence directories.
Software Vulkan is correctness and CPU-work evidence, never physical acceptance.
"""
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
import sys
import time
from zipfile import ZIP_DEFLATED, ZipFile

from PIL import Image, ImageChops, ImageDraw, ImageStat
from capture_relief import fixed_pose

IWAD_SHA256 = "31740ef23994b3959800134b41aaf86b04a2847336d328af8c4ae890450630ab"
VIEWS = {
    "entryway": ("MAP01", (-103, 1050, 90, 6)),
    "corridor": ("MAP01", (381, 1110, 90, -14)),
    # Keep the camera clear of the stock zombieman at (1808, 1088).
    "underhalls": ("MAP02", (1800, 1160, 225, -10)),
    "factory": ("MAP12", None),
}
MODES = {"original": 0, "off": 0, "stencil": 1, "depth": 2}


def require(value, message):
    if not value:
        raise RuntimeError(message)


def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def wad_directory(data):
    require(len(data) >= 12 and data[:4] == b"IWAD", "Expected original IWAD")
    count, offset = struct.unpack_from("<II", data, 4)
    require(count <= 100000 and offset <= len(data) and count * 16 <= len(data) - offset,
            "WAD directory exceeds file")
    rows = []
    for i in range(count):
        start, size, raw = struct.unpack_from("<II8s", data, offset + i * 16)
        require(start <= len(data) and size <= len(data) - start, "WAD lump exceeds file")
        rows.append((raw.rstrip(b"\0").decode("ascii"), data[start:start + size]))
    return rows


def map_lumps(rows, name):
    start = next(i for i, (n, _) in enumerate(rows) if n == name)
    result = {}
    for n, data in rows[start + 1:]:
        if re.fullmatch(r"MAP\d\d", n):
            break
        result[n] = data
    for n, size in (("VERTEXES", 4), ("LINEDEFS", 14), ("SIDEDEFS", 30),
                    ("SECTORS", 26), ("THINGS", 10)):
        require(n in result and len(result[n]) % size == 0, "Malformed classic map " + n)
    return result


def spawn_pose(lumps):
    for x, y, angle, kind, flags in struct.iter_unpack("<hhHHH", lumps["THINGS"]):
        if kind == 1:
            return (x, y, angle, 6)
    raise RuntimeError("Player start missing")


def interaction_pose(lumps, kind):
    vertices = list(struct.iter_unpack("<hh", lumps["VERTEXES"]))
    sides = list(struct.iter_unpack("<hh8s8s8sH", lumps["SIDEDEFS"]))
    sectors = list(struct.iter_unpack("<hh8s8shhh", lumps["SECTORS"]))
    for index, (va, vb, flags, special, tag, front, back) in enumerate(
            struct.iter_unpack("<7H", lumps["LINEDEFS"])):
        if front == 65535 or front >= len(sides):
            continue
        side = sides[front]
        if kind == "door":
            eligible = special == 1 and back != 65535 and back < len(sides)
        else:
            eligible = special not in (0, 11, 51, 52, 124) and any(
                t.startswith(b"SW1") for t in side[2:5])
        if not eligible:
            continue
        ax, ay = vertices[va]
        bx, by = vertices[vb]
        length = math.hypot(bx - ax, by - ay)
        if length < 32:
            continue
        nx, ny = (by - ay) / length, -(bx - ax) / length
        x, y = (ax + bx) / 2 + nx * 40, (ay + by) / 2 + ny * 40
        yaw = math.degrees(math.atan2(-ny, -nx)) % 360
        target_sector = sides[back][5] if back != 65535 else side[5]
        return (round(x, 5), round(y, 5), round(yaw, 5), 0), {
            "line": index, "side": front, "sector": target_sector,
            "special": special, "tag": tag, "kind": kind,
            "source_ceiling": sectors[target_sector][1],
        }
    raise RuntimeError("No suitable original " + kind + " in map")


def input_demo(path, map_name, action, count=4096):
    # Valid version-109 short-tic input only. The engine explicitly imports this
    # into CURRENT rules; this is not a vanilla demo-synchronisation claim.
    data = bytearray((109, 2, 1, int(map_name[3:]), 0, 0, 0, 0, 0, 1, 0, 0, 0))
    for tic in range(count):
        forward = side = yaw = buttons = 0
        if action == "roam":
            if 12 <= tic < 75:
                forward = 25
            if 40 <= tic < 110:
                side = 16
            if 100 <= tic < 145:
                yaw = 1
            if 20 <= tic < 125:
                buttons |= 1
        elif action in ("door", "switch"):
            if tic in (24, 60):
                buttons = 2
        data.extend((forward & 255, side & 255, yaw & 255, buttons))
    data.append(0x80)
    path.write_bytes(data)


def fixture(path, pose, *, flashlight=True, freeze=True, probe=None):
    x, y, yaw, pitch = pose
    sample = ""
    if probe:
        s, side = probe["sector"], probe["side"]
        sample = f'''
        Console.Printf("D2K3_PROBE %d %.6f [%s] [%s] [%s]",
            level.time, level.sectors[{s}].ceilingplane.ZatPoint(({x},{y})),
            TexMan.GetName(level.sides[{side}].GetTexture(Side.top)),
            TexMan.GetName(level.sides[{side}].GetTexture(Side.mid)),
            TexMan.GetName(level.sides[{side}].GetTexture(Side.bottom)));
'''
    gameplay = "" if freeze else '''
        let clip = players[0].mo.FindInventory("Clip");
        let shell = players[0].mo.FindInventory("Shell");
        Console.Printf("D2K3_STATE %d %.6f %.6f %.6f %d %d %d %s",
            level.time, players[0].mo.Pos.X, players[0].mo.Pos.Y, players[0].mo.Pos.Z,
            players[0].mo.health, clip == null ? 0 : clip.Amount,
            shell == null ? 0 : shell.Amount,
            players[0].ReadyWeapon == null ? 'None' : players[0].ReadyWeapon.GetClassName());
        ThinkerIterator actors = ThinkerIterator.Create("Actor");
        Actor actor;
        int count = 0;
        while (actor = Actor(actors.Next()))
        {
            if (actor.player != null || (!actor.bIsMonster && !actor.bShootable)) continue;
            Console.Printf("D2K3_ACTOR %d %s %.6f %.6f %.6f %d %d %d",
                level.time, actor.GetClassName(), actor.Pos.X, actor.Pos.Y, actor.Pos.Z,
                actor.health, actor.frame, actor.tics);
            count++;
        }
        Console.Printf("D2K3_ACTOR_END %d %d", level.time, count);
'''
    script = f'''version "4.10"
class RenaissanceCaptureInput : EventHandler
{{
    override void WorldTick()
    {{
        if (players[0].mo == null) return;
        if (level.time == 2)
        {{
            let pawn = players[0].mo;
            let sector = level.PointInSector(({x}, {y}));
            pawn.SetOrigin(({x}, {y}, sector.floorplane.ZatPoint(({x}, {y}))), false);
            pawn.A_SetAngle({yaw});
            pawn.A_SetPitch({pitch});
            let lamp = SDVKLocalFlashlightHandler(EventHandler.Find("SDVKLocalFlashlightHandler"));
            if (lamp != null) lamp.Enabled[0] = {"true" if flashlight else "false"};
            {"level.SetFrozen(true);" if freeze else ""}
        }}
        {sample}
        {gameplay}
    }}
}}
'''
    with ZipFile(path, "w", compression=ZIP_DEFLATED) as archive:
        archive.writestr("MAPINFO", 'GameInfo { AddEventHandlers = "RenaissanceCaptureInput" }\n')
        archive.writestr("ZSCRIPT", script)


def gameplay_records(messages):
    players = {}
    actors = {}
    for row in re.findall(r"D2K3_STATE (\d+) ([-\d.]+) ([-\d.]+) ([-\d.]+) (-?\d+) (-?\d+) (-?\d+) (\S+)", messages):
        players[row[0]] = [float(v) for v in row[1:4]] + [int(v) for v in row[4:7]] + [row[7]]
    for row in re.findall(r"D2K3_ACTOR (\d+) (\S+) ([-\d.]+) ([-\d.]+) ([-\d.]+) (-?\d+) (-?\d+) (-?\d+)", messages):
        actors.setdefault(row[0], []).append([row[1]] + [float(v) for v in row[2:5]] + [int(v) for v in row[5:]])
    ends = dict(re.findall(r"D2K3_ACTOR_END (\d+) (\d+)", messages))
    require(players and players.keys() == ends.keys(), "Incomplete native gameplay snapshots")
    for tic in players:
        snapshot = actors.setdefault(tic, [])
        require(len(snapshot) == int(ends[tic]), "Incomplete gameplay actor list at tic " + tic)
        snapshot.sort()
    return players, actors


def probe_records(messages):
    # Missing upper/lower textures are real empty names, not missing fields.
    return re.findall(r"D2K3_PROBE (\d+) ([-\d.]+) \[([^\]]*)\] \[([^\]]*)\] \[([^\]]*)\]", messages)


def validate_observation(data, sha, map_name, count, software):
    build = data["build"]
    require(build["commit"] == sha and build["working_tree"] == "clean", "Runtime source mismatch")
    require(build["backend"] == "vulkan", "Expected native Vulkan")
    if software:
        require(build["vulkan"]["device_type"] == 4 and
                "llvmpipe" in build["device"].lower() and
                not build["vulkan"]["ray_query_enabled"], "Expected CPU llvmpipe with RT disabled")
    require(data["status"] == "COLLECTED_PENDING_VALIDATION" and
            data["observed_frames"] == count and data["dropped_records"] == 0,
            "Incomplete capture: " + str(data.get("error")))
    frames = [r["data"] for r in data["records"] if r["kind"] == "frame"]
    require(len(frames) == count and all(f["map"] == map_name for f in frames),
            "Wrong map or missing frames")
    return frames


def completed_view_wall_summary(data):
    """Pair real completed-view endpoints with their native RenderView records."""
    frame_rows = [r for r in data["records"] if r["kind"] == "frame"]
    wall_rows = [r for r in data["records"] if r["kind"] == "completed-view"]
    frame_ids = [r["frame"] for r in frame_rows]
    wall_ids = [r["frame"] for r in wall_rows]
    availability = data["availability"]["completed_view_wall"]
    require(data["mode"] == "timing" and data["build"]["backend"] == "vulkan"
            and availability["available"] and availability["frames"] == len(frame_rows),
            "Completed-view wall timing is unavailable for this native interval")
    require(frame_ids and len(set(frame_ids)) == len(frame_ids)
            and len(set(wall_ids)) == len(wall_ids) and set(frame_ids) == set(wall_ids),
            "Incomplete or duplicate completed-view/frame pairing")
    endpoints = {r["frame"]: r["data"] for r in wall_rows}
    values = []
    for row in frame_rows:
        frame, wall = row["data"], endpoints[row["frame"]]
        elapsed = wall["wall_ms"]
        require(wall["endpoint"] == "normal-vulkan-update-return-after-graphics-fences"
                and all(wall[field] == frame[field] for field in ("map", "gametic", "level_tic"))
                and math.isfinite(elapsed) and elapsed >= frame["cpu_render_view_ms"] >= 0,
                "Invalid, stale or earlier-than-RenderView completed timing endpoint")
        values.append(elapsed)
    ordered = sorted(values)
    return {"median": statistics.median(values), "p95": ordered[math.ceil(.95 * len(ordered)) - 1],
            "samples": values, "scope": availability["scope"],
            "measurement": "CPU wall elapsed through normal graphics-fence completion; not GPU time or game FPS"}


def static_pause_clock(frames):
    """Verify the ordinary ticker stopped while two native renders completed."""
    require(len(frames) == 2, "Paused static comparison requires two retained frames")
    tics = [frame["level_tic"] for frame in frames]
    game_tics = [frame["gametic"] for frame in frames]
    require(all(isinstance(tic, int) and not isinstance(tic, bool) for tic in tics + game_tics),
            "Paused comparison has invalid native clock values")
    # Console waiting and the buffered pause input are not a level-tic
    # deadline: actual 9b6 captures paused at tic 18 after wait 8. Require
    # the real invariant, including completion of the tic-2 camera fixture.
    require(tics[0] >= 3 and tics[0] == tics[1] and game_tics[1] > game_tics[0],
            f"Ordinary pause did not hold the level clock while native game tics advanced: "
            f"level_tics={tics}, gametics={game_tics}")
    return {"method": "ordinary-console-pause", "delay_console_ticks": 8,
            "level_tic": tics[0], "retained_frames": 2}


def capture(args, label, map_name, pose, mode, *, motion=None, probe=None, timing=False,
            ambient=0.65, pause_static=False):
    require(math.isfinite(ambient) and 0 <= ambient <= 1, "Invalid requested ambient fill")
    require(not pause_static or (not motion and not timing),
            "The paused clock is only available to static material comparisons")
    folder = args.out / "work" / label
    folder.mkdir(parents=True)
    packet = folder / "input.pk3"
    fixture(packet, pose, flashlight=mode != "original", freeze=not motion, probe=probe)
    ini = folder / "clean.ini"
    ini.write_text("[GlobalSettings]\nvk_rayquery=false\nvid_fullscreen=false\ngl_texture_filter=0\ngl_texture_filter_anisotropic=0\n"
                   "[Doom.Player.Mod]\nsdvk_fl_aim_pitch=0\n", encoding="ascii")
    prefix = folder / "view"
    cache = folder / "application-cache"
    cache.mkdir()
    original = mode == "original"
    files = [args.addons / "Local-Flashlight.pk3"]
    if not original:
        files += [args.addons / "DoomII-NormalPBR.pk3",
                  args.addons / "DoomII-SpritePBR.pk3",
                  args.addons / "DoomII-Emitter-Lighting.pk3"]
    require(all(p.is_file() for p in files), "Material or flashlight package missing")
    count = args.motion_frames if motion else args.timing_frames if timing else 2 if pause_static else 1
    width, height = args.width, args.height
    argv = [str(args.engine), "-iwad", str(args.iwad), "-file", *map(str, files), str(packet),
            "-stdout", "-nostartup", "-noautoload", "-noautoexec", "-nosound", "-nojoy",
            "-rngseed", "2003", "-config", str(ini), "-savedir", str(folder),
            "-window", "-width", str(width), "-height", str(height),
            "-sdvkobserve", str(prefix), "-sdvkobservemode", "timing" if timing else "frames" if motion else "state",
            "-sdvkobservecache", str(cache),
            "-sdvkobservewarmup", "12" if not motion else "4",
            "-sdvkobserveframes", str(count), "-sdvkobservequit",
            "+vid_rendermode", "4", "+vid_setsize", str(width), str(height),
            "+gl_levelmesh", "false", "+gl_ubershaders", "false", "+gl_raytrace", "false",
            "+gl_multisample", "0", "+gl_light_shadows", "0", "+gl_ssao", "0",
            "+gl_bloom", "false", "+gl_texture_filter", "0",
            "+gl_lights", str(not original).lower(), "+gl_pbr_emission", str(not original).lower(),
            "+gl_spritelight", "0" if original else "2", "+r_actorspriteshadow", "0",
            "+gl_world_relief", str(not original).lower(),
            "+gl_sprite_lighting_relief", str(not original).lower(),
            "+gl_emitter_lighting", str(not original).lower(),
            "+gl_emitter_ambient", format(ambient, ".9g"), "+gl_emitter_ambient_specular", "0.35",
            "+gl_shadow_puppets", str(MODES[mode]), "+gl_shadow_puppet_softness", "1",
            "+sdvk_fl_offset_x", "16", "+sdvk_fl_offset_y", "0", "+sdvk_fl_offset_z", "12",
            "+sdvk_fl_horizontal", "68", "+sdvk_fl_vertical", "56", "+sdvk_fl_range", "540",
            "+cl_capfps", "false" if timing else "true", "+vid_maxfps", "0",
            "+vid_vsync", "false", "+r_drawplayersprites", str(bool(motion)).lower(),
            "+crosshair", "0", "+screenblocks", "12", "+con_notifylines", "0",
            "+show_messages", "false", "+screenshot_type", "png", "+screenshot_quiet", "true"]
    if original:
        # Built-in extras are loaded before the ordinary -noautoload guard.
        argv += ["-noextras"]
    if motion:
        demo = folder / "input.lmp"
        input_demo(demo, map_name, motion)
        argv += ["-sdvkobservepngs", "-playclassicinput", str(demo)]
    else:
        argv += ["+map", map_name]
    if pause_static:
        # Actor freeze does not stop FDynamicLight's Level->maptime pulses.
        # Use the ordinary pause command after the camera fixture has run.
        # Hide the normal pause plaque through the existing HUD control; the
        # scene remains a native render with its real lights and textures.
        pause_script = folder / "pause-static.cfg"
        pause_script.write_text("wait 8; pause\n", encoding="ascii")
        argv += ["+hud_toggled", "true", "+exec", str(pause_script)]
    log = args.out / "logs" / (label + ".log")
    environment = os.environ.copy()
    if args.require_software:
        environment["LP_NUM_THREADS"] = "2"
    launch = argv
    if sys.platform.startswith("linux"):
        stdbuf = shutil.which("stdbuf")
        require(stdbuf, "Line-buffered native crash evidence requires stdbuf")
        launch = [stdbuf, "-oL", "-eL", *argv]
    (args.out / "logs" / (label + ".invocation.json")).write_text(json.dumps({
        "arguments": launch, "cwd": str(folder), "software_render_threads": environment.get("LP_NUM_THREADS")}, indent=2) + "\n")
    start = time.monotonic()
    timed_out = False
    with log.open("wb") as stream:
        process = subprocess.Popen(launch, cwd=folder, env=environment, stdout=stream,
                                   stderr=subprocess.STDOUT, start_new_session=True)
        try:
            process.wait(timeout=120)
        except subprocess.TimeoutExpired:
            timed_out = True
        finally:
            # The SDL crash catcher forks a debugger/report UI and can kill
            # its parent. Retire the entire owned group before the next case.
            try:
                os.killpg(process.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
            if process.poll() is None:
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    process.wait(timeout=5)
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
    for crash in folder.glob("*-crash.log"):
        shutil.copyfile(crash, args.out / "logs" / (label + "-" + crash.name))
    (args.out / "logs" / (label + ".process.json")).write_text(json.dumps({
        "returncode": process.returncode, "timed_out": timed_out,
        "elapsed_seconds": time.monotonic() - start}, indent=2) + "\n")
    require(not timed_out, f"Native subrun exceeded 120 seconds; see {log.name}")
    require(process.returncode == 0, f"Engine returned {process.returncode}; see {log.name}")
    messages = log.read_text(encoding="utf-8", errors="replace")
    require("Unknown command" not in messages and "Script error" not in messages,
            "Unsupported setting or script; see " + log.name)
    data = json.loads(prefix.with_suffix(".renderer.json").read_text())
    frames = validate_observation(data, args.source_sha, map_name, count, args.require_software)
    expected_mode = "timing" if timing else "frames" if motion else "state"
    require(data.get("mode") == expected_mode, "Native observation mode differs from the requested scope")
    if motion:
        require(not any(row["kind"] in ("draw", "material", "light-query") for row in data["records"]),
                "Reduced motion observation unexpectedly collected per-draw state")
    submitted_art = validate_submitted_art(data, map_name) if not timing and not motion else None
    record = {
        "observation_mode": expected_mode,
        "submitted_art": submitted_art,
        "map": map_name, "mode": mode, "source_sha": args.source_sha, "device": data["build"]["device"],
        "driver": data["build"]["vulkan"].get("driver"), "resolution": [width, height],
        "observed_frames": len(frames), "capture_elapsed_seconds": round(time.monotonic() - start, 4),
        "camera_first": fixed_pose(frames[0]), "camera_last": fixed_pose(frames[-1]),
        "level_tics": [f["level_tic"] for f in frames],
        "gametics": [f["gametic"] for f in frames],
        "shadow_requested": sorted({f["shadow_puppets"]["requested"] for f in frames}),
        "shadow_active": sorted({f["shadow_puppets"]["active"] for f in frames}),
        "physical_gpu_acceptance": False,
        "settings": frames[0]["settings"],
        "stage_b": frames[0]["stage_b"],
        "application_cache": data["build"]["application_cache"],
    }
    if not motion:
        require(all(fixed_pose(f) == record["camera_first"] for f in frames), "Static camera drifted")
    if pause_static:
        record["static_clock"] = static_pause_clock(frames)
        require(all(f["stage_b"] == record["stage_b"] and f["settings"] == record["settings"]
                    for f in frames), "Paused material controls changed between native frames")
    if timing:
        require(record["shadow_requested"] == [MODES[mode]] and
                record["shadow_active"] == [MODES[mode]],
                "Timing did not exercise the requested steady shadow path")
        values = [f["cpu_render_view_ms"] for f in frames]
        require(all(math.isfinite(v) and v >= 0 for v in values), "Invalid CPU timing sample")
        ordered = sorted(values)
        record["cpu_render_view_ms"] = {
            "median": statistics.median(values), "p95": ordered[math.ceil(.95 * len(ordered)) - 1],
            "samples": values,
            "scope": "RenderView steady-clock; excludes later finish/presentation. CPU software device, not GPU frame time.",
        }
        record["completed_view_wall_ms"] = completed_view_wall_summary(data)
        (args.out / "timings" / (label + ".json")).write_text(json.dumps(data))
    elif motion:
        sequence = [folder / f"view.frame-{i}.png" for i in range(1, count + 1)]
        require(all(p.is_file() for p in sequence), "Missing motion frame")
        destination = args.out / "motion" / label
        destination.mkdir()
        for i, path in enumerate(sequence):
            shutil.copyfile(path, destination / f"{i:03d}.png")
        # This is a sequential native-frame preview. It is deliberately not a
        # real-time performance video: timing comes only from the separate runs.
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", "20",
                        "-i", str(destination / "%03d.png"), "-an", "-c:v", "libx264",
                        "-pix_fmt", "yuv420p", str(args.out / "motion" / (label + ".mp4"))],
                       check=True, timeout=60)
        probe_rows = probe_records(messages)
        record["gameplay_state"], actors = gameplay_records(messages)
        record["gameplay_actor_sha256"] = {
            tic: hashlib.sha256(json.dumps(snapshot, separators=(",", ":")).encode()).hexdigest()
            for tic, snapshot in actors.items()}
        record["gameplay_actor_counts"] = {tic: len(snapshot) for tic, snapshot in actors.items()}
        record["input_sha256"] = digest(demo)
        record["probe"] = probe
        if probe_rows:
            ceilings = [float(r[1]) for r in probe_rows]
            record["ceiling_motion"] = max(ceilings) - min(ceilings)
            record["switch_textures"] = sorted({tuple(r[2:]) for r in probe_rows})
        record["moving_camera"] = record["camera_first"] != record["camera_last"]
        record["sequence"] = str(destination.relative_to(args.out))
        record["playback"] = "Authored classic short-tic controls imported into current engine rules"
        if motion == "door":
            require(record.get("ceiling_motion", 0) > .1, "Original door did not move")
        elif motion == "switch":
            require(len(record.get("switch_textures", [])) > 1, "Original switch did not change state")
        else:
            require(record["moving_camera"], "Gameplay input did not move the player")
    else:
        path = args.out / "stills" / (label + ".png")
        shutil.copyfile(prefix.with_suffix(".png"), path)
        with Image.open(path) as im:
            require(im.size == (width, height) and len(im.convert("RGB").getcolors(width * height)) > 32,
                    "Blank or wrong-size scene image")
        record["image"] = str(path.relative_to(args.out))
    # Raw state is useful for receiver/caster and gameplay review, kept outside
    # publication thumbnails. It contains no WAD bytes or generated textures.
    if not timing:
        (args.out / "logs" / (label + ".renderer.json")).write_text(json.dumps(data))
    return record


def validate_submitted_art(data, map_name):
    """Validate actual source-albedo samplers and MAP12's unlit sky path."""
    materials = [row["data"] for row in data["records"] if row["kind"] == "material"]
    albedos = [layer for material in materials for layer in material["layers"]
               if layer["semantic"] == "albedo"]
    require(albedos, "No submitted source albedo samplers")
    for layer in albedos:
        sampler = layer["sampler"]
        require(sampler["available"] and sampler["min_filter"] == 0 and
                sampler["mag_filter"] == 0 and sampler["mipmap_mode"] == 0 and
                sampler["max_lod"] <= .25 and not sampler["anisotropy"],
                "Bound albedo sampler differs from the requested nearest policy")
    result = {"verified_nearest_albedo_draws": len(albedos)}
    if map_name == "MAP12":
        skies = [material for material in materials if material["name"] == "SKY2"]
        pipelines = [row["data"] for row in data["records"]
                     if row["kind"] == "pipeline" and row["data"].get("material") == "SKY2"]
        require(skies and pipelines, "Missing submitted Factory sky material/pipeline")
        require(all(material["shader"] == 0 and not any(layer["semantic"] in
                    ("normal", "metallic", "roughness", "ambient-occlusion", "height")
                    for layer in material["layers"]) for material in skies),
                "Original sky artwork was promoted into a generated PBR material")
        effects = sorted({row["key"]["shader"]["EffectState"] for row in pipelines})
        roles = {"textured_strips": 0, "untextured_caps": 0, "stencil_helpers": 0}
        for row in pipelines:
            shader = row["key"]["shader"]
            if shader["SpecialEffect"] == 3:  # EFF_STENCIL retains the bound material name.
                roles["stencil_helpers"] += 1
                continue
            require(shader["SpecialEffect"] == -1 and row["draw_count"] > 0,
                    "Unexpected Factory sky special effect or empty geometry")
            # DoRenderDome draws two untextured triangle-fan caps, then
            # textured triangle strips. SHADER_NoTexture is 6, not PBR.
            if row["key"]["DrawType"] == 3:  # DT_TriangleFan
                require(shader["EffectState"] == 6,
                        "Factory sky cap did not use its untextured effect")
                roles["untextured_caps"] += 1
            elif row["key"]["DrawType"] == 4:  # DT_TriangleStrip
                require(shader["EffectState"] == 0,
                        "Factory textured sky did not use its original effect")
                roles["textured_strips"] += 1
            else:
                require(False, "Unexpected Factory sky geometry primitive")
        require(roles["textured_strips"] and roles["untextured_caps"],
                "Missing Factory textured sky strips or untextured caps")
        result["sky"] = {"name": "SKY2", "pipeline_effects": effects,
                         "draw_roles": roles,
                         "albedo_sources": [layer["source"] for material in skies
                                            for layer in material["layers"] if layer["semantic"] == "albedo"]}
    return result


def compare_factory_sky(out, original, enhanced):
    """Use a matched original view; a few nonblack pixels cannot pass this gate."""
    require(original["camera_first"] == enhanced["camera_first"], "Factory sky camera mismatch")
    require(original["submitted_art"]["sky"] == enhanced["submitted_art"]["sky"],
            "Factory sky source binding changed")
    with Image.open(out / original["image"]) as first, Image.open(out / enhanced["image"]) as second:
        require(first.size == second.size, "Factory sky extent mismatch")
        width, height = first.size
        roi = tuple(round(value * scale) for value, scale in
                    zip((420, 8, 600, 48), (width / 640, height / 480, width / 640, height / 480)))
        reference, candidate = first.convert("RGB").crop(roi), second.convert("RGB").crop(roi)
    reference_mean, candidate_mean = ImageStat.Stat(reference).mean, ImageStat.Stat(candidate).mean
    delta = ImageChops.difference(reference, candidate)
    mean_delta = ImageStat.Stat(delta).mean
    require(min(reference_mean) > 25, "Factory reference sky ROI lacks the expected original artwork")
    require(max(mean_delta) <= 2 and all(.97 <= b / a <= 1.03
                                       for a, b in zip(reference_mean, candidate_mean)),
            "Factory sky pixels no longer preserve the matched original artwork")
    return {"rectangle_xyxy": roi, "reference_mean_rgb": reference_mean,
            "enhanced_mean_rgb": candidate_mean, "mean_absolute_rgb_delta": mean_delta,
            "scope": "Matched native unlit skyline, original source albedo and nearest sampling"}


def comparison_sheet(out, name, rows):
    if not rows:
        return
    w, h = Image.open(out / rows[0]["image"]).size
    sheet = Image.new("RGB", (w * 2, (h + 28) * math.ceil(len(rows) / 2)), "#10151b")
    draw = ImageDraw.Draw(sheet)
    for i, row in enumerate(rows):
        x, y = (i % 2) * w, (i // 2) * (h + 28)
        with Image.open(out / row["image"]) as im:
            sheet.paste(im.convert("RGB"), (x, y + 28))
        draw.text((x + 10, y + 8), name + " / " + row["mode"], fill="white")
    sheet.save(out / "stills" / (name + "-comparison.png"))


def run(args):
    args.out.mkdir(parents=True, exist_ok=False)
    for name in ("work", "logs", "stills", "motion", "timings"):
        (args.out / name).mkdir()
    require(digest(args.iwad) == IWAD_SHA256, "Unsupported IWAD identity; no capture attempted")
    if args.require_software:
        import os
        icd = os.environ.get("VK_DRIVER_FILES", "")
        require("lvp" in Path(icd).name and Path(icd).is_file(), "Select a single explicit lavapipe ICD first")
    rows = wad_directory(args.iwad.read_bytes())
    report = {
        "schema": "doom2oo3-renaissance-captures/v1", "source_sha": args.source_sha,
        "iwad_sha256": IWAD_SHA256, "software_vulkan": args.require_software,
        "physical_gpu_acceptance": False, "status": "RUNNING", "cases": {}, "failures": [],
        "performance_scope": "Matched frozen-view CPU RenderView samples, not display FPS or hardware-GPU performance.",
        "motion_scope": "Native frames in order at a fixed preview rate; live original gameplay. Reduced frame/owner/light snapshots omit per-draw diagnostics to stay within unchanged observer budgets. Tic-capped input replay does not qualify between-tic flashlight interpolation.",
    }

    def save():
        (args.out / "report.json").write_text(json.dumps(report, indent=2) + "\n")

    def attempt(label, *positional, **kwargs):
        try:
            row = capture(args, label, *positional, **kwargs)
            report["cases"][label] = row
            print(label, "PASS", flush=True)
            return row
        except Exception as error:
            report["failures"].append({"case": label, "error": str(error)})
            print(label, "FAIL:", error, flush=True)
            # Keep completed native images/state even when a strict command,
            # source or frame gate rejects the run. They are adverse evidence,
            # never promoted to a passing comparison.
            folder = args.out / "work" / label
            picture = folder / "view.png"
            state = folder / "view.renderer.json"
            if picture.is_file():
                shutil.copyfile(picture, args.out / "stills" / ("adverse-" + label + ".png"))
            if state.is_file():
                shutil.copyfile(state, args.out / "logs" / ("adverse-" + label + ".renderer.json"))
            images = sorted(folder.glob("view.frame-*.png"),
                            key=lambda p: int(p.stem.rsplit("-", 1)[1]))
            if images:
                destination = args.out / "motion" / ("adverse-" + label)
                destination.mkdir(exist_ok=True)
                for i, path in enumerate(images):
                    shutil.copyfile(path, destination / f"{i:03d}.png")
        finally:
            save()

    save()
    if args.group in ("all", "stills"):
        for name, (map_name, pose) in VIEWS.items():
            pose = pose or spawn_pose(map_lumps(rows, map_name))
            modes = ("original", "off", "stencil", "depth") if name == "entryway" else ("original", "depth")
            matched = [attempt(name + "-" + mode, map_name, pose, mode) for mode in modes]
            good = [r for r in matched if r]
            if good:
                if any(r["camera_first"] != good[0]["camera_first"] for r in good):
                    report["failures"].append({"case": name, "error": "Comparison camera mismatch"})
                comparison_sheet(args.out, name, good)
            if name == "factory" and all(matched):
                try:
                    report["factory_sky_preservation"] = compare_factory_sky(args.out, *matched)
                except Exception as error:
                    report["failures"].append({"case": "factory-sky-preservation", "error": str(error)})
                save()
    if args.group in ("all", "motion"):
        for label, map_name, action in (("entryway-roam", "MAP01", "roam"),
                                         ("entryway-door", "MAP01", "door"),
                                         ("underhalls-switch", "MAP02", "switch"),
                                         ("factory-roam", "MAP12", "roam")):
            try:
                lumps = map_lumps(rows, map_name)
                pose, probe = (spawn_pose(lumps), None) if action == "roam" else interaction_pose(lumps, action)
                original = attempt(label + "-original", map_name, pose, "original", motion=action, probe=probe)
                enhanced = attempt(label + "-depth", map_name, pose, "depth", motion=action, probe=probe)
                if original and enhanced:
                    common = set(original["gameplay_state"]) & set(enhanced["gameplay_state"])
                    require(len(common) >= 24, "Too few common game tics for regression comparison")
                    require(original["input_sha256"] == enhanced["input_sha256"], "Gameplay input changed")
                    mismatches = [tic for tic in sorted(common, key=int)
                                  if original["gameplay_state"][tic] != enhanced["gameplay_state"][tic]
                                  or original["gameplay_actor_sha256"][tic] != enhanced["gameplay_actor_sha256"][tic]]
                    report.setdefault("gameplay_comparisons", {})[label] = {
                        "common_tics": len(common), "mismatch_tics": mismatches,
                        "scope": "Same input: recorded per-tic player XYZ/health/ammo/weapon and sorted monster/shootable-actor XYZ/health/frame/tics; XYZ serialized at six decimals.",
                        "input_sha256": original["input_sha256"],
                    }
                    require(not mismatches, "Gameplay state changed with presentation on tics " + str(mismatches[:8]))
            except Exception as error:
                report["failures"].append({"case": label, "error": str(error)})
                save()
    if args.group in ("all", "timings"):
        for name in ("entryway", "underhalls"):
            map_name, pose = VIEWS[name]
            # Reverse the order on the second repeat to expose warm-cache/order effects.
            for repeat, order in enumerate((("original", "off", "stencil", "depth"), ("depth", "stencil", "off", "original")), 1):
                matched = []
                for mode in order:
                    row = attempt(f"timing-{name}-{repeat}-{mode}", map_name, pose, mode, timing=True)
                    if row:
                        matched.append(row)
                if matched and any(row["camera_first"] != matched[0]["camera_first"] for row in matched):
                    report["failures"].append({"case": f"timing-{name}-{repeat}", "error": "Timing camera mismatch across modes"})
    report["status"] = "FAIL" if report["failures"] else "PASS"
    save()
    return 1 if report["failures"] else 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("engine", "iwad", "addons", "out"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--source-sha", required=True)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--require-software", action="store_true")
    mode.add_argument("--allow-physical-capture", action="store_true",
                      help="explicit operator authorization for this bounded capture; does not grant acceptance")
    parser.add_argument("--group", choices=("all", "stills", "motion", "timings"), default="all")
    parser.add_argument("--width", type=int, default=640)
    parser.add_argument("--height", type=int, default=480)
    parser.add_argument("--motion-frames", type=int, default=96)
    parser.add_argument("--timing-frames", type=int, default=32)
    args = parser.parse_args()
    require(os.name == "posix", "This capture driver requires POSIX process groups")
    require(re.fullmatch(r"[0-9a-f]{40}", args.source_sha), "Expected full source SHA")
    require(16 <= args.motion_frames <= 128 and 16 <= args.timing_frames <= 120,
            "Frame request outside bounded capture budgets")
    require(320 <= args.width <= 1920 and 240 <= args.height <= 1080, "Unsupported capture size")
    for name in ("engine", "iwad", "addons", "out"):
        setattr(args, name, getattr(args, name).resolve())
    sys.exit(run(args))


if __name__ == "__main__":
    main()
