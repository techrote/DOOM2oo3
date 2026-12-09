"""Bounded PE32+ import audit for the native portable Windows runtime.

Read normal and delay imports directly; never search PATH or a build worker's
System32 for redistributables. PE layout reference:
https://learn.microsoft.com/en-us/windows/win32/debug/pe-format
"""
from __future__ import annotations
from pathlib import Path
import re
import struct

# Windows 10/11 system components. MSVC's redistributable DLLs intentionally do
# not appear here: they must be app-local if a future build imports them.
# wsock32 is the system Winsock compatibility shim explicitly linked by this
# engine: learn.microsoft.com/windows/win32/winsock/windows-sockets-compatibility-issues-2
WINDOWS_SYSTEM_DLLS = frozenset("""
advapi32.dll avrt.dll bcrypt.dll bcryptprimitives.dll cabinet.dll cfgmgr32.dll
comctl32.dll comdlg32.dll crypt32.dll cryptbase.dll cryptsp.dll dbghelp.dll
dinput8.dll dwmapi.dll dxgi.dll d3d11.dll d3d12.dll dsound.dll gdi32.dll
hid.dll imm32.dll iphlpapi.dll kernel32.dll kernelbase.dll mpr.dll msvcrt.dll
mswsock.dll ncrypt.dll netapi32.dll normaliz.dll ntdll.dll ole32.dll oleacc.dll
oleaut32.dll opengl32.dll powrprof.dll propsys.dll psapi.dll rpcrt4.dll
secur32.dll setupapi.dll shell32.dll shlwapi.dll synchronization.dll
ucrtbase.dll user32.dll userenv.dll usp10.dll uxtheme.dll version.dll
winhttp.dll wininet.dll winmm.dll winspool.drv wintrust.dll wldap32.dll
ws2_32.dll wsock32.dll wtsapi32.dll xinput1_4.dll
""".split())


