#pragma once

#include "vectors.h"

// A submitted special sprite can be sheared by pixel-stretch compensation.
// Its centered parallelogram has two distinct corner radii; UV mirroring
// exchanges them without changing the geometry.
inline float HWShadowPuppetCardRadius(const FVector3& across, const FVector3& down)
{
	const auto diagonal = across + down;
	const auto opposite = across - down;
	const auto& widest = diagonal.LengthSquared() >= opposite.LengthSquared() ? diagonal : opposite;
	return float(widest.Length() * 0.5);
}
