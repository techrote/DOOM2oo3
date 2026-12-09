"""Select reviewable capture evidence; game inputs, add-ons and raw dumps stay private."""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil

PUBLIC_DIRS = ("stills", "motion", "matched", "timings", "logs")


def review_page(output: Path, report: dict, source_sha: str) -> str:
    lines = ["# Doom2OO3 native visual comparisons", "", f"Source: `{source_sha}`", "",
             f"Capture status: **{report.get('status')}**. Physical GPU acceptance: **pending**.", "",
             "These are unchanged native captures of the original maps. Completed comparisons "
             "and rejected attempts are distinguished in [report.json](report.json). No IWAD, "
             "derived material pack or fixture package is included.", ""]
    sheets = sorted((output / "stills").glob("*-comparison.png"))
    if sheets:
        lines += ["## Completed still captures", "",
                  "Each sheet labels its actual presentation modes. The report records the "
                  "camera, resolution, requested/active shadow mode and device for every case.", ""]
        for path in sheets:
            label = path.stem.removesuffix("-comparison").replace("-", " ").title()
            lines += [f"### {label}", "", f"![{label} native comparison](stills/{path.name})", ""]
    clips = sorted((output / "motion").glob("*.mp4"))
    matched_path = output / "matched" / "matched-motion.json"
    if matched_path.is_file():
        matched = json.loads(matched_path.read_text())
        lines += ["## Comparisons at the same game tic", "",
                  "The left pane is Original and the right pane Enhanced. Native image panes "
                  "are unchanged; labels are added above them. Both views use the whole-tic "
                  "presentation and identical recorded input. These clips use a fixed **10 FPS "
                  "preview rate**, not real-time playback or performance measurement. Exact "
                  "source frame paths, game tics, hashes and active shadow modes are recorded "
                  "in [matched-motion.json](matched/matched-motion.json).", "",
                  f"Preview status: **{matched['status']}**. The parent capture status remains "
                  f"**{report.get('status')}**.", ""]
        for name, case in matched.get("scenarios", {}).items():
            lines += [f"### {name.replace('-', ' ').title()}", "",
                      f"![{name} matched native views](matched/{case['poster']})", "",
                      f"[Play matched preview](matched/{case['video']}) — "
                      f"{case['matched_game_tics']} paired frames; native active shadow modes "
                      f"{case['native_shadow_active_modes']} (0 Off, 2 Depth).", ""]
    if clips:
        lines += ["## Native motion sequences", "",
                  "These MP4s play completed native frames in order at a fixed 20 FPS preview "
                  "rate. They show gameplay and visual changes; they are not real-time "
                  "performance recordings. Original and enhanced inputs are identical within "
                  "each paired scenario.", ""]
        lines += [f"- [{path.stem.replace('-', ' ')}](motion/{path.name})" for path in clips]
        lines.append("")
    timings = [(name, case) for name, case in sorted(report.get("cases", {}).items())
               if "cpu_render_view_ms" in case]
    if timings:
        lines += ["## Matched CPU-work measurements", "",
                  "Frozen cameras, unlayered software Vulkan, fresh per-case application "
                  "caches and two reversed mode orders. The driver-global cache is uncontrolled. "
                  "Values cover CPU RenderView work and exclude later finish/presentation; "
                  "they are not hardware-GPU frame times or display FPS. Raw samples are in "
                  "[timings/summary.json](timings/summary.json).", "",
                  "| Case | Frames | Median ms | p95 ms |", "| --- | ---: | ---: | ---: |"]
        for name, case in timings:
            values = case["cpu_render_view_ms"]
            lines.append(f"| {name} | {case['observed_frames']} | {values['median']:.4f} | {values['p95']:.4f} |")
        lines.append("")
    completed = [(name, case) for name, case in sorted(report.get("cases", {}).items())
                 if "completed_view_wall_ms" in case]
    if completed:
        lines += ["## Completed-view wall measurements", "",
                  "Separate CPU wall intervals for the same frozen views, ending after the "
                  "normal Vulkan submission, presentation call and graphics-fence wait. "
                  "They include HUD work and observer end serialization, exclude simulation "
                  "before RenderView and display scan-out, and add no synchronization. "
                  "These CPU-device intervals are not hardware-GPU time or game FPS.", "",
                  "| Case | Frames | Median ms | p95 ms |", "| --- | ---: | ---: | ---: |"]
        for name, case in completed:
            values = case["completed_view_wall_ms"]
            lines.append(f"| {name} | {case['observed_frames']} | {values['median']:.4f} | {values['p95']:.4f} |")
        lines.append("")
    failures = report.get("failures", [])
    if failures:
        lines += ["## Retained failures", "",
                  f"This attempt contains **{len(failures)} failed checks**. Completed "
                  "subcases do not make the complete attempt pass. All failure details, "
                  "including any cases omitted from this short list, remain in report.json.", ""]
        lines += [f"- {item['case']}: {item['error']}" for item in failures[:10]]
        lines.append("")
    lines += ["Complete frames, raw observations, process receipts and adverse logs remain "
              "in the corresponding Actions artifact. Selected unchanged keyframes and logs "
              "are retained here. The physical-GPU stop remains in force.", ""]
    return "\n".join(lines)


def stage(source: Path, output: Path, source_sha: str) -> dict:
    if not re.fullmatch(r"[0-9a-f]{40}", source_sha):
        raise ValueError("Expected a full source commit")
    if output.exists():
        raise ValueError("Publication staging must be a new directory")
    selected = set()
    report_path = source / "report.json"
    report = json.loads(report_path.read_text()) if report_path.is_file() else {"status": "MISSING"}
    if report_path.is_file() and report.get("source_sha") != source_sha:
        raise ValueError("Capture report source does not match the publication source")
    output.mkdir(parents=True)
    if report_path.is_file():
        selected.add(report_path)
    selected.update((source / "stills").glob("*.png"))
    selected.update((source / "motion").glob("*.mp4"))
    matched_path = source / "matched" / "matched-motion.json"
    if matched_path.is_file():
        matched = json.loads(matched_path.read_text())
        if matched.get("renderer_source_sha") != source_sha:
            raise ValueError("Matched motion source does not match the publication source")
        if matched.get("parent_report_sha256") != hashlib.sha256(report_path.read_bytes()).hexdigest():
            raise ValueError("Matched motion belongs to a different capture report")
        selected.add(matched_path)
        selected.update((source / "matched").glob("*.mp4"))
        selected.update((source / "matched").glob("*.png"))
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
            "completed_view_wall_cases": {name: item["completed_view_wall_ms"]
                                           for name, item in report.get("cases", {}).items()
                                           if "completed_view_wall_ms" in item},
        }, indent=2) + "\n")
    (output / "README.md").write_text(review_page(output, report, source_sha), encoding="utf-8")
    files = {}
    for path in sorted(output.rglob("*")):
        if path.is_file():
            files[path.relative_to(output).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
    manifest = {"source_sha": source_sha, "capture_status": report.get("status"),
                "physical_gpu_acceptance": "PENDING", "game_inputs_included": False,
                "raw_state_and_all_frames": "Retained in the corresponding Actions artifact",
                "oversize_files_retained_only_in_artifact": omitted, "files": files}
    (output / "publication.json").write_text(json.dumps(manifest, indent=2) + "\n")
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
