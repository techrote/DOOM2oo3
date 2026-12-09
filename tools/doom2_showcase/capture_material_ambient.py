#!/usr/bin/env python3
"""Capture three fixed ambient choices on original maps for visual review.

This is a bounded comparison, not an appearance score or a performance run.
It changes no production default and never reuses an earlier source's image.
"""

import argparse
import hashlib
import json
import math
from pathlib import Path
import re
import subprocess
from datetime import datetime, timezone

from PIL import Image, ImageChops, ImageDraw, ImageStat

from capture_material_emission import software_driver
from capture_renaissance import (IWAD_SHA256, VIEWS, capture, compare_factory_sky,
                                digest, map_lumps, require, spawn_pose, wad_directory)


AMBIENTS = (0.35, 0.50, 0.65)
SCENES = ("entryway", "underhalls", "factory")
# Fixed source-view rectangles; statistics describe encoded image pixels,
# not calibrated scene luminance or an artistic acceptance threshold.
REGIONS = {
    "entryway": {"left_wall": (24, 144, 180, 288), "steps": (64, 352, 560, 456),
                 "foreground_actor": (232, 128, 328, 360)},
    "underhalls": {"left_corner": (8, 240, 200, 400), "lamp_ceiling": (124, 64, 276, 168),
                   "controls": (280, 218, 550, 340)},
    "factory": {"left_building": (8, 96, 176, 208), "right_building": (400, 120, 624, 236),
                "courtyard": (64, 272, 576, 448), "sky": (420, 8, 600, 48)},
}


def normalized(value):
    if isinstance(value, float):
        require(math.isfinite(value), "Nonfinite submitted comparison state")
        return round(value, 6)
    if isinstance(value, dict):
        return {key: normalized(item) for key, item in value.items()}
    if isinstance(value, list):
        return [normalized(item) for item in value]
    return value


def canonical(value):
    return json.dumps(normalized(value), sort_keys=True, separators=(",", ":"))


def submitted_signature(raw):
    """Compare submitted art/config and frozen actor samples across processes.

    Context clocks, allocation/resource IDs and transient light indices are
    excluded. Float components are rounded to six decimal places. This is not
    the separate full gameplay regression oracle.
    """
    groups = {name: [] for name in ("materials", "pipelines", "sprites", "actors", "lights")}
    for row in raw["records"]:
        data, kind = row["data"], row["kind"]
        if kind == "material":
            groups["materials"].append({key: item for key, item in data.items()
                                        if key not in ("context", "semantic_key", "resource")})
        elif kind == "pipeline":
            groups["pipelines"].append({key: item for key, item in data.items() if key != "context"})
        elif kind == "sprite-basis":
            groups["sprites"].append({key: item for key, item in data.items()
                                     if key not in ("context", "light_index")})
        elif kind == "light-query":
            # Aggregate query-summary records omit the actor's portal group;
            # compare actual candidate records, which carry that identity.
            if data.get("actor_class") and data.get("decision") != "query-summary":
                groups["actors"].append({key: data[key] for key in
                                         ("actor_class", "actor_tid", "query_position", "portal_group")})
            if data.get("light"):
                groups["lights"].append({key: item for key, item in data["light"].items()
                                        if key not in ("semantic_key", "level_list_ordinal")})
    require(all(groups.values()), "Missing submitted material, pipeline, sprite, actor or light samples")
    result = {}
    for name, rows in groups.items():
        # Queries repeat an actor/light pair; materials and draws retain their
        # multiplicity so a changed rendering path cannot masquerade as equal.
        encoded = [canonical(row) for row in rows]
        encoded = sorted(set(encoded)) if name in ("actors", "lights") else sorted(encoded)
        result[name] = {"count": len(encoded),
                        "sha256": hashlib.sha256("\n".join(encoded).encode()).hexdigest()}
    return result


