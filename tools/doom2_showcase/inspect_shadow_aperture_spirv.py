"""Inspect the bundled compiler's actual shadow-helper SPIR-V cache entries.

This is a read-only analysis of an already completed software-Vulkan capture.
It does not launch a renderer or infer physical-driver instructions or speed.
"""

from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import struct


SHADER_LUMP = "shaders/scene/shadowpuppet_depth.glsl"
HELPERS = ("ShadowPuppetDepthVisibility", "PuppetNearestDepth", "PuppetDiskVisibility")
TRANSCENDENTALS = {13: "Sin", 14: "Cos", 31: "Sqrt"}
MAX_CACHE_BYTES = 64 * 1024 * 1024


def require(condition, message):
    if not condition:
        raise ValueError(message)


class Reader:
    def __init__(self, data):
        self.data = memoryview(data)
        self.offset = 0

    def take(self, size):
        require(0 <= size <= len(self.data) - self.offset, "Truncated shader cache")
        result = self.data[self.offset:self.offset + size]
        self.offset += size
        return result

    def integer(self, size=4):
        return int.from_bytes(self.take(size), "little")

    def string(self):
        size = self.integer()
        require(size <= 4096, "Oversized shader-cache string")
        return bytes(self.take(size)).decode("utf-8")


def cache_entries(data):
    require(len(data) <= MAX_CACHE_BYTES, "Shader cache exceeds the analysis bound")
    reader = Reader(data)
    require(bytes(reader.take(11)) == b"shadercache" and reader.integer() == 2,
            "Expected native little-endian shadercache version 2")
    count = reader.integer()
    require(0 < count <= 16384, "Invalid shader-cache entry count")
    for _ in range(count):
        key = reader.string()
        last_used = reader.integer(8)
        code = reader.take(reader.integer() * 4)
        include_count = reader.integer()
        require(include_count <= 1024, "Oversized shader-cache include list")
        includes = []
        for _ in range(include_count):
            name = reader.string()
            private = reader.integer(1)
            require(private in (0, 1), "Invalid shader-cache include type")
            includes.append({"name": name, "private": bool(private), "sha1": reader.string()})
        yield {"key": key, "last_used": last_used, "code": code, "includes": includes}
    require(reader.offset == len(reader.data), "Unparsed shader-cache trailing bytes")


