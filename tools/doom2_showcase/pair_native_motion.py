"""Pair unchanged native images at shared game tics for a review preview.

The renderer is never run here. A fixed preview rate is independent of capture
speed and of the variable number of game tics between shared images.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

from PIL import Image, ImageDraw

SCENARIOS = ("entryway-roam", "entryway-door", "underhalls-switch", "factory-roam")
PREVIEW_RATE = 10


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def shared_frames(original, enhanced):
    """Return actual sequence indices, never assume equal indices mean equal tics."""
    for field in ("map", "source_sha", "resolution", "input_sha256"):
        require(original[field] == enhanced[field], "Motion inputs differ: " + field)
    require(original["mode"] == "original" and enhanced["mode"] == "depth",
            "Expected the recorded Original/Depth pair")
    index_maps = []
    for case in (original, enhanced):
        require(case["settings"]["cl_capfps"] is True,
                "Matching game tics requires the captured whole-tic presentation")
        tics = case["level_tics"]
        require(len(tics) == case["observed_frames"] and len(tics) >= 2,
                "Incomplete observed sequence")
        require(all(type(tic) is int and tic >= 0 for tic in tics) and tics == sorted(tics),
                "Native game tics must be ordered nonnegative integers")
        # Retain the first completed image if a tic was presented more than once.
        indices = {}
        for index, tic in enumerate(tics):
            indices.setdefault(tic, index)
        index_maps.append(indices)
    shared = sorted(index_maps[0].keys() & index_maps[1].keys())
    require(len(shared) >= 2, "Fewer than two shared rendered game tics")
    return [{"level_tic": tic, "original_index": index_maps[0][tic],
             "enhanced_index": index_maps[1][tic]} for tic in shared]


def native_path(source, case, index):
    relative = Path(case["sequence"]) / f"{index:03d}.png"
    require(not relative.is_absolute() and ".." not in relative.parts, "Invalid native frame path")
    path = source / relative
    require(path.is_file() and not path.is_symlink() and path.resolve().is_relative_to(source.resolve()),
            "Native frame is absent or outside the capture directory")
    return path


def pair_image(first, second, expected_size, scene, tic):
    with Image.open(first) as original, Image.open(second) as enhanced:
        require(original.size == enhanced.size == tuple(expected_size), "Native frame extents differ")
        width, height = original.size
        require(width % 2 == 0 and height % 2 == 0, "Expected even native video extents")
        output = Image.new("RGB", (width * 2, height + 32), "#10151b")
        output.paste(original.convert("RGB"), (0, 32))
        output.paste(enhanced.convert("RGB"), (width, 32))
    draw = ImageDraw.Draw(output)
    draw.text((10, 10), f"Original | {scene} | game tic {tic}", fill="white")
    draw.text((width + 10, 10), f"Enhanced / Depth selected | same game tic {tic}", fill="white")
    return output


def run(source, out, expected_source):
    require(re.fullmatch(r"[0-9a-f]{40}", expected_source), "Expected a full renderer source SHA")
    require(not out.exists(), "Preview output must be a new directory")
    report_path = source / "report.json"
    report = json.loads(report_path.read_text())
    require(report["source_sha"] == expected_source, "Capture source does not match the requested renderer")
    encoder = shutil.which("ffmpeg")
    inspector = shutil.which("ffprobe")
    require(encoder and inspector, "ffmpeg and ffprobe are required for the native-frame preview")
    out.mkdir(parents=True)
    receipt = {"schema": "doom2oo3/matched-native-motion/v1", "status": "INCOMPLETE",
               "renderer_source_sha": expected_source, "parent_capture_status": report["status"],
               "parent_report_sha256": digest(report_path), "physical_gpu_acceptance": False,
               "preview_frames_per_second": PREVIEW_RATE,
               "native_pose_scope": "Both native cases use cl_capfps=true, which fixes the renderer presentation fraction at 1.0; images are paired only at shared recorded game tics.",
               "scope": "Unchanged native image panes paired at equal game tics; added labels only. Fixed-rate preview, not real-time playback, renderer frame time or hardware acceptance.",
               "scenarios": {}, "failures": []}
    try:
        for scene in SCENARIOS:
            original, enhanced = (report["cases"][scene + suffix] for suffix in ("-original", "-depth"))
            gameplay = report["gameplay_comparisons"][scene]
            require(gameplay["mismatch_tics"] == [] and gameplay["input_sha256"] == original["input_sha256"],
                    "The underlying gameplay comparison did not pass")
            frames = shared_frames(original, enhanced)
            sources = []
            with tempfile.TemporaryDirectory(prefix="native-pairs-", dir=out) as temporary:
                temporary = Path(temporary)
                for sequence_index, pair in enumerate(frames):
                    first = native_path(source, original, pair["original_index"])
                    second = native_path(source, enhanced, pair["enhanced_index"])
                    paired = pair_image(first, second, original["resolution"], scene, pair["level_tic"])
                    paired.save(temporary / f"{sequence_index:03d}.png")
                    if sequence_index == len(frames) // 2:
                        paired.save(out / f"{scene}-matched.png")
                    sources.append({**pair, "original": first.relative_to(source).as_posix(),
                                    "enhanced": second.relative_to(source).as_posix(),
                                    "original_sha256": digest(first), "enhanced_sha256": digest(second)})
                video = out / f"{scene}-matched.mp4"
                subprocess.run([encoder, "-v", "error", "-nostdin", "-y", "-framerate", str(PREVIEW_RATE),
                                "-i", str(temporary / "%03d.png"), "-an", "-c:v", "libx264", "-threads", "2", "-crf", "16",
                                "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(video)],
                               check=True, timeout=60)
            stream = json.loads(subprocess.check_output(
                [inspector, "-v", "error", "-count_frames", "-select_streams", "v:0",
                 "-show_entries", "stream=nb_read_frames,width,height,r_frame_rate", "-of", "json", str(video)],
                text=True, timeout=20))["streams"][0]
            require(int(stream["nb_read_frames"]) == len(frames) and
                    [stream["width"], stream["height"]] == [original["resolution"][0] * 2, original["resolution"][1] + 32] and
                    stream["r_frame_rate"] == f"{PREVIEW_RATE}/1", "Encoded preview count, extent or rate changed")
            receipt["scenarios"][scene] = {"map": original["map"], "frames": sources,
                                           "native_shadow_active_modes": enhanced["shadow_active"],
                                           "matched_game_tics": len(frames),
                                           "video": video.name, "video_sha256": digest(video),
                                           "encoded_stream": stream,
                                           "poster": f"{scene}-matched.png",
                                           "poster_sha256": digest(out / f"{scene}-matched.png")}
        receipt["status"] = "COMPLETE_MATCHED_NATIVE_PREVIEW"
    except Exception as error:
        receipt["failures"].append(str(error))
        raise
    finally:
        (out / "matched-motion.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps({"status": receipt["status"], "parent_capture_status": receipt["parent_capture_status"],
                      "matched_game_tics": {name: data["matched_game_tics"]
                                             for name, data in receipt["scenarios"].items()}}, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=lambda p: Path(p).resolve(), required=True)
    parser.add_argument("--out", type=lambda p: Path(p).resolve(), required=True)
    parser.add_argument("--source-sha", required=True)
    args = parser.parse_args()
    run(args.source, args.out, args.source_sha)
