"""Create a source-bound portable Windows evaluator without game data.

Only the known CMake runtime and the locally frozen material tool are admitted.
An engine from another commit, stale generator, corrupt PK3 or missing DLL is
an error. The output is a new directory; an existing evaluation is never erased.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import struct
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZipFile
from windows_imports import audit_frozen_msvc, audit_native_runtime

ROOT = Path(__file__).resolve().parents[2]
ENGINE_PK3 = (
    "vkdoom.pk3", "game_support.pk3", "lights.pk3", "brightmaps.pk3",
    "game_widescreen_gfx.pk3",
)
REQUIRED = (
    "vkdoom.exe", "vktool.exe", "zmusic.dll", "openal32.dll", "libsndfile-1.dll",
    *ENGINE_PK3, "licenses.zip", "soundfonts/vkdoom.sf2",
    "fm_banks/GENMIDI.GS.wopl", "fm_banks/gs-by-papiezak-and-sneakernets.wopn",
)


def sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def source_identity(root: Path = ROOT) -> dict[str, str]:
    def git(*args: str) -> str:
        return subprocess.check_output(["git", "-C", str(root), *args], text=True).strip()
    if git("status", "--porcelain", "--untracked-files=normal"):
        raise ValueError("The source checkout must be clean before packaging")
    return {"commit": git("rev-parse", "HEAD"), "tree": git("rev-parse", "HEAD^{tree}")}


def require_x64_pe(path: Path) -> None:
    with path.open("rb") as stream:
        header = stream.read(64)
        if len(header) != 64 or header[:2] != b"MZ":
            raise ValueError(f"Not a native PE executable: {path.name}")
        pe_offset = struct.unpack_from("<I", header, 60)[0]
        if pe_offset < 64 or pe_offset + 26 > path.stat().st_size:
            raise ValueError(f"Invalid PE header offset: {path.name}")
        stream.seek(pe_offset)
        pe = stream.read(26)
    if pe[:4] != b"PE\0\0" or struct.unpack_from("<H", pe, 4)[0] != 0x8664:
        raise ValueError(f"Expected x64 PE machine type: {path.name}")
    if struct.unpack_from("<H", pe, 24)[0] != 0x20B:
        raise ValueError(f"Expected PE32+ optional header: {path.name}")


def require_archive(path: Path) -> None:
    with ZipFile(path) as archive:
        if not archive.namelist() or archive.testzip() is not None:
            raise ValueError(f"Empty or corrupt resource archive: {path.name}")


def require_version(text: str, commit: str, name: str) -> None:
    if not re.search(rf"(?m)^Commit: {re.escape(commit)}\r?$", text):
        raise ValueError(f"{name} does not identify the requested source commit")
    if not re.search(r"(?m)^Working tree: clean\r?$", text):
        raise ValueError(f"{name} was not built from a clean source checkout")


def copy_source_tree(source: Path, output: Path) -> None:
    """Copy editable generator source; never copy locally produced art or WADs."""
    for path in sorted(source.rglob("*")):
        if not path.is_file() or "__pycache__" in path.parts:
            continue
        relative = path.relative_to(source)
        if path.suffix not in (".py", ".ps1") and relative.parts[0] != "flashlight" and relative.as_posix() != "original-profile.json":
            continue
        if path.suffix.lower() in (".wad", ".pk3", ".zip", ".png", ".lmp"):
            raise ValueError(f"Generated or game content in source input: {relative}")
        target = output / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, target)


def package(build: Path, generator: Path, flashlight: Path, output: Path,
            expected_commit: str, *, root: Path = ROOT) -> dict:
    identity = source_identity(root)
    if not re.fullmatch(r"[0-9a-f]{40}", expected_commit) or identity["commit"] != expected_commit:
        raise ValueError("Requested commit and checked-out source do not match")
    if output.exists():
        raise ValueError("Output must be a new directory; existing evaluations are preserved")
    inputs = {name: build / name for name in REQUIRED}
    missing = [name for name, path in inputs.items() if not path.is_file()]
    if missing:
        raise ValueError("Missing native runtime requirements: " + ", ".join(missing))
    for name, path in inputs.items():
        if path.suffix.lower() in (".exe", ".dll"):
            require_x64_pe(path)
        if path.suffix.lower() in (".pk3", ".zip"):
            require_archive(path)
    require_archive(flashlight)
    require_x64_pe(generator / "Build-Materials.exe")
    generator_identity = json.loads((generator / "BUILD-IDENTITY.json").read_text(encoding="utf-8"))
    if generator_identity["source"] != identity:
        raise ValueError("Material generator is from a different source commit/tree")
    for relative, expected in generator_identity["source_files"].items():
        if not re.fullmatch(r"tools/doom2_showcase/[A-Za-z0-9_./-]+", relative) or ".." in Path(relative).parts:
            raise ValueError("Invalid generator source path")
        if sha256(root / relative) != expected:
            raise ValueError(f"Material generator source changed after freezing: {relative}")
    # Inspect the linked binary imports, not the worker's installed DLLs. All
    # packaged DLLs are audited, so an indirect dependency cannot be hidden by
    # Visual Studio or by the frozen Python tool's separate DLL directory.
    import_audit = audit_native_runtime(inputs)
    import_audit["frozen_material_tool_msvc"] = audit_frozen_msvc(generator)
    versions = {}
    for name in ("vkdoom.exe", "vktool.exe"):
        result = subprocess.run([str(inputs[name]), "--version"], check=True,
                                capture_output=True, text=True, timeout=20)
        require_version(result.stdout, expected_commit, name)
        versions[name] = result.stdout
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".doom2oo3-evaluator-", dir=output.parent) as tmp:
        staged = Path(tmp) / "package"
        for name, path in inputs.items():
            dest = staged / "runtime" / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, dest)
        shutil.copytree(generator, staged / "tools" / "material-generator")
        copy_source_tree(root / "tools" / "doom2_showcase", staged / "source" / "doom2_showcase")
        shutil.copyfile(flashlight, staged / "Local-Flashlight.pk3")
        for name in ("Play-Windows.ps1", "Verify-Package.ps1", "RUN-WINDOWS.cmd", "README-WINDOWS.md"):
            shutil.copyfile(root / "tools" / "windows_evaluator" / name, staged / name)
        shutil.copyfile(root / "LICENSE", staged / "LICENSE")
        (staged / "SOURCE.txt").write_text(
            f"Source commit: {expected_commit}\nSource tree: {identity['tree']}\n"
            f"https://github.com/techrote/DOOM2oo3/tree/{expected_commit}\n"
            "Experimental / Draft / HOLD. Physical GPU moving-flashlight acceptance remains pending.\n",
            encoding="utf-8",
        )
        (staged / "build-version.txt").write_text(
            "\n".join(f"{name}\n{text}" for name, text in versions.items()), encoding="utf-8")
        (staged / "WINDOWS-IMPORTS.json").write_text(
            json.dumps({"source": identity, **import_audit}, indent=2) + "\n", encoding="utf-8")
        files = {p.relative_to(staged).as_posix(): sha256(p)
                 for p in sorted(staged.rglob("*")) if p.is_file()}
        if any(Path(name).suffix.lower() == ".wad" for name in files):
            raise ValueError("A game WAD must never enter the distributable evaluator")
        manifest = {
            "format": 1, "product": "Doom2OO3 Windows evaluator",
            "source": identity, "architecture": "x86_64",
            "physical_gpu_acceptance": "PENDING", "flashlight_initial_shadow_mode": "off",
            "game_iwad_included": False, "standalone_material_generator": True,
            "files": files,
        }
        (staged / "PACKAGE-SHA256.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        staged.rename(output)
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build", type=Path, required=True, help="the CMake RelWithDebInfo runtime directory")
    parser.add_argument("--generator", type=Path, required=True)
    parser.add_argument("--flashlight", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--expected-commit", required=True)
    args = parser.parse_args()
    manifest = package(args.build.resolve(), args.generator.resolve(), args.flashlight.resolve(),
                       args.out.resolve(), args.expected_commit)
    print(json.dumps({"status": "PASS", "source": manifest["source"], "files": len(manifest["files"]),
                      "physical_gpu_acceptance": "PENDING"}, indent=2))


if __name__ == "__main__":
    main()
