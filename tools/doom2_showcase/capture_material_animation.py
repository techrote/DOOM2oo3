"""Native source-animation emission ON/OFF/restore, on software Vulkan only.

One bounded process observes the real LAVA1..4 flat and FIREBLU1..2 wall
translations. Pixel pairs must have the same resolved native frame names.
No original artwork is embedded in the generated fixture.
"""

import argparse
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import re
import shutil
import subprocess
import time
from zipfile import ZipFile

from PIL import Image, ImageDraw

from capture_material_emission import (CONTROL, SIZE, differences, prepare, software_driver,
                                       validate_albedo_sampling, validate_build)
from capture_relief import fixed_pose, require, sha256
from dbp50_effective import IWAD_SHA256


MAP = "EM003ANM"
FRAMES = 128
FAMILIES = {"floor": ("LAVA1", "LAVA2", "LAVA3", "LAVA4"),
            "wall": ("FIREBLU1", "FIREBLU2")}
EXTENTS = {"floor": (64, 64), "wall": (128, 128)}
# Interior regions of the two visible source surfaces at the validated pose.
# Both must change; a working floor must not conceal a missing wall effect.
SURFACE_REGIONS = {"floor": (200, 430, 440, 470), "wall": (240, 200, 400, 320)}


def resolved_materials(materials):
    """Require each translated native frame to own its authored emission map."""
    names = {}
    selected = {}
    for family, frames in FAMILIES.items():
        found = set(frames) & materials.keys()
        require(len(found) == 1, f"Missing unique resolved {family} animation frame")
        name = found.pop()
        names[family] = name
        selected[name] = materials[name]
        for row in materials[name]:
            require(row["shader"] == 4, f"Resolved frame {name} is not a PBR material")
            bright = [layer for layer in row["layers"] if layer["semantic"] == "brightmap-emissive"]
            require(len(bright) == 1 and bright[0]["role"] == "authored-layer" and
                    (bright[0]["source"]["width"], bright[0]["source"]["height"]) == EXTENTS[family],
                    f"Resolved frame {name} lost its native authored emission map")
    require(materials.get(CONTROL), "The unrelated PBR control was not submitted")
    selected[CONTROL] = materials[CONTROL]
    nearest_draws = validate_albedo_sampling(selected)
    values = {row["pbr_tuning"]["self_emission_strength"]
              for rows in selected.values() for row in rows}
    require(len(values) == 1 and values <= {0, 1}, "Master emission leaked between animation frames")
    return names, values.pop(), nearest_draws


def observations(raw, folder):
    frame_rows = {row["frame"]: row["data"] for row in raw["records"] if row["kind"] == "frame"}
    png_rows = {row["frame"]: row["data"] for row in raw["records"] if row["kind"] == "frame-sequence"}
    require(frame_rows.keys() == png_rows.keys() and len(frame_rows) == FRAMES,
            "Missing completed animation frame images")
    material_rows = {}
    for row in raw["records"]:
        if row["kind"] == "material":
            material_rows.setdefault(row["frame"], {}).setdefault(row["data"]["name"], []).append(row["data"])
    observed = []
    for ordinal, frame in frame_rows.items():
        require(frame["map"] == MAP and frame["hardware_renderer"] and
                (frame["width"], frame["height"]) == SIZE and frame["walls"] > 0 and frame["flats"] > 0 and
                frame["active_lights"] == 0 and not frame["settings"]["gl_levelmesh"] and
                not frame["settings"]["gl_ubershaders"], f"Unexpected animation scene at frame {ordinal}")
        pose = fixed_pose(frame)
        require(math.dist(pose["position"], (0, -96, 41)) < 0.02 and
                abs(pose["angles"][0] - 90) < 0.02 and abs(pose["angles"][1] + 10) < 0.02,
                f"Animation fixture camera moved at frame {ordinal}")
        names, strength, nearest_draws = resolved_materials(material_rows.get(ordinal, {}))
        filename = png_rows[ordinal]["image"]
        require(filename == Path(filename).name and (folder / filename).is_file(),
                f"Missing owned animation image at frame {ordinal}")
        observed.append({"frame": ordinal, "image": filename, "level_tic": frame["level_tic"],
                         "animation": names, "strength": strength, "camera": pose,
                         "verified_nearest_albedo_draws": nearest_draws})
    return observed


def image_at(folder, row):
    with Image.open(folder / row["image"]) as image:
        require(image.size == SIZE, "Incorrect native animation image extent")
        return image.convert("RGB")


