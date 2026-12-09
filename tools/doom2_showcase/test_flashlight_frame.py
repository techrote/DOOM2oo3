"""Compile and exercise the render optical-frame code without a GPU or IWAD."""

import json
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest


ROOT = Path(__file__).resolve().parents[2]


class FlashlightFrameTests(unittest.TestCase):
    def test_native_optical_frame_and_retained_pole_negative(self):
        compiler = os.environ.get("CXX") or next(
            (path for name in ("c++", "g++", "clang++") if (path := shutil.which(name))), None
        )
        if not compiler:
            self.skipTest("A C++17 compiler is required for the CPU optical-frame fixture")
        with TemporaryDirectory(prefix="doom2oo3-flashlight-") as temporary:
            executable = Path(temporary) / ("frame.exe" if os.name == "nt" else "frame")
            command = [
                compiler, "-std=c++17", "-O2", "-Wall", "-Wextra", "-pedantic",
                "-I", str(ROOT / "src/common/utility"),
                "-I", str(ROOT / "src/common/thirdparty"),
                "-I", str(ROOT / "src/rendering/hwrenderer"),
                str(Path(__file__).with_name("flashlight_frame_fixture.cpp")),
                "-o", str(executable),
            ]
            compiled = subprocess.run(command, text=True, capture_output=True, timeout=30)
            self.assertEqual(compiled.returncode, 0,
                             "Native fixture compile failed:\n" + compiled.stdout + compiled.stderr)
            result = subprocess.run([str(executable)], text=True, capture_output=True, timeout=10)
            self.assertEqual(result.returncode, 0,
                             "Native fixture execution failed:\n" + result.stdout + result.stderr)
            receipt = json.loads(result.stdout)
            self.assertEqual(receipt["status"], "PASS")
            self.assertGreater(receipt["checks"], 60000)
            self.assertGreater(receipt["pole_adjacent_dot_min"], .999999)
            self.assertLess(receipt["donor_pole_adjacent_dot_min"], .90)
            self.assertLess(receipt["card_bound_old_radius"], receipt["card_bound_radius"] - 1)
            self.assertLess(receipt["card_bound_nearest_corner"], 360)
            self.assertFalse(receipt["physical_gpu_acceptance"])
            print(result.stdout.strip())


if __name__ == "__main__":
    unittest.main()
