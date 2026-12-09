"""Ordinary enhanced save/load and MAP01 -> MAP02 on explicitly software Vulkan.

The probe only reads live game state. Input uses the normal save, load, map and
flashlight console commands. Save data and generated fixture PK3 are not public
artifacts; their hashes, native observations and screenshots are retained.
"""
from __future__ import annotations
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import time
from zipfile import ZIP_DEFLATED, ZipFile

from PIL import Image, ImageDraw
from capture_flashlight_continuity import require, sha256, software_environment
from capture_renaissance import IWAD_SHA256

SIZE = (320, 240)
FRAMES = 128
SAVE_NAME = "renaissance-lifecycle.zds"
SCRIPT = '''version "4.10"
class RenaissanceLifecycleProbe : StaticEventHandler
{
    int Generation;
    override void WorldLoaded(WorldEvent e)
    {
        ++Generation;
        Console.Printf("D2L_WORLD %d %s %d %d", Generation, level.MapName, int(e.IsSaveGame), level.time);
    }
    override void WorldTick()
    {
        let pawn = players[0].mo;
        if (pawn == null) return;
        let lamp = SDVKLocalFlashlightHandler(EventHandler.Find("SDVKLocalFlashlightHandler"));
        int enabled = -1, beams = 0, owned = 0;
        if (lamp != null)
        {
            enabled = int(lamp.Enabled[0]);
            for (int i = 0; i < SDVKLocalFlashlightHandler.MAX_BEAMS; ++i)
            {
                if (lamp.Beams[i] == null) continue;
                ++beams;
                if (lamp.Beams[i].master == pawn) ++owned;
            }
        }
        let ammo = pawn.FindInventory("Clip");
        Console.Printf("D2L_STATE %d %s %d %.6f %.6f %.6f %d %d %s %d %d %d %d",
            Generation, level.MapName, level.time, pawn.Pos.X, pawn.Pos.Y, pawn.Pos.Z,
            pawn.health, ammo == null ? 0 : ammo.Amount, pawn.GetClassName(), pawn.tid,
            enabled, beams, owned);
    }
}
'''


def prepare(folder: Path) -> tuple[Path, Path]:
    fixture = folder / "lifecycle-probe.pk3"
    with ZipFile(fixture, "w", compression=ZIP_DEFLATED) as archive:
        archive.writestr("MAPINFO", 'GameInfo { AddEventHandlers = "RenaissanceLifecycleProbe" }\n')
        archive.writestr("ZSCRIPT", SCRIPT)
    commands = folder / "lifecycle.cfg"
    # Startup can advance several tics before its first view. Every operation
    # is gated later by actual load callbacks, state, save content and frames.
    commands.write_text(
        "wait 48; netevent SDVKFlashlightOn; wait 24; "
        f'save {SAVE_NAME} "Renaissance lifecycle"; wait 12; '
        "netevent SDVKFlashlightOff; wait 12; "
        f"load {SAVE_NAME}; wait 16; map MAP02; wait 12; "
        "netevent SDVKFlashlightOn\n", encoding="ascii")
    return fixture, commands


def read_probe(messages: str) -> tuple[list[dict], list[dict]]:
    worlds = [{"generation": int(g), "map": m, "save_restore": bool(int(s)), "level_tic": int(t)}
              for g, m, s, t in re.findall(r"D2L_WORLD (\d+) (\S+) ([01]) (\d+)", messages)]
    states = []
    pattern = (r"D2L_STATE (\d+) (\S+) (\d+) ([-\d.]+) ([-\d.]+) ([-\d.]+) "
               r"(-?\d+) (-?\d+) (\S+) (-?\d+) (-?\d+) (\d+) (\d+)")
    for g, m, t, x, y, z, health, ammo, actor, tid, enabled, beams, owned in re.findall(pattern, messages):
        states.append({"generation": int(g), "map": m, "level_tic": int(t),
                       "player": {"position": [float(x), float(y), float(z)], "health": int(health),
                                  "ammo": int(ammo), "class": actor, "tid": int(tid)},
                       "enabled": int(enabled), "beams": int(beams), "owned_beams": int(owned)})
    return worlds, states


def read_save(path: Path) -> dict:
    require(path.is_file(), "The ordinary save command did not create its requested file")
    with ZipFile(path) as archive:
        require(archive.testzip() is None, "The written save has an invalid CRC")
        info = json.loads(archive.read("info.json"))
        globals_ = json.loads(archive.read("globals.json"))
        require(info["Current Map"] == "MAP01" and info["Save Version"] > 0,
                "The written save does not contain the original MAP01")
        require(globals_.get("ticrate") == 35 and globals_.get("leveltime", 0) > 0,
                "The written save has no ordinary 35 Hz level state")
        return {"sha256": sha256(path), "bytes": path.stat().st_size,
                "map": info["Current Map"], "version": info["Save Version"],
                "level_tic": globals_["leveltime"], "members": archive.namelist()}