def compare(folder, observed):
    require(observed, "No animation observations")
    phases = []
    buckets = []
    transitions = {family: [] for family in FAMILIES}
    previous = {}
    for row in observed:
        require(row["camera"] == observed[0]["camera"], "Animation camera changed during the toggle")
        for family, names in FAMILIES.items():
            name = row["animation"][family]
            require(name in names, f"Unexpected native {family} frame")
            if family in previous and previous[family] != name:
                require((names.index(name) - names.index(previous[family])) % len(names) == 1,
                        f"Native {family} animation skipped or reversed a frame")
                transitions[family].append({"from": previous[family], "to": name, "level_tic": row["level_tic"]})
            previous[family] = name
        if not phases or phases[-1]["strength"] != row["strength"]:
            phases.append({"strength": row["strength"], "frames": 0})
            buckets.append({})
        phases[-1]["frames"] += 1
        key = tuple(row["animation"][family] for family in FAMILIES)
        buckets[-1].setdefault(key, []).append(row)
    require([phase["strength"] for phase in phases] == [1, 0, 1],
            "Missing native initial ON, master OFF or restored ON phase")
    states = set(buckets[0])
    require(states == set(buckets[1]) == set(buckets[2]),
            "Each ON/OFF/restored phase must contain the same native animation states")
    for index, family in enumerate(FAMILIES):
        require({state[index] for state in states} == set(FAMILIES[family]),
                f"Incomplete native {family} animation cycle")
    comparisons = []
    sheet = Image.new("RGB", (SIZE[0] * 3, (SIZE[1] + 30) * len(states)), "#15191f")
    draw = ImageDraw.Draw(sheet)
    for state_index, state in enumerate(sorted(states)):
        samples = [bucket[state] for bucket in buckets]
        require(all(len(rows) >= 2 for rows in samples), "An animation state lacks stable frame pairs")
        images = [image_at(folder, rows[0]) for rows in samples]
        for rows, reference in zip(samples, images):
            require(all(differences(reference, image_at(folder, row))["changed_pixels"] == 0 for row in rows),
                    "A resolved native animation state changed within one emission phase")
        off = differences(images[0], images[1])
        restored = differences(images[0], images[2])
        require(32 < off["pixels_over_2"] < SIZE[0] * SIZE[1] * 0.98,
                "Animated emission OFF had no bounded visible effect")
        require(restored["changed_pixels"] == 0, "Restored animation state did not exactly preserve ON pixels")
        surface_differences = {}
        for family, rectangle in SURFACE_REGIONS.items():
            difference = differences(images[0].crop(rectangle), images[1].crop(rectangle))
            require(difference["pixels_over_2"] > 32,
                    f"Animated {family} emission OFF had no visible effect on its own surface")
            surface_differences[family] = {"rectangle_xyxy": rectangle, **difference}
        ceiling = (0, 0, SIZE[0], 16)
        require(differences(images[0].crop(ceiling), images[1].crop(ceiling))["changed_pixels"] == 0,
                "Animation emission altered the unrelated ceiling")
        examples = [rows[0]["image"] for rows in samples]
        comparisons.append({"animation": dict(zip(FAMILIES, state)), "phase_frame_counts": list(map(len, samples)),
                            "images": examples, "off_vs_on": off, "restored_vs_on": restored,
                            "surface_off_vs_on": surface_differences,
                            "unrelated_ceiling_changed_pixels": 0})
        for column, (image, label) in enumerate(zip(images, ("ON", "OFF", "Restored: exact ON"))):
            x, y = column * SIZE[0], state_index * (SIZE[1] + 30)
            draw.text((x + 8, y + 8), f"{' / '.join(state)} - {label}", fill="white")
            sheet.paste(image, (x, y + 30))
    sheet.save(folder.parent / "animation-on-off-restored.png")
    return {"phases": phases, "states": comparisons, "native_transitions": transitions,
            "coverage": {family: list(names) for family, names in FAMILIES.items()}}


