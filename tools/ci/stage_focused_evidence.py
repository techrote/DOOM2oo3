"""Retain sparse focused-native evidence without IWADs, PK3s or raw state dumps."""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil


def stage(source: Path, output: Path, source_sha: str) -> dict:
    if not re.fullmatch(r"[0-9a-f]{40}", source_sha):
        raise ValueError("Expected full source commit")
    if output.exists():
        raise ValueError("Evidence publication must be a new directory")
    output.mkdir(parents=True)
    selected = set(source.rglob("*.log")) | set(source.rglob("*.gif"))
    selected.update((source / "ambient" / "stills").glob("*-ambient.png"))
    selected.update(path for path in source.rglob("*.json") if not path.name.endswith(".renderer.json"))
    folders = {source, *(p for p in source.rglob("*") if p.is_dir() and not p.is_symlink())}
    for folder in folders:
        # Native observer indices are not zero-padded. The final standalone
        # frame.png can also be outside the observed sequence; select the
        # actual numbered frames in chronological order when they exist.
        numbered = [p for p in folder.glob("*.png") if re.search(r"\.frame-\d+\.png$", p.name)]
        frames = (sorted(numbered, key=lambda p: int(re.search(r"\.frame-(\d+)\.png$", p.name).group(1)))
                  if numbered else sorted(folder.glob("*.png")))
        if frames:
            selected.update(frames[i] for i in {0, len(frames) // 2, len(frames) - 1})
    omitted = []
    for path in sorted(selected):
        if not path.is_file() or path.is_symlink() or not path.resolve().is_relative_to(source.resolve()):
            raise ValueError("Invalid focused evidence path")
        relative = path.relative_to(source)
        limit = 2 * 1024 * 1024 if path.suffix in (".json", ".log") else 64 * 1024 * 1024
        if path.stat().st_size > limit:
            omitted.append(relative.as_posix())
            continue
        target = output / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, target)
    status = {}
    for label, report in (("flashlight", "manifest.json"), ("materials", "emission-qualification.json"),
                          ("animation", "animation-qualification.json"),
                          ("aperture", "aperture-experiment.json"),
                          ("ambient", "ambient-comparison.json"),
                          ("validation", "validation-qualification.json"), ("lifecycle", "lifecycle-qualification.json")):
        path = source / label / report
        status[label] = json.loads(path.read_text()).get("status", "INCOMPLETE") if path.is_file() else "MISSING"
    files = {path.relative_to(output).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
             for path in sorted(output.rglob("*")) if path.is_file()}
    receipt = {"source_sha": source_sha, "capture_status": status, "physical_gpu_acceptance": "PENDING",
               "game_inputs_or_fixtures_included": False, "files": files,
               "oversize_files_retained_only_in_artifact": omitted,
               "raw_state_and_all_frames": "Retained in the corresponding Actions artifact"}
    (output / "publication.json").write_text(json.dumps(receipt, indent=2) + "\n")
    (output / "README.md").write_text(
        "# Focused native evidence\n\n" + f"Source: {source_sha}\n\n" +
        f"Capture outcomes: {json.dumps(status)}. Physical GPU acceptance: **pending**.\n\n" +
        "PNG images are unchanged native captures or explicitly labelled diagnostic differences. " +
        "Only the first, middle and last PNG in each capture folder are retained here. " +
        "The GIF is a fixed-rate preview, not a frame-time measurement. All frames, raw state " +
        "and adverse results remain in the Actions artifact. No game input or fixture PK3 is included.\n")
    return receipt


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--source-sha", required=True)
    args = parser.parse_args()
    print(json.dumps(stage(args.source.resolve(), args.out.resolve(), args.source_sha), indent=2))
