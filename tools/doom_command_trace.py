#!/usr/bin/env python3
"""Compare Doom command traces and emit a vanilla Doom v1.9 demo from one."""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any


SCHEMA = "doom-command-trace"
VERSION = 1
DEFAULT_STATE_FIELDS = (
    "position16_16,momentum16_16,angleBam,health,playerState,kills,items,secrets,readyWeapon"
)
CLASSIC_BUTTONS = 0x03  # attack and use
CLASSIC_CHANGE = 0x04
CLASSIC_EXTRA_WEAPON = 0x40
DEM_INVUSE = 19


class TraceError(ValueError):
    pass


@dataclass
class TraceDocument:
    path: Path
    header: dict[str, Any]
    tics: list[dict[str, Any]]
    ended: bool
    truncated: bool = False


@dataclass
class ConversionStats:
    tics: int = 0
    quantized_yaw_tics: int = 0
    ignored_button_mask: int = 0
    ignored_pitch_limit_commands: int = 0


def read_trace(path: str | Path) -> TraceDocument:
    trace_path = Path(path)
    try:
        with trace_path.open("r", encoding="utf-8") as stream:
            raw_lines = stream.readlines()
            lines = enumerate(raw_lines, 1)
            first_line, first_text = next(lines, (0, ""))
            if not first_text:
                raise TraceError(f"{trace_path}: empty trace")
            try:
                header = json.loads(first_text)
            except json.JSONDecodeError as exc:
                raise TraceError(f"{trace_path}:{first_line}: invalid JSON: {exc}") from exc
            if not isinstance(header, dict) or header.get("type") != "header":
                raise TraceError(f"{trace_path}:{first_line}: first record must be a header")
            if header.get("schema") != SCHEMA or header.get("version") != VERSION:
                raise TraceError(f"{trace_path}:{first_line}: unsupported trace schema or version")

            tics: list[dict[str, Any]] = []
            ended = False
            truncated = False
            for line_number, text in lines:
                if not text.strip():
                    continue
                try:
                    record = json.loads(text)
                except json.JSONDecodeError as exc:
                    if line_number == len(raw_lines) and not text.endswith(("\n", "\r")):
                        # A process stopped mid-write; keep the complete prefix and mark it incomplete.
                        truncated = True
                        break
                    raise TraceError(f"{trace_path}:{line_number}: invalid JSON: {exc}") from exc
                if not isinstance(record, dict):
                    raise TraceError(f"{trace_path}:{line_number}: trace record must be an object")
                if record.get("type") == "tic":
                    if ended:
                        raise TraceError(f"{trace_path}:{line_number}: tic follows end record")
                    if record.get("tic") != len(tics):
                        raise TraceError(
                            f"{trace_path}:{line_number}: expected tic {len(tics)}, got {record.get('tic')!r}"
                        )
                    if not isinstance(record.get("cmd"), dict) or not isinstance(record.get("state"), dict):
                        raise TraceError(f"{trace_path}:{line_number}: tic requires cmd and state objects")
                    tics.append(record)
                elif record.get("type") == "end":
                    if ended:
                        raise TraceError(f"{trace_path}:{line_number}: duplicate end record")
                    if record.get("tics") != len(tics):
                        raise TraceError(f"{trace_path}:{line_number}: end tic count does not match trace")
                    ended = True
                else:
                    raise TraceError(f"{trace_path}:{line_number}: unknown record type {record.get('type')!r}")
    except OSError as exc:
        raise TraceError(f"cannot read trace {trace_path}: {exc}") from exc
    if not tics:
        raise TraceError(f"{trace_path}: trace contains no gameplay tics")
    return TraceDocument(trace_path, header, tics, ended, truncated)


def _differences(left: Any, right: Any, prefix: str = "") -> list[str]:
    if isinstance(left, dict) and isinstance(right, dict):
        differences: list[str] = []
        for key in sorted(set(left) | set(right)):
            name = f"{prefix}.{key}" if prefix else key
            if key not in left:
                differences.append(f"{name}: absent on left, right={right[key]!r}")
            elif key not in right:
                differences.append(f"{name}: left={left[key]!r}, absent on right")
            else:
                differences.extend(_differences(left[key], right[key], name))
        return differences
    if left != right:
        return [f"{prefix}: {left!r} != {right!r}"]
    return []


