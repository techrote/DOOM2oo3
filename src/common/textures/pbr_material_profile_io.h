#pragma once

#include "pbr_material_tuning.h"
#include <algorithm>
#include <cmath>
#include <ostream>
#include <sstream>
#include <string>
#include <utility>

// Original five-field profiles keep unit self-emission. New six-field rows
// are all-or-nothing: malformed trailing values never become partial edits.
inline bool ParsePBRMaterialOverride(const std::string& line, std::string& key,
	PBRMaterialTuning& tuning)
{
	std::istringstream row(line);
	std::string parsedKey;
	std::array<int, 6> values = { 0, 0, 100, 100, 100, 100 };
	if (!(row >> parsedKey) || parsedKey.front() == '#')
		return false;
	for (size_t i = 0; i < 5; ++i)
	{
		if (!(row >> values[i]))
			return false;
	}
	row >> std::ws;
	if (!row.eof())
	{
		if (!(row >> values[5]))
			return false;
		row >> std::ws;
		if (!row.eof())
			return false;
	}
	PBRMaterialTuning parsed;
	for (size_t i = 0; i < values.size(); ++i)
		parsed.Values[i] = std::clamp(values[i], i < 2 ? -100 : 0, i < 2 ? 100 : 200) / 100.f;
	key = std::move(parsedKey);
	tuning = parsed;
	return true;
}

inline void WritePBRMaterialOverride(std::ostream& output, const std::string& key,
	const PBRMaterialTuning& tuning)
{
	output << key;
	for (float value : tuning.Values)
		output << ' ' << std::lround(value * 100.f);
	output << '\n';
}
