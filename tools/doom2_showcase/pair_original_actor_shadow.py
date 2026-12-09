"""Pair retained Enhanced Off/Depth native images; never execute the renderer."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import sys

import numpy as np
from PIL import Image, ImageDraw

RENDERER = "9b6d2b3fad3af63a522fbefee589c1ef1942d6ab"
CAPTURE_HARNESS = "856fb2c79543bc73674183e87a3d30cf0385234a"
REPORT_GIT_BLOB = "29d70678bfada79365a097fe106f1e84563ab636"
PREVIEW_RATE = 5

def require(value, message):
    if not value:
        raise RuntimeError(message)

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def checked_path(source, report, relative):
    relative = Path(relative)
    require(not relative.is_absolute() and ".." not in relative.parts, "Invalid retained path")
    path = source / relative
    require(path.is_file() and not path.is_symlink() and path.resolve().is_relative_to(source.resolve()),
            "Retained file missing or outside source directory")
    require(digest(path) == report["files"][relative.as_posix()], "Retained native bytes changed")
    return path

def raw_frames(source, report, label):
    path = checked_path(source, report, Path("work") / label / "view.renderer.json")
    raw = json.loads(path.read_text())
    require(raw["build"]["commit"] == RENDERER and raw["build"]["working_tree"] == "clean"
            and raw["build"]["backend"] == "vulkan"
            and raw["build"]["vulkan"]["device_type"] == 4
            and not raw["build"]["vulkan"]["ray_query_enabled"], "Native source/device mismatch")
    frames = {r["frame"] - 1: r["data"] for r in raw["records"] if r["kind"] == "frame"}
    require(raw["dropped_records"] == 0 and len(frames) == 32, "Incomplete native frame record")
    return frames

def same_camera(a, b):
    return all(np.allclose(a[key], b[key], rtol=0, atol=1e-5)
               for key in ("position", "angles", "hardware_angles")) and abs(a["fov"] - b["fov"]) < 1e-8

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    source, out = args.source.resolve(), args.out.resolve()
    require(not out.exists(), "Preview output must be new")
    out.mkdir(parents=True)
    receipt = {"schema": 1, "status": "INCOMPLETE", "renderer_executions": 0,
               "renderer_source": RENDERER, "capture_harness_source": CAPTURE_HARNESS,
               "physical_gpu_acceptance": False, "preview_frames_per_second": PREVIEW_RATE,
               "scope": "Enhanced shadows Off versus Enhanced Depth; unchanged source image panes at equal recorded level game tics and equal actual camera poses. Fixed-rate compressed preview, not real-time cadence.",
               "pairs": [], "unpaired_common_tics": [], "failures": []}
    try:
        report_path = source / "report.json"
        raw_report = report_path.read_bytes()
        git_blob = hashlib.sha1(b"blob " + str(len(raw_report)).encode() + b"\0" + raw_report).hexdigest()
        require(git_blob == REPORT_GIT_BLOB, "Original report differs from the published Git blob")
        report = json.loads(raw_report)
        require(report["renderer_source"] == RENDERER and report["generator_source"] == RENDERER
                and report["harness_source"] == CAPTURE_HARNESS, "Capture provenance mismatch")
        receipt.update(parent_capture_status=report["status"], parent_report_git_blob=git_blob,
                       parent_report_sha256=digest(report_path), parent_capture_failures=report["failures"],
                       factory_status=report["comparisons"]["factory-stairs"])
        scene = "underhalls-motion"
        require(report["comparisons"][scene]["status"] == "PASS_BOUNDED_MOTION"
                and report["comparisons"][scene]["mismatch_tics"] == [],
                "Underlying Underhalls motion did not pass")
        off, depth = [report["captures"][scene + "-" + mode] for mode in ("off", "depth")]
        for key in ("map", "source_sha", "resolution", "input_sha256"):
            require(off[key] == depth[key], "Off/Depth source/input differs: " + key)
        require(off["mode"] == "off" and depth["mode"] == "depth",
                "Expected actual Enhanced Off/Depth captures")
        require(off["settings"]["cl_capfps"] is True and depth["settings"]["cl_capfps"] is True,
                "Native whole-tic presentation required for matching")
        native = [raw_frames(source, report, scene + "-" + mode) for mode in ("off", "depth")]
        by_tic = []
        for case in (off, depth):
            require(len(case["level_tics"]) == case["observed_frames"] == 32, "Missing native sequence")
            index = {}
            for number, tic in enumerate(case["level_tics"]):
                index.setdefault(tic, number)
            by_tic.append(index)
        common = sorted(set(by_tic[0]) & set(by_tic[1]))
        require(len(common) >= 2, "Fewer than two shared rendered game tics")
        encoder, inspector = shutil.which("ffmpeg"), shutil.which("ffprobe")
        require(encoder and inspector, "Missing preview encoder or inspector")
        frames = []
        with tempfile.TemporaryDirectory(prefix="paired-native-", dir=out) as temporary:
            temporary = Path(temporary)
            for tic in common:
                indices = [index[tic] for index in by_tic]
                observed = [rows[index] for rows, index in zip(native, indices)]
                reason = None
                if not same_camera(observed[0]["camera"], observed[1]["camera"]):
                    reason = "Actual camera poses differ"
                elif observed[0]["shadow_puppets"]["active"] != 0 or observed[1]["shadow_puppets"]["active"] != 2:
                    reason = "Pair lacks native Off and accepted Depth"
                elif off["gameplay_state"].get(str(tic)) != depth["gameplay_state"].get(str(tic)) or off["gameplay_actor_sha256"].get(str(tic)) != depth["gameplay_actor_sha256"].get(str(tic)):
                    reason = "Recorded gameplay state differs"
                if reason:
                    receipt["unpaired_common_tics"].append({"level_tic": tic, "reason": reason})
                    continue
                paths = [checked_path(source, report, Path(case["sequence"]) / f"{index:03d}.png")
                         for case, index in zip((off, depth), indices)]
                images = []
                for path in paths:
                    with Image.open(path) as native_image:
                        require(native_image.size == tuple(off["resolution"]), "Wrong native image extent")
                        images.append(native_image.convert("RGB"))
                width, height = off["resolution"]
                paired = Image.new("RGB", (width * 2, height + 40), "#10151b")
                paired.paste(images[0], (0, 40))
                paired.paste(images[1], (width, 40))
                draw = ImageDraw.Draw(paired)
                draw.text((8, 7), f"Enhanced / shadows Off | MAP02 | game tic {tic}", fill="white")
                draw.text((width + 8, 7), f"Enhanced / Depth active | same game tic {tic}", fill="white")
                draw.text((8, 23), "5 fps review preview; unchanged native panes; not real-time", fill="white")
                require(np.array_equal(np.asarray(paired)[40:, :width], np.asarray(images[0]))
                        and np.array_equal(np.asarray(paired)[40:, width:], np.asarray(images[1])),
                        "Compositor changed native pane pixels")
                delta = np.asarray(images[0], dtype=np.int16) - np.asarray(images[1], dtype=np.int16)
                dark = int(np.sum(np.max(delta, axis=2) > 2))
                bright = int(np.sum(np.min(delta, axis=2) < -2))
                pair = {"level_tic": tic, "off_index": indices[0], "depth_index": indices[1],
                        "off": paths[0].relative_to(source).as_posix(),
                        "depth": paths[1].relative_to(source).as_posix(),
                        "off_sha256": digest(paths[0]), "depth_sha256": digest(paths[1]),
                        "native_shadow_active": [0, 2], "native_game_tics": [f["gametic"] for f in observed],
                        "camera": observed[0]["camera"], "darkened_pixels_over_2": dark,
                        "brightened_pixels_over_2": bright}
                receipt["pairs"].append(pair)
                paired.save(temporary / f"{len(frames):03d}.png")
                frames.append(paired)
            require(len(frames) >= 2, "Fewer than two actual equal-pose, accepted-shadow pairs")
            require(sum(p["darkened_pixels_over_2"] >= 16 for p in receipt["pairs"]) >= 2,
                    "Paired images do not visibly distinguish the selected shadows")
            require(all(p["brightened_pixels_over_2"] <= max(8, p["darkened_pixels_over_2"] // 100)
                        for p in receipt["pairs"]), "Paired frames have unexplained brightening")
            frames[len(frames) // 2].save(out / "underhalls-off-depth-matched.png")
            video = out / "underhalls-off-depth-matched.mp4"
            subprocess.run([encoder, "-v", "error", "-nostdin", "-y", "-framerate", str(PREVIEW_RATE),
                            "-i", str(temporary / "%03d.png"), "-an", "-c:v", "libx264",
                            "-threads", "2", "-crf", "16", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
                            str(video)], check=True, timeout=60)
        stream = json.loads(subprocess.check_output(
            [inspector, "-v", "error", "-count_frames", "-select_streams", "v:0", "-show_entries",
             "stream=nb_read_frames,width,height,r_frame_rate", "-of", "json", str(video)],
            text=True, timeout=20))["streams"][0]
        require(int(stream["nb_read_frames"]) == len(receipt["pairs"]) and
                [stream["width"], stream["height"]] == [off["resolution"][0] * 2, off["resolution"][1] + 40]
                and stream["r_frame_rate"] == f"{PREVIEW_RATE}/1", "Encoded preview metadata changed")
        receipt.update(status="COMPLETE_PAIRED_UNDERHALLS_PREVIEW", shared_rendered_tics=len(common),
                       paired_equal_pose_tics=len(receipt["pairs"]), encoded_stream=stream,
                       video=video.name, video_sha256=digest(video),
                       poster="underhalls-off-depth-matched.png",
                       poster_sha256=digest(out / "underhalls-off-depth-matched.png"))
    except Exception as error:
        receipt["failures"].append(str(error))
        print("FAIL:", str(error), flush=True)
        return 1
    finally:
        (out / "paired-review.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps({key: receipt[key] for key in ("status", "parent_capture_status", "paired_equal_pose_tics",
                                                   "renderer_executions", "physical_gpu_acceptance")}), flush=True)
    return 0

if __name__ == "__main__":
    sys.exit(main())