def pe_imports(path: Path) -> dict[str, list[str]]:
    """Read x64 import names, rejecting malformed and unbacked RVA ranges."""
    data = path.read_bytes()

    def fields(fmt: str, offset: int):
        if offset < 0 or offset + struct.calcsize(fmt) > len(data):
            raise ValueError(f"Truncated PE structure in {path.name}")
        return struct.unpack_from(fmt, data, offset)

    if len(data) < 64 or data[:2] != b"MZ":
        raise ValueError(f"Invalid DOS header in {path.name}")
    pe = fields("<I", 60)[0]
    if pe < 64 or data[pe:pe + 4] != b"PE\0\0":
        raise ValueError(f"Invalid PE signature in {path.name}")
    machine, count = fields("<HH", pe + 4)
    optional_size = fields("<H", pe + 20)[0]
    optional = pe + 24
    if machine != 0x8664 or fields("<H", optional)[0] != 0x20B:
        raise ValueError(f"Expected x64 PE32+ imports in {path.name}")
    if not 1 <= count <= 96 or optional_size < 112:
        raise ValueError(f"Invalid PE section/optional header in {path.name}")
    directories = fields("<I", optional + 108)[0]
    if directories > 16 or 112 + directories * 8 > optional_size:
        raise ValueError(f"Invalid PE data directories in {path.name}")
    image_base = fields("<Q", optional + 24)[0]
    header_size = fields("<I", optional + 60)[0]
    sections = []
    for index in range(count):
        section = optional + optional_size + index * 40
        fields("<40s", section)
        virtual_size, rva, raw_size, raw = fields("<IIII", section + 8)
        if raw_size and raw + raw_size > len(data):
            raise ValueError(f"Truncated PE section in {path.name}")
        sections.append((rva, max(virtual_size, raw_size), raw, raw_size))

    def locate(rva: int, size: int) -> int:
        if rva < 0 or size < 0:
            raise ValueError(f"Invalid import RVA in {path.name}")
        if rva < header_size and rva + size <= min(header_size, len(data)):
            return rva
        for start, extent, raw, raw_size in sections:
            delta = rva - start
            if 0 <= delta < extent and delta + size <= raw_size:
                return raw + delta
        raise ValueError(f"Unbacked import RVA in {path.name}: {rva:#x}")

    def dll_name(rva: int) -> str:
        name = bytearray()
        for offset in range(256):
            value = data[locate(rva + offset, 1)]
            if value == 0:
                break
            name.append(value)
        else:
            raise ValueError(f"Unterminated DLL name in {path.name}")
        try:
            result = name.decode("ascii").lower()
        except UnicodeDecodeError as error:
            raise ValueError(f"Non-ASCII DLL name in {path.name}") from error
        if not re.fullmatch(r"[a-z0-9_.-]+\.(dll|drv)", result):
            raise ValueError(f"Invalid DLL import name in {path.name}: {result!r}")
        return result

    output = {}
    for label, directory, width in (("normal", 1, 20), ("delay", 13, 32)):
        names = set()
        if directory < directories:
            start, size = fields("<II", optional + 112 + directory * 8)
            if bool(start) != bool(size):
                raise ValueError(f"Incomplete {label} import directory in {path.name}")
            if start:
                if not width <= size <= 16 * 1024 * 1024:
                    raise ValueError(f"Invalid {label} import size in {path.name}")
                for index in range(min(size // width, 4096)):
                    record = fields("<" + "I" * (width // 4), locate(start + index * width, width))
                    if not any(record):
                        break
                    name_rva = record[3] if label == "normal" else record[1]
                    if label == "delay":
                        if record[0] & ~1:
                            raise ValueError(f"Unsupported delay import attributes in {path.name}")
                        if not record[0] & 1:
                            name_rva -= image_base
                    names.add(dll_name(name_rva))
                else:
                    raise ValueError(f"Unterminated {label} import table in {path.name}")
        output[label] = sorted(names)
    return output


def audit_native_runtime(paths: dict[str, Path]) -> dict:
    """Every non-system import must resolve within this runtime directory."""
    native = {name.lower(): path for name, path in paths.items()
              if path.suffix.lower() in (".exe", ".dll")}
    if len(native) != sum(path.suffix.lower() in (".exe", ".dll") for path in paths.values()):
        raise ValueError("Duplicate native runtime names differ only by case")
    records = {}
    missing = []
    for name, path in sorted(native.items()):
        imports = pe_imports(path)
        resolution = {}
        for dependency in sorted(set(imports["normal"] + imports["delay"])):
            if dependency in native:
                resolution[dependency] = "app-local"
            elif dependency in WINDOWS_SYSTEM_DLLS or re.fullmatch(r"(?:api|ext)-ms-[a-z0-9-]+\.dll", dependency):
                resolution[dependency] = "Windows system"
            else:
                missing.append(f"{name} -> {dependency}")
        records[name] = {**imports, "resolution": resolution}
    if missing:
        raise ValueError("Missing app-local native DLL dependencies (PATH and generator _internal do not count): "
                         + "; ".join(missing))
    return {"format": 1, "status": "PASS", "architecture": "x86_64",
            "scope": "native engine/tool and every packaged native runtime DLL; normal and delay imports",
            "host_PATH_used": False, "generator_internal_used": False,
            "dynamic_LoadLibrary_dependencies": "not represented by PE imports; Vulkan driver remains a host requirement",
            "binaries": records}


def audit_frozen_msvc(root: Path) -> dict:
    """Check MSVC dependencies against PyInstaller's actual application folders.

    The bootloader's imports must resolve before it can establish _internal as
    its DLL directory. Python extension modules can also use that directory.
    """
    root = root.resolve()
    binaries = [p for p in sorted(root.rglob("*")) if p.is_file()
                and p.suffix.lower() in (".exe", ".dll", ".pyd")]
    index = {p.relative_to(root).as_posix().lower(): p for p in binaries}
    dependencies = {}
    missing = []
    family = re.compile(r"(?:vcruntime|msvcp|msvcr|concrt|vcomp)\d[a-z0-9_]*\.dll")
    for binary in binaries:
        imports = pe_imports(binary)
        required = sorted(name for name in set(imports["normal"] + imports["delay"]) if family.fullmatch(name))
        resolved = {}
        for name in required:
            directories = [binary.parent]
            if binary.suffix.lower() != ".exe":
                directories.append(root / "_internal")
            match = next((index.get((directory / name).relative_to(root).as_posix().lower())
                          for directory in directories
                          if (directory / name).relative_to(root).as_posix().lower() in index), None)
            if match is None:
                missing.append(f"{binary.relative_to(root).as_posix()} -> {name}")
            else:
                resolved[name] = match.relative_to(root).as_posix()
        if required:
            dependencies[binary.relative_to(root).as_posix()] = resolved
    if not binaries:
        raise ValueError("Frozen material tool contains no native files")
    if missing:
        raise ValueError("Missing bundled frozen-tool MSVC dependencies (worker System32 does not count): "
                         + "; ".join(missing))
    return {"status": "PASS", "checked_native_files": len(binaries),
            "scope": "MSVC-family normal/delay imports in every frozen EXE, DLL and PYD",
            "worker_System32_or_PATH_used": False, "dependencies": dependencies}
