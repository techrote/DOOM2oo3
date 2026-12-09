from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from aperture_variant import LUMP, numerical_receipt, replace_private_shader, strata, variant

SOURCE = Path(__file__).resolve().parents[2] / "wadsrc/static/shaders/scene/shadowpuppet_depth.glsl"


class ApertureVariantTests(unittest.TestCase):
    def test_binary32_table_preserves_original_offset_order(self):
        receipt = numerical_receipt(4097)
        self.assertEqual(receipt["max_absolute_delta"], 0)
        self.assertEqual(receipt["binary32_offset_components"], 16 * 4097 * 7 * 2)
        self.assertEqual(len(strata()), 16)

    def test_private_archive_changes_one_member_and_rejects_wrong_source(self):
        source = SOURCE.read_bytes()
        candidate = variant(source)
        with TemporaryDirectory() as directory:
            archive = Path(directory) / "vkdoom.pk3"
            with ZipFile(archive, "w") as target:
                target.writestr(LUMP, source)
                target.writestr("engine-resource", b"must stay identical")
            receipt = replace_private_shader(archive, source, candidate)
            self.assertEqual(receipt["changed_members"], [LUMP])
            self.assertEqual(receipt["unchanged_decompressed_members"], 1)
            with ZipFile(archive) as target:
                self.assertEqual(target.read("engine-resource"), b"must stay identical")
            with self.assertRaisesRegex(ValueError, "differs from"):
                replace_private_shader(archive, source, candidate)

    def test_source_drift_and_noop_variants_are_rejected(self):
        source = SOURCE.read_bytes()
        with self.assertRaisesRegex(ValueError, "implementation changed"):
            variant(source.replace(b"2.39996323", b"2.0"))
        with TemporaryDirectory() as directory:
            archive = Path(directory) / "vkdoom.pk3"
            with ZipFile(archive, "w") as target:
                target.writestr(LUMP, source)
            with self.assertRaisesRegex(ValueError, "besides"):
                replace_private_shader(archive, source, source)


if __name__ == "__main__":
    unittest.main()
