"""Wait for both Windows native processes and record their actual exit status."""
import argparse
import json
from pathlib import Path
import subprocess
from package import require_version


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runtime", type=Path, required=True)
    parser.add_argument("--source-sha", required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    report = {"source_sha": args.source_sha, "status": "INCOMPLETE", "binaries": {}}
    try:
        for name in ("vkdoom.exe", "vktool.exe"):
            result = subprocess.run([str((args.runtime / name).resolve()), "--version"],
                                    text=True, capture_output=True, timeout=20)
            (args.out / (name + ".stdout.log")).write_text(result.stdout, encoding="utf-8")
            (args.out / (name + ".stderr.log")).write_text(result.stderr, encoding="utf-8")
            report["binaries"][name] = {"returncode": result.returncode}
            print(f"{name} observed process exit: {result.returncode}\n{result.stdout}", flush=True)
            if result.returncode:
                raise RuntimeError(f"{name} exited {result.returncode}: {result.stderr}")
            require_version(result.stdout, args.source_sha, name)
        report["status"] = "PASS"
    except Exception as error:
        report["status"] = "FAIL"
        report["error"] = str(error)
        raise
    finally:
        (args.out / "identity.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