def _serialized_command(record: dict[str, Any]) -> Any:
    projection = record.get("vanillaCmd")
    if projection is None:
        return record["cmd"]
    if not isinstance(projection, dict):
        return projection
    # These fields encode the actual short-tic input. yawQuantized and
    # representable describe the conversion, not bytes in the demo.
    fields = ("forward", "side", "angleturn", "buttons", "classicWeapon")
    return {field: projection[field] for field in fields if field in projection}


def compare_traces(left: TraceDocument, right: TraceDocument, state_fields: tuple[str, ...]) -> tuple[int | None, list[str], int | None, list[str]]:
    first_command_tic: int | None = None
    first_command_diffs: list[str] = []
    first_state_tic: int | None = None
    first_state_diffs: list[str] = []

    for tic_index, (left_tic, right_tic) in enumerate(zip(left.tics, right.tics)):
        if first_command_tic is None:
            left_command = _serialized_command(left_tic)
            right_command = _serialized_command(right_tic)
            diffs = _differences(left_command, right_command, "vanillaCmd")
            if diffs:
                first_command_tic = tic_index
                first_command_diffs = diffs
        if first_state_tic is None:
            state_diffs: list[str] = []
            if left_tic.get("map") != right_tic.get("map"):
                state_diffs.append(f"map: {left_tic.get('map')!r} != {right_tic.get('map')!r}")
            for field in state_fields:
                left_has = field in left_tic["state"]
                right_has = field in right_tic["state"]
                if not left_has or not right_has:
                    if left_has != right_has:
                        state_diffs.append(f"state.{field}: missing from {'right' if left_has else 'left'} trace")
                    continue
                state_diffs.extend(_differences(left_tic["state"][field], right_tic["state"][field], f"state.{field}"))
            if state_diffs:
                first_state_tic = tic_index
                first_state_diffs = state_diffs

    if len(left.tics) != len(right.tics):
        shorter = min(len(left.tics), len(right.tics))
        if first_state_tic is None:
            first_state_tic = shorter
            first_state_diffs = [f"trace lengths differ: {len(left.tics)} != {len(right.tics)}"]

    return first_command_tic, first_command_diffs, first_state_tic, first_state_diffs


def _metadata_differences(left: dict[str, Any], right: dict[str, Any]) -> list[str]:
    fields = (
        "map", "skill", "deathmatch", "respawn", "fast", "noMonsters",
        "playerCount", "consolePlayer", "ticrate", "ticdup", "rngSeed", "startGameTic",
    )
    return [
        f"{field}: {left[field]!r} != {right[field]!r}"
        for field in fields
        if field in left and field in right and left[field] != right[field]
    ]


def _classic_map(map_name: Any) -> tuple[int, int]:
    if not isinstance(map_name, str):
        raise TraceError("trace header has no map name")
    doom2 = re.fullmatch(r"MAP(\d{2})", map_name, flags=re.IGNORECASE)
    if doom2:
        map_number = int(doom2.group(1))
        if not 1 <= map_number <= 32:
            raise TraceError(f"unsupported Doom II map name {map_name!r}")
        return 1, map_number
    doom1 = re.fullmatch(r"E([1-4])M([1-9])", map_name, flags=re.IGNORECASE)
    if doom1:
        return int(doom1.group(1)), int(doom1.group(2))
    raise TraceError(f"unsupported classic Doom map name {map_name!r}")


def _signed_byte(value: int, field: str, tic: int) -> int:
    if not isinstance(value, int) or not -128 <= value <= 127:
        raise TraceError(f"tic {tic}: {field}={value!r} is outside the classic signed-byte range")
    return value & 0xFF


def _raw_specials(record: dict[str, Any], weapon: int | None, tic: int) -> bool:
    raw = record.get("specials", "")
    if not isinstance(raw, str) or len(raw) % 2:
        raise TraceError(f"tic {tic}: malformed special-command hex")
    try:
        data = bytes.fromhex(raw)
    except ValueError as exc:
        raise TraceError(f"tic {tic}: malformed special-command hex") from exc
    if not data:
        return False
    # Doom2OO3 announces pitch limits at level start. Vanilla has no freelook
    # state, so this exact setting command has no classic simulation effect.
    if len(data) == 3 and data[0] == 63:
        return True
    if len(data) == 5 and data[0] == DEM_INVUSE and weapon is not None:
        return False
    raise TraceError(f"tic {tic}: special commands are preserved in the trace but cannot be represented in a vanilla demo")


