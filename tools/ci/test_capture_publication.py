"""Publication boundary: a review contains captures, never IWADs or generated assets."""
import json
from pathlib import Path
import tempfile
import unittest
from stage_focused_evidence import stage as stage_focused
from stage_capture_evidence import stage


class CapturePublicationTests(unittest.TestCase):
    def test_focused_keyframes_use_native_numeric_order_and_keep_failed_logs(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "source"
            motion = source / "flashlight/motion"
            motion.mkdir(parents=True)
            for number in range(1, 33):
                (motion / f"frame.frame-{number}.png").write_bytes(b"native image fixture")
            (motion / "frame.png").write_bytes(b"final screenshot outside sequence")
            (motion / "frame.renderer.json").write_text("{}")
            (source / "private.wad").write_bytes(b"private")
            (source / "fixture.pk3").write_bytes(b"private")
            (source / "adverse.log").write_text("Material command failed")
            stage_focused(source, root / "public", "1" * 40)
            images = sorted(p.name for p in (root / "public/flashlight/motion").glob("*.png"))
            self.assertEqual(images, ["frame.frame-1.png", "frame.frame-17.png", "frame.frame-32.png"])
            self.assertEqual((root / "public/adverse.log").read_text(), "Material command failed")
            self.assertFalse((root / "public/private.wad").exists())
            self.assertFalse((root / "public/fixture.pk3").exists())
            self.assertFalse((root / "public/flashlight/motion/frame.renderer.json").exists())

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
            (source / "report.json").write_text(json.dumps({"status": "FAIL", "source_sha": "1" * 40, "cases": {}}))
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

    def test_foreign_source_cannot_be_relabelled_for_publication(self):
        with tempfile.TemporaryDirectory() as temporary:
            source = Path(temporary) / "capture"
            source.mkdir()
            (source / "report.json").write_text(json.dumps({"status": "PASS", "source_sha": "2" * 40}))
            output = Path(temporary) / "public"
            with self.assertRaisesRegex(ValueError, "source does not match"):
                stage(source, output, "1" * 40)
            self.assertFalse(output.exists())


if __name__ == "__main__":
    unittest.main()
