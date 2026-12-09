"""Bounded software-Vulkan emission default/off/restore qualification.

Uses the owner's actual COMPSTA1 texture on an isolated authored wall, an
unrelated constant PBR control, and the real console/material upload path.
Requires an explicit software Vulkan ICD; this script never authorizes a
physical-GPU test or substitutes for the moving-flashlight owner playtest.
"""

import argparse
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import re
import subprocess
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from PIL import Image, ImageChops, ImageDraw

from capture_relief import fixed_pose, require, sha256
from dbp50_effective import IWAD_SHA256
from gallery import Map, png, wad


SIZE = (640, 480)
MAP = "EM003000"
MATERIAL = "COMPSTA1"
CONTROL = "EM003CTL"
SEQUENCE_FRAMES = 128


def software_driver():
    selection = os.environ.get("VK_DRIVER_FILES") or os.environ.get("VK_ICD_FILENAMES", "")
    paths = [Path(part) for part in selection.split(os.pathsep) if part]
    require(len(paths) == 1, "Select one software Vulkan ICD in VK_DRIVER_FILES or VK_ICD_FILENAMES")
    data = json.loads(paths[0].read_text(encoding="utf-8-sig"))
    library = str(data.get("ICD", {}).get("library_path", "")).lower()
    require("lvp" in library or "swiftshader" in library,
            "Emission qualification requires an explicit Lavapipe or SwiftShader ICD")
    return {"icd": str(paths[0]), "library": library, "sha256": sha256(paths[0])}


def prepare(path, *, floor_texture="EM003FLR", wall_texture=MATERIAL, map_name=MAP):
    room = Map()
    sector = room.sector(ft=floor_texture, light=64)
    room.rows["sector"][sector].update(textureceiling="EM003CEI", heightceiling=144)
    corners = ((-128, -224), (-128, 128), (128, 128), (128, -224))
    for index, (a, b) in enumerate(zip(corners, corners[1:] + corners[:1])):
        room.line(a, b, sector, texture=wall_texture if index == 1 else CONTROL)
        room.rows["sidedef"][-1].update(scalex_mid=1, scaley_mid=1)
    room.thing(1, 0, -96, angle=90)
    members = {
        f"maps/{map_name}.wad": wad(map_name, room.text()),
        "MAPINFO": f'GameInfo {{ AddEventHandlers = "MaterialEmissionPose" }}\nmap {map_name} "Source display emission" {{}}\n'.encode(),
        "ZSCRIPT": b'''version "4.10"
class MaterialEmissionPose : EventHandler
{
    override void WorldTick()
    {
        if (level.time == 2 && players[0].mo != null)
            players[0].mo.A_SetPitch(-10);
    }
}
''',
    }
    for name, value, namespace in ((CONTROL, 72, "textures"), ("EM003FLR", 62, "flats"),
                                    ("EM003CEI", 52, "flats")):
        members[f"{namespace}/{name}.png"] = png(Image.new("RGB", (64, 64), (value,) * 3))
    layers = {"normal": ("RGB", (128, 128, 255)), "metallic": ("L", 0),
              "roughness": ("L", 192), "ao": ("L", 255), "brightmap": ("L", 0)}
    declarations = []
    for channel, (mode, value) in layers.items():
        name = f"em003control/{channel}.png"
        members[name] = png(Image.new(mode, (64, 64), value))
        declarations.append(f'{channel} "{name}" {{ filter nearest }}')
    members["GLDEFS"] = f'material texture {CONTROL} {{ {" ".join(declarations)} }}\n'.encode()
    with ZipFile(path, "w") as archive:
        for name, data in sorted(members.items()):
            archive.writestr(ZipInfo(name), data, compress_type=ZIP_DEFLATED)


def validate_build(raw, identity, frames):
    build = raw["build"]
    require(raw["status"] == "COLLECTED_PENDING_VALIDATION" and raw["observed_frames"] == frames
            and raw["dropped_records"] == 0 and build["backend"] == "vulkan"
            and build["commit"] == identity and build["working_tree"] == "clean"
            and not build["vulkan"]["ray_query_enabled"],
            "Incomplete exact-source Vulkan evidence or dirty/stale native build")
    require(build["vulkan"]["device_type"] == 4 and
            re.search(r"llvmpipe|lavapipe|swiftshader", build["device"], re.I) is not None,
            "The native capture does not report the selected software CPU device")
    return build


