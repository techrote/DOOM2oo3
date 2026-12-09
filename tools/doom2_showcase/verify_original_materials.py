"""Compare original-profile PK3 payloads against the pristine PR190 builder.

Needs the baseline Git commit locally and the owner's supported WADs. Exports
only generator source from that commit. Generated artwork is temporary; the
retained report contains counts, hashes and any differing member names.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
from zipfile import ZipFile


BASELINE = "844b06b7a63f105a0b7bb6f98b57fcb636256149"


def compare_packages(before, after):
    with ZipFile(before) as a, ZipFile(after) as b:
        names_a, names_b = set(a.namelist()), set(b.namelist())
        missing, added = sorted(names_a - names_b), sorted(names_b - names_a)
        different = sorted(name for name in names_a & names_b if a.read(name) != b.read(name))
        return {
            "status": "PASS" if not (missing or added or different) else "FAIL",
            "baseline_members": len(names_a),
            "candidate_members": len(names_b),
            "matched_payloads": len(names_a & names_b) - len(different),
            "missing": missing,
            "added": added,
            "different": different,
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--doom2", type=Path, required=True)
    parser.add_argument("--dbp50", type=Path)
    parser.add_argument("--baseline-ref", default=BASELINE)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if not re.fullmatch(r"[a-f0-9]{40}", args.baseline_ref):
        parser.error("--baseline-ref must be a full lowercase Git commit SHA")
    if args.out.exists():
        parser.error("--out must name a new directory")
    root = Path(__file__).resolve().parents[2]
    names = subprocess.check_output(
        ["git", "ls-tree", "-r", "--name-only", args.baseline_ref, "--", "tools/doom2_showcase"],
        cwd=root, text=True,
    ).splitlines()
    if "tools/doom2_showcase/build.py" not in names:
        parser.error("baseline source is unavailable; fetch that exact commit first")
    args.out.mkdir(parents=True)
    source_args = ["--doom2", str(args.doom2.resolve())]
    if args.dbp50:
        source_args += ["--dbp50", str(args.dbp50.resolve())]
    report = {
        "schema": 1,
        "status": "INCOMPLETE",
        "baseline_source": args.baseline_ref,
        "candidate_source": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip(),
        "candidate_dirty": bool(subprocess.check_output(["git", "status", "--porcelain"], cwd=root, text=True).strip()),
        "inputs": {
            "doom2_sha256": hashlib.sha256(args.doom2.read_bytes()).hexdigest(),
            "dbp50_sha256": hashlib.sha256(args.dbp50.read_bytes()).hexdigest() if args.dbp50 else None,
        },
        "comparison": "Every decompressed PNG and GLDEFS payload; ZIP timestamps are excluded",
        "stages": {},
    }
    # Keep numerical libraries bounded identically for both pipelines. This
    # comparison does not need one BLAS worker per host CPU.
    environment = dict(os.environ, OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1")
    try:
        with TemporaryDirectory(prefix="original-material-comparison-", dir=args.out) as temporary:
            scratch = Path(temporary)
            baseline = scratch / "baseline-source"
            for name in names:
                relative = Path(name).relative_to("tools/doom2_showcase")
                destination = baseline / relative
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_bytes(subprocess.check_output(
                    ["git", "show", f"{args.baseline_ref}:{name}"], cwd=root,
                ))
            for label, builder, options in (
                ("baseline", baseline / "build.py", []),
                ("candidate", Path(__file__).with_name("build.py"), ["--material-profile", "original"]),
            ):
                command = [sys.executable, "-u", "-B", str(builder), *source_args, *options,
                           "--out", str(scratch / label)]
                started = time.monotonic()
                with (args.out / f"{label}.log").open("wb") as log:
                    result = subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, env=environment)
                report["stages"][label] = {"returncode": result.returncode,
                                            "wall_seconds": time.monotonic() - started,
                                            "argv": command}
                if result.returncode:
                    raise RuntimeError(f"{label} material generation exited {result.returncode}; see {label}.log")
            games = ("DoomII", "DBP50") if args.dbp50 else ("DoomII",)
            packages = {
                name: compare_packages(scratch / "baseline" / name, scratch / "candidate" / name)
                for game in games for name in (f"{game}-NormalPBR.pk3", f"{game}-SpritePBR.pk3")
            }
            report["packages"] = packages
            report["status"] = "PASS" if all(item["status"] == "PASS" for item in packages.values()) else "FAIL"
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        report["status"] = "ERROR"
        report["error"] = str(error)
        raise
    finally:
        (args.out / "original-profile-comparison.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
