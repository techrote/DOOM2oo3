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
    comparison = source / "resources" / "resource-lifecycle.png"
    if comparison.is_file():
        selected.add(comparison)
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
                          ("resources", "resource-lifecycle-qualification.json"),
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
    lines = ["# Focused native evidence", "", f"Source: `{source_sha}`", "",
             "Physical GPU acceptance: **pending**. Completed components do not erase a failed "
             "containing attempt. Exact outcomes and unchanged file hashes are in "
             "[publication.json](publication.json).", "",
             "| Component | Native outcome | Receipt |",
             "| --- | --- | --- |"]
    names = {"flashlight": ("Presented flashlight and caster lifecycle", "manifest.json"),
             "materials": ("Material emission and restoration", "emission-qualification.json"),
             "animation": ("Lava and fire animation", "animation-qualification.json"),
             "validation": ("Active core Vulkan validation", "validation-qualification.json"),
             "lifecycle": ("Save/load and map ownership", "lifecycle-qualification.json"),
             "resources": ("Sampler, shadow-mode and resize lifecycle", "resource-lifecycle-qualification.json"),
             "ambient": ("Matched ambient alternatives", "ambient-comparison.json"),
             "aperture": ("Nonshipping aperture experiment", "aperture-experiment.json")}
    for key, (title, filename) in names.items():
        link = f"[report]({key}/{filename})" if (output / key / filename).is_file() else "Missing"
        lines.append(f"| {title} | {status[key]} | {link} |")
    lines += ["", "## Native visual comparisons", "",
              "Comparison sheets add labels and may resize panes for review. Underlying native "
              "PNGs are retained unchanged. The GIF uses a fixed preview rate, not real-time "
              "playback or frame-time measurement.", ""]
    for path in sorted((output / "ambient" / "stills").glob("*-ambient.png")):
        lines += [f"### {path.stem.removesuffix('-ambient').title()} ambient fill", "",
                  f"![Native ambient alternatives](ambient/stills/{path.name})", ""]
    resource_sheet = output / "resources" / "resource-lifecycle.png"
    if resource_sheet.is_file():
        lines += ["### Ordinary resource changes", "",
                  "![Native filter, shadow and resize phases](resources/resource-lifecycle.png)", ""]
    motion = output / "flashlight" / "motion" / "motion-preview.gif"
    if motion.is_file():
        lines += ["### Presented flashlight motion", "",
                  "![Sampled native flashlight motion](flashlight/motion/motion-preview.gif)", ""]
    lines += ["All native frames, raw state and adverse logs remain in the corresponding Actions "
              "artifact. Sparse keyframes and the explicitly selected comparison sheets are retained "
              "here. No game input, material pack or fixture PK3 is included.", ""]
    (output / "README.md").write_text("\n".join(lines), encoding="utf-8")
    return receipt


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--source-sha", required=True)
    args = parser.parse_args()
    print(json.dumps(stage(args.source.resolve(), args.out.resolve(), args.source_sha), indent=2))