def validate_albedo_sampling(submitted):
    """Check the sampler actually bound to each source/control albedo."""
    count = 0
    for name, materials in submitted.items():
        for material in materials:
            layers = [layer for layer in material["layers"] if layer["semantic"] == "albedo"]
            require(len(layers) == 1, f"Missing unique source albedo sampler for {name}")
            sampler = layers[0]["sampler"]
            require(sampler["available"] and sampler["min_filter"] == 0 and
                    sampler["mag_filter"] == 0 and sampler["mipmap_mode"] == 0 and
                    sampler["max_lod"] <= 0.25 and not sampler["anisotropy"],
                    f"Source albedo is not using the requested nearest sampler for {name}")
            count += 1
    return count


def capture(args, folder, fixture, sequence, identity):
    folder.mkdir()
    config = folder / "clean.ini"
    # NOINITCALL filtering CVARs must be present before sampler creation;
    # startup +commands alone change their values without rebuilding samplers.
    config.write_text("[GlobalSettings]\nvk_rayquery=false\nvid_fullscreen=false\n"
                      "gl_texture_filter=0\ngl_texture_filter_anisotropic=0\n", encoding="ascii")
    prefix = folder / "frame"
    frames = SEQUENCE_FRAMES if sequence else 4
    width, height = map(str, SIZE)
    command = [
        str(args.exe), "-iwad", str(args.iwad), "-file", str(args.addons / "DoomII-NormalPBR.pk3"),
        str(fixture), "-stdout", "-nostartup", "-noautoload", "-noautoexec", "-noextras", "-nosound", "-nojoy",
        "-rngseed", "2003", "-config", str(config), "-savedir", str(folder), "-window",
        "-width", width, "-height", height, "-sdvkobserve", str(prefix), "-sdvkobservemode", "state",
        "-sdvkobservewarmup", "2" if sequence else "6", "-sdvkobserveframes", str(frames),
        "-sdvkobservepngs", "-sdvkobservequit", "+vid_rendermode", "4", "+vid_setsize", width, height,
        "+gl_levelmesh", "false", "+gl_ubershaders", "false", "+lm_dynlights", "false",
        "+gl_light_shadows", "0", "+gl_shadow_puppets", "0", "+gl_lights", "false",
        "+gl_lightprobe", "false", "+gl_ssao", "0", "+gl_bloom", "false", "+gl_tonemap", "0",
        "+gl_multisample", "0", "+cl_capfps", "true", "+vid_vsync", "false", "+gl_precache", "true",
        "+gl_pbr_emission", "true", "+r_drawplayersprites", "false", "+screenblocks", "12",
        "+fov", "90", "+crosshair", "0", "+use_mouse", "false", "+con_notifylines", "0",
        "+show_messages", "false", "+screenshot_quiet", "true", "+screenshot_type", "png",
        "+gl_world_relief", "false", "+gl_sprite_lighting_relief", "false",
        "+gl_emitter_lighting", "false", "+map", MAP,
    ]
    if sequence:
        # A single console command chain preserves wait scheduling. Separate
        # cfg lines would each execute immediately and are not equivalent.
        # The retained 193173d attempt first observed level tic 35, after its
        # original 24-tic ON phase had ended. Keep that adverse result and hold
        # initial ON through ordinary map setup. Later transitions at 84, 108
        # and 132 still fit the unchanged 128-frame observation budget.
        commands = folder / "emission-sequence.cfg"
        commands.write_text(
            f"pbr_material select wall:{MATERIAL}; pbr_material set emission 1; "
            "wait 60; pbr_material set emission 0; wait 24; "
            "pbr_material set emission 1; wait 24; gl_pbr_emission false; wait 24; "
            "gl_pbr_emission true; pbr_material show\n", encoding="ascii")
        command += ["+exec", str(commands)]
    (folder / "invocation.json").write_text(json.dumps({
        "argv": command, "cwd": str(args.exe.parent), "source_sha": identity,
        "requested_frames": frames, "sequence": sequence, "physical_gpu_acceptance": False,
    }, indent=2) + "\n", encoding="utf-8")
    with (folder / "engine.log").open("wb") as log:
        subprocess.run(command, cwd=args.exe.parent, stdout=log, stderr=subprocess.STDOUT,
                       timeout=120, check=True)
    log_text = (folder / "engine.log").read_text(encoding="utf-8", errors="replace")
    require("Unknown command" not in log_text and "No PBR material" not in log_text,
            f"Material console command failed in {folder}")
    raw = json.loads(prefix.with_suffix(".renderer.json").read_text(encoding="utf-8"))
    build = validate_build(raw, identity, frames)
    frame_rows = {row["frame"]: row["data"] for row in raw["records"] if row["kind"] == "frame"}
    png_rows = {row["frame"]: row["data"] for row in raw["records"] if row["kind"] == "frame-sequence"}
    require(frame_rows.keys() == png_rows.keys() and len(frame_rows) == frames,
            f"Missing completed native frame images in {folder}")
    material_rows = {}
    for row in raw["records"]:
        if row["kind"] == "material" and row["data"].get("name") in (MATERIAL, CONTROL):
            material_rows.setdefault(row["frame"], {}).setdefault(row["data"]["name"], []).append(row["data"])
    observed = []
    for ordinal, frame in frame_rows.items():
        require(frame["map"] == MAP and frame["hardware_renderer"] and
                (frame["width"], frame["height"]) == SIZE and frame["walls"] > 0 and frame["flats"] > 0 and
                frame["active_lights"] == 0 and not frame["settings"]["gl_levelmesh"] and
                not frame["settings"]["gl_ubershaders"], f"Unexpected scene conditions at frame {ordinal}")
        pose = fixed_pose(frame)
        # The single pose setup at tic 2 may still precede the first rendered
        # warm-up frame on a very fast host. Retain it but do not compare it.
        if not (math.dist(pose["position"], (0, -96, 41)) < 0.02 and
                abs(pose["angles"][0] - 90) < 0.02 and abs(pose["angles"][1] + 10) < 0.02):
            continue
        submitted = material_rows.get(ordinal, {})
        require(submitted.get(MATERIAL) and submitted.get(CONTROL),
                f"The display and unrelated PBR control were not both submitted at frame {ordinal}")
        nearest_draws = validate_albedo_sampling(submitted)
        values = {row["pbr_tuning"]["self_emission_strength"] for row in submitted[MATERIAL]}
        require(len(values) == 1 and values <= {0, 1}, f"Incorrect submitted emission at frame {ordinal}")
        control = {row["pbr_tuning"]["self_emission_strength"] for row in submitted[CONTROL]}
        require(len(control) == 1 and control <= {0, 1},
                f"Incorrect effective emission on the unrelated control at frame {ordinal}")
        filename = png_rows[ordinal]["image"]
        require(filename == Path(filename).name and (folder / filename).is_file(),
                f"Missing owned frame image at frame {ordinal}")
        observed.append({"frame": ordinal, "image": filename, "strength": values.pop(),
                         "master_enabled": bool(control.pop()), "camera": pose, "level_tic": frame["level_tic"],
                         "verified_nearest_albedo_draws": nearest_draws})
    require(observed, f"No complete fixed-pose material frames in {folder}")
    return {"folder": folder, "argv": command, "build": build, "observed": observed}


