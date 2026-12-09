"""Freeze the checked-in material builder for users without a Python install."""
from __future__ import annotations
import argparse
import importlib.metadata
import json
from pathlib import Path
import shutil
import subprocess
import sys
from package import ROOT, sha256, source_identity


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    output = args.out.resolve()
    if output.exists():
        parser.error("--out must be a new directory")
    identity = source_identity()
    showcase = ROOT / "tools" / "doom2_showcase"
    work = ROOT / "build" / "freeze-materials"
    work.mkdir(parents=True, exist_ok=True)
    subprocess.run([
        sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--onedir", "--console",
        "--name", "Build-Materials", "--distpath", str(work / "dist"),
        "--workpath", str(work / "work"), "--specpath", str(work),
        "--paths", str(showcase), "--add-data", f"{showcase / 'flashlight'};flashlight",
        str(showcase / "build.py"),
    ], check=True)
    produced = work / "dist" / "Build-Materials"
    if not (produced / "Build-Materials.exe").is_file():
        raise ValueError("This evaluator requires a native Windows frozen executable")
    license_root = produced / "licenses"
    license_root.mkdir()
    versions = {}
    for name in ("numpy", "Pillow", "pyinstaller", "pyinstaller-hooks-contrib", "altgraph", "packaging"):
        distribution = importlib.metadata.distribution(name)
        versions[name] = distribution.version
        for file in distribution.files or ():
            if "license" not in str(file).lower() and "copying" not in str(file).lower():
                continue
            path = Path(distribution.locate_file(file))
            if not path.is_file() or path.suffix.lower() in (".py", ".pyc"):
                continue
            target = license_root / name / str(file).replace("..", "_").replace(":", "_")
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, target)
    python_license = Path(sys.base_prefix) / "LICENSE.txt"
    if not python_license.is_file():
        raise ValueError("Python redistributable license was not found")
    shutil.copyfile(python_license, license_root / "Python-LICENSE.txt")
    (license_root / "Microsoft-Runtime-NOTICE.txt").write_text(
        "Microsoft Visual C++ Runtime files\n\n"
        "The unchanged application-local MSVC runtime DLLs collected with CPython and native Python "
        "dependencies are copyright Microsoft Corporation. Their embedded version/copyright resources "
        "are retained. The actual import/resolution inventory is in the evaluator's WINDOWS-IMPORTS.json.\n\n"
        "Redistribution information and Microsoft Software License Terms:\n"
        "https://learn.microsoft.com/en-us/cpp/windows/redistributing-visual-cpp-files\n"
        "https://visualstudio.microsoft.com/license-terms/\n\n"
        "Python and each collected dependency's license notices accompany this file.\n",
        encoding="utf-8")
    sources = {p.relative_to(ROOT).as_posix(): sha256(p) for p in sorted(showcase.rglob("*"))
               if p.is_file() and "__pycache__" not in p.parts
               and (p.suffix in (".py", ".ps1") or "flashlight" in p.relative_to(showcase).parts)}
    (produced / "BUILD-IDENTITY.json").write_text(json.dumps({
        "source": identity, "source_files": sources,
        "python": sys.version, "dependencies": versions,
    }, indent=2) + "\n", encoding="utf-8")
    output.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(produced), str(output))
    print(f"Frozen material builder: {output}")


if __name__ == "__main__":
    main()
