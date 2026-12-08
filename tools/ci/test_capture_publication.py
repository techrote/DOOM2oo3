"""Publication boundary: a review contains captures, never IWADs or generated assets."""
import json
from pathlib import Path
import tempfile
import unittest
from stage_capture_evidence import stage


class CapturePublicationTests(unittest.TestCase):
    def test_selected_frames_only_and_failed_evidence_is_retained(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            source = root / "capture"
            (source / "motion" / "sequence").mkdir(parents=True)
            for index in range(96):
                (source / "motion" / "sequence" / f"{index:03}.png").write_bytes(b"native-frame")
            (source / "motion" / "sequence.mp4").write_bytes(b"native-motion")
            (source / "logs").mkdir()
            (source / "logs" / "failure.log").write_text("genuine failure")
            (source / "logs" / "raw.renderer.json").write_text("large per-draw observations")
            (source / "work").mkdir()
            (source / "work" / "input.pk3").write_bytes(b"private fixture")
            (source / "work" / "doom2.wad").write_bytes(b"private IWAD")
            (source / "report.json").write_text(json.dumps({"status": "FAIL", "cases": {}}))
            output = root / "public"
            manifest = stage(source, output, "1" * 40)
            files = set(manifest["files"])
            self.assertEqual(manifest["capture_status"], "FAIL")
            self.assertEqual({f for f in files if f.endswith(".png")},
                             {"motion/sequence/000.png", "motion/sequence/048.png", "motion/sequence/095.png"})
            self.assertIn("logs/failure.log", files)
            self.assertIn("motion/sequence.mp4", files)
            self.assertNotIn("logs/raw.renderer.json", files)
            self.assertFalse((output / "work").exists())
            self.assertFalse(any(Path(name).suffix in (".wad", ".pk3", ".lmp") for name in files))


if __name__ == "__main__":
    unittest.main()
