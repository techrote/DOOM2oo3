"""Retain one qualified evaluator as an unpublished, source-bound draft download."""
from pathlib import Path, PurePosixPath
from zipfile import ZipFile
import hashlib
import json
import os
import re
import shutil
import subprocess

ROOT = Path("delivery-input")
OUT = Path("delivery")
OUT.mkdir()
SOURCE = os.environ["EVALUATOR_SOURCE"]
WINDOWS_RUN = int(os.environ["WINDOWS_RUN"])
LINUX_RUN = int(os.environ["LINUX_RUN"])
REPO = os.environ["GH_REPO"]
assert re.fullmatch(r"[0-9a-f]{40}", SOURCE)
assert re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", REPO)

def api(path):
    return json.loads(subprocess.check_output(["gh", "api", path], text=True, timeout=45))

def digest(path):
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()

runs = {}
for label, run_id in (("windows", WINDOWS_RUN), ("linux", LINUX_RUN)):
    run = api(f"repos/{REPO}/actions/runs/{run_id}")
    assert run["head_sha"] == SOURCE and run["status"] == "completed" and run["conclusion"] == "success", label + " qualification is not complete"
    runs[label] = {"id": run_id, "url": run["html_url"], "conclusion": run["conclusion"]}
pr = api(f"repos/{REPO}/pulls/216")
assert pr["draft"] and not pr["merged"] and pr["head"]["sha"] == SOURCE
artifacts = api(f"repos/{REPO}/actions/runs/{WINDOWS_RUN}/artifacts")["artifacts"]
matching = [a for a in artifacts if a["name"] == "Doom2OO3-Windows-" + SOURCE and not a["expired"]]
assert len(matching) == 1
artifact = matching[0]
packages = list(ROOT.rglob("Doom2OO3-Windows-*.zip"))
assert len(packages) == 1
package = packages[0]
assert package.name == "Doom2OO3-Windows-" + SOURCE[:12] + ".zip"
sidecars = list(ROOT.rglob(package.name + ".sha256"))
assert len(sidecars) == 1
package_sha = digest(package)
assert sidecars[0].read_text().split()[0].lower() == package_sha
reports = list(ROOT.rglob("WINDOWS-MATERIAL-QUALIFICATION.json"))
assert len(reports) == 1
qualification = json.loads(reports[0].read_text(encoding="utf-8-sig"))
assert qualification["status"] == "PASS_FULL_FROZEN_GENERATION"
assert qualification["source_commit"] == SOURCE and qualification["physical_gpu_acceptance"] is False
with ZipFile(package) as archive:
    names = archive.namelist()
    manifests = [n for n in names if PurePosixPath(n).name == "PACKAGE-SHA256.json"]
    assert len(manifests) == 1
    manifest_name = manifests[0]
    prefix = manifest_name[:-len("PACKAGE-SHA256.json")]
    manifest_bytes = archive.read(manifest_name)
    manifest = json.loads(manifest_bytes.decode("utf-8-sig"))
    assert manifest["source"]["commit"] == SOURCE
    assert manifest["physical_gpu_acceptance"] == "PENDING"
    assert manifest["game_iwad_included"] is False
    assert manifest["standalone_material_generator"] is True
    assert manifest["flashlight_initial_shadow_mode"] == "off"
    assert not any(PurePosixPath(n).suffix.lower() == ".wad" for n in names)
    for path, expected in manifest["files"].items():
        safe = PurePosixPath(path)
        assert not safe.is_absolute() and ".." not in safe.parts
        assert hashlib.sha256(archive.read(prefix + path)).hexdigest() == expected, path
    (OUT / "PACKAGE-SHA256.json").write_bytes(manifest_bytes)
for path in (package, sidecars[0], reports[0]):
    shutil.copyfile(path, OUT / path.name)
for name in ("windows-launcher.png", "windows-launcher.json"):
    paths = list(ROOT.rglob(name))
    assert len(paths) == 1
    shutil.copyfile(paths[0], OUT / name)
chooser = json.loads((OUT / "windows-launcher.json").read_text(encoding="utf-8-sig"))
assert chooser["image"]["source_commit"] == SOURCE
assert chooser["image"]["sha256"] == digest(OUT / "windows-launcher.png")
tag = "renaissance-003-evaluator-" + SOURCE[:12]
lookup = subprocess.run(["gh", "api", f"repos/{REPO}/releases/tags/{tag}"],
                        text=True, capture_output=True, timeout=45)
