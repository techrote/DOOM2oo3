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

    def test_production_surface_stream_crosses_blocks_and_recycles(self):
        root = Path(__file__).resolve().parents[2]
        backend = root / "src/common/rendering/vulkan"
        implementation = (backend / "buffers/vk_rsbuffers.cpp").read_text()
        header = (backend / "shaders/vk_shader.h").read_text()

        def definition(signature):
            start = implementation.index(signature)
            opening = implementation.index("{", start)
            depth = 1
            end = opening + 1
            while depth:
                depth += (implementation[end] == "{") - (implementation[end] == "}")
                end += 1
            return implementation[start:end]

        # Compile the production write, advance and reset bodies, not a second
        # implementation of their cursor arithmetic. Only GPU allocation and
        # fence completion are replaced with guarded CPU memory and an explicit
        # reset. This checks the 117-row block and full-stream rollover; it does
        # not establish GPU synchronization or shader/runtime correctness.
        declarations = re.search(r"^#define MAX_SURFACE_UNIFORMS[^\n]+", header, re.M).group(0)
        declarations += "\n" + re.search(r"struct SurfaceUniformsUBO\s*\{.*?\};", header, re.S).group(0)
        methods = "\n".join(definition(signature) for signature in (
            "uint32_t VkStreamBuffer::NextStreamDataBlock()",
            "bool VkSurfaceUniformsBufferWriter::Write(const SurfaceUniforms& data)",
            "void VkSurfaceUniformsBufferWriter::Reset()",
        ))
        text = r'''
#include <cstdint>
#include <cassert>
#include <cstring>
#include <memory>
#include <vector>
#include "palentry.h"
#include "hw_surfaceuniforms.h"
''' + declarations + r'''
struct Allocation { size_t size; };
class VkStreamBuffer
{
public:
    explicit VkStreamBuffer(uint32_t blockSize)
        : UBO(new Allocation{size_t(blockSize) * 300}),
          storage(UBO->size + 128, 0xa5), mBlockSize(blockSize)
    { Data = storage.data() + 64; }
    uint32_t NextStreamDataBlock();
    void Reset() { mStreamDataOffset = 0; }
    bool GuardsIntact() const
    {
        for (size_t i = 0; i < 64; ++i)
            if (storage[i] != 0xa5 || storage[64 + UBO->size + i] != 0xa5) return false;
        return true;
    }
    std::unique_ptr<Allocation> UBO;
    std::vector<uint8_t> storage;
    void* Data = nullptr;
    uint32_t mBlockSize = 0;
    uint32_t mStreamDataOffset = 0;
};
class VkSurfaceUniformsBufferWriter
{
public:
    explicit VkSurfaceUniformsBufferWriter(uint32_t alignment)
        : mBuffer(new VkStreamBuffer(uint32_t((sizeof(SurfaceUniformsUBO) + alignment - 1) / alignment * alignment))) {}
    bool Write(const SurfaceUniforms& data);
    void Reset();
    std::unique_ptr<VkStreamBuffer> mBuffer;
    uint32_t mDataIndex = MAX_SURFACE_UNIFORMS - 1;
    uint32_t mOffset = 0;
};
''' + methods + r'''
int main()
{
    static_assert(MAX_SURFACE_UNIFORMS == 117);
    static_assert(sizeof(SurfaceUniformsUBO) == 65520);
    // The existing stream policy reserves its first and last allocated blocks.
    constexpr uint32_t usableRows = 298 * MAX_SURFACE_UNIFORMS;
    for (uint32_t alignment : {16u, 64u, 256u, 4096u})
    {
        VkSurfaceUniformsBufferWriter writer(alignment);
        uint32_t inEpoch = 0;
        unsigned recycled = 0;
        for (uint32_t n = 0; n < usableRows * 2 + 1; ++n)
        {
            SurfaceUniforms value = {};
            value.uTextureIndex = int(n);
            value.uPBRAdditionalFactors.X = float(n % 201) / 100.f;
            if (!writer.Write(value))
            {
                assert(inEpoch == usableRows);
                assert(writer.mOffset == 0xffffffffu);
                assert(writer.mBuffer->GuardsIntact());
                ++recycled;
                writer.Reset(); // production performs this after waiting for submitted fences
                inEpoch = 0;
                assert(writer.Write(value));
            }
            assert(writer.mDataIndex == inEpoch % MAX_SURFACE_UNIFORMS);
            assert(writer.mDataIndex < MAX_SURFACE_UNIFORMS);
            assert(writer.mOffset == (1 + inEpoch / MAX_SURFACE_UNIFORMS) * writer.mBuffer->mBlockSize);
            assert(writer.mOffset % alignment == 0);
            assert(size_t(writer.mOffset) + sizeof(SurfaceUniformsUBO) <= writer.mBuffer->UBO->size);
            const auto location = static_cast<const uint8_t*>(writer.mBuffer->Data) +
                writer.mOffset + sizeof(SurfaceUniforms) * writer.mDataIndex;
            assert(std::memcmp(location, &value, sizeof(value)) == 0);
            ++inEpoch;
        }
        assert(recycled == 2);
        assert(writer.mBuffer->GuardsIntact());
    }
}
'''
        self.compile_and_run(text, [root / "src/common/utility", root / "src/common/thirdparty",
                                    root / "src/common/rendering/hwrenderer/data"])


if __name__ == "__main__":
    unittest.main()