def trace_to_v109(trace: TraceDocument) -> tuple[bytes, ConversionStats]:
    header = trace.header
    if header.get("playerCount") != 1 or header.get("consolePlayer") != 0 or header.get("deathmatch") != 0:
        raise TraceError("vanilla output supports single-player traces with player zero only")
    skill = header.get("skill")
    if not isinstance(skill, int) or not 0 <= skill <= 4:
        raise TraceError("trace skill must be the vanilla 0..4 value")
    episode, map_number = _classic_map(header.get("map"))
    for flag in ("respawn", "fast", "noMonsters"):
        if not isinstance(header.get(flag), bool):
            raise TraceError(f"trace header is missing boolean {flag!r}")

    # Vanilla Doom 1.9: version, skill, episode, map, deathmatch, flags,
    # console player, then the four player-in-game bytes.
    demo = bytearray((109, skill, episode, map_number, 0,
                      int(header["respawn"]), int(header["fast"]), int(header["noMonsters"]),
                      0, 1, 0, 0, 0))
    stats = ConversionStats()
    for tic_index, record in enumerate(trace.tics):
        cmd = record["cmd"]
        for field in ("forwardmove", "sidemove", "upmove", "yaw", "pitch", "roll", "buttons"):
            if not isinstance(cmd.get(field), int):
                raise TraceError(f"tic {tic_index}: command is missing integer {field!r}")
        if cmd["upmove"] or cmd["pitch"] or cmd["roll"]:
            raise TraceError(f"tic {tic_index}: vertical movement, pitch, and roll are not representable in vanilla Doom")
        # These command bits change simulation behavior and have no vanilla equivalent.
        if cmd["buttons"] & 0xFC:
            raise TraceError(f"tic {tic_index}: jump/crouch/turn180/alternate-fire/zoom/reload input is not representable")
        if cmd["buttons"] & ~0x03:
            stats.ignored_button_mask |= cmd["buttons"] & ~0x03

        vanilla = record.get("vanillaCmd")
        if vanilla is not None:
            if not isinstance(vanilla, dict) or vanilla.get("representable") is not True:
                raise TraceError(f"tic {tic_index}: command trace marks this input as not representable in vanilla Doom")
            forward_value = vanilla.get("forward")
            side_value = vanilla.get("side")
            angle_value = vanilla.get("angleturn")
            button_byte = vanilla.get("buttons")
            if not isinstance(forward_value, int) or not isinstance(side_value, int) or not isinstance(angle_value, int):
                raise TraceError(f"tic {tic_index}: malformed vanillaCmd movement or turn fields")
            if not isinstance(button_byte, int) or not 0 <= button_byte <= 0x7F:
                raise TraceError(f"tic {tic_index}: malformed vanillaCmd button byte")
            forward = _signed_byte(forward_value, "forwardmove", tic_index)
            side = _signed_byte(side_value, "sidemove", tic_index)
            angleturn = _signed_byte(angle_value, "angleturn", tic_index)
            weapon = vanilla.get("classicWeapon")
            if vanilla.get("yawQuantized"):
                stats.quantized_yaw_tics += 1
        else:
            forward_fixed = cmd["forwardmove"]
            side_fixed = cmd["sidemove"]
            if forward_fixed % 256 or side_fixed % 256:
                raise TraceError(f"tic {tic_index}: movement is not on the 8.8 vanilla input grid")
            forward = _signed_byte(forward_fixed // 256, "forwardmove", tic_index)
            side = _signed_byte(side_fixed // 256, "sidemove", tic_index)
            yaw = cmd["yaw"]
            if not -32768 <= yaw <= 32767:
                raise TraceError(f"tic {tic_index}: yaw is outside Doom2OO3's recorded 16-bit range")
            angleturn = (yaw >> 8) & 0xFF
            if yaw & 0xFF:
                stats.quantized_yaw_tics += 1
            weapon = cmd.get("classicWeapon")
            button_byte = cmd["buttons"] & CLASSIC_BUTTONS
            if weapon is not None:
                if weapon == 8:
                    button_byte |= CLASSIC_CHANGE | (2 << 3) | CLASSIC_EXTRA_WEAPON
                else:
                    button_byte |= CLASSIC_CHANGE | (weapon << 3)

        if weapon is not None and (not isinstance(weapon, int) or not 0 <= weapon <= 8):
            raise TraceError(f"tic {tic_index}: unsupported classic weapon selector {weapon!r}")
        weapon_class = cmd.get("weaponClass", "")
        if weapon_class and weapon is None:
            raise TraceError(f"tic {tic_index}: weapon {weapon_class!r} has no vanilla weapon mapping")
        if _raw_specials(record, weapon, tic_index):
            stats.ignored_pitch_limit_commands += 1
        demo.extend((forward, side, angleturn, button_byte))
        stats.tics += 1
    demo.append(0x80)
    return bytes(demo), stats


def compare_command(args: argparse.Namespace) -> int:
    left = read_trace(args.left)
    right = read_trace(args.right)
    state_fields = tuple(field.strip() for field in args.state_fields.split(",") if field.strip())
    first_cmd, cmd_diffs, first_state, state_diffs = compare_traces(left, right, state_fields)

    print(f"Left:  {left.path} ({len(left.tics)} tics, {left.header.get('engine', 'unknown')}, {left.header.get('map', 'unknown')})")
    print(f"Right: {right.path} ({len(right.tics)} tics, {right.header.get('engine', 'unknown')}, {right.header.get('map', 'unknown')})")
    metadata_diffs = _metadata_differences(left.header, right.header)
    if metadata_diffs:
        print("Run metadata differs: " + "; ".join(metadata_diffs))
    if first_cmd is None:
        print("Serialized vanilla command bytes match across the shared tics.")
    else:
        print(f"First serialized vanilla-command divergence: tic {first_cmd}")
        for difference in cmd_diffs[:12]:
            print(f"  {difference}")
    if first_state is None:
        print("Selected gameplay state matches across the shared tics.")
    else:
        print(f"First state divergence: tic {first_state}")
        for difference in state_diffs[:12]:
            print(f"  {difference}")
    if not left.ended or not right.ended:
        print("At least one trace has no end record; treat the final tics as an incomplete capture.")
    diverged = first_cmd is not None or first_state is not None or metadata_diffs or len(left.tics) != len(right.tics)
    return 1 if diverged else 0


def convert_command(args: argparse.Namespace) -> int:
    trace = read_trace(args.trace)
    if not trace.ended and not args.allow_incomplete:
        raise TraceError("trace has no end record; stop it cleanly or pass --allow-incomplete")
    output_path = Path(args.output)
    if output_path.resolve() == trace.path.resolve():
        raise TraceError("output must be a separate file from the source trace")
    if output_path.exists() and not args.force:
        raise TraceError(f"output already exists: {output_path}; pass --force to replace it")
    demo, stats = trace_to_v109(trace)
    try:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_bytes(demo)
    except OSError as exc:
        raise TraceError(f"cannot write vanilla demo {output_path}: {exc}") from exc
    print(f"Wrote {output_path}: Doom v1.9 version-109 short-tic demo, {stats.tics} tics, {len(demo)} bytes.")
    if stats.quantized_yaw_tics:
        print(f"Quantized sub-byte yaw on {stats.quantized_yaw_tics} tics to vanilla short-tic precision.")
    if stats.ignored_button_mask:
        print(f"Dropped non-simulation Doom2OO3 button flags 0x{stats.ignored_button_mask:08x}; review the trace before claiming input equivalence.")
    if stats.ignored_pitch_limit_commands:
        print(f"Ignored {stats.ignored_pitch_limit_commands} Doom2OO3 pitch-limit setting commands; vanilla has no freelook setting.")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    compare = subparsers.add_parser("compare", help="find the first command and state divergence between traces")
    compare.add_argument("left")
    compare.add_argument("right")
    compare.add_argument("--state-fields", default=DEFAULT_STATE_FIELDS,
                         help=f"comma-separated state fields to compare (default: {DEFAULT_STATE_FIELDS})")
    compare.set_defaults(handler=compare_command)

    convert = subparsers.add_parser("to-v109", help="write a separate vanilla Doom v1.9 demo from a trace")
    convert.add_argument("trace")
    convert.add_argument("output")
    convert.add_argument("--allow-incomplete", action="store_true", help="convert a trace without a clean end record")
    convert.add_argument("--force", action="store_true", help="replace an existing output file")
    convert.set_defaults(handler=convert_command)

    args = parser.parse_args(argv)
    try:
        return args.handler(args)
    except TraceError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
