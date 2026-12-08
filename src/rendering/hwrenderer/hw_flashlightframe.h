#pragma once

#include "quaternion.h"
#include <cmath>

// Render-only optical frame. Keeping the mount, beam and shadow projection in
// one frame avoids mixing a game-tic light with an interpolated player view.
struct HWFlashlightFrame
{
	DVector3 Position, Direction, Up;
};

inline bool HWFiniteFlashlightVector(const DVector3& vector)
{
	return std::isfinite(vector.X) && std::isfinite(vector.Y) && std::isfinite(vector.Z);
}

inline bool HWBuildFlashlightFrame(const DVector3& eye, const DQuaternion& rotation,
	const DVector3& mount, const DVector3& localDirection, HWFlashlightFrame& frame)
{
	// These vectors are supplied by the optional add-on. Reject malformed or
	// uninitialised state instead of passing NaNs into the projection/sector lookup.
	if (!HWFiniteFlashlightVector(eye) || !HWFiniteFlashlightVector(mount) ||
		!(std::abs(localDirection.LengthSquared() - 1.0) <= 1e-5) ||
		!(std::abs(rotation.LengthSquared() - 1.0) <= 1e-5))
		return false;
	frame.Position = eye + rotation * mount;
	frame.Direction = rotation * localDirection;
	frame.Up = rotation * DVector3(0.0, 0.0, 1.0);
	return HWFiniteFlashlightVector(frame.Position) && HWFiniteFlashlightVector(frame.Direction) &&
		HWFiniteFlashlightVector(frame.Up);
}

inline bool HWFlashlightProjectionUp(const DVector3& direction, const DVector3& referenceUp,
	DVector3& up)
{
	const double directionLength = direction.LengthSquared();
	if (!HWFiniteFlashlightVector(direction) || !HWFiniteFlashlightVector(referenceUp) ||
		!std::isfinite(directionLength) || directionLength < 1e-12)
		return false;
	// Carry head roll through the pole. Switching between world-up axes at a
	// pitch threshold rotates the depth texel grid abruptly while the lamp moves
	// smoothly. A valid local flashlight never aims parallel to its head-up axis.
	up = referenceUp - direction * ((referenceUp | direction) / directionLength);
	const double upLength = up.LengthSquared();
	if (!std::isfinite(upLength) || upLength < 1e-12) return false;
	up /= std::sqrt(upLength);
	return HWFiniteFlashlightVector(up);
}
