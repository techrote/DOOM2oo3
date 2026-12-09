"""Bounded external-gdb diagnosis of the retained original-map motion crash.

The renderer may be an earlier exact-source artifact. This script does not
qualify the current renderer, performance, or any physical GPU.
"""

import argparse
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys
from tempfile import TemporaryDirectory
import time

SHOWCASE = Path(__file__).resolve().parents[1] / "doom2_showcase"
sys.path.insert(0, str(SHOWCASE))
import capture_renaissance as original
from capture_flashlight_continuity import require, sha256, software_environment


def retire_group(process):
    # gdb normally kills a stopped inferior on batch quit. Also retire its
    # owned session after a timeout, including an inferior in a separate group.
    owned = []
    for entry in Path("/proc").iterdir():
        if entry.name.isdigit():
            pid = int(entry.name)
            try:
                if pid != os.getpid() and os.getsid(pid) == process.pid:
                    owned.append(pid)
            except ProcessLookupError:
                pass
    for pid in owned:
        try:
            os.kill(pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    try:
        process.wait(timeout=2)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait(timeout=2)


def run_case(args, label, changes, observer_mode, pose, work, *, omit=(), startup="classic-input", validation=False):
    folder = args.out / label
    folder.mkdir()
    packet, demo = work / (label + ".pk3"), work / (label + ".lmp")
    original.fixture(packet, pose, flashlight=True, freeze=False)
    original.input_demo(demo, "MAP01", "roam")
    ini = folder / "clean.ini"
    ini.write_text("[GlobalSettings]\nvk_rayquery=false\nvid_fullscreen=false\n"
                   + ("vk_debug=true\n" if validation else "")
                   + "[Doom.Player.Mod]\nsdvk_fl_aim_pitch=0\n", encoding="ascii")
    cache = folder / "application-cache"
    cache.mkdir()
    prefix = folder / "view"
    settings = {
        "vid_rendermode": "4", "vid_setsize": ["640", "480"],
        "gl_levelmesh": "false", "gl_ubershaders": "false", "gl_raytrace": "false",
        "gl_multisample": "0", "gl_light_shadows": "0", "gl_ssao": "0", "gl_bloom": "false",
        "gl_texture_filter": "0", "gl_lights": "true", "gl_pbr_emission": "true",
        "gl_spritelight": "2", "r_actorspriteshadow": "0", "gl_world_relief": "true",
        "gl_sprite_lighting_relief": "true", "gl_emitter_lighting": "true",
        "gl_emitter_ambient": "0.38", "gl_emitter_ambient_specular": "0.35",
        "gl_shadow_puppets": "2", "gl_shadow_puppet_softness": "1",
        "sdvk_fl_offset_x": "16", "sdvk_fl_offset_y": "0", "sdvk_fl_offset_z": "12",
        "sdvk_fl_horizontal": "68", "sdvk_fl_vertical": "56", "sdvk_fl_range": "540",
        "cl_capfps": "true", "vid_maxfps": "0", "vid_vsync": "false",
        "r_drawplayersprites": "true", "crosshair": "0", "screenblocks": "12",
        "con_notifylines": "0", "show_messages": "false", "screenshot_type": "png",
        "screenshot_quiet": "true",
    }
    settings.update(changes)
    packages = [path for path in args.packages if path.name not in omit]
    engine_command = [str(args.engine), "-iwad", str(args.iwad), "-file", *map(str, packages), str(packet),
        "-stdout", "-nostartup", "-noautoload", "-noautoexec", "-nosound", "-nojoy", "-rngseed", "2003",
        "-config", str(ini), "-savedir", str(work), "-window", "-width", "640", "-height", "480",
        "-sdvkobserve", str(prefix), "-sdvkobservemode", observer_mode,
        "-sdvkobservecache", str(cache), "-sdvkobservewarmup", "4", "-sdvkobserveframes", "4",
        "-sdvkobservequit"]
    engine_command += ["-playclassicinput", str(demo)] if startup == "classic-input" else ["+map", "MAP01"]
    if observer_mode == "state":
        engine_command.append("-sdvkobservepngs")
    for name, value in settings.items():
        engine_command.extend(["+" + name, *(value if isinstance(value, list) else [value])])
    commands = folder / "stop-before-handler.gdb"
    commands.write_text("set pagination off\nset confirm off\nset print thread-events off\n"
        "set startup-with-shell on\nset debuginfod enabled off\nset follow-fork-mode parent\n"
        f"set exec-wrapper {args.stdbuf} -oL -eL\n"
        "handle SIGPIPE nostop noprint pass\nhandle SIGSEGV stop print nopass\n"
        "handle SIGABRT stop print nopass\nstart\n"
        'printf "\\nD2K3_GDB_STARTUP_READY\\n"\ncontinue\n'
        'printf "\\nD2K3_GDB_INFERIOR_STOP\\n"\ninfo program\nbt 32\n'
        "thread apply all bt 16\ninfo registers\nx/12i $pc-12\ninfo proc mappings\nquit\n", encoding="ascii")
    command = [args.gdb, "--quiet", "--batch", "-x", str(commands), "--args", *engine_command]
    (folder / "invocation.json").write_text(json.dumps({"arguments": command, "cwd": str(folder),
        "renderer_source_sha": args.source_sha, "observer_mode": observer_mode,
        "input_sha256": sha256(demo) if startup == "classic-input" else None,
        "fixture_sha256": sha256(packet), "changes": changes,
        "startup": startup, "omitted_packages": list(omit), "core_validation_requested": validation,
        "package_sha256": {path.name: sha256(path) for path in packages}}, indent=2) + "\n")
    environment = args.environment.copy()
    if validation:
        environment["VK_INSTANCE_LAYERS"] = "VK_LAYER_KHRONOS_validation"
    started, timed_out = time.monotonic(), False
    with (folder / "gdb.log").open("wb") as stream:
        process = subprocess.Popen(command, cwd=folder, env=environment, stdout=stream,
                                   stderr=subprocess.STDOUT, start_new_session=True)
        try:
            process.wait(timeout=60 if args.control_set == "lazy" else 100)
        except subprocess.TimeoutExpired:
            timed_out = True
        finally:
            retire_group(process)
    elapsed = time.monotonic() - started
    log = (folder / "gdb.log").read_text(encoding="utf-8", errors="replace")
    native_identity = ("Commit: " + args.source_sha in log and "Working tree: clean" in log
                       and "Vulkan device: llvmpipe" in log and "Vulkan device type: cpu" in log)
    fault = re.search(r"(?:Program|Thread [^\n]+) received signal (SIG\w+)", log)
    raw_path = prefix.with_suffix(".renderer.json")
    observed = None
    if raw_path.is_file():
        raw = json.loads(raw_path.read_text())
        build = raw["build"]
        require(build["commit"] == args.source_sha and build["working_tree"] == "clean"
                and build["vulkan"]["device_type"] == 4 and not build["vulkan"]["ray_query_enabled"],
                "Debugger replay produced unexpected renderer identity")
        observed = {key: raw[key] for key in ("status", "observed_frames", "dropped_records")}
    backtrace = re.findall(r"^#\d+[^\n]*", log, flags=re.MULTILINE)
    startup_ready = "D2K3_GDB_STARTUP_READY" in log
    debugger_stop = bool(startup_ready and fault and "D2K3_GDB_INFERIOR_STOP" in log and backtrace)
    engine_fatal = "*** Fatal Error ***" in log and "signal 11" in log
    validation_errors = [line for line in log.splitlines() if re.search(
        r"VUID-[A-Za-z0-9_-]+|SYNC-HAZARD-[A-Z_]+|Validation Error|\[vulkan error\]", line, re.I)]
    completed = (startup_ready and observed and observed["status"] == "COLLECTED_PENDING_VALIDATION"
                 and observed["observed_frames"] == 4 and observed["dropped_records"] == 0)
    result = {"status": "TIMEOUT" if timed_out else "STOPPED_" + fault[1] if debugger_stop else
                        "COMPLETED_4_FRAMES" if completed else
                        "ENGINE_FATAL_WITHOUT_DEBUGGER_STACK" if engine_fatal else "INCOMPLETE",
        "native_identity_verified": native_identity, "gdb_returncode": process.returncode,
        "debugger_reached_main": startup_ready,
        "debugger_stop_with_backtrace": debugger_stop, "backtrace_lines": len(backtrace),
        "engine_reported_sigsegv": engine_fatal,
        "startup": startup, "omitted_packages": list(omit),
        "core_validation": {"requested": validation,
            "active": "VK_LAYER_KHRONOS_validation enabled; debug messenger active" in log,
            "error_line_count": len(validation_errors), "first_error_lines": validation_errors[:32]},
        "elapsed_seconds": elapsed, "observation": observed, "changes": changes,
        "observer_mode": observer_mode, "log": label + "/gdb.log"}
    (folder / "result.json").write_text(json.dumps(result, indent=2) + "\n")
    print(label, result["status"], flush=True)
    for line in backtrace[:12]:
        print(line, flush=True)
    if validation:
        print("Core validation", json.dumps(result["core_validation"]), flush=True)
    if not debugger_stop and not completed:
        print("\n".join(log.splitlines()[-24:]), flush=True)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("engine", "iwad", "addons", "out"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--source-sha", required=True)
    parser.add_argument("--require-software", action="store_true")
    parser.add_argument("--control-set", choices=("historical", "lazy"), default="historical",
                        help="Keep the retained historical controls or isolate material/startup acquisition")
    args = parser.parse_args()
    require(args.require_software, "Physical GPU replay is not authorized by this diagnostic")
    require(re.fullmatch(r"[0-9a-f]{40}", args.source_sha), "An exact renderer source SHA is required")
    for name in ("engine", "iwad", "addons", "out"):
        setattr(args, name, getattr(args, name).resolve())
    require(not args.out.exists(), "Use a fresh diagnostic directory; preserve adverse evidence")
    require((args.engine.parent / "source-sha").read_text().strip() == args.source_sha, "Runtime package source mismatch")
    require(sha256(args.iwad) == original.IWAD_SHA256, "Unsupported original input")
    args.packages = [args.addons / name for name in ("Local-Flashlight.pk3", "DoomII-NormalPBR.pk3",
                     "DoomII-SpritePBR.pk3", "DoomII-Emitter-Lighting.pk3")]
    require(all(path.is_file() for path in args.packages), "Missing source-derived material packages")
    args.gdb = shutil.which("gdb")
    require(args.gdb, "External gdb is required")
    args.stdbuf = shutil.which("stdbuf")
    require(args.stdbuf, "Line-buffered inferior output requires stdbuf")
    args.environment, software = software_environment()
    args.environment["LP_NUM_THREADS"] = "2"
    require(args.environment.get("DISPLAY"), "Run this bounded debugger driver under xvfb-run")
    args.out.mkdir(parents=True)
    harness_sha = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=SHOWCASE, text=True).strip()
    report = {"status": "INCOMPLETE", "physical_gpu_acceptance": False,
        "renderer_source_sha": args.source_sha, "harness_source_sha": harness_sha,
        "control_set": args.control_set, "case_timeout_seconds": 60 if args.control_set == "lazy" else 100,
        "harness_sha256": sha256(Path(__file__)), "fixture_source_sha256": sha256(Path(original.__file__)),
        "engine_sha256": sha256(args.engine), "iwad_sha256": sha256(args.iwad),
        "package_sha256": {path.name: sha256(path) for path in args.packages}, "software": software,
        "scope": "Old exact-source renderer under external debugger; diagnostic controls, not current-source qualification",
        "cases": {}}
    try:
        pose = original.spawn_pose(original.map_lumps(original.wad_directory(args.iwad.read_bytes()), "MAP01"))
        cases = (("state-depth-weapon", {}, "state", {}),
                 ("state-depth-hidden", {"r_drawplayersprites": "false"}, "state", {}),
                 ("state-off-weapon", {"gl_shadow_puppets": "0"}, "state", {}),
                 ("timing-depth-weapon", {}, "timing", {}),
                 ("state-depth-sector-weapon", {"gl_viewmodel_lighting": "1"}, "state", {}))
        if args.control_set == "lazy":
            cases = (("lazy-baseline", {}, "state", {}),
                     ("lazy-no-world-pbr", {}, "state", {"omit": ("DoomII-NormalPBR.pk3",)}),
                     ("lazy-no-sprite-pbr", {}, "state", {"omit": ("DoomII-SpritePBR.pk3",)}),
                     ("lazy-no-pbr", {}, "state", {"omit": ("DoomII-NormalPBR.pk3", "DoomII-SpritePBR.pk3")}),
                     ("lazy-relief-off", {"gl_world_relief": "false", "gl_sprite_lighting_relief": "false"}, "state", {}),
                     ("lazy-sync-textures", {"gl_async_textures": "false"}, "state", {}),
                     ("ordinary-map-startup", {}, "state", {"startup": "ordinary-map"}),
                     ("lazy-core-validation", {}, "state", {"validation": True}))
        with TemporaryDirectory(prefix="doom2oo3-crash-input-", dir=args.out.parent) as temporary:
            for label, changes, mode, options in cases:
                try:
                    report["cases"][label] = run_case(args, label, changes, mode, pose, Path(temporary), **options)
                except Exception as error:
                    report["cases"][label] = {"status": "DRIVER_ERROR", "error": str(error)}
                (args.out / "report.json").write_text(json.dumps(report, indent=2) + "\n")
        require(all(case.get("native_identity_verified") for case in report["cases"].values()),
                "One or more debugger subruns did not establish the expected CPU renderer identity")
        require(all(not case["core_validation"]["requested"] or case["core_validation"]["active"]
                    for case in report["cases"].values()),
                "The requested core validation control did not confirm an active Khronos layer and messenger")
        require(all(case["status"] == "COMPLETED_4_FRAMES" or
                    (case["status"] in ("STOPPED_SIGSEGV", "STOPPED_SIGABRT")
                     and case.get("debugger_stop_with_backtrace"))
                    for case in report["cases"].values()),
                "One or more debugger subruns neither completed four frames nor retained a fault stack")
        report["status"] = "COLLECTED_DIAGNOSTIC_ONLY"
    finally:
        report["files"] = {path.relative_to(args.out).as_posix(): sha256(path)
                           for path in sorted(args.out.rglob("*")) if path.is_file() and path.name != "report.json"}
        (args.out / "report.json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main()
