"""Compile and exercise the production saved-material row parser."""

from pathlib import Path
import re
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
    const auto authored = restored.Values;
    const auto disabled = restored.WithEmissionEnabled(false);
    assert(disabled.Values[5] == 0.f && restored.Values == authored);
    for (int i = 0; i < 5; ++i) assert(disabled.Values[i] == authored[i]);
    assert(restored.WithEmissionEnabled(true).Values == authored);
    restored.Values[5] = 0.f;
    assert(restored.WithEmissionEnabled(true).Values[5] == 0.f);
}
'''


class MaterialProfileIOTests(unittest.TestCase):
    def compile_and_run(self, text, includes):
        compiler = shutil.which("c++") or shutil.which("g++") or shutil.which("clang++")
        msvc = shutil.which("cl") if compiler is None else None
        if compiler is None and msvc is None:
            self.skipTest("C++ compiler not available for production parser check")
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "profile.cpp"
            source.write_text(text, encoding="utf-8")
            binary = root / ("profile.exe" if msvc else "profile")
            command = ([msvc, "/nologo", "/EHsc", "/std:c++17", *["/I" + str(path) for path in includes],
                        str(source), "/Fe:" + str(binary)] if msvc else
                       [compiler, "-std=c++17", "-O0", *["-I" + str(path) for path in includes], str(source),
                        "-o", str(binary)])
            result = subprocess.run(command, cwd=root, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            subprocess.run([str(binary)], cwd=root, check=True, capture_output=True, text=True)

    def test_legacy_new_invalid_and_round_trip_rows(self):
        root = Path(__file__).resolve().parents[2]
        self.compile_and_run(SOURCE, [root / "src/common/textures"])

    def test_production_surface_layout_matches_every_glsl_member(self):
        root = Path(__file__).resolve().parents[2]
        shader = (root / "wadsrc/static/shaders/binding_struct_definitions.glsl").read_text()
        body = re.search(r"struct SurfaceUniforms\s*\{(.*?)\};", shader, re.S).group(1)
        body = re.sub(r"/\*.*?\*/|//[^\n]*", "", body, flags=re.S)
        fields = re.findall(r"(\w+)\s+(\w+)\s*;", body)
        # Standard scalar/vector storage-buffer layout. Fail on a new type;
        # do not guess a matrix/array layout from a hand-copied CPU struct.
        layout = {"float": (4, 4), "int": (4, 4), "uint": (4, 4),
                  "vec2": (8, 8), "vec3": (16, 12), "vec4": (16, 16)}
        offset = 0
        assertions = []
        for kind, name in fields:
            alignment, size = layout[kind]
            offset = (offset + alignment - 1) // alignment * alignment
            assertions.append(f'static_assert(offsetof(SurfaceUniforms, {name}) == {offset}, "{name}");')
            offset += size
        extent = (offset + 15) // 16 * 16
        self.assertEqual(extent, 560)
        self.assertGreater(len(fields), 40)
        text = ('#include <cstdint>\n#include "palentry.h"\n#include "hw_surfaceuniforms.h"\n'
                '#include "pbr_material_tuning.h"\n#include <cassert>\n' +
                "\n".join(assertions) + f'\nstatic_assert(sizeof(SurfaceUniforms) == {extent});\n' +
                'int main() { SurfaceUniforms surface; PBRMaterialTuning tuning;\n'
                'assert(surface.uPBRAdditionalFactors.X == 1.f);\n'
                'tuning.Values[5] = 0.f; surface.SetPBRMaterialTuning(tuning.Values);\n'
                'assert(surface.uPBRAdditionalFactors.X == 0.f);\n'
                'tuning.Values[5] = 1.f; surface.SetPBRMaterialTuning(tuning.Values);\n'
                'assert(surface.uPBRAdditionalFactors.X == 1.f); }\n')
        self.compile_and_run(text, [root / "src/common/textures", root / "src/common/utility",
                                    root / "src/common/thirdparty",
                                    root / "src/common/rendering/hwrenderer/data"])


if __name__ == "__main__":
    unittest.main()