def spirv_functions(code):
    require(len(code) >= 20 and len(code) % 4 == 0, "Invalid SPIR-V word extent")
    word = lambda index: struct.unpack_from("<I", code, index * 4)[0]
    require(word(0) == 0x07230203, "Expected little-endian SPIR-V magic")
    names, imports, functions = {}, {}, {}
    current = None
    position = 5
    while position < len(code) // 4:
        instruction = word(position)
        size, opcode = instruction >> 16, instruction & 0xffff
        require(size > 0 and position + size <= len(code) // 4, "Truncated SPIR-V instruction")
        operands = [word(position + index) for index in range(1, size)]
        if opcode in (5, 11):  # OpName, OpExtInstImport
            require(size >= 3, "Invalid SPIR-V name/import")
            raw = bytes(code[(position + 2) * 4:(position + size) * 4])
            require(b"\0" in raw, "Unterminated SPIR-V name/import")
            value = raw.split(b"\0", 1)[0].decode("utf-8")
            (names if opcode == 5 else imports)[operands[0]] = value
        if opcode == 54:  # OpFunction
            require(size == 5 and current is None, "Invalid SPIR-V function start")
            current = operands[1]
            require(current not in functions, "Repeated SPIR-V function ID")
            functions[current] = {"opcodes": Counter(), "extensions": Counter(), "calls": Counter()}
        if current is not None:
            function = functions[current]
            function["opcodes"][opcode] += 1
            if opcode == 12:  # OpExtInst
                require(size >= 5, "Invalid SPIR-V extended instruction")
                function["extensions"][(operands[2], operands[3])] += 1
            if opcode == 57:  # OpFunctionCall
                require(size >= 4, "Invalid SPIR-V function call")
                function["calls"][operands[2]] += 1
        if opcode == 56:  # OpFunctionEnd
            require(size == 1 and current is not None, "Invalid SPIR-V function end")
            current = None
        position += size
    require(current is None, "Unterminated SPIR-V function")
    result = {}
    for identifier, function in functions.items():
        name = names.get(identifier, "").split("(", 1)[0]
        if name not in HELPERS:
            continue
        require(name not in result, "Ambiguous shadow-helper function overload")
        extensions = function["extensions"]
        result[name] = {
            "transcendentals": {label: sum(count for (owner, op), count in extensions.items()
                                           if imports.get(owner) == "GLSL.std.450" and op == number)
                                for number, label in TRANSCENDENTALS.items()},
            "loop_merges": function["opcodes"][246],
            "image_gathers": function["opcodes"][96],
            "image_fetches": function["opcodes"][95],
            "helper_call_sites": {helper: sum(count for callee, count in function["calls"].items()
                                              if names.get(callee, "").split("(", 1)[0] == helper)
                                  for helper in HELPERS},
        }
    return result


def inspect(cache, shader, observation, source_sha):
    require(re.fullmatch(r"[0-9a-f]{40}", source_sha) is not None, "Expected full source commit")
    raw = json.loads(observation.read_text(encoding="utf-8"))
    build = raw["build"]
    require(raw["status"] == "COLLECTED_PENDING_VALIDATION" and raw["observed_frames"] > 0 and
            raw["dropped_records"] == 0 and build["commit"] == source_sha and
            build["working_tree"] == "clean" and build["backend"] == "vulkan" and
            build["vulkan"]["device_type"] == 4 and not build["vulkan"]["ray_query_enabled"],
            "Expected complete clean exact-source software-Vulkan observation")
    observed_cache = build["application_cache"]
    require(observed_cache["available"] and Path(observed_cache["path"]).resolve() == cache.parent.resolve() and
            cache.name == "shadercache.zdsc", "Cache does not belong to the isolated native observation")
    require(cache.stat().st_size <= MAX_CACHE_BYTES, "Shader cache exceeds the analysis bound")
    data = cache.read_bytes()
    source = shader.read_bytes()
    source_hash = hashlib.sha1(source).hexdigest()
    entries, candidates, modules = 0, 0, []
    for entry in cache_entries(data):
        entries += 1
        includes = [item for item in entry["includes"] if item["name"] == SHADER_LUMP]
        if not includes:
            continue
        candidates += 1
        require(all(item["private"] and item["sha1"] == source_hash for item in includes),
                "Cached shadow helper does not match the inspected production GLSL")
        functions = spirv_functions(entry["code"])
        if "ShadowPuppetDepthVisibility" not in functions:
            continue
        modules.append({"cache_key": entry["key"], "spirv_bytes": len(entry["code"]),
                        "spirv_sha256": hashlib.sha256(entry["code"]).hexdigest(), "functions": functions})
    require(modules, "No compiled ShadowPuppetDepthVisibility function in the native cache")
    return {
        "schema": 1, "status": "PASS_COMPILER_INSPECTION_ONLY", "source_sha": source_sha,
        "cache_sha256": hashlib.sha256(data).hexdigest(),
        "observation_sha256": hashlib.sha256(observation.read_bytes()).hexdigest(),
        "production_shader": SHADER_LUMP, "production_shader_sha1": source_hash,
        "cache_entries": entries, "entries_including_helper": candidates,
        "modules_with_compiled_helper": len(modules), "modules": modules,
        "count_scope": "Static instructions/call sites inside named functions in production bundled-compiler SPIR-V",
        "limits": ["SPIR-V instructions may be transformed by the final device driver",
                   "Static operation counts are not frame-time or physical-GPU performance measurements",
                   "Compiled function presence alone does not prove every branch executed"],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("cache", "shader", "observation", "out"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--source-sha", required=True)
    args = parser.parse_args()
    require(not args.out.exists(), "Analysis output must be a new file")
    report = {"status": "INCOMPLETE", "source_sha": args.source_sha}
    try:
        report = inspect(args.cache.resolve(), args.shader.resolve(), args.observation.resolve(), args.source_sha)
    except (OSError, ValueError, KeyError) as error:
        report["error"] = str(error)
        raise
    finally:
        args.out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