def qualify(raw: dict, messages: str, save: dict, source_sha: str) -> dict:
    build = raw["build"]
    require(build["commit"] == source_sha and build["working_tree"] == "clean", "Runtime source mismatch")
    require(build["backend"] == "vulkan" and build["vulkan"]["device_type"] == 4
            and "llvmpipe" in build["device"].lower() and not build["vulkan"]["ray_query_enabled"],
            "The actual renderer was not CPU lavapipe with ray queries disabled")
    require(raw["mode"] == "frames" and raw["status"] == "COLLECTED_PENDING_VALIDATION"
            and raw["observed_frames"] == FRAMES and raw["dropped_records"] == 0,
            "Incomplete bounded lifecycle observation: " + str(raw.get("error")))
    worlds, states = read_probe(messages)
    require([(w["generation"], w["map"], w["save_restore"]) for w in worlds] ==
            [(1, "MAP01", False), (2, "MAP01", True), (3, "MAP02", False)],
            "The ordinary engine did not complete new MAP01, save restoration and new MAP02 in order")
    require(worlds[1]["level_tic"] == save["level_tic"], "Load did not restore the written save's level time")
    groups = {g: [s for s in states if s["generation"] == g] for g in (1, 2, 3)}
    require(all(groups.values()), "Missing actual player state in a lifecycle phase")
    require(all(s["player"]["health"] > 0 and 0 <= s["enabled"] <= 1
                and s["beams"] == s["owned_beams"] <= 1 for s in states),
            "Missing/dead player, duplicate beam, or beam referencing a foreign player")
    require(any(s["enabled"] == 1 and s["beams"] == 1 for s in groups[1])
            and any(s["enabled"] == 0 and s["beams"] == 0 and s["level_tic"] > save["level_tic"]
                    for s in groups[1]), "The saved flashlight was not enabled and then visibly cleared before load")
    require(len([s for s in groups[2] if s["enabled"] == 1 and s["beams"] == 1]) >= 2
            and all(s["enabled"] == 1 for s in groups[2]), "Save loading did not restore the serialized flashlight")
    require(any(s["enabled"] == 0 and s["beams"] == 0 for s in groups[3])
            and len([s for s in groups[3] if s["enabled"] == 1 and s["beams"] == 1]) >= 2,
            "New-map flashlight reset and ordinary re-enabling were not both observed")
    before = {s["level_tic"]: s for s in groups[1]}
    after = [s for s in groups[2] if s["level_tic"] in before][:4]
    require(len(after) >= 2 and all(s["player"] == before[s["level_tic"]]["player"] for s in after),
            "Restored player position, health, ammo or actor identity differs at matched saved tics")

    frames = {r["frame"]: r["data"] for r in raw["records"] if r["kind"] == "frame"}
    resources = {r["frame"]: r["data"] for r in raw["records"] if r["kind"] == "resource"}
    require(len(frames) == FRAMES and frames.keys() == resources.keys(), "Incomplete frame/resource pairing")
    owners = []
    frame_groups = {}
    for ordinal, frame in frames.items():
        resource = resources[ordinal]
        owner = resource["levelmesh"]["owner"]
        require(owner > 0 and (frame["width"], frame["height"]) == SIZE and frame["hardware_renderer"],
                "Missing live mesh owner or wrong native image size")
        require(frame["stage_b"]["requested"] and frame["shadow_puppets"]["requested"] == 2,
                "Enhanced fixture lighting or the selected depth mode was disabled")
        require(resource["descriptor_failures"] == 0 and resource["descriptor_invalid_frees"] == 0
                and resource["lifetime"]["invalid_retires"] == 0
                and resource["lifetime"]["duplicate_activations"] == 0,
                "Native descriptor lifecycle error during save/load or map transition")
        require(resource["lightmap_state"]["map"] == frame["map"], "Resource owner belongs to a stale map")
        if not owners or owners[-1]["owner"] != owner:
            owners.append({"owner": owner, "map": frame["map"], "first_frame": ordinal, "frames": 0})
        owners[-1]["frames"] += 1
        frame_groups[ordinal] = len(owners)
    require([g["map"] for g in owners] == ["MAP01", "MAP01", "MAP02"]
            and all(g["frames"] >= 2 for g in owners)
            and owners[0]["owner"] < owners[1]["owner"] < owners[2]["owner"],
            "Load/map transition did not retire each previous live mesh and present the expected new level")
    poses = [r for r in raw["records"] if r["kind"] == "flashlight-pose"]
    require({frame_groups[r["frame"]] for r in poses} == {1, 2, 3},
            "A presented flashlight pose is missing before save, after load, or after map transition")
    pose_ids = []
    for row in poses:
        require(row["frame"] in frames and row["data"]["beam_ordinal"] == 0,
                "Unexpected or unowned flashlight pose")
        group = frame_groups[row["frame"]]
        require(row["data"]["owner_tid"] == groups[group][0]["player"]["tid"],
                "Presented flashlight owner differs from the active player")
        require(row["data"]["map"] == frames[row["frame"]]["map"]
                and row["data"]["light_actor_class"] == "SDVKLocalFlashlightBeam",
                "Presented light identity belongs to a stale map or unexpected actor")
        pose_ids.append({"frame": row["frame"], "mesh_owner": owners[group - 1]["owner"],
                         "map": frames[row["frame"]]["map"], "beam_ordinal": row["data"]["beam_ordinal"],
                         "player_tid": row["data"]["owner_tid"], "light_actor_tid": row["data"]["light_actor_tid"],
                         "light_actor_class": row["data"]["light_actor_class"],
                         "portal_group": row["data"]["portal_group"]})
    return {"world_events": worlds, "mesh_lifetimes": owners, "matched_restored_player_tics": len(after),
            "observed_player_states": len(states), "flashlight_frame_identities": pose_ids,
            "identity_scope": "TIDs and beam ordinals are semantic identifiers, qualified by native mesh lifetime and frame",
            "saved_file": save, "build": build, "native_frames": FRAMES,
            "player_states": states}


