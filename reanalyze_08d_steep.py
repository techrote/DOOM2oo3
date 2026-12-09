"""Reanalyze retained 08d steep observations without executing the renderer.

The original missing-manifest failure is retained. The altered observation
negative below is a synthetic coverage check, not another native capture.
"""
import argparse
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import types

RENDERER = "08d53a2dfa401cc34306774b61361c7d378fbe7f"
VERIFIER = "a3a1906f861bf5ae3d35c377e919068fa5aa6478"
ARTIFACT = "2f6a4b7255a433e384280a5f7356073cc6283c61737301acd868278bc5e31e10"
HELPER = "tools/doom2_showcase/capture_flashlight_continuity.py"
VERIFIER_BLOB = "9eb5653a941a967d4f5a7ac376bc70838c2122af"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkout", type=Path, required=True)
    parser.add_argument("--input-root", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.checkout = args.checkout.resolve()
    args.input_root = args.input_root.resolve()
    args.out = args.out.resolve()
    negative_out = args.out.with_name("synthetic-missing-projection.json")
    assert not args.out.exists() and not negative_out.exists(), "Preserve earlier reanalysis outputs"
    source = args.checkout / HELPER
    source_data = source.read_bytes()
    source_blob = hashlib.sha1(b"blob " + str(len(source_data)).encode() + b"\0" + source_data).hexdigest()
    assert source_blob == VERIFIER_BLOB, "Use the exact published repaired verifier"
    sys.path.insert(0, str(source.parent))
    spec = importlib.util.spec_from_file_location("repaired_steep_verifier", source)
    fixed = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fixed)
    original_source = subprocess.check_output(
        ["git", "show", RENDERER + ":" + HELPER], cwd=args.checkout, text=True)
    original = types.ModuleType("original_08d_steep_verifier")
    original.__file__ = str(source)
    exec(compile(original_source, "<retained 08d verifier>", "exec"), original.__dict__)
    inputs = {}

    def read(label):
        folder = args.input_root / label
        raw = json.loads((folder / "frame.renderer.json").read_text())
        build = raw["build"]
        assert build["commit"] == RENDERER and build["working_tree"] == "clean"
        assert build["backend"] == "vulkan" and build["vulkan"]["device_type"] == 4
        assert "llvmpipe" in build["device"].lower() and not build["vulkan"]["ray_query_enabled"]
        assert raw["mode"] == "frames" and raw["availability"]["frame_capture"]["available"]
        assert raw["status"] == "COLLECTED_PENDING_VALIDATION"
        assert raw["observed_frames"] == 48 and raw["dropped_records"] == 0
        frames = [r for r in raw["records"] if r["kind"] == "frame"]
        images = [r for r in raw["records"] if r["kind"] == "frame-sequence"]
        assert len(frames) == len(images) == 48
        assert all(r["data"]["map"] == "FLCSTEEP" and r["data"]["width"] == 320
                   and r["data"]["height"] == 240 and r["data"]["settings"]["cl_capfps"] for r in frames)
        files = [folder / "frame.renderer.json", folder / "engine.log"]
        files += [folder / r["data"]["image"] for r in images]
        for path in files:
            inputs[path.relative_to(args.input_root).as_posix()] = digest(path)
        return None, None, raw, (folder / "engine.log").read_text()

    baseline, candidate = read("steep-off"), read("steep-depth")
    capture_args = types.SimpleNamespace(out=args.input_root)
    positive = fixed.verify_steep(capture_args, baseline, candidate)
    assert positive["status"] == "PASS" and type(positive["threshold_crossings"]) is int
    json.dumps(positive, allow_nan=False)

    altered = copy.deepcopy(candidate[2])
    first = next(r["frame"] for r in altered["records"] if r["kind"] == "frame")
    altered["records"] = [r for r in altered["records"]
                          if not (r["kind"] == "flashlight-shadow" and r["frame"] == first)]
    next(r for r in altered["records"] if r["kind"] == "frame" and r["frame"] == first)["data"]["shadow_puppets"]["active"] = 0
    partial = fixed.verify_steep(capture_args, baseline, (None, None, altered, candidate[3]))
    assert partial["status"] == "PARTIAL_CASTER_OR_RECEIVER_COVERAGE"
    assert partial["frames_with_accepted_projection"] == 47
    serialized_partial = json.dumps(partial, indent=2, allow_nan=False)

    before = original.verify_steep(capture_args, baseline, candidate)
    try:
        json.dumps(before, allow_nan=False)
    except TypeError as error:
        assert "int64" in str(error)
        old_error = str(error)
    else:
        raise AssertionError("The original 08d scalar serialization failure was not reproduced")

    report = {
        "status": "PASS_REANALYSIS_SOFTWARE_STEEP_ONLY",
        "renderer_source_sha": RENDERER,
        "verifier_source_sha": VERIFIER,
        "verifier_file_sha256": digest(source),
        "verifier_git_blob_sha": source_blob,
        "analysis_script_sha256": digest(Path(__file__)),
        "artifact_id": 16238685190,
        "artifact_zip_sha256": ARTIFACT,
        "run_id": 48203775196,
        "original_attempt_outcome": "FAIL: flashlight manifest missing after NumPy int64 serialization error",
        "original_encoder_failure_reproduced": old_error,
        "native_engine_executions": 0,
        "input_artifacts_modified": False,
        "physical_gpu_acceptance": False,
        "scope": "Retained 48 Off and 48 Depth frames only; original full suite outcome is unchanged",
        "artifact_limitations": "The focused artifact did not retain clean.ini or invocation.json for these cases; settings and native identities are available in the unmodified observer records and engine logs",
        "build": candidate[2]["build"],
        "observer_retained_bytes": {"off": baseline[2]["limits"]["retained_bytes"],
                                    "depth": candidate[2]["limits"]["retained_bytes"]},
        "full_positive_strict_json": "PASS",
        "synthetic_partial_strict_json": "PASS",
        "synthetic_negative_scope": "One accepted projection removed in a memory copy and its active mode set to zero; no altered native files",
        "synthetic_negative_result": partial["status"],
        "inputs_sha256": inputs,
        "steep": positive,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    negative_out.write_text(serialized_partial + "\n")
    print(json.dumps({"status": report["status"], "steep": {k: v for k, v in positive.items() if k != "frames"}}, indent=2))


if __name__ == "__main__":
    main()
