"""Extract exact retained native diagnostics; never execute the renderer."""
from pathlib import Path
from zipfile import ZipFile
import hashlib
import json
import shutil

SOURCE = "1dd5a78ac36a80b8203076237834939786061c96"
out = Path("review-output")
out.mkdir()
focused = Path("retained/focused")
selected = []
for path in focused.rglob("*"):
    if not path.is_file() or path.is_symlink():
        continue
    rel = path.relative_to(focused)
    parts = rel.parts
    ambient = len(parts) >= 4 and parts[0] == "ambient" and parts[1] == "work" and parts[2].startswith("entryway-ambient-") and path.name.endswith(".renderer.json")
    timing = len(parts) >= 3 and parts[0] == "aperture" and parts[1].startswith("timing-") and (path.name.endswith(".renderer.json") or path.name in ("engine.log", "invocation.json"))
    if ambient or timing:
        if path.name.endswith(".renderer.json"):
            raw = json.loads(path.read_text())
            assert raw["build"]["commit"] == SOURCE and raw["build"]["working_tree"] == "clean"
        selected.append((path, Path("focused") / rel))
for suffix in ("035", "050", "065"):
    assert any("entryway-ambient-" + suffix in p.parts for _, p in selected), "Missing Entryway raw input " + suffix
assert any("timing-1-table" in p.parts for _, p in selected), "Missing rejected table timing"

windows = Path("retained/windows")
for name in ("windows-launcher.png", "windows-launcher.json", "WINDOWS-MATERIAL-QUALIFICATION.json"):
    matches = list(windows.rglob(name))
    assert len(matches) == 1, "Expected one " + name
    selected.append((matches[0], Path("windows") / name))
archives = list(windows.rglob("Doom2OO3-Windows-*.zip"))
assert len(archives) == 1
package = archives[0]
package_bytes = package.read_bytes()
package_sha = hashlib.sha256(package_bytes).hexdigest()
sidecars = list(windows.rglob(package.name + ".sha256"))
assert len(sidecars) == 1 and sidecars[0].read_text().split()[0].lower() == package_sha
with ZipFile(package) as archive:
    manifests = [name for name in archive.namelist() if Path(name).name == "PACKAGE-SHA256.json"]
    assert len(manifests) == 1
    manifest = archive.read(manifests[0])
    assert json.loads(manifest)["source"]["commit"] == SOURCE
    (out / "windows").mkdir()
    (out / "windows" / "PACKAGE-SHA256.json").write_bytes(manifest)
for source, relative in selected:
    assert source.stat().st_size <= 4 * 1024 * 1024, "Unexpected diagnostic size"
    target = out / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, target)
summary = {}
for path in (out / "focused").rglob("*.renderer.json"):
    raw = json.loads(path.read_text())
    frames = [row["data"] for row in raw["records"] if row["kind"] == "frame"]
    summary[path.relative_to(out).as_posix()] = {
        "status": raw["status"], "mode": raw["mode"], "observed_frames": raw["observed_frames"],
        "dropped_records": raw["dropped_records"],
        "frames": [{"ordinal": index + 1, "map": frame.get("map"),
                    "width": frame.get("width"), "height": frame.get("height"),
                    "camera": frame.get("camera"), "settings": frame.get("settings"),
                    "shadow_puppets": frame.get("shadow_puppets")} for index, frame in enumerate(frames)]}
(out / "raw-frame-summary.json").write_text(json.dumps(summary, indent=2) + "\n")
receipt = {
    "schema": "doom2oo3/retained-diagnostic-extraction/v1", "source_sha": SOURCE,
    "renderer_executions": 0, "physical_gpu_acceptance": False,
    "focused_artifact": {"run": 48207540802, "id": 16238154202, "bytes": 117979273,
                         "sha256": "2606bd63a188a4596692dcd8fd5dc130ec8305010ecd1d10d076009aa9b1dcc0"},
    "windows_artifact": {"run": 48207540785, "id": 16238853608, "bytes": 58372238,
                         "sha256": "1149e816975b643d8890ec31eacf13fcbc01db0cf7608258979bf0265a7686aa"},
    "package": {"name": package.name, "bytes": len(package_bytes), "sha256": package_sha},
    "files": {p.relative_to(out).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
              for p in sorted(out.rglob("*")) if p.is_file()}}
(out / "extraction.json").write_text(json.dumps(receipt, indent=2) + "\n")
(out / "README.md").write_text(
    "# Retained 1dd native diagnostics\n\n"
    "Exact existing native records from the declared Actions artifacts. "
    "This extraction executed **zero renderers** and does not change either original report. "
    "The original focused attempt remains FAIL for its Entryway ambient signature mismatch; "
    "the nonshipping aperture experiment remains FAIL for a rejected timing sample.\n\n"
    "[Input identities and unchanged file hashes](extraction.json). "
    "[Selected actual frame fields](raw-frame-summary.json).\n\n"
    "## Actual Windows launcher\n\n"
    "![Native WinForms launcher](windows/windows-launcher.png)\n\n"
    "The launcher image comes from the extracted Windows package test. It is not a game capture "
    "or physical GPU qualification. [Chooser receipt](windows/windows-launcher.json).\n\n"
    "No game inputs, generated material packs or engine binaries are published here. "
    "The physical-GPU STOP remains in force.\n")
print(json.dumps({"selected_files":len(receipt["files"]), "package":receipt["package"]},indent=2))
