"""One bounded native depth-shadow capture with the actual Khronos validation layer.

This job does not supply performance samples or physical GPU acceptance. The
ordinary capture/timing jobs keep their original, unlayered environment.
"""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "doom2_showcase"))
import capture_flashlight_continuity as native

ACTIVATION = "VK_LAYER_KHRONOS_validation enabled; debug messenger active"


def check_log(text: str) -> dict:
    errors = [line for line in text.splitlines() if re.search(
        r"VUID-[A-Za-z0-9_-]+|SYNC-HAZARD-[A-Z_]+|Validation Error|\[vulkan error\]", line, re.I)]
    if ACTIVATION not in text:
        raise ValueError("The engine did not confirm an active Khronos validation layer and debug messenger")
    if errors:
        raise ValueError("Native Vulkan validation reported errors: " + "\n".join(errors[:12]))
    return {"active_layer": "VK_LAYER_KHRONOS_validation", "engine_debug_messenger": True,
            "vuid_or_error_lines": 0}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("engine", "iwad", "addons", "out"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--source-sha", required=True)
    args = parser.parse_args()
    if not re.fullmatch(r"[0-9a-f]{40}", args.source_sha):
        parser.error("A full exact source SHA is required")
    for name in ("engine", "iwad", "addons", "out"):
        setattr(args, name, getattr(args, name).resolve())
    native.require(not args.out.exists(), "Use a new output directory; failed validation evidence is retained")
    args.out.mkdir(parents=True)
    report = {"source_sha": args.source_sha, "status": "INCOMPLETE", "physical_gpu_acceptance": "PENDING",
              "scope": "One native depth-shadow fixture, 42 warmup frames plus one observed frame on CPU Vulkan",
              "performance_samples": False}
    try:
        args.environment, software = native.software_environment()
        args.environment["VK_INSTANCE_LAYERS"] = "VK_LAYER_KHRONOS_validation"
        # Old Ubuntu SDKs use ENABLES; newer layers also expose VALIDATE_SYNC.
        # Core layer activation is positively checked. Sync is recorded as a
        # request because supported settings vary with the installed SDK.
        args.environment["VK_LAYER_ENABLES"] = "VK_VALIDATION_FEATURE_ENABLE_SYNCHRONIZATION_VALIDATION_EXT"
        args.environment["VK_LAYER_VALIDATE_SYNC"] = "1"
        report["software_preflight"] = software
        report["synchronization_validation_requested"] = True
        args.validation = True
        args.motion_frames = 1
        args.observer_cache = args.out / "application-cache"
        args.observer_cache.mkdir()
        args.flashlight = args.addons / "Local-Flashlight.pk3"
        args.fixture = args.out / "validation-fixture.pk3"
        native.require(all(p.is_file() for p in (args.engine, args.iwad, args.flashlight)), "Missing native inputs")
        native.fixture.build(args.fixture)
        _, state, _, messages = native.capture(args, "depth", 2, True)
        report["capture"] = state
        report["validation"] = check_log(messages)
        native.require(state["active_modes"] == [2] and any(row.get("casters", 0) > 0 for row in state["shadow_records"]),
                       "Depth projection did not actually execute with a caster")
        shader_cache = args.observer_cache / "shadercache.zdsc"
        native.require(state["build"]["application_cache"]["available"] and shader_cache.is_file()
                       and shader_cache.stat().st_size > 0, "The production compiler cache was not retained")
        report["production_shader_cache"] = {"path": shader_cache.relative_to(args.out).as_posix(),
                                              "sha256": native.sha256(shader_cache),
                                              "bytes": shader_cache.stat().st_size,
                                              "scope": "Exact-source bundled compiler output; not a timing sample"}
        report["status"] = "PASS_CORE_VALIDATION_SOFTWARE_ONLY"
    except Exception as error:
        report["status"] = "FAIL"
        report["error"] = str(error)
        raise
    finally:
        (args.out / "validation-qualification.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