def capture(args, folder, fixture):
    folder.mkdir()
    config = folder / "clean.ini"
    config.write_text("[GlobalSettings]\nvk_rayquery=false\nvid_fullscreen=false\n"
                      "gl_texture_filter=0\ngl_texture_filter_anisotropic=0\n", encoding="ascii")
    commands = folder / "animation-sequence.cfg"
    # At 193173d first retained level tic was 35. An initial 72-tic hold
    # leaves a full 32-tic cycle before OFF; restore104 fits the128-frame cap.
    commands.write_text("gl_pbr_emission true; wait 72; gl_pbr_emission false; wait 32; "
                        "gl_pbr_emission true\n", encoding="ascii")
    prefix = folder / "frame"
    width, height = map(str, SIZE)
    command = [str(args.exe), "-iwad", str(args.iwad), "-file", str(args.addons / "DoomII-NormalPBR.pk3"),
               str(fixture), "-stdout", "-nostartup", "-noautoload", "-noautoexec", "-noextras", "-nosound", "-nojoy",
               "-rngseed", "2003", "-config", str(config), "-savedir", str(folder), "-window",
               "-width", width, "-height", height, "-sdvkobserve", str(prefix), "-sdvkobservemode", "state",
               "-sdvkobservewarmup", "2", "-sdvkobserveframes", str(FRAMES), "-sdvkobservepngs", "-sdvkobservequit",
               "+vid_rendermode", "4", "+vid_setsize", width, height, "+gl_levelmesh", "false",
               "+gl_ubershaders", "false", "+lm_dynlights", "false", "+gl_light_shadows", "0",
               "+gl_shadow_puppets", "0", "+gl_lights", "false", "+gl_lightprobe", "false", "+gl_ssao", "0",
               "+gl_bloom", "false", "+gl_tonemap", "0", "+gl_multisample", "0", "+cl_capfps", "true",
               "+vid_vsync", "false", "+gl_precache", "true", "+gl_pbr_emission", "true",
               "+r_drawplayersprites", "false", "+screenblocks", "12", "+fov", "90", "+crosshair", "0",
               "+use_mouse", "false", "+con_notifylines", "0", "+show_messages", "false",
               "+screenshot_quiet", "true", "+screenshot_type", "png", "+gl_world_relief", "false",
               "+gl_sprite_lighting_relief", "false", "+gl_emitter_lighting", "false", "+map", MAP,
               "+exec", str(commands)]
    if shutil.which("stdbuf"):
        command = [shutil.which("stdbuf"), "-oL", "-eL", *command]
    (folder / "invocation.json").write_text(json.dumps({"argv": command, "cwd": str(args.exe.parent),
                                                      "source_sha": args.source_sha, "requested_frames": FRAMES,
                                                      "physical_gpu_acceptance": False}, indent=2) + "\n")
    process = {"returncode": None, "timeout_seconds": 120}
    start = time.monotonic()
    try:
        with (folder / "engine.log").open("wb") as log:
            result = subprocess.run(command, cwd=args.exe.parent, stdout=log, stderr=subprocess.STDOUT, timeout=120)
            process["returncode"] = result.returncode
    finally:
        process["wall_seconds"] = time.monotonic() - start
        (folder / "process.json").write_text(json.dumps(process, indent=2) + "\n")
    require(process["returncode"] == 0, f"Native animation process failed: {process['returncode']}")
    log = (folder / "engine.log").read_text(encoding="utf-8", errors="replace")
    require("Unknown command" not in log and "No PBR material" not in log, "Animation console command failed")
    raw = json.loads(prefix.with_suffix(".renderer.json").read_text())
    build = validate_build(raw, args.source_sha, FRAMES)
    return {"build": build, "observed": observations(raw, folder), "process": process}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", "--engine", dest="exe", type=lambda p: Path(p).resolve(), required=True)
    parser.add_argument("--source-sha", required=True)
    for option in ("iwad", "addons", "out"):
        parser.add_argument(f"--{option}", type=lambda p: Path(p).resolve(), required=True)
    args = parser.parse_args()
    require(re.fullmatch(r"[0-9a-f]{40}", args.source_sha) is not None, "Expected full source SHA")
    require(not args.out.exists(), "--out must name a new directory")
    driver = software_driver()
    require(sha256(args.iwad) == IWAD_SHA256, "Expected the supported owner-supplied Doom II IWAD")
    material = args.addons / "DoomII-NormalPBR.pk3"
    with ZipFile(material) as archive:
        definitions = archive.read("GLDEFS").decode()
        for frames in FAMILIES.values():
            for name in frames:
                definition = re.search(rf"material (?:texture|flat) {name}\s*\{{(.*?)\n", definitions)
                require(definition is not None and "brightmap" in definition.group(1),
                        f"Regenerate --emissive-surfaces: missing animated emission for {name}")
    version = subprocess.check_output([str(args.exe), "--version"], cwd=args.exe.parent, text=True, timeout=20)
    identity = re.search(r"^Commit: ([0-9a-f]{40})$", version, re.M)
    require(identity is not None and identity.group(1) == args.source_sha, "Native source identity mismatch")
    args.out.mkdir(parents=True)
    report = {"status": "INCOMPLETE", "started_utc": datetime.now(timezone.utc).isoformat(),
              "source_sha": args.source_sha, "software_driver": driver,
              "inputs": {"engine_sha256": sha256(args.exe), "iwad_sha256": sha256(args.iwad),
                         "materials_sha256": sha256(material)}}
    try:
        fixture = args.out / "animation-fixture.pk3"
        prepare(fixture, floor_texture="LAVA1", wall_texture="FIREBLU1", map_name=MAP)
        folder = args.out / "sequence"
        report["capture"] = capture(args, folder, fixture)
        report["comparisons"] = compare(folder, report["capture"]["observed"])
        report["status"] = "PASS_SOFTWARE_VULKAN_ONLY"
        print(json.dumps({"status": report["status"], "phases": report["comparisons"]["phases"],
                          "matched_native_states": len(report["comparisons"]["states"])}, indent=2))
    except (OSError, ValueError, KeyError, RuntimeError, subprocess.SubprocessError) as error:
        report["error"] = str(error)
        raise
    finally:
        report["files"] = {path.relative_to(args.out).as_posix(): sha256(path)
                           for path in sorted(args.out.rglob("*")) if path.is_file()}
        (args.out / "animation-qualification.json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main()
