#include "g_classicinput.h"

#include <array>
#include <fstream>
#include <iostream>
#include <iterator>
#include <stdexcept>
#include <string>
#include <vector>

namespace
{
using Bytes = std::vector<uint8_t>;

void Require(bool condition, const std::string& message)
{
    if (!condition) throw std::runtime_error(message);
}

void AppendLE32(Bytes& bytes, uint32_t value)
{
    bytes.push_back(uint8_t(value));
    bytes.push_back(uint8_t(value >> 8));
    bytes.push_back(uint8_t(value >> 16));
    bytes.push_back(uint8_t(value >> 24));
}

void SetLE32(Bytes& bytes, size_t offset, uint32_t value)
{
    bytes[offset] = uint8_t(value);
    bytes[offset + 1] = uint8_t(value >> 8);
    bytes[offset + 2] = uint8_t(value >> 16);
    bytes[offset + 3] = uint8_t(value >> 24);
}

Bytes MakeTrailer(const std::array<std::string, 3>& names = { "FEATURES", "PORTNAME", "CMDLINE" })
{
    const std::array<std::string, 3> values = {
        std::string("Crosshair, Quickstart Cache\nfeature-hash") + std::string(2, '\0'),
        "dsda-doom 0.29.4",
        "-iwad \"doom2.wad\" -complevel 2 "
    };
    Bytes wad = { 'P', 'W', 'A', 'D', 0, 0, 0, 0, 0, 0, 0, 0 };
    std::array<uint32_t, 3> offsets{};
    for (size_t i = 0; i < values.size(); ++i)
    {
        offsets[i] = uint32_t(wad.size());
        wad.insert(wad.end(), values[i].begin(), values[i].end());
    }

    const uint32_t directoryOffset = uint32_t(wad.size());
    SetLE32(wad, 4, 3);
    SetLE32(wad, 8, directoryOffset);
    for (size_t i = 0; i < values.size(); ++i)
    {
        AppendLE32(wad, offsets[i]);
        AppendLE32(wad, uint32_t(values[i].size()));
        for (size_t j = 0; j < 8; ++j)
            wad.push_back(j < names[i].size() ? uint8_t(names[i][j]) : 0);
    }
    return wad;
}

Bytes MakeDemo(bool withEndMarker = true, bool withTrailer = false)
{
    Bytes demo = { 109, 3, 1, 1, 0, 0, 0, 0, 0, 1, 0, 0, 0 };
    // Forward +1, side -1, signed yaw -128, attack/use.
    demo.insert(demo.end(), { 1, 255, 128, 3 });
    // Explicit classic weapon group 7 (chainsaw).
    demo.insert(demo.end(), { 0, 0, 0, 0x3c });
    if (withEndMarker) demo.push_back(0x80);
    if (withTrailer)
    {
        const Bytes trailer = MakeTrailer();
        demo.insert(demo.end(), trailer.begin(), trailer.end());
    }
    return demo;
}

bool Parse(const Bytes& bytes, ClassicInput::Header& header, std::string& error, bool mapxx = true)
{
    return ClassicInput::Parse(bytes.data(), bytes.size(), mapxx, header, error);
}

void ExpectFailure(const Bytes& bytes, const std::string& expectedError)
{
    ClassicInput::Header header;
    std::string error;
    Require(!Parse(bytes, header, error), "invalid input was accepted");
    Require(error.find(expectedError) != std::string::npos,
        "unexpected parser error: " + error + " (wanted '" + expectedError + "')");
}

void TestValidHeaderTicsAndWeapon()
{
    const Bytes bytes = MakeDemo();
    ClassicInput::Header header;
    std::string error;
    Require(Parse(bytes, header, error), "valid v109 input rejected: " + error);
    Require(header.skill == 3 && header.episode == 1 && header.map == 1,
        "v109 map/skill header decoded incorrectly");
    Require(header.tics == 2 && header.endMarkerOffset == 21,
        "tic count or end-marker offset is incorrect");
    Require(!header.respawn && !header.fast && !header.noMonsters,
        "game flags decoded incorrectly");

    ClassicInput::Tic tic;
    Require(ClassicInput::DecodeTic(bytes.data() + ClassicInput::HeaderSize, 4, tic, error),
        "valid movement tic rejected: " + error);
    Require(tic.forward == 256 && tic.side == -256 && tic.yaw == -32768 &&
        tic.buttons == 3 && tic.weapon == -1, "movement tic fields decoded incorrectly");
    Require(ClassicInput::DecodeTic(bytes.data() + ClassicInput::HeaderSize + 4, 4, tic, error),
        "valid weapon tic rejected: " + error);
    Require(tic.weapon == 7, "classic chainsaw selection was not preserved");

    Bytes superShotgun = MakeDemo();
    superShotgun[ClassicInput::HeaderSize + 4 + 3] = 0x54; // change + slot 3 + extra weapon
    Require(ClassicInput::DecodeTic(superShotgun.data() + ClassicInput::HeaderSize + 4, 4, tic, error),
        "valid Doom II super-shotgun selection rejected: " + error);
    Require(tic.weapon == 8, "classic super-shotgun extra-weapon bit was not preserved");
}

void TestDsdaTrailer()
{
    const Bytes bytes = MakeDemo(true, true);
    ClassicInput::Header header;
    std::string error;
    Require(Parse(bytes, header, error), "valid DSDA PWAD trailer rejected: " + error);
    Require(header.trailer.present && header.trailer.offset == 22 &&
        header.trailer.size == bytes.size() - header.trailer.offset,
        "DSDA trailer bounds were not preserved");
    Require(header.trailer.portName == "dsda-doom 0.29.4",
        "DSDA PORTNAME provenance was lost");
    Require(header.trailer.commandLine.find("-complevel 2") != std::string::npos,
        "DSDA CMDLINE provenance was lost");
    Require(header.trailer.features.size() == 42 && header.trailer.features.back() == '\0',
        "DSDA FEATURES bytes, including NUL padding, were not preserved");
}

void TestGameFlags()
{
    Bytes bytes = MakeDemo();
    bytes[5] = 1;
    bytes[6] = 1;
    bytes[7] = 1;
    ClassicInput::Header header;
    std::string error;
    Require(Parse(bytes, header, error), "valid game flags rejected: " + error);
    Require(header.respawn && header.fast && header.noMonsters,
        "respawn/fast/no-monsters header flags were not decoded");

    bytes[4] = 1;
    ExpectFailure(bytes, "deathmatch classic demos are not supported");
}

void TestInvalidInputs()
{
    Bytes bytes = MakeDemo();
    bytes.resize(12);
    ExpectFailure(bytes, "13-byte header");

    bytes = { 109, 3, 1, 1, 0, 0, 0, 0, 0, 1, 0, 0, 0, 1, 2 };
    ExpectFailure(bytes, "Truncated classic input tic");

    ExpectFailure(MakeDemo(false), "missing its 0x80 end marker");

    bytes = MakeDemo();
    bytes[0] = 111;
    ExpectFailure(bytes, "only Doom v1.9 version-109 short-tic");

    bytes = MakeDemo();
    bytes[10] = 1;
    ExpectFailure(bytes, "single-player");

    bytes = MakeDemo();
    bytes[ClassicInput::HeaderSize + 3] = 0x80;
    ExpectFailure(bytes, "special commands");

    bytes = MakeDemo();
    bytes[ClassicInput::HeaderSize + 3] = 0x40;
    ExpectFailure(bytes, "invalid extra-weapon selection");

    bytes = MakeDemo();
    bytes.push_back(0x41);
    ExpectFailure(bytes, "unsupported trailing data");

    bytes = MakeDemo();
    bytes.insert(bytes.end(), { 'P', 'W', 'A', 'D' });
    ExpectFailure(bytes, "unsupported trailing data");

    bytes = MakeDemo(true, true);
    const size_t trailerOffset = 22;
    SetLE32(bytes, trailerOffset + 8, 0xffffffffu);
    ExpectFailure(bytes, "directory bounds");

    bytes = MakeDemo(true, true);
    // Rename CMDLINE to an unsupported lump; valid WAD framing must not hide it.
    const size_t directory = trailerOffset + ClassicInput::ReadLE32(bytes.data() + trailerOffset + 8);
    const std::array<uint8_t, 8> unknownName = { 'O', 'T', 'H', 'E', 'R', 0, 0, 0 };
    for (size_t i = 0; i < unknownName.size(); ++i)
        bytes[directory + 2 * 16 + 8 + i] = unknownName[i];
    ExpectFailure(bytes, "Unsupported or duplicate DSDA PWAD trailer lump");

    bytes = MakeDemo(true, true);
    bytes[trailerOffset + 12 + 42] = 'x'; // Change the PORTNAME prefix.
    ExpectFailure(bytes, "PORTNAME does not identify DSDA-Doom");

    bytes = MakeDemo();
    bytes[5] = 2;
    ExpectFailure(bytes, "invalid respawn, fast, or no-monsters flags");

    const uint8_t tiny[13] = { 109, 3, 1, 1, 0, 0, 0, 0, 0, 1, 0, 0, 0 };
    ClassicInput::Header header;
    std::string error;
    Require(!ClassicInput::Parse(tiny, ClassicInput::MaxFileSize + 1, true, header, error) &&
        error.find("8 MiB safety limit") != std::string::npos,
        "oversized input was not rejected before reading or allocating");
}

void TestSuppliedMap01(const std::string& path)
{
    std::ifstream file(path, std::ios::binary);
    Require(bool(file), "cannot open supplied DSDA MAP01 demo: " + path);
    const Bytes bytes((std::istreambuf_iterator<char>(file)), std::istreambuf_iterator<char>());
    ClassicInput::Header header;
    std::string error;
    Require(Parse(bytes, header, error), "supplied MAP01 demo rejected: " + error);
    Require(header.skill == 3 && header.episode == 1 && header.map == 1 && header.tics == 1431,
        "supplied MAP01 demo header or tic count changed");
    Require(header.endMarkerOffset == 5737 && header.trailer.present && header.trailer.size == 211,
        "supplied MAP01 demo end marker or DSDA trailer bounds are incorrect");
    Require(header.trailer.portName == "dsda-doom 0.29.4" &&
        header.trailer.commandLine.find("-complevel 2") != std::string::npos,
        "supplied MAP01 DSDA provenance was not retained");
}

void TestGeneratedV109(const std::string& path)
{
    std::ifstream file(path, std::ios::binary);
    Require(bool(file), "cannot open generated vanilla demo: " + path);
    const Bytes bytes((std::istreambuf_iterator<char>(file)), std::istreambuf_iterator<char>());
    ClassicInput::Header header;
    std::string error;
    Require(Parse(bytes, header, error), "generated v109 demo rejected: " + error);
    Require(header.skill == 2 && header.episode == 1 && header.map == 1,
        "generated v109 demo has incorrect MAP01/skill header");
    Require(header.tics > 0 && header.endMarkerOffset == bytes.size() - 1 && !header.trailer.present,
        "generated v109 demo has an invalid tic stream, marker, or unexpected trailer");
}
}

int main(int argc, char** argv)
{
    try
    {
        TestValidHeaderTicsAndWeapon();
        TestDsdaTrailer();
        TestGameFlags();
        TestInvalidInputs();
        if (argc > 2 && std::string(argv[1]) == "--generated-v109") TestGeneratedV109(argv[2]);
        else if (argc > 1) TestSuppliedMap01(argv[1]);
        std::cout << "classic input parser tests passed\n";
        return 0;
    }
    catch (const std::exception& error)
    {
        std::cerr << "classic input parser test failed: " << error.what() << '\n';
        return 1;
    }
}
