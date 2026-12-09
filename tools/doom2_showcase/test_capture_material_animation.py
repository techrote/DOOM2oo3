"""Adverse controls for native animation binding and matched-frame pixels."""

from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from PIL import Image

from capture_material_animation import (CONTROL, FAMILIES, MAP, SIZE, compare, prepare,
                                        resolved_materials)


class MaterialAnimationTests(unittest.TestCase):
    def example(self, root):
        folder = root / "sequence"
        folder.mkdir()
        observed = []
        pose = {"position": [0, -96, 41], "angles": [90, -10, 0], "fov": 90}
        states = [(f"LAVA{index + 1}", f"FIREBLU{index % 2 + 1}") for index in range(4)]
        for phase, strength in enumerate((1, 0, 1)):
            for index, state in enumerate(states):
                for sample in range(2):
                    frame = len(observed) + 1
                    image = Image.new("RGB", SIZE, (72, 72, 72))
                    image.paste((120 + index * 16, 28, 20) if strength else (30 + index * 4, 7, 5),
                                (160, 400, 480, 480))
                    image.paste((32, 48, 180 + (index % 2) * 20) if strength else (8, 12, 45 + (index % 2) * 5),
                                (220, 180, 420, 350))
                    name = f"frame-{frame}.png"
                    image.save(folder / name)
                    observed.append({"frame": frame, "image": name, "level_tic": frame,
                                     "animation": dict(zip(FAMILIES, state)), "strength": strength,
                                     "camera": pose})
        return folder, observed

    def test_complete_native_frame_pairs_preserve_original_animation_images(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            result = compare(*self.example(root))
            self.assertEqual([phase["strength"] for phase in result["phases"]], [1, 0, 1])
            self.assertEqual(len(result["states"]), 4)
            self.assertTrue(all(state["phase_frame_counts"] == [2, 2, 2] for state in result["states"]))
            self.assertTrue(all(state["restored_vs_on"]["changed_pixels"] == 0 for state in result["states"]))
            self.assertEqual(result["coverage"]["floor"], ["LAVA1", "LAVA2", "LAVA3", "LAVA4"])

    def test_missing_animation_state_and_wrong_cycle_order_are_rejected(self):
        for missing in (True, False):
            with self.subTest(missing=missing), TemporaryDirectory() as temporary:
                folder, observed = self.example(Path(temporary))
                if missing:
                    # Keep all three phases but omit one OFF state.
                    observed = [row for row in observed if not (row["strength"] == 0 and row["animation"]["floor"] == "LAVA4")]
                    expected = "same native animation states|skipped or reversed"
                else:
                    observed[2]["animation"]["floor"] = "LAVA3"
                    expected = "skipped or reversed"
                with self.assertRaisesRegex(RuntimeError, expected):
                    compare(folder, observed)

    def test_restoration_is_matched_by_resolved_frame_and_control_pixels(self):
        for failure in ("different_frame", "ceiling", "absent_effect"):
            with self.subTest(failure=failure), TemporaryDirectory() as temporary:
                folder, observed = self.example(Path(temporary))
                if failure == "different_frame":
                    for index in (16, 17):
                        observed[index]["image"] = observed[2]["image"]
                    expected = "exactly preserve ON pixels"
                elif failure == "ceiling":
                    for row in observed:
                        if row["strength"] == 0:
                            path = folder / row["image"]
                            with Image.open(path) as image:
                                changed = image.copy()
                            changed.putpixel((5, 5), (0, 0, 0))
                            changed.save(path)
                    expected = "unrelated ceiling"
                else:
                    for index in range(8, 16):
                        observed[index]["image"] = observed[index - 8]["image"]
                    expected = "no bounded visible effect"
                with self.assertRaisesRegex(RuntimeError, expected):
                    compare(folder, observed)

    def test_each_resolved_frame_requires_its_own_native_emission_binding(self):
        def material(width, height):
            return {"shader": 4, "pbr_tuning": {"self_emission_strength": 1},
                    "layers": [{"semantic": "albedo", "sampler": {
                        "available": True, "min_filter": 0, "mag_filter": 0,
                        "mipmap_mode": 0, "max_lod": 0.25, "anisotropy": False}},
                        {"semantic": "brightmap-emissive", "role": "authored-layer",
                         "source": {"width": width, "height": height}}]}

        submitted = {"LAVA1": [material(64, 64)], "FIREBLU1": [material(128, 128)],
                     CONTROL: [material(64, 64)]}
        names, strength, draws = resolved_materials(submitted)
        self.assertEqual(names, {"floor": "LAVA1", "wall": "FIREBLU1"})
        self.assertEqual((strength, draws), (1, 3))
        for defect in ("fallback", "extent", "missing", "leaked_master", "stale_sampler"):
            candidate = deepcopy(submitted)
            row = candidate["LAVA1"][0]
            if defect == "fallback":
                row["layers"][1]["role"] = "fallback-placeholder"
            elif defect == "extent":
                row["layers"][1]["source"]["width"] = 1
            elif defect == "missing":
                row["layers"].pop()
            elif defect == "leaked_master":
                row["pbr_tuning"]["self_emission_strength"] = 0
            else:
                row["layers"][0]["sampler"]["min_filter"] = 1
            with self.subTest(defect=defect), self.assertRaises(RuntimeError):
                resolved_materials(candidate)

    def test_one_working_surface_cannot_conceal_another_missing_effect(self):
        for family, rectangle in (("floor", (160, 400, 480, 480)),
                                  ("wall", (220, 180, 420, 350))):
            with self.subTest(family=family), TemporaryDirectory() as temporary:
                folder, observed = self.example(Path(temporary))
                for index in range(8, 16):
                    path = folder / observed[index]["image"]
                    with Image.open(path) as image:
                        changed = image.copy()
                    with Image.open(folder / observed[index - 8]["image"]) as original:
                        changed.paste(original.crop(rectangle), rectangle)
                    changed.save(path)
                with self.assertRaisesRegex(RuntimeError, f"Animated {family} emission OFF"):
                    compare(folder, observed)

    def test_animated_fixture_references_original_frames_without_embedding_art(self):
        with TemporaryDirectory() as temporary:
            path = Path(temporary) / "animation.pk3"
            prepare(path, floor_texture="LAVA1", wall_texture="FIREBLU1", map_name=MAP)
            with ZipFile(path) as archive:
                self.assertIsNone(archive.testzip())
                source = archive.read(f"maps/{MAP}.wad")
                self.assertIn(b'texturefloor="LAVA1"', source)
                self.assertIn(b'texturemiddle="FIREBLU1"', source)
                self.assertFalse(any("lava" in name.lower() or "fireblu" in name.lower()
                                     for name in archive.namelist()))
                self.assertEqual(sum(name.endswith(".png") for name in archive.namelist()), 8)


if __name__ == "__main__":
    unittest.main()
