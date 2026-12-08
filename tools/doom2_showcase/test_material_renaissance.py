"""Source-only controls for material profiles and selective emission."""

import hashlib
import json
from pathlib import Path
from types import SimpleNamespace
import unittest

import numpy as np

from emissive_surfaces import build_mask


def row(name="COMPSTA1", kind="wall", shape=(128, 128)):
    return {"kind": kind, "name": name,
            "pixels": np.full((*shape, 4), (64, 64, 64, 255), dtype=np.uint8)}


class MaterialRenaissanceTests(unittest.TestCase):
    def test_frozen_original_profile_sources(self):
        root = Path(__file__).resolve().parent
        manifest = json.loads((root / "original-profile.json").read_text())
        for name, identity in manifest["files"].items():
            data = (root / name).read_bytes()
            # Git text may be checked out with CRLF by Windows users.
            data = data.replace(b"\r\n", b"\n")
            git_blob = b"blob " + str(len(data)).encode() + b"\0" + data
            self.assertEqual(hashlib.sha1(git_blob).hexdigest(), identity["git_blob_sha1"])

    def test_display_mask_uses_source_windows_and_keeps_art(self):
        source = row()
        source["pixels"][8:20, 8:20, :3] = (24, 196, 32)
        source["pixels"][70:90, 8:20, :3] = (24, 196, 32)
        original = source["pixels"].copy()
        mask, info = build_mask(source)
        self.assertEqual(mask.shape, (128, 128))
        self.assertEqual(int(mask[10, 10]), 112)
        self.assertEqual(int(mask[75, 10]), 0)  # same colour on housing
        self.assertEqual(int(mask[10, 30]), 0)  # grey inside window
        self.assertEqual(info["luminous_pixels"], 144)
        np.testing.assert_array_equal(source["pixels"], original)

    def test_transparent_display_pixels_do_not_emit(self):
        source = row()
        source["pixels"][8:20, 8:20, :3] = (24, 196, 32)
        source["pixels"][8:14, 8:20, 3] = 0
        source["pixels"][14, 8:20, 3] = 128
        mask, _ = build_mask(source)
        self.assertFalse(mask[8:15, 8:20].any())
        self.assertTrue(mask[15:20, 8:20].any())

    def test_comptall_hazard_paint_and_keys_do_not_emit(self):
        source = row("COMPTALL", shape=(128, 256))
        source["pixels"][10:24, 112:146, :3] = (224, 160, 16)
        source["pixels"][97:104, 146:158, :3] = (196, 128, 32)
        self.assertIsNone(build_mask(source)[0])
        source["pixels"][12:20, 212:220, :3] = (24, 196, 32)
        source["pixels"][98:106, 164:172, :3] = (16, 24, 196)
        mask, _ = build_mask(source)
        self.assertFalse(mask[10:24, 112:146].any())
        self.assertFalse(mask[97:104, 146:158].any())
        self.assertEqual(int(mask[14, 214]), 112)
        self.assertEqual(int(mask[100, 166]), 112)

    def test_inactive_spacew3_stray_pixel_and_room_emission_are_rejected(self):
        from stageb_layout import Sector, wall_emitters

        source = row("SPACEW3", shape=(128, 64))
        source["pixels"][8, 8, :3] = (24, 196, 32)
        self.assertIsNone(build_mask(source)[0])

        def inferred(name):
            side = (0, 0, b"-", b"-", name.encode(), 0)
            geometry = SimpleNamespace(
                vertices=((0, 0), (64, 0)), lines=((0, 1, 0, 0, 0, 0, 65535),),
                sectors=(Sector(0, 128, "FLOOR0_1", "CEIL1_1", 128),),
                line_sides=lambda front, back: [(side, None, False)],
                contains=lambda sector, x, y: True,
            )
            return list(wall_emitters(geometry, {name: (64, 128)}))

        self.assertFalse(inferred("SPACEW3"))
        self.assertTrue(inferred("TEKGREN5"))

    def test_replacement_art_does_not_inherit_stock_emission(self):
        source = row()
        source["pixels"][:, :, :3] = (24, 196, 32)
        source["pattern_changed"] = True
        mask, info = build_mask(source, fixture_mask=np.full((128, 128), 100, dtype=np.uint8))
        self.assertIsNone(mask)
        self.assertIn("replacement", info["reason"])

    def test_wrong_size_or_unknown_surface_stays_nonemissive(self):
        for source in (row(shape=(64, 64)), row("STONE2"), row("TEKWALL4"),
                       row("COMPBLUE"), row("GRNLITE1", "flat", (64, 64))):
            source["pixels"][:, :, :3] = (255, 64, 0)
            self.assertIsNone(build_mask(source)[0])

    def test_switch_light_follows_current_state_and_device_ownership(self):
        first = row("SW1BRCOM")
        second = row("SW2BRCOM")
        for source in (first, second):
            source["pixels"][40:48, 48:56, :3] = (24, 4, 4)
            source["pixels"][52:60, 48:56, :3] = (4, 24, 4)
        first["pixels"][40:48, 48:56, :3] = (208, 16, 16)
        second["pixels"][52:60, 48:56, :3] = (16, 208, 16)
        # A changed bright red patch outside the actual device is paint.
        first["pixels"][8:16, 8:16, :3] = (208, 16, 16)
        device = np.zeros((128, 128), dtype=np.float32)
        device[36:64, 44:60] = 1
        before, _ = build_mask(first, {"paired_pixels": second["pixels"], "switch_mask": device})
        after, _ = build_mask(second, {"paired_pixels": first["pixels"], "switch_mask": device})
        self.assertEqual(int(before[42, 50]), 148)
        self.assertEqual(int(before[54, 50]), 0)
        self.assertEqual(int(after[42, 50]), 0)
        self.assertEqual(int(after[54, 50]), 148)
        self.assertEqual(int(before[10, 10]), 0)

    def test_switch_requires_source_pair_and_device_mask(self):
        source = row("SW1METAL")
        source["pixels"][40:48, 48:56, :3] = (208, 16, 16)
        self.assertIsNone(build_mask(source)[0])
        self.assertIsNone(build_mask(source, {"paired_pixels": row()["pixels"]})[0])
        self.assertIsNone(build_mask(source, {"switch_mask": np.ones((128, 128))})[0])
        source["name"] = "SW1SKIN"
        self.assertIsNone(build_mask(source, {"paired_pixels": row()["pixels"],
                                             "switch_mask": np.ones((128, 128))})[0])

    def test_existing_fixture_mask_keeps_native_values(self):
        source = row("LITE3", shape=(128, 32))
        fixture = np.zeros((128, 32), dtype=np.uint8)
        fixture[:, 4:28] = 154
        result, info = build_mask(source, fixture_mask=fixture)
        np.testing.assert_array_equal(result, fixture)
        self.assertEqual(info["maximum_mask"], 154)
        self.assertIn("self-emission only", info["light_transport"])

    def test_masks_are_repeatable_and_bounds_are_checked(self):
        source = row()
        source["pixels"][4:42, 4:58, :3] = (24, 196, 32)
        np.testing.assert_array_equal(build_mask(source)[0], build_mask(source)[0])
        with self.assertRaises(ValueError):
            build_mask(source, fixture_mask=np.zeros((1, 1), dtype=np.uint8))
        source["pixels"] = source["pixels"].astype(np.float32)
        with self.assertRaises(ValueError):
            build_mask(source)


if __name__ == "__main__":
    unittest.main()
