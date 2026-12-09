#pragma once

#include "matrix.h"
#include "hw_shadowpuppetmesh.h"
#include "hw_shadowpuppetbudget.h"
#include <array>
#include <unordered_set>
#include <vector>

class AActor;
struct FDynamicLight;
struct HWDrawInfo;

struct HWShadowPuppetLightSet
{
	// The local flashlight add-on uses up to five spots at one optical origin.
	static constexpr unsigned MaxBeams = 5;
	std::array<const FDynamicLight*, MaxBeams> Beams{};
	unsigned Count = 0;

	bool Contains(const FDynamicLight* light) const
	{
		for (unsigned i = 0; i < Count; ++i)
			if (Beams[i] == light) return true;
		return false;
	}
};

struct HWShadowPuppetScene
{
	struct CasterSnapshot
	{
		const AActor* Actor;
		FVector3 TopLeft, Across, Down;
	};
	static constexpr unsigned MaxCasterSnapshots = 16;
	HWShadowPuppetLightSet Flashlight;
	FVector3 Origin;
	VSMatrix LightProjection = VSMatrix::identity();
	HWShadowPuppetMesh Mesh;
	HWShadowPuppetBudget Budget;
	unsigned OffscreenCasters = 0;
	std::unordered_set<const AActor*> Casters;
	// Populated only by the explicit state observer, from the accepted mesh card.
	std::vector<CasterSnapshot> CasterSnapshots;
};

bool BuildShadowPuppetScene(HWDrawInfo& di, HWShadowPuppetScene& scene, bool stencil);
VSMatrix ShadowPuppetVulkanProjection(const VSMatrix& projection, const VSMatrix& view);

extern thread_local HWShadowPuppetLightSet HWShadowPuppetFlashlight;
