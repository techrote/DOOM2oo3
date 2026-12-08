#pragma once

#include <cstddef>

// Bound the complete optical scene before any native buffer upload. Reserve
// complete sprite masks; an exhausted scene falls back as a whole rather than
// dropping whichever casters happened to be visited after the budget limit.
struct HWShadowPuppetBudget
{
	static constexpr std::size_t Limit = 65536;
	std::size_t Used = 0;
	bool Exhausted = false;

	bool Reserve(std::size_t rectangles, std::size_t edges)
	{
		if (Exhausted) return false;
		if (rectangles > Limit || edges > Limit - rectangles ||
			Used > Limit - rectangles - edges)
		{
			Exhausted = true;
			return false;
		}
		Used += rectangles + edges;
		return true;
	}
};
