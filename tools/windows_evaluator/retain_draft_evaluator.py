"""Verify one source-bound portable evaluator before retaining its download.

This reads successful qualification artifacts. It never creates a release,
changes the physical stop, executes the renderer, or modifies the package.
"""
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
assert qualification["source_commit"] == SOURCE and qualification["physical_gpu_acceptance"] == "PENDING"
with ZipFile(package) as archive:
    names = archive.namelist()
    assert len(names) == len(set(names)), "Duplicate ZIP paths"
    for name in names:
        safe = PurePosixPath(name)
        assert not safe.is_absolute() and ".." not in safe.parts and "\\" not in name
    manifests = [n for n in names if PurePosixPath(n).name == "PACKAGE-SHA256.json"]
    assert len(manifests) == 1
    manifest_name = manifests[0]
    prefix = manifest_name[:-len("PACKAGE-SHA256.json")]
    manifest_bytes = archive.read(manifest_name)
    manifest = json.loads(manifest_bytes.decode("utf-8-sig"))
    assert manifest["source"]["commit"] == SOURCE
    assert manifest["source"] == qualification["source"]
    assert manifest["physical_gpu_acceptance"] == "PENDING"
    assert manifest["game_iwad_included"] is False
    assert manifest["standalone_material_generator"] is True
    assert manifest["flashlight_initial_shadow_mode"] == "off"
    assert not any(PurePosixPath(n).suffix.lower() == ".wad" for n in names)
    files = {n for n in names if not n.endswith("/")}
    assert files == {prefix + p for p in manifest["files"]} | {manifest_name}, "Unmanifested package files"
    for path, expected in manifest["files"].items():
        safe = PurePosixPath(path)
        assert not safe.is_absolute() and ".." not in safe.parts and "\\" not in path
        assert re.fullmatch(r"[0-9a-f]{64}", expected)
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
assert chooser["shadows"] == "Off"
assert chooser["modes"]["Original"] == {"effects_enabled": False, "shadows_enabled": False}
members = sum(value["members"] for profile in qualification["profiles"].values() for value in profile.values())
notes = f"""# Renaissance 003 portable Windows evaluator — Draft / HOLD

Source: `{SOURCE}`. [Cumulative implementation and retained adverse evidence](https://github.com/{REPO}/pull/216).

**Physical flashlight correction and owner acceptance remain unestablished.** PR #215's physical-GPU stop remains in force. This is an evaluation artifact attached to a draft pull request, not an accepted release.

Download the artifact, then extract `{package.name}` fully into a writable folder and run **RUN-WINDOWS.cmd**. Choose your own supported IWAD and a presentation. Python and a development environment are unnecessary. The chooser starts with shadows Off. Any physical comparison remains subject to the existing stop being separately lifted.

The ZIP contains engine/resources, the standalone local material builder, controls and integrity information. No game IWAD or generated original-game material pack is included.

## Actual qualification

- [Windows build, extracted chooser and complete source/frozen generation]({runs["windows"]["url"]}).
- [Native software-Vulkan captures, gameplay comparisons and bounded validation]({runs["linux"]["url"]}).
- All {len(manifest["files"])} packaged file hashes were verified again before retaining this download.
- The full Windows source/frozen generator comparison matched {members:,} decompressed members.
- Software-Vulkan timings are not physical GPU time; fixed-rate videos are not real-time playback.
- The actual Windows chooser image and full generation receipt accompany the package.

ZIP: {package.stat().st_size:,} bytes.

SHA-256: `{package_sha}`.

Original/Flashlight/ClassicPBR/Enhanced are selectable. L toggles the lamp, O opens its settings, J cycles shadow modes, and R/V/B compare relief and fixtures in Enhanced. See README-WINDOWS.md inside the archive for the complete guide.

The source checkout's workspace connection failed during delivery. This verified GitHub artifact is the available download; no separate ChatGPT attachment was made. Retention is requested for 90 days, subject to the repository's artifact policy.
"""
(OUT / "EVALUATOR-README.md").write_text(notes, encoding="utf-8")
files = {p.name: {"bytes": p.stat().st_size, "sha256": digest(p)}
         for p in sorted(OUT.iterdir()) if p.is_file()}
receipt = {"schema": "doom2oo3/retained-evaluator-verification/v1",
           "status": "QUALIFIED_PACKAGE_VERIFIED_FOR_RETENTION", "source": manifest["source"],
           "pull_request": 216, "pull_request_draft": True, "physical_gpu_acceptance": "PENDING",
           "runs": runs, "source_artifact": {"id": artifact["id"], "bytes": artifact["size_in_bytes"],
                                            "digest": artifact.get("digest"), "name": artifact["name"]},
           "verified_package_files": len(manifest["files"]),
           "matching_generated_members": members, "files": files,
           "renderer_executions_by_delivery": 0, "release_created": False,
           "retention_days_requested": 90}
(OUT / "EVALUATOR-VERIFICATION.json").write_text(json.dumps(receipt, indent=2) + "\n")
print(json.dumps(receipt, indent=2))