def paused_submitted_signature(raw):
    """Keep every light field and require stable state in both paused frames."""
    signatures = [submitted_signature({"records": [row for row in raw["records"]
                                                    if row["frame"] == frame]})
                  for frame in (1, 2)]
    require(signatures[0] == signatures[1],
            "Submitted scene changed between the two paused native frames")
    return signatures[0]


def validate_ambient(row, requested):
    stage = row["stage_b"]
    require(stage["requested"] and abs(stage["ambient"] - requested) < 1e-6 and
            abs(stage["intensity"] - 1) < 1e-6 and abs(stage["ambient_specular"] - 0.35) < 1e-6,
            "Submitted Stage B values differ from the requested single-variable comparison")
    require(row["shadow_requested"] == [0] and row["shadow_active"] == [0],
            "Ambient comparison must keep both requested and active shadows Off")


def pixel_regions(path, rectangles):
    result = {}
    with Image.open(path) as source:
        require(source.size == (640, 480), "Ambient comparison extent changed")
        rgb = source.convert("RGB")
        for name, rect in rectangles.items():
            x0, y0, x1, y1 = rect
            require(0 <= x0 < x1 <= 640 and 0 <= y0 < y1 <= 480, "Pixel region exceeds source image")
            region = rgb.crop(rect)
            channels = region.split()
            maximum = ImageChops.lighter(ImageChops.lighter(channels[0], channels[1]), channels[2])
            histogram = maximum.histogram()
            count = (x1 - x0) * (y1 - y0)
            result[name] = {"rectangle_xyxy": rect, "pixels": count,
                            "mean_encoded_rgb": ImageStat.Stat(region).mean,
                            "fraction_max_rgb_at_most_8": sum(histogram[:9]) / count,
                            "fraction_max_rgb_at_most_16": sum(histogram[:17]) / count,
                            "rgb_sha256": hashlib.sha256(region.tobytes()).hexdigest()}
    return result


def compare_rows(rows):
    require(len(rows) == len(AMBIENTS), "Incomplete three-way ambient comparison")
    for row, ambient in zip(rows, AMBIENTS):
        validate_ambient(row, ambient)
        for field in ("source_sha", "camera_first", "camera_last", "settings", "submitted_signature",
                      "resolution", "observed_frames", "shadow_requested", "shadow_active",
                      "static_clock", "level_tics"):
            require(row[field] == rows[0][field], f"Ambient comparison changed {field}")
    return {"ambient_values": list(AMBIENTS), "images": [row["image"] for row in rows],
            "controlled_submitted_state": rows[0]["submitted_signature"],
            "controlled_level_clock": rows[0]["static_clock"],
            "pixel_regions": [row["pixel_regions"] for row in rows],
            "scope": "Readability statistics for owner review; no appearance threshold or performance claim"}


def sheet(out, scene, rows):
    image = Image.new("RGB", (640 * len(rows), 508), "#10151b")
    draw = ImageDraw.Draw(image)
    for index, row in enumerate(rows):
        x = index * 640
        draw.text((x + 10, 8), f"{scene} / ambient {row['requested_ambient']:.2f} / shadows Off / paused tic {row['static_clock']['level_tic']}", fill="white")
        with Image.open(out / row["image"]) as native:
            image.paste(native.convert("RGB"), (x, 28))
    path = out / "stills" / f"{scene}-ambient.png"
    image.save(path)
    return path.relative_to(out).as_posix()