def load_image(shot, row):
    with Image.open(shot["folder"] / row["image"]) as image:
        require(image.size == SIZE, "Incorrect emission image extent")
        return image.convert("RGB")


def differences(first, second):
    red, green, blue = ImageChops.difference(first, second).split()
    histogram = ImageChops.lighter(ImageChops.lighter(red, green), blue).histogram()
    return {"changed_pixels": first.width * first.height - histogram[0],
            "pixels_over_2": sum(histogram[3:]),
            "maximum_channel_delta": max(index for index, count in enumerate(histogram) if count)}


def compare(out, default, sequence):
    require(default["build"] == sequence["build"], "Renderer/device changed between emission captures")
    reference_row = default["observed"][-1]
    reference = load_image(default, reference_row)
    require(all(row["strength"] == 1 and row["master_enabled"] for row in default["observed"]),
            "Default emission was not enabled at unit strength")
    require(all(differences(reference, load_image(default, row))["changed_pixels"] == 0
                for row in default["observed"]), "Default emission frames were not stable")
    phases = []
    examples = {}
    for row in sequence["observed"]:
        state = row["strength"], row["master_enabled"]
        if not phases or (phases[-1]["strength"], phases[-1]["master_enabled"]) != state:
            phases.append({"strength": state[0], "master_enabled": state[1], "frames": 0})
        phases[-1]["frames"] += 1
        require(row["camera"] == reference_row["camera"], "Camera changed during the emission toggle")
        image = load_image(sequence, row)
        delta = differences(reference, image)
        if row["strength"] == 1:
            require(delta["changed_pixels"] == 0, "Unit/restored emission did not exactly preserve default pixels")
        else:
            require(32 < delta["pixels_over_2"] < SIZE[0] * SIZE[1] * 0.6,
                    "Emission OFF had no bounded visible effect on the source display")
            floor = (0, SIZE[1] - 16, SIZE[0], SIZE[1])
            require(differences(reference.crop(floor), image.crop(floor))["changed_pixels"] == 0,
                    "Changing display emission altered the unrelated foreground floor")
        examples[len(phases) - 1] = (image, delta)
    require([(phase["strength"], phase["master_enabled"]) for phase in phases] ==
            [(1, True), (0, True), (1, True), (0, False), (1, True)] and
            all(phase["frames"] >= 2 for phase in phases),
            "Missing selected and master OFF/restored emission phases or leaked material ownership")
    require(differences(examples[1][0], examples[3][0])["changed_pixels"] == 0,
            "Master OFF changed more than the selected emissive source")
    sheet = Image.new("RGB", (SIZE[0] * 3, (SIZE[1] + 30) * 2), "#15191f")
    draw = ImageDraw.Draw(sheet)
    for index, (image, label) in enumerate(((reference, "Default 1"),
                                          (examples[1][0], "Selected display emission 0"),
                                          (examples[2][0], "Selected restored: exact default"),
                                          (examples[3][0], "PBR master emission OFF"),
                                          (examples[4][0], "Master restored: exact default"))):
        x, y = (index % 3) * SIZE[0], (index // 3) * (SIZE[1] + 30)
        draw.text((x + 8, y + 8), label, fill="white")
        sheet.paste(image, (x, y + 30))
    sheet.save(out / "emission-default-off-restored.png")
    return {"phases": phases, "off_vs_default": examples[1][1],
            "restore_vs_default": examples[2][1], "master_off_vs_default": examples[3][1],
            "master_restore_vs_default": examples[4][1], "unrelated_floor_changed_pixels": 0,
            "master_vs_selected_off_changed_pixels": 0}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", "--engine", dest="exe", type=lambda p: Path(p).resolve(), required=True)
    parser.add_argument("--source-sha", required=True, help="full expected source commit from the build job")
    for option in ("iwad", "addons", "out"):
        parser.add_argument(f"--{option}", type=lambda p: Path(p).resolve(), required=True)
    args = parser.parse_args()
    require(re.fullmatch(r"[0-9a-f]{40}", args.source_sha) is not None, "Expected full source SHA")
    require(not args.out.exists(), "--out must name a new directory")
    driver = software_driver()
    require(sha256(args.iwad) == IWAD_SHA256, "Expected the supported owner-supplied Doom II IWAD")
    material = args.addons / "DoomII-NormalPBR.pk3"
    with ZipFile(material) as archive:
        definition = re.search(r"material texture COMPSTA1\s*\{(.*?)\n", archive.read("GLDEFS").decode())
        require(definition is not None and "brightmap" in definition.group(1),
                "Generate the renaissance material pack with --emissive-surfaces first")
    version = subprocess.check_output([str(args.exe), "--version"], cwd=args.exe.parent,
                                      text=True, timeout=20)
    identity = re.search(r"^Commit: ([0-9a-f]{40})$", version, re.M)
    require(identity is not None and identity.group(1) == args.source_sha,
            "Native build identity does not match the requested source commit")
    args.out.mkdir(parents=True)
    report = {"status": "INCOMPLETE", "started_utc": datetime.now(timezone.utc).isoformat(),
              "software_driver": driver, "renderer_commit": identity.group(1), "source_sha": args.source_sha,
              "inputs": {"engine_sha256": sha256(args.exe), "iwad_sha256": sha256(args.iwad),
                         "materials_sha256": sha256(material)}, "captures": {}}
    try:
        fixture = args.out / "emission-fixture.pk3"
        prepare(fixture)
        default = capture(args, args.out / "default", fixture, False, identity.group(1))
        report["captures"]["default"] = {**default, "folder": default["folder"].name}
        sequence = capture(args, args.out / "sequence", fixture, True, identity.group(1))
        report["captures"]["sequence"] = {**sequence, "folder": sequence["folder"].name}
        report["comparisons"] = compare(args.out, default, sequence)
        report["status"] = "PASS_SOFTWARE_VULKAN_ONLY"
        print(json.dumps(report["comparisons"], indent=2))
    except (OSError, ValueError, KeyError, RuntimeError, subprocess.SubprocessError) as error:
        report["error"] = str(error)
        raise
    finally:
        report["files"] = {path.relative_to(args.out).as_posix(): sha256(path)
                           for path in sorted(args.out.rglob("*")) if path.is_file()}
        (args.out / "emission-qualification.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
