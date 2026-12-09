"""Source-only controls for material profiles and selective emission."""

import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from zipfile import ZipFile

import numpy as np

from emissive_surfaces import build_mask


def row(name="COMPSTA1", kind="wall", shape=(128, 128)):
    return {"kind": kind, "name": name,
            "pixels": np.full((*shape, 4), (64, 64, 64, 255), dtype=np.uint8)}


class MaterialRenaissanceTests(unittest.TestCase):
    def test_renaissance_pack_keeps_sky_unlit_and_other_payloads_identical(self):
        from build import CHANNELS, unlit_artwork, write_wall_pack
        from material_generator import family_of

        source = [("wall", "SKY1"), ("wall", "SKY2"), ("wall", "SKY3"),
                  ("flat", "F_SKY1"), ("wall", "STONE2"), ("flat", "FLAT2")]
        entries = [dict(kind=kind, name=name, id=index, placeholder=False,
                        family=family_of(name, kind))
                   for index, (kind, name) in enumerate(source, 1)]
        shared = {key: {channel: f"{key}:{channel}".encode() for channel in CHANNELS}
                  for key in source}
        overrides = {("wall", "STONE2"): dict(shared[("wall", "STONE2")],
                                               brightmap=b"reviewed emission")}
        heights = {("flat", "FLAT2"): b"structural floor height"}
        for game in ("DoomII", "DBP50"):
            with self.subTest(game=game), TemporaryDirectory() as temporary:
                root = Path(temporary)
                original, enhanced = root / "original", root / "enhanced"
                original.mkdir()
                enhanced.mkdir()
                # Default direct pack callers retain the historical profile.
                self.assertEqual(write_wall_pack(original, game, entries, shared,
                                                 overrides, heights), 6)
                self.assertEqual(write_wall_pack(enhanced, game, entries, shared,
                                                 overrides, heights, "renaissance"), 2)
                with ZipFile(original / f"{game}-NormalPBR.pk3") as baseline, \
                        ZipFile(enhanced / f"{game}-NormalPBR.pk3") as candidate:
                    original_defs = baseline.read("GLDEFS").decode().splitlines()
                    enhanced_defs = candidate.read("GLDEFS").decode().splitlines()
                    self.assertEqual(enhanced_defs, original_defs[4:])
                    self.assertEqual(set(candidate.namelist()),
                                     {"GLDEFS", *(name for name in baseline.namelist()
                                       if name.startswith(("sdvkwallpbr/0005/",
                                                           "sdvkwallpbr/0006/")))})
                    for name in candidate.namelist():
                        if name != "GLDEFS":
                            self.assertEqual(candidate.read(name), baseline.read(name))
        self.assertEqual({(entry["kind"], entry["name"])
                          for entry in unlit_artwork(entries, "renaissance")}, set(source[:4]))
        self.assertEqual(unlit_artwork(entries, "original"), [])

    def test_unlit_sky_policy_respects_effective_art_classification(self):
        from build import unlit_artwork

        # DBP50 custom sky artwork can have a different name. Classification,
        # not a new name-prefix heuristic, decides whether to bind PBR layers.
        entries = [dict(kind="wall", name="CLOUDS", placeholder=False,
                        family="sky / static artwork"),
                   dict(kind="wall", name="SKYMETAL", placeholder=False,
                        family="metal"),
                   dict(kind="wall", name="AASHITTY", placeholder=True,
                        family="sky / static artwork")]
        self.assertEqual([entry["name"] for entry in unlit_artwork(entries, "renaissance")],
                         ["CLOUDS"])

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

    def test_missing_animation_frames_use_their_reviewed_family_geometry(self):
        from build import fixture_brightmap

        cases = (("LAVA1", "flat", (64, 64), (0, 64)),
                 ("LAVA2", "flat", (64, 64), (0, 64)),
                 ("FIREWALA", "wall", (112, 128), (0, 100)),
                 ("FIREWALB", "wall", (112, 128), (0, 100)),
                 ("FIREMAG1", "wall", (128, 128), (32, 128)),
                 ("FIREBLU1", "wall", (128, 128), (0, 128)))
        for name, kind, shape, (top, bottom) in cases:
            with self.subTest(name=name):
                source = row(name, kind, shape)
                source["pixels"][:, :, :3] = (255, 112, 24)
                original = source["pixels"].copy()
                # The old emitter-only and original paths remain unchanged.
                self.assertIsNone(fixture_brightmap(source))
                fixture = fixture_brightmap(source, complete_animation=True)
                expected = np.zeros(shape, dtype=np.uint8)
                expected[top:bottom] = 154
                np.testing.assert_array_equal(fixture, expected)
                mask, info = build_mask(source, fixture_mask=fixture)
                np.testing.assert_array_equal(mask, expected)
                np.testing.assert_array_equal(source["pixels"], original)
                self.assertEqual(info["profile"], "reviewed animation-frame lamp region")

    def test_animation_aliases_reject_changed_art_wrong_extent_and_transparency(self):
        from build import fixture_brightmap

        for source in (row("LAVA1", "wall", (64, 64)), row("LAVA1", "flat", (32, 32)),
                       row("FIREWALA", "wall", (128, 128)), row("FIREBLU3")):
            source["pixels"][:, :, :3] = (255, 112, 24)
            self.assertIsNone(fixture_brightmap(source, complete_animation=True))
        source = row("LAVA1", "flat", (64, 64))
        source["pixels"][:, :, :3] = (255, 112, 24)
        source["pattern_changed"] = True
        self.assertIsNone(fixture_brightmap(source, complete_animation=True))
        source["pattern_changed"] = False
        source["pixels"][0, 0, 3] = 0
        source["pixels"][0, 1, 3] = 128
        source["pixels"][1:3, 0, :3] = (104, 104, 104)
        mask = fixture_brightmap(source, complete_animation=True)
        self.assertFalse(mask[0, :2].any())
        self.assertFalse(mask[1:3, 0].any())
        self.assertEqual(int(mask[4, 4]), 154)

    def test_existing_animation_masks_and_room_emitters_are_unchanged(self):
        from build import fixture_brightmap
        from stageb_layout import FLAT_FIXTURES, WALL_FIXTURES

        for name, kind, shape in (("LAVA3", "flat", (64, 64)), ("LAVA4", "flat", (64, 64)),
                                   ("FIREWALL", "wall", (112, 128)),
                                   ("FIRELAV3", "wall", (128, 128)), ("FIRELAVA", "wall", (128, 128)),
                                   ("FIREMAG2", "wall", (128, 128)), ("FIREMAG3", "wall", (128, 128)),
                                   ("FIREBLU2", "wall", (128, 128))):
            source = row(name, kind, shape)
            source["pixels"][:, :, :3] = (255, 112, 24)
            np.testing.assert_array_equal(fixture_brightmap(source),
                                          fixture_brightmap(source, complete_animation=True))
        self.assertFalse({"LAVA1", "LAVA2"} & FLAT_FIXTURES.keys())
        self.assertFalse({"FIREWALA", "FIREWALB", "FIREMAG1", "FIREBLU1"} & WALL_FIXTURES.keys())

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
