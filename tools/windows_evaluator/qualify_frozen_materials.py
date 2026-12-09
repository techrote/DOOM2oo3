"""Compare full supported-IWAD generation from source and the extracted Windows tool.

The four builds share a 280-second deadline. Only the receipt and driver logs are
published: the original input and all generated art stay in the private build area.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import ntpath
import os
from pathlib import Path
import re
import subprocess
import sys
import time
from zipfile import ZipFile

IWAD_SHA256 = "31740ef23994b3959800134b41aaf86b04a2847336d328af8c4ae890450630ab"


def isolated_windows_environment(environment: dict) -> dict:
    # Windows os.environ performs case-insensitive lookup, but copy() returns
    # a regular dictionary whose keys are uppercase. Preserve that contract
    # explicitly instead of depending on the worker's original spelling.
    result = {key.upper(): value for key, value in environment.items()}
    windows = result.get("SYSTEMROOT")
    if not windows:
        raise ValueError("Windows SYSTEMROOT is required for isolated frozen generation")
    result["PATH"] = ntpath.join(windows, "System32") + ";" + windows
    for variable in ("PYTHONHOME", "PYTHONPATH"):
        result.pop(variable, None)
    return result


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def members(path: Path) -> dict:
    result = {}
    with ZipFile(path) as archive:
        for entry in archive.infolist():
            if entry.filename in result:
                raise ValueError(f"Duplicate member in {path.name}: {entry.filename}")
            with archive.open(entry) as stream:
                result[entry.filename] = {"sha256": hashlib.file_digest(stream, "sha256").hexdigest(),
                                          "bytes": entry.file_size}
    if not result:
        raise ValueError(f"Empty material archive: {path.name}")
    return result


def compare_archives(source: Path, frozen: Path) -> dict:
    left, right = members(source), members(frozen)
    if left != right:
        changed = [name for name in sorted(left.keys() | right.keys()) if left.get(name) != right.get(name)]
        raise ValueError(f"Frozen payload differs in {source.name}: " + ", ".join(changed[:20]))
    manifest = json.dumps(left, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return {"members": len(left), "uncompressed_bytes": sum(entry["bytes"] for entry in left.values()),
            "payload_manifest_sha256": hashlib.sha256(manifest).hexdigest(),
            "source_archive_sha256": digest(source), "frozen_archive_sha256": digest(frozen)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--frozen", type=Path, required=True)
    parser.add_argument("--source-generator", type=Path, required=True)
    parser.add_argument("--iwad", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--expected-commit", required=True)
    args = parser.parse_args()
    if not re.fullmatch(r"[0-9a-f]{40}", args.expected_commit):
        parser.error("Expected a full source commit")
    for name in ("frozen", "source_generator", "iwad", "out"):
        setattr(args, name, getattr(args, name).resolve())
    if args.out.exists():
        parser.error("Use a new output directory; failed outputs are retained")
    args.out.mkdir(parents=True)
    start = time.monotonic()
    deadline = start + 280
    report = {"status": "INCOMPLETE", "source_commit": args.expected_commit,
              "scope": "Original and renaissance full supported-IWAD PK3 payloads from source versus frozen Windows executable",
              "physical_gpu_acceptance": "PENDING", "runs": [], "profiles": {}}
    try:
        if digest(args.iwad) != IWAD_SHA256:
            raise ValueError("Qualification input is not the pinned supported original Doom II IWAD")
        report["input_sha256"] = IWAD_SHA256
        identity = json.loads((args.frozen.parent / "BUILD-IDENTITY.json").read_text(encoding="utf-8"))
        if identity["source"]["commit"] != args.expected_commit:
            raise ValueError("Frozen generator source identity differs")
        root = args.source_generator.parents[2]
        source_commit = subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()
        if source_commit != args.expected_commit:
            raise ValueError("Source generator checkout differs")
        report["source"] = identity["source"]
        report["frozen_executable_sha256"] = digest(args.frozen)
        frozen_environment = isolated_windows_environment(os.environ)
        report["frozen_environment"] = {"PATH": "Windows/System32 and Windows only", "external_python_paths_cleared": True}
        for profile in ("original", "renaissance"):
            flags = ["--material-profile", profile]
            if profile == "renaissance":
                flags += ["--relief", "--sprite-relief", "--emitter-lighting", "--emissive-surfaces"]
            outputs = {}
            for implementation in ("source", "frozen"):
                destination = args.out / f"{implementation}-{profile}"
                outputs[implementation] = destination
                command = ([sys.executable, str(args.source_generator)] if implementation == "source" else [str(args.frozen)])
                command += ["--doom2", str(args.iwad), "--out", str(destination), *flags]
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise TimeoutError("Full frozen/source qualification exceeded its 280-second budget")
                entry = {"implementation": implementation, "profile": profile,
                         "log": f"{implementation}-{profile}.log", "returncode": None}
                report["runs"].append(entry)
                began = time.monotonic()
                try:
                    with (args.out / entry["log"]).open("wb") as log:
                        result = subprocess.run(command, stdout=log, stderr=subprocess.STDOUT,
                                                timeout=remaining, cwd=root,
                                                env=frozen_environment if implementation == "frozen" else None)
                    entry["returncode"] = result.returncode
                    if result.returncode:
                        raise ValueError(f"{implementation} {profile} generator failed; see {entry['log']}")
                finally:
                    entry["seconds"] = time.monotonic() - began
            names = {p.name for p in outputs["source"].glob("*.pk3")}
            if not names or names != {p.name for p in outputs["frozen"].glob("*.pk3")}:
                raise ValueError(f"Source/frozen archive set differs for {profile}")
            report["profiles"][profile] = {name: compare_archives(outputs["source"] / name, outputs["frozen"] / name)
                                            for name in sorted(names)}
        report["status"] = "PASS_FULL_FROZEN_GENERATION"
        print(json.dumps({"status": report["status"], "source": report["source"],
                          "profiles": list(report["profiles"])}, indent=2))
    except Exception as error:
        report["status"] = "FAIL"
        report["error"] = str(error)
        raise
    finally:
        report["seconds"] = time.monotonic() - start
        (args.out / "qualification.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
