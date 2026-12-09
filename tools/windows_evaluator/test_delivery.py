"""Focused delivery checks: wrong source, broken PE/resources and private data exclusion."""
from __future__ import annotations
import json
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile
import package as delivery
from qualify_frozen_materials import compare_archives, isolated_windows_environment


def pe64():
    data = bytearray(128)
    data[:2] = b"MZ"
    struct.pack_into("<I", data, 60, 64)
    data[64:68] = b"PE\0\0"
    struct.pack_into("<H", data, 68, 0x8664)
    struct.pack_into("<H", data, 88, 0x20B)
    return bytes(data)


class DeliveryTests(unittest.TestCase):
    def test_frozen_environment_preserves_windows_case_insensitivity_without_host_paths(self):
        for root_key in ("SYSTEMROOT", "SystemRoot", "systemroot"):
            source = {root_key: r"C:\Windows", "Path": r"C:\Python311;C:\VisualStudio",
                      "pythonhome": r"C:\Python311", "PythonPath": r"C:\hosted\modules",
                      "TEMP": r"C:\scratch"}
            result = isolated_windows_environment(source)
            self.assertEqual(result["PATH"], r"C:\Windows\System32;C:\Windows")
            self.assertEqual(result["SYSTEMROOT"], r"C:\Windows")
            self.assertEqual(result["TEMP"], source["TEMP"])
            self.assertNotIn("PYTHONHOME", result)
            self.assertNotIn("PYTHONPATH", result)
            self.assertIn("Path", source)

    def test_frozen_environment_rejects_missing_system_root(self):
        for source in ({}, {"SYSTEMROOT": ""}, {"PATH": r"C:\Python311"}):
            with self.assertRaisesRegex(ValueError, "SYSTEMROOT"):
                isolated_windows_environment(source)

    def test_frozen_comparison_checks_decompressed_members_and_member_set(self):
        with tempfile.TemporaryDirectory() as temporary:
            source, frozen = Path(temporary) / "source.pk3", Path(temporary) / "frozen.pk3"
            with ZipFile(source, "w") as archive:
                archive.writestr("material.txt", b"source-derived fixture")
            with ZipFile(frozen, "w") as archive:
                archive.writestr("material.txt", b"source-derived fixture")
            self.assertEqual(compare_archives(source, frozen)["members"], 1)
            for replacement in ({"material.txt": b"changed"}, {"different.txt": b"source-derived fixture"}):
                with ZipFile(frozen, "w") as archive:
                    for name, content in replacement.items():
                        archive.writestr(name, content)
                with self.assertRaisesRegex(ValueError, "Frozen payload differs"):
                    compare_archives(source, frozen)

    def test_native_identity_rejects_other_source_or_dirty_tree(self):
        sha = "1" * 40
        good = f"ShadeDoomVK\nCommit: {sha}\nWorking tree: clean\n"
        delivery.require_version(good, sha, "engine")
        for bad in (good.replace(sha, "2" * 40), good.replace("clean", "modified"),
                    f"Some preceding text Commit: {sha}\nWorking tree: clean\n"):
            with self.assertRaises(ValueError):
                delivery.require_version(bad, sha, "engine")

    def test_native_architecture_rejects_truncated_and_x86_payloads(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "native.exe"
            path.write_bytes(pe64())
            delivery.require_x64_pe(path)
            for data in (b"MZ", pe64().replace(b"\x64\x86", b"\x4c\x01", 1),
                         pe64()[:88] + b"\x0b\x01"):
                path.write_bytes(data)
                with self.assertRaises(ValueError):
                    delivery.require_x64_pe(path)

    def test_source_export_never_collects_local_wads_or_generated_art(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            src = root / "source"
            src.mkdir()
            (src / "build.py").write_text("pass\n", encoding="utf-8")
            (src / "private.wad").write_bytes(b"IWAD private input")
            (src / "material.png").write_bytes(b"derived original art")
            (src / "__pycache__").mkdir()
            (src / "__pycache__/build.pyc").write_bytes(b"bytecode")
            delivery.copy_source_tree(src, root / "out")
            self.assertEqual([p.name for p in (root / "out").iterdir()], ["build.py"])

    def test_required_runtime_and_stale_generator_block_publication(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            build = root / "build"
            build.mkdir()
            identity = {"commit": "1" * 40, "tree": "2" * 40}
            with patch.object(delivery, "source_identity", return_value=identity):
                with self.assertRaisesRegex(ValueError, "Missing native"):
                    delivery.package(build, root / "generator", root / "flash.pk3",
                                     root / "out", identity["commit"], root=root)
                for name in delivery.REQUIRED:
                    p = build / name
                    p.parent.mkdir(parents=True, exist_ok=True)
                    if p.suffix in (".exe", ".dll"):
                        p.write_bytes(pe64())
                    elif p.suffix in (".pk3", ".zip"):
                        with ZipFile(p, "w") as archive:
                            archive.writestr("synthetic", b"fixture")
                    else:
                        p.write_bytes(b"synthetic non-game fixture")
                with ZipFile(root / "flash.pk3", "w") as archive:
                    archive.writestr("ZSCRIPT", b"fixture")
                generator = root / "generator"
                generator.mkdir()
                (generator / "Build-Materials.exe").write_bytes(pe64())
                (generator / "BUILD-IDENTITY.json").write_text(json.dumps({
                    "source": {"commit": "3" * 40, "tree": identity["tree"]}, "source_files": {},
                }), encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "different source"):
                    delivery.package(build, generator, root / "flash.pk3",
                                     root / "out", identity["commit"], root=root)
                self.assertFalse((root / "out").exists())

    def test_existing_evaluation_is_never_replaced(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            out = root / "evaluation"
            out.mkdir()
            (out / "owner-save.zds").write_bytes(b"preserve me")
            identity = {"commit": "1" * 40, "tree": "2" * 40}
            with patch.object(delivery, "source_identity", return_value=identity):
                with self.assertRaisesRegex(ValueError, "existing evaluations"):
                    delivery.package(root, root, root, out, identity["commit"], root=root)
            self.assertEqual((out / "owner-save.zds").read_bytes(), b"preserve me")


if __name__ == "__main__":
    unittest.main()
