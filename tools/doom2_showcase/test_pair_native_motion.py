"""Native-frame comparison must pair time correctly and retain image pixels."""
from copy import deepcopy
from pathlib import Path
import tempfile
import unittest

from PIL import Image

from pair_native_motion import native_path, pair_image, shared_frames


class MatchedMotionTests(unittest.TestCase):
    def cases(self):
        original = {"map": "MAP01", "source_sha": "a" * 40, "resolution": [4, 2],
                    "input_sha256": "input", "mode": "original", "observed_frames": 4,
                    "settings": {"cl_capfps": True},
                    "level_tics": [35, 36, 37, 38]}
        enhanced = {**deepcopy(original), "mode": "depth", "level_tics": [34, 35, 35, 38]}
        return original, enhanced

    def test_equal_indices_do_not_substitute_for_equal_game_tics(self):
        first, second = self.cases()
        self.assertEqual(shared_frames(first, second), [
            {"level_tic": 35, "original_index": 0, "enhanced_index": 1},
            {"level_tic": 38, "original_index": 3, "enhanced_index": 3}])
        for defect in ("source_sha", "map", "input_sha256", "resolution", "order", "count", "overlap", "fraction"):
            candidate = deepcopy(second)
            if defect in ("source_sha", "map", "input_sha256", "resolution"):
                candidate[defect] = "changed"
            elif defect == "order":
                candidate["level_tics"] = [35, 34, 35, 38]
            elif defect == "count":
                candidate["observed_frames"] = 5
            elif defect == "fraction":
                candidate["settings"]["cl_capfps"] = False
            else:
                candidate["level_tics"] = [40, 41, 42, 43]
            with self.subTest(defect=defect), self.assertRaises(ValueError):
                shared_frames(first, candidate)

    def test_comparison_keeps_both_native_panes_byte_identical(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            first, second = root / "000.png", root / "001.png"
            a, b = Image.new("RGB", (4, 2), (7, 19, 253)), Image.new("RGB", (4, 2), (42, 88, 17))
            a.save(first); b.save(second)
            paired = pair_image(first, second, (4, 2), "test", 35)
            self.assertEqual(paired.crop((0, 32, 4, 34)).tobytes(), a.tobytes())
            self.assertEqual(paired.crop((4, 32, 8, 34)).tobytes(), b.tobytes())
            self.assertEqual(native_path(root, {"sequence": "."}, 0), first)
            for invalid in ("../outside", "/outside"):
                with self.assertRaises(ValueError):
                    native_path(root, {"sequence": invalid}, 0)
            with self.assertRaises(ValueError):
                pair_image(first, second, (6, 2), "test", 35)


if __name__ == "__main__":
    unittest.main()
