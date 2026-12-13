// Classic Doom 1.9 short-tic input parsing. Simulation policy lives in g_game.cpp.
#pragma once

#include <array>
#include <cstddef>
#include <cstdint>
#include <string>
#include <utility>

namespace ClassicInput
{
constexpr size_t HeaderSize = 13;
constexpr size_t MaxFileSize = 8 * 1024 * 1024;

struct TrailerMetadata
{
    bool present = false;
    size_t offset = 0; // Offset of the complete PWAD trailer in the original file.
    size_t size = 0;
    std::string features;
    std::string portName;
    std::string commandLine;
};

struct Header
{
    unsigned skill = 0, episode = 0, map = 0;
    bool respawn = false, fast = false, noMonsters = false;
    size_t tics = 0;
    size_t endMarkerOffset = 0;
    TrailerMetadata trailer;
};

// Native demo CVar backup deliberately omits latched CVars. These two imported
// startup settings need their own ownership, without altering the latch queue.
struct StartupValues
{
    bool captured = false;
    int skill = 0, deathmatch = 0;
    void Capture(int currentSkill, int currentDeathmatch)
    {
        skill = currentSkill; deathmatch = currentDeathmatch; captured = true;
    }
    template<class RestoreValues> void Restore(RestoreValues restore)
    {
        if (!captured) return;
        captured = false;
        restore(skill, deathmatch);
    }
};

struct Tic
{
    int16_t forward = 0, side = 0, yaw = 0;
    uint32_t buttons = 0;
    int weapon = -1; // Original zero-based Doom weapon group, 7 = chainsaw.
};

template<class Actor> inline bool OwnsInventory(Actor* owner, Actor* requested)
{
    if (!owner || !requested) return false;
    for (Actor* item = owner->Inventory; item; item = item->Inventory)
        if (item == requested) return true;
    return false;
}

inline int SignedByte(uint8_t value)
{
    return value < 128 ? int(value) : int(value) - 256;
}

inline bool DecodeTic(const uint8_t* data, size_t size, Tic& out, std::string& error)
{
    error.clear();
    if (!data || size < 4) { error = "Truncated classic input tic"; return false; }
    const unsigned buttons = data[3];
    if (buttons & 0x80)
    {
        error = "Classic pause/save special commands are not supported";
        return false;
    }
    const bool extraWeapon = (buttons & 0x40) != 0;
    if ((!(buttons & 4) && (buttons & 0x38)) ||
        (extraWeapon && (!(buttons & 4) || ((buttons >> 3) & 7) != 2)))
    {
        error = "Classic tic uses reserved button or invalid extra-weapon selection bits";
        return false;
    }
    // Multiplication, rather than left-shifting negative signed values, is defined.
    out.forward = int16_t(SignedByte(data[0]) * 256);
    out.side = int16_t(SignedByte(data[1]) * 256);
    out.yaw = int16_t(SignedByte(data[2]) * 256);
    out.buttons = buttons & 3; // Doom and current engine agree on attack/use bits.
    out.weapon = buttons & 4 ? int((buttons >> 3) & 7) : -1;
    // Doom II 1.9 uses the extra-weapon bit with slot 3 to select the super shotgun.
    if (extraWeapon) out.weapon = 8;
    return true;
}

inline uint32_t ReadLE32(const uint8_t* data)
{
    return uint32_t(data[0]) | (uint32_t(data[1]) << 8) |
        (uint32_t(data[2]) << 16) | (uint32_t(data[3]) << 24);
}

inline bool IsMetadataText(const std::string& value)
{
    bool padding = false;
    for (unsigned char ch : value)
    {
        if (ch == 0)
        {
            padding = true;
            continue;
        }
        if (padding || (ch < 0x20 && ch != '\t' && ch != '\r' && ch != '\n') || ch > 0x7e)
            return false;
    }
    return true;
}

inline bool IsDsdaPortName(const std::string& value)
{
    static constexpr char prefix[] = "dsda-doom ";
    if (value.size() < sizeof(prefix) - 1) return false;
    for (size_t i = 0; i < sizeof(prefix) - 1; ++i)
    {
        unsigned char ch = static_cast<unsigned char>(value[i]);
        if (ch >= 'A' && ch <= 'Z') ch = static_cast<unsigned char>(ch + ('a' - 'A'));
        if (ch != static_cast<unsigned char>(prefix[i])) return false;
    }
    return true;
}

inline bool ParseDsdaTrailer(const uint8_t* data, size_t size, size_t fileOffset,
    TrailerMetadata& out, std::string& error)
{
    if (!data || size < 12 || data[0] != 'P' || data[1] != 'W' || data[2] != 'A' || data[3] != 'D')
    {
        error = "Classic input has unsupported trailing data; only a DSDA PWAD metadata trailer is supported";
        return false;
    }

    const uint32_t lumpCount = ReadLE32(data + 4);
    const uint32_t directoryOffset = ReadLE32(data + 8);
    if (lumpCount != 3)
    {
        error = "Unsupported DSDA metadata trailer: expected FEATURES, PORTNAME, and CMDLINE lumps";
        return false;
    }
    if (directoryOffset < 12 || directoryOffset > size ||
        size_t(lumpCount) > (size - directoryOffset) / 16 ||
        size_t(directoryOffset) + size_t(lumpCount) * 16 != size)
    {
        error = "Malformed DSDA PWAD trailer directory bounds";
        return false;
    }

    struct Entry { std::string name; uint32_t offset = 0, size = 0; };
    std::array<Entry, 3> entries;
    for (size_t i = 0; i < entries.size(); ++i)
    {
        const uint8_t* row = data + directoryOffset + i * 16;
        Entry& entry = entries[i];
        entry.offset = ReadLE32(row);
        entry.size = ReadLE32(row + 4);

        size_t nameLength = 0;
        while (nameLength < 8 && row[8 + nameLength] != 0) ++nameLength;
        if (nameLength == 0)
        {
            error = "Malformed DSDA PWAD trailer lump name";
            return false;
        }
        for (size_t j = nameLength; j < 8; ++j)
        {
            if (row[8 + j] != 0)
            {
                error = "Malformed DSDA PWAD trailer lump name padding";
                return false;
            }
        }
        for (size_t j = 0; j < nameLength; ++j)
        {
            const uint8_t ch = row[8 + j];
            if (!((ch >= 'A' && ch <= 'Z') || (ch >= '0' && ch <= '9') || ch == '_'))
            {
                error = "Malformed DSDA PWAD trailer lump name";
                return false;
            }
        }
        entry.name.assign(reinterpret_cast<const char*>(row + 8), nameLength);

        if (entry.size == 0 || entry.offset < 12 || entry.offset > directoryOffset ||
            entry.size > directoryOffset - entry.offset)
        {
            error = "Malformed DSDA PWAD trailer lump bounds";
            return false;
        }
    }

    for (size_t i = 0; i < entries.size(); ++i)
    {
        for (size_t j = i + 1; j < entries.size(); ++j)
        {
            const Entry& a = entries[i];
            const Entry& b = entries[j];
            if (a.offset < b.offset + b.size && b.offset < a.offset + a.size)
            {
                error = "Overlapping DSDA PWAD trailer metadata lumps";
                return false;
            }
        }
    }

    TrailerMetadata parsed;
    parsed.offset = fileOffset;
    parsed.size = size;
    bool haveFeatures = false, havePortName = false, haveCommandLine = false;
    for (const Entry& entry : entries)
    {
        std::string value(reinterpret_cast<const char*>(data + entry.offset), entry.size);
        if (!IsMetadataText(value))
        {
            error = "DSDA PWAD trailer contains non-text or malformed metadata";
            return false;
        }

        if (entry.name == "FEATURES" && !haveFeatures)
        {
            parsed.features = std::move(value);
            haveFeatures = true;
        }
        else if (entry.name == "PORTNAME" && !havePortName)
        {
            parsed.portName = std::move(value);
            havePortName = true;
        }
        else if (entry.name == "CMDLINE" && !haveCommandLine)
        {
            parsed.commandLine = std::move(value);
            haveCommandLine = true;
        }
        else
        {
            error = "Unsupported or duplicate DSDA PWAD trailer lump '" + entry.name + "'";
            return false;
        }
    }
    if (!haveFeatures || !havePortName || !haveCommandLine)
    {
        error = "Unsupported DSDA metadata trailer: required metadata lump is missing";
        return false;
    }
    if (!IsDsdaPortName(parsed.portName))
    {
        error = "Unsupported PWAD metadata trailer: PORTNAME does not identify DSDA-Doom";
        return false;
    }

    parsed.present = true;
    out = std::move(parsed);
    return true;
}

inline bool Parse(const uint8_t* data, size_t size, bool mapxx, Header& out, std::string& error)
{
    error.clear();
    out = {};
    if (!data) { error = "Classic input data is missing"; return false; }
    if (size > MaxFileSize)
    {
        error = "Classic input exceeds the 8 MiB safety limit";
        return false;
    }
    if (size < HeaderSize + 1)
    {
        error = "Classic input needs a complete 13-byte header and 0x80 end marker";
        return false;
    }
    if (data[0] != 109)
    {
        error = "Unsupported classic demo version " + std::to_string(unsigned(data[0])) +
            "; only Doom v1.9 version-109 short-tic input is supported";
        return false;
    }
    if (data[1] > 4 || !data[2] || !data[3] ||
        (mapxx ? data[2] != 1 || data[3] > 32 : data[2] > 4 || data[3] > 9))
    {
        error = "Classic input has an unsupported skill, episode, or map header";
        return false;
    }
    if (data[4] != 0)
    {
        error = "Multiplayer or deathmatch classic demos are not supported; single-player is required";
        return false;
    }
    if (data[8] != 0 || data[9] != 1 || data[10] || data[11] || data[12])
    {
        error = "Only single-player classic input with console player zero is supported";
        return false;
    }
    if (data[5] > 1 || data[6] > 1 || data[7] > 1)
    {
        error = "Classic input has invalid respawn, fast, or no-monsters flags";
        return false;
    }

    Header parsed;
    parsed.skill = data[1]; parsed.episode = data[2]; parsed.map = data[3];
    parsed.respawn = data[5] != 0; parsed.fast = data[6] != 0; parsed.noMonsters = data[7] != 0;
    size_t offset = HeaderSize;
    while (offset < size)
    {
        if (data[offset] == 0x80)
        {
            if (!parsed.tics)
            {
                error = "Classic input contains no tic commands";
                return false;
            }
            parsed.endMarkerOffset = offset;
            if (offset + 1 < size && !ParseDsdaTrailer(data + offset + 1,
                size - offset - 1, offset + 1, parsed.trailer, error))
                return false;
            out = std::move(parsed);
            return true;
        }

        Tic tic;
        if (!DecodeTic(data + offset, size - offset, tic, error)) return false;
        offset += 4;
        ++parsed.tics;
    }
    error = "Classic input is missing its 0x80 end marker";
    return false;
}
}