def run_native(command: list[str], folder: Path, environment: dict, *,
               screen_size: tuple[int, int] = (640, 480)) -> dict:
    stdbuf = shutil.which("stdbuf")
    require(stdbuf, "Line-buffered crash diagnostics require stdbuf")
    command = [stdbuf, "-oL", "-eL", *command]
    if not environment.get("DISPLAY"):
        xvfb = shutil.which("xvfb-run")
        require(xvfb, "DISPLAY or xvfb-run is required")
        require(len(screen_size) == 2 and all(isinstance(v, int) and 0 < v <= 4096 for v in screen_size),
                "Invalid bounded Xvfb screen extent")
        command = [xvfb, "-a", "-s",
                   f"-screen 0 {screen_size[0]}x{screen_size[1]}x24 -nolisten tcp", *command]
    (folder / "invocation.json").write_text(json.dumps({"argv": command, "cwd": str(folder)}, indent=2) + "\n")
    began = time.monotonic()
    timed_out = False
    with (folder / "engine.log").open("wb") as log:
        process = subprocess.Popen(command, cwd=folder, env=environment, stdout=log,
                                   stderr=subprocess.STDOUT, start_new_session=True)
        try:
            process.wait(timeout=120)
        except subprocess.TimeoutExpired:
            timed_out = True
        finally:
            for sig, delay in ((signal.SIGTERM, 5), (signal.SIGKILL, 2)):
                try:
                    os.killpg(process.pid, sig)
                except ProcessLookupError:
                    pass
                if process.poll() is None:
                    try:
                        process.wait(timeout=delay)
                    except subprocess.TimeoutExpired:
                        pass
    receipt = {"returncode": process.returncode, "timed_out": timed_out,
               "wall_seconds": time.monotonic() - began}
    (folder / "process.json").write_text(json.dumps(receipt, indent=2) + "\n")
    require(not timed_out and process.returncode == 0, "Native lifecycle process failed; logs and crash evidence retained")
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("engine", "iwad", "addons", "out"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--source-sha", required=True)
    args = parser.parse_args()
    require(re.fullmatch(r"[0-9a-f]{40}", args.source_sha), "A full source commit is required")
    for name in ("engine", "iwad", "addons", "out"):
        setattr(args, name, getattr(args, name).resolve())
    require(not args.out.exists(), "Use a new output directory; failed evidence is never replaced")
    args.out.mkdir(parents=True)
    report = {"schema": "doom2oo3-save-load-lifecycle/v1", "status": "INCOMPLETE",
              "source_sha": args.source_sha, "physical_gpu_acceptance": False,
              "scope": "Ordinary save/load and MAP01 to MAP02, enhanced materials, read-only state probe",
              "transition_capture": "wipetype=0 keeps every main view on the ordinary presentation hook; wipe animation is not qualified"}
    try:
        require(sha256(args.iwad) == IWAD_SHA256, "Original input identity differs")
        environment, report["software_preflight"] = software_environment()
        for variable, leaf in (("XDG_CACHE_HOME", "xdg-cache"), ("XDG_CONFIG_HOME", "xdg-config")):
            path = args.out / leaf
            path.mkdir()
            environment[variable] = str(path)
        packs = [args.addons / name for name in ("Local-Flashlight.pk3", "DoomII-NormalPBR.pk3",
                                                "DoomII-SpritePBR.pk3", "DoomII-Emitter-Lighting.pk3")]
        require(args.engine.is_file() and all(p.is_file() for p in packs), "Missing exact-source native inputs")
        report["inputs"] = {p.name: sha256(p) for p in [args.iwad, *packs]}
        fixture, commands = prepare(args.out)
        report["probe_sha256"] = sha256(fixture)
        report["console_input_sha256"] = sha256(commands)
        config = args.out / "clean.ini"
        # V_Init2 builds immutable samplers before startup +commands, while
        # NOINITCALL filtering callbacks are disabled. Seed the real sampler state
        # before device creation; anisotropic=0 retains the engine automatic policy.
        config.write_text("[GlobalSettings]\nvk_rayquery=false\nvid_fullscreen=false\n"
                          "gl_texture_filter=0\ngl_texture_filter_anisotropic=0\n", encoding="ascii")
        cache = args.out / "application-cache"
        cache.mkdir()
        prefix = args.out / "frame"
        command = [str(args.engine), "-iwad", str(args.iwad), "-file", *map(str, packs), str(fixture),
                   "-stdout", "-nostartup", "-noautoload", "-noautoexec", "-noextras", "-nosound", "-nojoy",
                   "-rngseed", "2003", "-config", str(config), "-savedir", str(args.out),
                   "-window", "-width", str(SIZE[0]), "-height", str(SIZE[1]),
                   "-sdvkobserve", str(prefix), "-sdvkobservemode", "frames", "-sdvkobservecache", str(cache),
                   "-sdvkobservewarmup", "0", "-sdvkobserveframes", str(FRAMES), "-sdvkobservepngs", "-sdvkobservequit",
                   "+vid_rendermode", "4", "+vid_setsize", str(SIZE[0]), str(SIZE[1]),
                   "+gl_levelmesh", "false", "+gl_ubershaders", "false", "+gl_raytrace", "false",
                   "+gl_lightprobe", "false", "+gl_light_shadows", "0", "+gl_multisample", "0",
                   "+gl_lights", "true", "+gl_spritelight", "2", "+r_actorspriteshadow", "0",
                   "+gl_world_relief", "true", "+gl_sprite_lighting_relief", "true", "+gl_emitter_lighting", "true",
                   "+gl_pbr_emission", "true", "+gl_shadow_puppets", "2", "+gl_shadow_puppet_softness", "1",
                   "+sdvk_fl_power", "100", "+gl_texture_filter", "0", "+gl_ssao", "0", "+gl_bloom", "false",
                   "+cl_capfps", "true", "+vid_maxfps", "0", "+vid_vsync", "false", "+gl_precache", "true",
                   # PerformWipe bypasses End2DAndUpdate/FramePresented. Keep this
                   # capture on the ordinary hook without changing save/load rules.
                   "+wipetype", "0", "+crosshair", "0", "+screenblocks", "12", "+con_notifylines", "0", "+show_messages", "false",
                   "+screenshot_quiet", "true", "+screenshot_type", "png", "+use_mouse", "false",
                   "+map", "MAP01", "+exec", str(commands)]
        report["process"] = run_native(command, args.out, environment)
        messages = (args.out / "engine.log").read_text(encoding="utf-8", errors="replace")
        require("Unknown command" not in messages and "Script error" not in messages,
                "Unsupported lifecycle command or probe script")
        raw = json.loads(prefix.with_suffix(".renderer.json").read_text())
        report["qualification"] = qualify(raw, messages, read_save(args.out / SAVE_NAME), args.source_sha)
        images = []
        for ordinal in range(1, FRAMES + 1):
            path = args.out / f"frame.frame-{ordinal}.png"
            with Image.open(path) as image:
                require(image.size == SIZE, f"Missing/wrong native frame image {ordinal}")
            images.append(path)
        report["image_hashes"] = {p.name: sha256(p) for p in images}
        sheet = Image.new("RGB", (SIZE[0] * 3, SIZE[1] + 28), "#15191f")
        draw = ImageDraw.Draw(sheet)
        for index, phase in enumerate(report["qualification"]["mesh_lifetimes"]):
            ordinal = phase["first_frame"] + phase["frames"] - 1
            with Image.open(images[ordinal - 1]) as image:
                sheet.paste(image.convert("RGB"), (SIZE[0] * index, 28))
            draw.text((SIZE[0] * index + 5, 8), ["Before load", "Restored save", "New MAP02"][index], fill="white")
        sheet.save(args.out / "save-load-map.png")
        report["status"] = "PASS_SOFTWARE_VULKAN_ONLY"
    except Exception as error:
        report["status"] = "FAIL"
        report["error"] = str(error)
        raise
    finally:
        (args.out / "lifecycle-qualification.json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main()
