"""Select reviewable capture evidence; game inputs, add-ons and raw dumps stay private."""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil

PUBLIC_DIRS = ("stills", "motion", "timings", "logs")


def stage(source: Path, output: Path, source_sha: str) -> dict:
    if not re.fullmatch(r"[0-9a-f]{40}", source_sha):
        raise ValueError("Expected a full source commit")
    if output.exists():
        raise ValueError("Publication staging must be a new directory")
    output.mkdir(parents=True)
    selected = set()
    report_path = source / "report.json"
    report = json.loads(report_path.read_text()) if report_path.is_file() else {"status": "MISSING"}
    if report_path.is_file():
        selected.add(report_path)
    selected.update((source / "stills").glob("*.png"))
    selected.update((source / "motion").glob("*.mp4"))
    if (source / "motion").is_dir():
        for sequence in sorted((source / "motion").iterdir()):
            if sequence.is_dir() and not sequence.is_symlink():
                frames = sorted(sequence.glob("*.png"))
                if frames:
                    selected.update(frames[index] for index in {0, len(frames) // 2, len(frames) - 1})
    selected.update((source / "logs").glob("*.log"))
    for receipt in ("original-profile-comparison.json", "material-build.json"):
        comparison = source / "timings" / receipt
        if comparison.is_file():
            selected.add(comparison)
    omitted = []
    for path in sorted(selected):
        if not path.is_file() or path.is_symlink() or not path.resolve().is_relative_to(source.resolve()):
            raise ValueError("Invalid capture evidence path")
        relative = path.relative_to(source)
        limit = 2 * 1024 * 1024 if path.suffix in (".log", ".json") else 64 * 1024 * 1024
        if path.stat().st_size > limit:
            omitted.append(relative.as_posix())
            continue
        destination = output / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, destination)
    timings = {name: item["cpu_render_view_ms"] for name, item in report.get("cases", {}).items()
               if "cpu_render_view_ms" in item}
    if timings:
        destination = output / "timings" / "summary.json"
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(json.dumps({
            "source_sha": source_sha,
            "scope": "Matched CPU RenderView samples on software Vulkan; not physical GPU frame time or FPS",
            "cases": timings,
        }, indent=2) + "\n")
    files = {}
    for path in sorted(output.rglob("*")):
        if path.is_file():
            files[path.relative_to(output).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
    manifest = {"source_sha": source_sha, "capture_status": report.get("status"),
                "physical_gpu_acceptance": "PENDING", "game_inputs_included": False,
                "raw_state_and_all_frames": "Retained in the corresponding Actions artifact",
                "oversize_files_retained_only_in_artifact": omitted, "files": files}
    (output / "publication.json").write_text(json.dumps(manifest, indent=2) + "\n")
    (output / "README.md").write_text(
        "# Doom2OO3 source-bound visual evidence\n\n"
        f"Source: {source_sha}\n\n"
        f"Capture status: **{report.get('status')}**. Physical GPU acceptance: **pending**.\n\n"
        "Stills and selected motion keyframes are unchanged native captures. Motion MP4s are "
        "fixed-rate previews, not performance recordings. Read report.json and timings/summary.json "
        "for measured scope and failures. Complete frames, raw observations and adverse logs "
        "remain in the Actions artifact. No IWAD, derived material pack or fixture package is included.\n"
    )
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--source-sha", required=True)
    args = parser.parse_args()
    print(json.dumps(stage(args.source.resolve(), args.out.resolve(), args.source_sha), indent=2))


if __name__ == "__main__":
    main()