if lookup.returncode == 0:
    raise RuntimeError("This draft already exists; inspect its assets before any further write")
assert "HTTP 404" in lookup.stderr, lookup.stderr
notes = f"""# Renaissance 003 portable Windows evaluator — Draft / HOLD

Source: `{SOURCE}`. [Cumulative implementation and retained adverse evidence](https://github.com/{REPO}/pull/216).

**Physical flashlight correction and owner acceptance remain unestablished.** PR #215's physical-GPU stop remains in force. This is an unpublished evaluation draft, not an accepted release.

Download `{package.name}`, extract the whole archive into a writable folder, and run **RUN-WINDOWS.cmd**. Choose your own supported IWAD and a presentation. Python and a development environment are unnecessary. Start with shadows Off; Stencil and Depth remain available for the explicit owner comparison. Existing Original presentation, source art and normal gameplay rules remain available.

The ZIP contains engine/resources, the standalone local material builder, controls and integrity information. No game IWAD or generated original-game material pack is included.

## Actual qualification

- [Windows build, extracted chooser and complete source/frozen generation]({runs["windows"]["url"]}).
- [Native software-Vulkan captures, gameplay comparisons and bounded validation]({runs["linux"]["url"]}).
- All {len(manifest["files"])} packaged file hashes were verified again before retaining this draft.
- Software-Vulkan timings are not physical GPU time; fixed-rate videos are not real-time playback.
- The actual Windows chooser image and full generation receipt are included as separate assets.

ZIP: {package.stat().st_size:,} bytes.

SHA-256: `{package_sha}`.

Original/Flashlight/ClassicPBR/Enhanced are selectable. L toggles the lamp, O opens its settings, J cycles shadow modes, and R/V/B compare relief and fixtures in Enhanced. See README-WINDOWS.md inside the archive for the complete guide.
"""
notes_file = OUT / "EVALUATOR-README.md"
notes_file.write_text(notes, encoding="utf-8")
assets = sorted(p for p in OUT.iterdir() if p.is_file())
subprocess.run(["gh", "release", "create", tag, *map(str, assets),
                "--target", SOURCE, "--title", "Renaissance 003 Windows evaluator [Draft / HOLD]",
                "--notes-file", str(notes_file), "--draft", "--prerelease"],
               check=True, timeout=180)
release = api(f"repos/{REPO}/releases/tags/{tag}")
assert release["draft"] and release["prerelease"] and release["target_commitish"] == SOURCE
by_name = {asset["name"]: asset for asset in release["assets"]}
published = {}
for path in assets:
    asset = by_name[path.name]
    sha = digest(path)
    assert asset["state"] == "uploaded" and asset["size"] == path.stat().st_size
    if asset.get("digest"):
        assert asset["digest"] == "sha256:" + sha
    published[path.name] = {"bytes": path.stat().st_size, "sha256": sha,
                            "asset_id": asset["id"], "url": asset["browser_download_url"],
                            "github_digest": asset.get("digest")}
receipt = {"schema": "doom2oo3/draft-evaluator-delivery/v1",
           "status": "QUALIFIED_PACKAGE_RETAINED_AS_DRAFT", "source": manifest["source"],
           "draft": True, "prerelease": True, "physical_gpu_acceptance": False,
           "release_id": release["id"], "release_url": release["html_url"], "tag": tag,
           "runs": runs, "source_artifact": {"id": artifact["id"], "bytes": artifact["size_in_bytes"],
                                            "digest": artifact.get("digest")},
           "verified_package_files": len(manifest["files"]),
           "matching_generated_members": sum(value["members"] for profile in qualification["profiles"].values() for value in profile.values()),
           "assets": published, "renderer_executions_by_delivery": 0}
(OUT / "EVALUATOR-DELIVERY.json").write_text(json.dumps(receipt, indent=2) + "\n")
subprocess.run(["gh", "release", "upload", tag, str(OUT / "EVALUATOR-DELIVERY.json")], check=True, timeout=45)
print(json.dumps(receipt, indent=2))