def run(args):
    require(re.fullmatch(r"[0-9a-f]{40}", args.source_sha), "Expected the exact full source SHA")
    require(not args.out.exists(), "--out must name a new directory")
    require(digest(args.iwad) == IWAD_SHA256, "Unsupported owner-provided IWAD identity")
    driver = software_driver()
    version = subprocess.check_output([str(args.engine), "--version"], text=True,
                                      cwd=args.engine.parent, timeout=20)
    require(f"Commit: {args.source_sha}" in version and "Working tree: clean" in version,
            "Ambient comparison requires the exact clean native build")
    addons = ("Local-Flashlight.pk3", "DoomII-NormalPBR.pk3", "DoomII-SpritePBR.pk3",
              "DoomII-Emitter-Lighting.pk3")
    inputs = {name: digest(args.addons / name) for name in addons}
    inputs.update(engine_sha256=digest(args.engine), iwad_sha256=IWAD_SHA256)
    args.width, args.height, args.require_software = 640, 480, True
    args.out.mkdir(parents=True)
    for name in ("work", "logs", "stills"):
        (args.out / name).mkdir()
    directory = wad_directory(args.iwad.read_bytes())
    report = {"schema": "doom2oo3-ambient-comparison/v2", "status": "INCOMPLETE",
              "started_utc": datetime.now(timezone.utc).isoformat(), "source_sha": args.source_sha,
              "software_driver": driver, "inputs": inputs, "ambient_values": list(AMBIENTS),
              "cases": {}, "scenes": {}, "failures": [], "physical_gpu_acceptance": False,
              "scope": "Ten bounded native stills, each verified by two ordinary paused-clock frames: three ambient choices on three original maps and one matched Factory sky reference. No appearance acceptance or renderer performance measurement."}

    def save():
        (args.out / "ambient-comparison.json").write_text(json.dumps(report, indent=2) + "\n")

    def attempt(label, map_name, pose, mode, ambient):
        try:
            row = capture(args, label, map_name, pose, mode, ambient=ambient, pause_static=True)
            row["requested_ambient"] = ambient
            raw = json.loads((args.out / "work" / label / "view.renderer.json").read_text())
            if mode != "original":
                validate_ambient(row, ambient)
                row["submitted_signature"] = paused_submitted_signature(raw)
            report["cases"][label] = row
            print(label, "CAPTURED", flush=True)
            return row
        except (OSError, ValueError, KeyError, RuntimeError, subprocess.SubprocessError) as error:
            report["failures"].append({"case": label, "error": str(error)})
            print(label, "INCOMPLETE:", error, flush=True)
        finally:
            save()  # Complete and adverse raw images/logs remain in work/.

    save()
    for scene in SCENES:
        map_name, pose = VIEWS[scene]
        pose = pose or spawn_pose(map_lumps(directory, map_name))
        rows = []
        for ambient in AMBIENTS:
            label = f"{scene}-ambient-{round(ambient * 100):03d}"
            row = attempt(label, map_name, pose, "off", ambient)
            if row:
                row["pixel_regions"] = pixel_regions(args.out / row["image"], REGIONS[scene])
                rows.append(row)
        try:
            report["scenes"][scene] = compare_rows(rows)
            report["scenes"][scene]["comparison_image"] = sheet(args.out, scene, rows)
            if scene == "factory":
                original = attempt("factory-original-reference", map_name, pose, "original", 0.65)
                require(original is not None, "Factory original reference did not complete")
                checks = [compare_factory_sky(args.out, original, row) for row in rows]
                require(all(check["mean_absolute_rgb_delta"] == [0, 0, 0] for check in checks),
                        "Ambient fill changed the original Factory sky pixels")
                report["scenes"][scene]["matched_original_sky"] = checks
        except (OSError, ValueError, KeyError, RuntimeError) as error:
            report["failures"].append({"scene": scene, "error": str(error)})
        finally:
            save()
    report["status"] = "COMPLETE_SOFTWARE_VULKAN_COMPARISON" if not report["failures"] else "INCOMPLETE"
    report["completed_utc"] = datetime.now(timezone.utc).isoformat()
    save()
    require(not report["failures"], "Ambient comparison is incomplete; retained report lists every failure")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ("engine", "iwad", "addons", "out"):
        parser.add_argument("--" + option, type=lambda value: Path(value).resolve(), required=True)
    parser.add_argument("--source-sha", required=True)
    run(parser.parse_args())


if __name__ == "__main__":
    main()
