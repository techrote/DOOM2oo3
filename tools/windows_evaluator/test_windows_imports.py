"""Exercise normal/delay imports and app-local dependency closure without Windows."""
from pathlib import Path
import struct
import tempfile
import unittest
from windows_imports import audit_frozen_msvc, audit_native_runtime, pe_imports


def imported_pe(normal=(), delay=()):
    data = bytearray(0xA00)
    data[:2] = b"MZ"
    struct.pack_into("<I", data, 60, 0x80)
    data[0x80:0x84] = b"PE\0\0"
    struct.pack_into("<HH", data, 0x84, 0x8664, 1)
    struct.pack_into("<H", data, 0x94, 240)
    optional = 0x98
    struct.pack_into("<H", data, optional, 0x20B)
    struct.pack_into("<Q", data, optional + 24, 0x140000000)
    struct.pack_into("<I", data, optional + 60, 0x200)
    struct.pack_into("<I", data, optional + 108, 16)
    struct.pack_into("<IIII", data, optional + 240 + 8, 0x800, 0x1000, 0x800, 0x200)
    name_offset = 0x400
    for names, index, start, width in ((normal, 1, 0x200, 20), (delay, 13, 0x300, 32)):
        if not names:
            continue
        struct.pack_into("<II", data, optional + 112 + index * 8, start + 0xE00, (len(names) + 1) * width)
        for number, name in enumerate(names):
            encoded = name.encode("ascii") + b"\0"
            data[name_offset:name_offset + len(encoded)] = encoded
            if index == 1:
                struct.pack_into("<IIIII", data, start + number * width, 0, 0, 0, name_offset + 0xE00, 0)
            else:
                struct.pack_into("<IIIIIIII", data, start + number * width, 1, name_offset + 0xE00, 0, 0, 0, 0, 0, 0)
            name_offset += len(encoded)
    return bytes(data)


class ImportTests(unittest.TestCase):
    def test_frozen_extensions_require_module_local_or_internal_runtime(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "_internal/numpy").mkdir(parents=True)
            (root / "Build-Materials.exe").write_bytes(imported_pe(("kernel32.dll",)))
            (root / "_internal/numpy/module.pyd").write_bytes(imported_pe(("vcruntime140.dll",)))
            with self.assertRaisesRegex(ValueError, "Missing bundled"):
                audit_frozen_msvc(root)
            (root / "_internal/vcruntime140.dll").write_bytes(imported_pe(("kernel32.dll",)))
            result = audit_frozen_msvc(root)
            self.assertEqual(result["dependencies"]["_internal/numpy/module.pyd"]["vcruntime140.dll"],
                             "_internal/vcruntime140.dll")
            self.assertFalse(result["worker_System32_or_PATH_used"])

    def test_bootloader_cannot_use_internal_runtime_before_starting(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "_internal").mkdir()
            (root / "Build-Materials.exe").write_bytes(imported_pe(("vcruntime140.dll",)))
            (root / "_internal/vcruntime140.dll").write_bytes(imported_pe())
            with self.assertRaisesRegex(ValueError, "Build-Materials.exe -> vcruntime140.dll"):
                audit_frozen_msvc(root)
            (root / "vcruntime140.dll").write_bytes(imported_pe())
            self.assertEqual(audit_frozen_msvc(root)["status"], "PASS")

    def test_normal_and_delay_imports_and_transitive_local_runtime(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            engine, music = root / "engine.exe", root / "music.dll"
            engine.write_bytes(imported_pe(("KERNEL32.dll", "music.dll", "WSOCK32.dll"), ("WINMM.dll",)))
            music.write_bytes(imported_pe(("api-ms-win-core-synch-l1-2-0.dll",)))
            self.assertEqual(pe_imports(engine), {"normal": ["kernel32.dll", "music.dll", "wsock32.dll"], "delay": ["winmm.dll"]})
            result = audit_native_runtime({"engine.exe": engine, "music.dll": music})
            self.assertEqual(result["binaries"]["engine.exe"]["resolution"]["music.dll"], "app-local")
            self.assertEqual(result["binaries"]["engine.exe"]["resolution"]["wsock32.dll"], "Windows system")
            self.assertFalse(result["host_PATH_used"])
            music.write_bytes(imported_pe(delay=("VCRUNTIME140.dll",)))
            with self.assertRaisesRegex(ValueError, r"music.dll -> vcruntime140.dll"):
                audit_native_runtime({"engine.exe": engine, "music.dll": music})

    def test_frozen_tool_runtime_does_not_satisfy_native_engine_import(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "_internal").mkdir()
            (root / "_internal/vcruntime140.dll").write_bytes(imported_pe())
            engine = root / "engine.exe"
            engine.write_bytes(imported_pe(("VCRUNTIME140.dll",)))
            with self.assertRaisesRegex(ValueError, "Missing app-local"):
                audit_native_runtime({"engine.exe": engine})

    def test_invalid_rva_truncation_or_path_import_is_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "bad.exe"
            unbacked = bytearray(imported_pe(("kernel32.dll",)))
            struct.pack_into("<I", unbacked, 0x200 + 12, 0x70000000)
            for broken in (bytes(unbacked), imported_pe()[:-100], imported_pe(("../hidden.dll",))):
                path.write_bytes(broken)
                with self.assertRaises(ValueError):
                    pe_imports(path)


if __name__ == "__main__":
    unittest.main()
