"""Compile and exercise the production saved-material row parser."""

from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest


SOURCE = r'''
#include "pbr_material_profile_io.h"
#include <cassert>
#include <sstream>
int main()
{
    std::string key = "untouched";
    PBRMaterialTuning value;
    assert(ParsePBRMaterialOverride("doom2|pack|1:metal 0 0 125 90 140", key, value));
    assert(key == "doom2|pack|1:metal");
    assert(value.Values[2] == 1.25f && value.Values[5] == 1.f);
    assert(ParsePBRMaterialOverride("wall 0 0 100 100 100 0", key, value));
    assert(value.Values[5] == 0.f);
    assert(ParsePBRMaterialOverride("wall -800 900 -25 340 250 300", key, value));
    assert(value.Values[0] == -1.f && value.Values[1] == 1.f);
    assert(value.Values[2] == 0.f && value.Values[3] == 2.f && value.Values[5] == 2.f);
    const auto unchanged = value.Values;
    for (const auto* malformed : {
        "wall 0 0 100", "wall 0 0 100 100 100 nan",
        "wall 0 0 100 100 100 50 garbage", "wall 0 0 100 100 100 12.5",
        "wall 0 0 100 100 100 99999999999999999999999999", "# comment", "" })
    {
        assert(!ParsePBRMaterialOverride(malformed, key, value));
        assert(value.Values == unchanged);
    }
    value.Values = { -0.25f, 0.35f, 0.8f, 1.1f, 1.5f, 0.45f };
    std::ostringstream output;
    WritePBRMaterialOverride(output, "a|b|1:compsta1", value);
    PBRMaterialTuning restored;
    assert(ParsePBRMaterialOverride(output.str(), key, restored));
    assert(key == "a|b|1:compsta1" && restored.Values == value.Values);
}
'''


class MaterialProfileIOTests(unittest.TestCase):
    def test_legacy_new_invalid_and_round_trip_rows(self):
        compiler = shutil.which("c++") or shutil.which("g++") or shutil.which("clang++")
        msvc = shutil.which("cl") if compiler is None else None
        if compiler is None and msvc is None:
            self.skipTest("C++ compiler not available for production parser check")
        include = Path(__file__).resolve().parents[2] / "src/common/textures"
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "profile.cpp"
            source.write_text(SOURCE, encoding="utf-8")
            binary = root / ("profile.exe" if msvc else "profile")
            command = ([msvc, "/nologo", "/EHsc", "/std:c++17", "/I" + str(include),
                        str(source), "/Fe:" + str(binary)] if msvc else
                       [compiler, "-std=c++17", "-O0", "-I", str(include), str(source),
                        "-o", str(binary)])
            subprocess.run(command, cwd=root, check=True, capture_output=True, text=True)
            subprocess.run([str(binary)], cwd=root, check=True, capture_output=True, text=True)


if __name__ == "__main__":
    unittest.main()
