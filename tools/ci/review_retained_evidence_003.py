"""Extract exact retained native diagnostics; never execute the renderer."""
from pathlib import Path
from zipfile import ZipFile
import hashlib
import json
import shutil

SOURCE = "4f3498758848afb309c7513375b65bc800cf912f"
out = Path("review-output")
out.mkdir()
focused = Path("retained/focused")
selected = []
for path in focused.rglob("*"):
    if not path.is_file() or path.is_symlink():
        continue
    rel = path.relative_to(focused)
    parts = rel.parts
    ambient = len(parts) >= 4 and parts[0] == "ambient" and parts[1] == "work" and path.name.endswith(".renderer.json")
    timing = len(parts) >= 3 and parts[0] == "aperture" and (parts[1].startswith("timing-") or parts[1].startswith("image-")) and (path.name.endswith(".renderer.json") or path.name in ("engine.log", "invocation.json"))
    ambient_log = len(parts) >= 3 and parts[0] == "ambient" and parts[1] == "logs" and path.suffix in (".log", ".json")
    resource = parts[0] == "resources" and path.name in ("frame.renderer.json", "engine.log", "invocation.json")
    if ambient or timing or ambient_log or resource:
        if path.name.endswith(".renderer.json"):
            raw = json.loads(path.read_text())
            assert raw["build"]["commit"] == SOURCE and raw["build"]["working_tree"] == "clean"
        selected.append((path, Path("focused") / rel))
for suffix in ("035", "050", "065"):
    assert any("entryway-ambient-" + suffix in p.parts for _, p in selected), "Missing Entryway raw input " + suffix
assert any(p.name == "frame.renderer.json" and "resources" in p.parts for _, p in selected), "Missing actual resource lifecycle state"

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
    assert source.stat().st_size <= 20 * 1024 * 1024, "Unexpected diagnostic size"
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
                    "level_tic": frame.get("level_tic"), "gametic": frame.get("gametic"),
                    "camera": frame.get("camera"), "settings": frame.get("settings"), "stage_b": frame.get("stage_b"),
                    "shadow_puppets": frame.get("shadow_puppets")} for index, frame in enumerate(frames)]}
(out / "raw-frame-summary.json").write_text(json.dumps(summary, indent=2) + "\n")

resource_path = out / "focused/resources/frame.renderer.json"
raw = json.loads(resource_path.read_text())
resource_rows = {row["frame"]: row["data"] for row in raw["records"] if row["kind"] == "resource"}
materials = {}
for row in raw["records"]:
    if row["kind"] == "material" and row["data"].get("name") == "COMPSTA1":
        data = row["data"]
        materials.setdefault(row["frame"], []).append({
            "owner": data.get("resource"), "context": data.get("context"),
            "samplers": {layer["semantic"]: layer.get("sampler") for layer in data.get("layers", [])}})
frames = []
groups = []
for row in raw["records"]:
    if row["kind"] != "frame":
        continue
    number, data = row["frame"], row["data"]
    key = [data["settings"]["gl_texture_filter"], data["shadow_puppets"]["requested"], data["width"], data["height"]]
    frame = {"ordinal": number, "level_tic": data["level_tic"], "gametic": data["gametic"],
             "phase_key": key, "active_shadow_mode": data["shadow_puppets"]["active"],
             "resource": resource_rows.get(number), "materials": materials.get(number, [])}
    frames.append(frame)
    if not groups or groups[-1]["settings"] != key:
        groups.append({"settings": key, "frames": [], "level_tics": [], "gametics": []})
    groups[-1]["frames"].append(number)
    groups[-1]["level_tics"].append(data["level_tic"])
    groups[-1]["gametics"].append(data["gametic"])
resource_summary = {"source": SOURCE, "raw_sha256": hashlib.sha256(resource_path.read_bytes()).hexdigest(),
                    "raw_bytes": resource_path.stat().st_size, "status": raw["status"], "mode": raw["mode"],
                    "observed_frames": raw["observed_frames"], "dropped_records": raw["dropped_records"],
                    "error": raw.get("error"), "groups": groups, "frames": frames,
                    "renderer_executions_by_extraction": 0}
(out / "resource-phase-summary.json").write_text(json.dumps(resource_summary, indent=2) + "\n")

receipt = {
    "schema": "doom2oo3/retained-diagnostic-extraction/v1", "source_sha": SOURCE,
    "renderer_executions": 0, "physical_gpu_acceptance": False,
    "focused_artifact": {"run": 48216528240, "id": 16244431619, "bytes": 202213999,
                         "sha256": "205daf93114e192971fa34ad95500fc73415453885edd2165824314d2fb2b68c"},
    "windows_artifact": {"run": 48216528228, "id": 16243612458, "bytes": 58389717,
                         "sha256": "4cb6bcdfd67cb7c4afdadd0127a2e0ee734b104d6777f8cbd36307d01fff93e5"},
    "package": {"name": package.name, "bytes": len(package_bytes), "sha256": package_sha},
    "files": {p.relative_to(out).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
              for p in sorted(out.rglob("*")) if p.is_file()}}
(out / "extraction.json").write_text(json.dumps(receipt, indent=2) + "\n")
(out / "README.md").write_text(
    "# Retained 4f349 native diagnostics\n\n"
    "Exact existing native records from the declared Actions artifacts. "
    "This extraction executed **zero renderers** and does not change either original report. "
    "The original focused attempt remains FAIL for an incomplete stable lifecycle phase; "
    "the ambient and nonshipping aperture reports completed independently. The unchanged resource raw state and compact phase summary are retained.\n\n"
    "[Input identities and unchanged file hashes](extraction.json). "
    "[Selected actual frame fields](raw-frame-summary.json).\n\n"
    "## Actual Windows launcher\n\n"
    "![Native WinForms launcher](windows/windows-launcher.png)\n\n"
    "The launcher image comes from the extracted Windows package test. It is not a game capture "
    "or physical GPU qualification. [Chooser receipt](windows/windows-launcher.json).\n\n"
    "No game inputs, generated material packs or engine binaries are published here. "
    "The physical-GPU STOP remains in force.\n")
print(json.dumps({"selected_files":len(receipt["files"]), "package":receipt["package"]},indent=2))
