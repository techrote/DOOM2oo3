"""Bounded native filter, shadow-mode and resize checks under core validation.

Uses ordinary console commands and the existing static flashlight room. The
room's wall is COMPSTA1 from the owner's IWAD, so the actual PBR shader consumes
the fixed BRDF descriptor while material sampler owners are retired/replaced.
No renderer behavior, observation limits or production settings are changed.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile

import numpy as np
from PIL import Image, ImageDraw

from capture_flashlight_continuity import (require, sha256, software_environment,
                                          verify_presented_poses)
from capture_relief import fixed_pose
from capture_renaissance import IWAD_SHA256
from capture_save_load_lifecycle import run_native
import flashlight_continuity_scene as fixture

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ci"))
from capture_vulkan_validation import check_log

FRAMES = 64
MATERIAL = "COMPSTA1"
# Each adjacent phase changes exactly one ordinary setting. Repeated tuples
# remain separate phases; successful restoration is checked on native pixels.
PHASES = (
    ("initial", 0, 0, 640, 480),
    ("filtered", 6, 0, 640, 480),
    ("filter-restored", 0, 0, 640, 480),
    ("stencil", 0, 1, 640, 480),
    ("depth", 0, 2, 640, 480),
    ("resized", 0, 2, 800, 600),
    ("size-restored", 0, 2, 640, 480),
    ("stencil-restored", 0, 1, 640, 480),
    ("off-restored", 0, 0, 640, 480),
)
COMMANDS = ("gl_texture_filter 6", "gl_texture_filter 0", "gl_shadow_puppets 1",
            "gl_shadow_puppets 2", "vid_setsize 800 600", "vid_setsize 640 480",
            "gl_shadow_puppets 1", "gl_shadow_puppets 0")


def prepare(folder: Path) -> tuple[Path, Path]:
    path = folder / "resource-lifecycle.pk3"
    fixture.build(path)
    with ZipFile(path) as archive:
        members = {info.filename: archive.read(info) for info in archive.infolist()}
    room = fixture.room(False)
    for side in room.rows["sidedef"]:
        for key, value in side.items():
            if value == "FCLWALL":
                side[key] = MATERIAL
        # Make the rear wall minify at this fixed narrow view; otherwise both
        # filter modes legitimately use nearest magnification and an image
        # positive control would say nothing about their different mip policy.
        side.update(scalex_mid=8, scaley_mid=8)
    members["maps/FLCSTILL.wad"] = fixture.wad("FLCSTILL", room.text())
    with ZipFile(path, "w", compression=ZIP_DEFLATED) as archive:
        for name, data in sorted(members.items()):
            archive.writestr(name, data)
    commands = folder / "resource-lifecycle.cfg"
    steps = ["echo D2R_PHASE initial", "wait 48"]
    for index, command in enumerate(COMMANDS, 1):
        steps += [command, "echo D2R_PHASE " + PHASES[index][0]]
        if index < len(COMMANDS):
            steps.append("wait 6")
    # A native timedemo keeps one simulation tic per main frame. Stop observing
    # before resetting the replay through the ordinary map command; direct
    # timedemo quit would reach its intentional fatal benchmark-summary path.
    steps += ["wait 32", "echo D2R_CLEANUP_BEGIN", "map FLCSTILL",
              "wait 4", "echo D2R_CLEANUP_DONE", "quit"]
    commands.write_text("; ".join(steps) + "\n", encoding="ascii")
    return path, commands


def recording_command(replay: list[str], demo: Path, script: Path, folder: Path) -> list[str]:
    """Use the supported native recorder, without observation/replay arguments."""
    pairs = {"-sdvkobserve", "-sdvkobservemode", "-sdvkobservecache",
             "-sdvkobservewarmup", "-sdvkobserveframes", "-timedemo"}
    singles = {"-sdvkobservepngs", "-sdvkobservequit"}
    replacements = {"-config": folder / "clean.ini", "-savedir": folder, "+exec": script}
    result = [replay[0], "-record", str(demo)]
    index = 1
    while index < len(replay):
        flag = replay[index]
        if flag in pairs:
            index += 2
        elif flag in singles:
            index += 1
        elif flag in replacements:
            result += [flag, str(replacements[flag])]
            index += 2
        else:
            result.append(flag)
            index += 1
    return result


def native_demo_receipt(path: Path) -> dict:
    data = path.read_bytes()
    require(20 <= len(data) <= 4 * 1024 * 1024 and data[:4] == b"FORM"
            and data[8:12] == b"ZDEM" and b"FLCSTILL\0" in data,
            "The native recording is not the bounded FLCSTILL ZDEM")
    lengths = {order: int.from_bytes(data[4:8], order) for order in ("little", "big")}
    matching = [order for order, length in lengths.items() if length == len(data) - 8]
    require(bool(matching), "Native FORM length differs from the complete recorded file")
    return {"sha256": sha256(path), "bytes": len(data), "form_payload_bytes": len(data) - 8,
            "form_length_byte_order": matching, "format": "native FORM/ZDEM",
            "producer": "same exact-source engine -record; ordinary stop closes the stream",
            "game_rules_scope": "Synthetic resource fixture only; no gameplay sync or performance claim"}


def require_cleanup_order(messages: str):
    collected = messages.find("SDVK_OBSERVATION_COLLECTED:")
    reset = messages.find("D2R_CLEANUP_BEGIN")
    finished = messages.find("D2R_CLEANUP_DONE")
    require(0 <= collected < reset < finished,
            "Native observation did not finish before ordinary replay cleanup")
    require("This is not really an error." not in messages,
            "Timedemo reached its benchmark-summary error path")


def token(material: dict) -> tuple[int, ...]:
    owner = material["resource"]
    require(owner["available"] and owner["span"] >= 8 and owner["generation"] > 0
            and owner["epoch"] > 0, "PBR material has no live bindless owner")
    return tuple(owner[key] for key in ("index", "generation", "epoch", "span"))


def check_sampler(material: dict, filtering: int) -> dict:
    layers = [row for row in material["layers"] if row["semantic"] == "albedo"]
    require(len(layers) == 1 and layers[0]["requested_sampling"] == -1,
            "The original albedo did not use the ordinary global sampler policy")
    value = layers[0]["sampler"]
    require(value["available"] and value["mag_filter"] == 0, "Missing actual albedo sampler")
    if filtering == 0:
        require(value["min_filter"] == 0 and value["mipmap_mode"] == 0
                and value["max_lod"] <= .25 and not value["anisotropy"],
                "Nearest filter retained a stale filtered sampler")
    else:
        # Anisotropic=0 means the existing automatic CPU-device policy (4),
        # not disabled anisotropy. Explicit auxiliary maps keep their policy.
        require(value["min_filter"] == 1 and value["mipmap_mode"] == 1
                and value["max_lod"] >= 100 and value["anisotropy"]
                and value["max_anisotropy"] == 4,
                "Filter 6 retained a stale nearest sampler or wrong CPU policy")
    return value


def qualify(raw: dict, messages: str, source_sha: str) -> dict:
    validation = check_log(messages)
    require_cleanup_order(messages)
    require("Unknown command" not in messages and "Script error" not in messages
            and "SDVK_OBSERVATION_REJECTED" not in messages, "Native commands or observation were rejected")
    markers = re.findall(r"D2R_PHASE ([a-z-]+)", messages)
    require(markers == [phase[0] for phase in PHASES], "Ordinary phase commands did not all execute in order")
    build = raw["build"]
    require(build["commit"] == source_sha and build["working_tree"] == "clean", "Runtime source mismatch")
    require(build["backend"] == "vulkan" and build["vulkan"]["device_type"] == 4
            and "llvmpipe" in build["device"].lower() and not build["vulkan"]["ray_query_enabled"],
            "Actual renderer was not the declared CPU Vulkan device")
    require(raw["mode"] == "state" and raw["status"] == "COLLECTED_PENDING_VALIDATION"
            and raw["observed_frames"] == FRAMES and raw["dropped_records"] == 0,
            "Incomplete bounded state capture: " + str(raw.get("error")))
    frames, resources = {}, {}
    materials, shadows = defaultdict(list), defaultdict(list)
    for row in raw["records"]:
        index, data = row["frame"], row["data"]
        if row["kind"] in ("frame", "resource"):
            target = frames if row["kind"] == "frame" else resources
            require(index not in target, "Duplicate native frame/resource identity")
            target[index] = data
        elif row["kind"] == "material" and data.get("name") == MATERIAL:
            materials[index].append(data)
        elif row["kind"] == "flashlight-shadow":
            shadows[index].append(data)
    require(set(frames) == set(range(1, FRAMES + 1)) == set(resources), "Incomplete frame/resource pairing")
    ordered_frames = [frames[index] for index in range(1, FRAMES + 1)]
    for field in ("level_tic", "gametic"):
        values = [frame[field] for frame in ordered_frames]
        require(all(isinstance(value, int) and not isinstance(value, bool) for value in values)
                and all(b == a + 1 for a, b in zip(values, values[1:])),
                "Native timedemo did not advance exactly one tic per completed frame: " + field)
    camera = fixed_pose(frames[1])
    require(camera["position"][:2] == [0., -64.] and camera["angles"] == [90., 0., 0.]
            and camera["fov"] == 30, "Wrong static flashlight fixture pose")
    groups = []
    auxiliary = None
    epochs = None
    previous_counts = None
    for ordinal, frame in sorted(frames.items()):
        require(frame["hardware_renderer"] and frame["map"] == "FLCSTILL"
                and frame["walls"] > 0 and frame["flats"] > 0 and fixed_pose(frame) == camera,
                "Static fixture geometry or camera changed")
        require(frame["settings"]["cl_capfps"] and frame["settings"]["gl_texture_filter_anisotropic"] == 0,
                "The declared cadence or anisotropy policy changed")
        filtering = frame["settings"]["gl_texture_filter"]
        mode = frame["shadow_puppets"]["requested"]
        require(frame["shadow_puppets"]["active"] == mode, "Requested shadow mode fell back or did not execute")
        key = (filtering, mode, frame["width"], frame["height"])
        if not groups or tuple(groups[-1]["settings"]) != key:
            phase = len(groups)
            require(phase < len(PHASES) and key == PHASES[phase][1:],
                    "Observed filter/shadow/size phases differ from the ordinary command sequence")
            groups.append({"phase": PHASES[phase][0], "settings": list(key), "frames": [], "owners": []})
        group = groups[-1]
        group["frames"].append(ordinal)
        require(materials[ordinal], "Missing native PBR material during a lifecycle phase")
        owners = set()
        for material in materials[ordinal]:
            require(material["shader"] == 4 and material["context"]["type"] == "main",
                    "The live wall did not execute the ordinary PBR material route")
            owners.add(token(material))
            group["sampler"] = check_sampler(material, filtering)
            explicit = {layer["semantic"]: layer["sampler"] for layer in material["layers"]
                        if layer["semantic"] in ("normal", "metallic", "roughness", "ambient-occlusion",
                                                 "height", "brightmap-emissive")
                        and layer["role"] == "authored-layer" and layer["requested_sampling"] >= 0}
            require(len(explicit) == 6, "A generated PBR auxiliary layer or explicit sampling policy is missing")
            if auxiliary is None:
                auxiliary = explicit
            require(explicit == auxiliary, "Global filter cycling changed an explicit auxiliary sampling policy")
        require(len(owners) == 1, "One wall material references multiple live descriptor owners")
        owner = list(next(iter(owners)))
        if not group["owners"] or group["owners"][-1] != owner:
            group["owners"].append(owner)
        if mode:
            require(any(row.get("casters", 0) > 0 for row in shadows[ordinal]),
                    "A selected shadow mode did not process the actual flashlight caster")
        resource = resources[ordinal]
        require(resource["descriptor_failures"] == resource["descriptor_invalid_frees"] == 0
                and resource["lifetime"]["invalid_retires"] == resource["lifetime"]["duplicate_activations"] == 0,
                "Native descriptor lifecycle failure")
        require(resource["lightmap_state"]["map"] == "FLCSTILL", "Resource snapshot belongs to a different map")
        current_epochs = tuple(resource[name] for name in ("texture_epoch", "lightmap_epoch", "probe_epoch", "async_upload_epoch"))
        if epochs is None:
            epochs = current_epochs
        require(current_epochs == epochs, "Sampler/mode/resize unexpectedly replaced an unrelated texture owner epoch")
        counts = tuple(resource[name] for name in ("descriptor_allocations", "descriptor_frees"))
        require(previous_counts is None or all(a >= b for a, b in zip(counts, previous_counts)),
                "Native cumulative descriptor counters moved backwards")
        previous_counts = counts
        group.setdefault("first_resource", resource)
        group["last_resource"] = resource
    require(len(groups) == len(PHASES) and all(len(g["frames"]) >= 2 for g in groups),
            "A lifecycle phase has fewer than two completed native frames")
    require(all(len(g["owners"]) == 1 for g in groups), "Material owner changed inside a stable phase")
    require(len({tuple(g["owners"][0]) for g in groups[:3]}) == 3,
            "Filter replacement reused a stale material owner generation")
    for before, after in zip(groups[:2], groups[1:3]):
        require(after["first_resource"]["descriptor_frees"] > before["last_resource"]["descriptor_frees"]
                and after["first_resource"]["descriptor_allocations"] > before["last_resource"]["descriptor_allocations"],
                "Filter replacement did not retire and allocate real descriptor owners")
    require(all(g["owners"] == groups[2]["owners"] for g in groups[2:]),
            "Shadow-mode or size cycling replaced a stable material owner")
    return {"validation": validation, "build": build, "phases": groups, "camera": camera,
            "presented_light": verify_presented_poses(raw), "explicit_auxiliary_samplers": auxiliary,
            "owner_scope": "Actual dynamic bindless index/generation/epoch/span; fixed slots and framebuffer handles have no observer identity",
            "native_frames": FRAMES}


def compare_images(qualification: dict, folder: Path) -> dict:
    representatives = {}
    hashes = {}
    for group in qualification["phases"]:
        expected = tuple(group["settings"][2:])
        reference = None
        for ordinal in group["frames"]:
            path = folder / f"frame.frame-{ordinal}.png"
            with Image.open(path) as image:
                require(image.size == expected, f"Native frame {ordinal} has the wrong presented extent")
                pixels = np.asarray(image.convert("RGB"), dtype=np.int16)
            hashes[path.name] = sha256(path)
            if reference is None:
                reference = pixels
            require(np.array_equal(reference, pixels), "Static native pixels changed within phase " + group["phase"])
        representatives[group["phase"]] = reference
    comparisons = {}
    for original, restored in (("initial", "filter-restored"), ("initial", "off-restored"),
                               ("stencil", "stencil-restored"), ("depth", "size-restored")):
        delta = np.abs(representatives[original] - representatives[restored])
        maximum = int(delta.max())
        changed = int(np.count_nonzero(np.any(delta != 0, axis=2)))
        require(maximum == 0, f"{restored} did not restore exact native pixels ({changed} changed)")
        comparisons[restored] = {"reference": original, "changed_pixels": changed, "max_channel_delta": maximum}
    controls = {}
    for name in ("filtered", "stencil", "depth"):
        delta = np.abs(representatives["initial"] - representatives[name])
        changed = int(np.count_nonzero(np.max(delta, axis=2) > 2))
        maximum = int(delta.max())
        require(changed > 20 and maximum > 2, "Native positive image control had no visible effect: " + name)
        controls[name] = {"pixels_over_two_codes": changed, "max_channel_delta": maximum}
    sheet = Image.new("RGB", (960, 804), "#15191f")
    draw = ImageDraw.Draw(sheet)
    for index, group in enumerate(qualification["phases"]):
        x, y = (index % 3) * 320, (index // 3) * 268
        image = Image.fromarray(representatives[group["phase"]].astype(np.uint8))
        image.thumbnail((320, 240), Image.Resampling.NEAREST)
        sheet.paste(image, (x, y + 28))
        draw.text((x + 5, y + 8), group["phase"], fill="white")
    sheet.save(folder / "resource-lifecycle.png")
    return {"restoration": comparisons, "positive_controls": controls, "frame_sha256": hashes}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("engine", "iwad", "addons", "out"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--source-sha", required=True)
    args = parser.parse_args()
    require(re.fullmatch(r"[0-9a-f]{40}", args.source_sha), "A full exact source SHA is required")
    for name in ("engine", "iwad", "addons", "out"):
        setattr(args, name, getattr(args, name).resolve())
    require(not args.out.exists(), "Use a fresh output directory; failed native evidence is retained")
    args.out.mkdir(parents=True)
    report = {"schema": "doom2oo3-resource-lifecycle/v1", "status": "INCOMPLETE", "source_sha": args.source_sha,
              "physical_gpu_acceptance": False, "performance_samples": False,
              "scope": "Ordinary filter 0/6/0, Off/Stencil/Depth and 640x480/800x600/640x480, static source-derived PBR wall",
              "synchronization_validation_requested": True,
              "scheduling": "Supported native record then timedemo: one simulation tic per main frame; "
                            "ordinary console wait commands schedule resource transitions. "
                            "This is a deterministic resource fixture, not ordinary gameplay or performance."}
    try:
        packs = [args.addons / name for name in ("Local-Flashlight.pk3", "DoomII-NormalPBR.pk3")]
        require(args.engine.is_file() and all(path.is_file() for path in packs), "Missing exact-source native inputs")
        require(sha256(args.iwad) == IWAD_SHA256, "Original input identity differs")
        report["inputs"] = {path.name: sha256(path) for path in [args.iwad, args.engine, *packs]}
        environment, report["software_preflight"] = software_environment()
        environment.update(VK_INSTANCE_LAYERS="VK_LAYER_KHRONOS_validation",
                           VK_LAYER_ENABLES="VK_VALIDATION_FEATURE_ENABLE_SYNCHRONIZATION_VALIDATION_EXT",
                           VK_LAYER_VALIDATE_SYNC="1")
        for variable, leaf in (("XDG_CACHE_HOME", "xdg-cache"), ("XDG_CONFIG_HOME", "xdg-config")):
            path = args.out / leaf
            path.mkdir()
            environment[variable] = str(path)
        cache = args.out / "application-cache"
        cache.mkdir()
        config = args.out / "clean.ini"
        config.write_text("[GlobalSettings]\nvk_debug=true\nvk_rayquery=false\nvid_fullscreen=false\n"
                          "gl_texture_filter=0\ngl_texture_filter_anisotropic=0\n"
                          "\n[Doom.Player.Mod]\nsdvk_fl_offset_y=-16\n", encoding="ascii")
        with TemporaryDirectory(prefix="doom2oo3-resource-fixture-") as temporary:
            scene, commands = prepare(Path(temporary))
            report["fixture_sha256"] = sha256(scene)
            report["console_commands"] = commands.read_text()
            demo = Path(temporary) / "resource-idle.lmp"
            record_script = Path(temporary) / "record.cfg"
            record_script.write_text("wait 256; stop; wait 2; quit\n", encoding="ascii")
            producer = args.out / "producer"
            producer.mkdir()
            (producer / "clean.ini").write_bytes(config.read_bytes())
            # The supported native timedemo route makes wait6 span six rendered
            # tics even when CPU Vulkan costs more than one real-time game tic.
            # Warmup32 excludes fixture startup; observation64 ends before the
            # final ordinary map reset, and keeps all nine phases within16MiB.
            command = [str(args.engine), "-timedemo", str(demo), "-iwad", str(args.iwad), "-file", *map(str, packs), str(scene),
                       "-stdout", "-nostartup", "-noautoload", "-noautoexec", "-nosound", "-nojoy", "-rngseed", "2003",
                       "-config", str(config), "-savedir", str(args.out), "-window", "-width", "640", "-height", "480",
                       "-sdvkobserve", str(args.out / "frame"), "-sdvkobservemode", "state",
                       "-sdvkobservecache", str(cache), "-sdvkobservewarmup", "32", "-sdvkobserveframes", str(FRAMES),
                       "-sdvkobservepngs", "+vid_rendermode", "4", "+vid_setsize", "640", "480",
                       "+gl_levelmesh", "false", "+gl_raytrace", "false", "+lm_dynlights", "false",
                       "+gl_ubershaders", "false", "+gl_lights", "true", "+gl_light_shadows", "0",
                       "+gl_lightprobe", "false", "+gl_ssao", "0", "+gl_bloom", "false", "+gl_multisample", "0",
                       "+gl_emitter_lighting", "false", "+gl_world_relief", "false", "+gl_sprite_lighting_relief", "false",
                       "+gl_spritelight", "2", "+gl_light_sprites", "true", "+gl_spriteclip", "0",
                       "+r_actorspriteshadow", "0", "+r_drawplayersprites", "false", "+screenblocks", "12",
                       "+gl_shadow_puppets", "0", "+gl_shadow_puppet_softness", "0", "+gl_shadow_puppet_offscreen", "true",
                       "+flc_beam", "true", "+sdvk_fl_offset_x", "0", "+sdvk_fl_offset_z", "12",
                       "+sdvk_fl_aim_yaw", "0", "+sdvk_fl_aim_pitch", "0", "+sdvk_fl_power", "100",
                       "+sdvk_fl_range", "360", "+sdvk_fl_horizontal", "56", "+sdvk_fl_vertical", "56",
                       "+fov", "30", "+crosshair", "0", "+con_notifylines", "0", "+show_messages", "false",
                       "+use_mouse", "false", "+cl_capfps", "true", "+vid_vsync", "false", "+vid_maxfps", "0",
                       "+gl_precache", "true", "+wipetype", "0", "+screenshot_type", "png", "+screenshot_quiet", "true",
                       "+map", "FLCSTILL", "+exec", str(commands)]
            producer_environment = environment.copy()
            for variable, leaf in (("XDG_CACHE_HOME", "xdg-cache"), ("XDG_CONFIG_HOME", "xdg-config")):
                directory = producer / leaf
                directory.mkdir()
                producer_environment[variable] = str(directory)
            report["producer"] = run_native(
                recording_command(command, demo, record_script, producer), producer,
                producer_environment, screen_size=(1024, 768))
            producer_messages = (producer / "engine.log").read_text(errors="replace")
            require(f"Commit: {args.source_sha}" in producer_messages and "Working tree: clean" in producer_messages
                    and "Unknown command" not in producer_messages and "Script error" not in producer_messages,
                    "Native recording source identity or commands failed")
            require(f"Demo {demo} recorded" in producer_messages,
                    "The engine did not confirm closing the native recording")
            report["producer_validation"] = check_log(producer_messages)
            report["native_input"] = native_demo_receipt(demo)
            report["process"] = run_native(command, args.out, environment, screen_size=(1024, 768))
        messages = (args.out / "engine.log").read_text(encoding="utf-8", errors="replace")
        raw = json.loads((args.out / "frame.renderer.json").read_text())
        report["qualification"] = qualify(raw, messages, args.source_sha)
        report["images"] = compare_images(report["qualification"], args.out)
        report["status"] = "PASS_CORE_VALIDATION_SOFTWARE_ONLY"
    except Exception as error:
        report["status"] = "FAIL"
        report["error"] = str(error)
        raise
    finally:
        (args.out / "resource-lifecycle-qualification.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
