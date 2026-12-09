#include "hw_flashlightframe.h"
#include "hw_shadowpuppetbudget.h"
#include "hw_shadowpuppetbounds.h"
#include "matrix.h"
#include <array>
#include <algorithm>
#include <cstdlib>
#include <iostream>
#include <limits>

namespace
{
unsigned checks = 0;
void require(bool value, const char* label)
{
	++checks;
	if (!value) { std::cerr << "FAIL: " << label << '\n'; std::exit(1); }
}
double radians(double degrees) { return degrees * 3.14159265358979323846 / 180.0; }

DQuaternion rotation(double yaw, double pitch, double roll)
{
	const auto qx = DQuaternion(std::sin(radians(roll) * .5), 0, 0, std::cos(radians(roll) * .5));
	const auto qy = DQuaternion(0, std::sin(radians(pitch) * .5), 0, std::cos(radians(pitch) * .5));
	const auto qz = DQuaternion(0, 0, std::sin(radians(yaw) * .5), std::cos(radians(yaw) * .5));
	return qz * qy * qx;
}

// Independent Euler matrix oracle: no engine quaternion/vector rotation.
DVector3 expectedRotation(DVector3 p, double yaw, double pitch, double roll)
{
	const double sy = std::sin(radians(yaw)), cy = std::cos(radians(yaw));
	const double sp = std::sin(radians(pitch)), cp = std::cos(radians(pitch));
	const double sr = std::sin(radians(roll)), cr = std::cos(radians(roll));
	const double x1 = p.X, y1 = cr * p.Y - sr * p.Z, z1 = sr * p.Y + cr * p.Z;
	const double x2 = cp * x1 + sp * z1, y2 = y1, z2 = -sp * x1 + cp * z1;
	return {cy * x2 - sy * y2, sy * x2 + cy * y2, z2};
}

double squaredDistance(const DVector3& a, const DVector3& b) { return (a - b).LengthSquared(); }

DVector3 unit(DVector3 vector)
{
	return vector / std::sqrt(vector.LengthSquared());
}

void frameCases()
{
	const DVector3 mount(7, -12, 16), local = unit(DVector3(1, .27, -.38));
	for (double yaw : {-359.0, -180.0, -71.0, 0.0, 53.0, 180.0, 359.0})
	for (double pitch : {-95.0, -90.0, -78.6, -30.0, 0.0, 30.0, 78.6, 90.0, 95.0})
	for (double roll : {-20.0, 0.0, 15.0})
	for (double fraction : {0.0, .125, .5, .875, 1.0})
	{
		const DVector3 eye(640 + fraction * 12, -320 - fraction * 6, 41 + fraction * 3);
		HWFlashlightFrame frame;
		require(HWBuildFlashlightFrame(eye, rotation(yaw, pitch, roll), mount, local, frame), "valid optical frame");
		require(squaredDistance(frame.Position, eye + expectedRotation(mount, yaw, pitch, roll)) < 1e-20, "mount follows presented eye");
		require(squaredDistance(frame.Direction, expectedRotation(local, yaw, pitch, roll)) < 1e-22, "beam follows presented orientation");
		require(squaredDistance(frame.Up, expectedRotation(DVector3(0, 0, 1), yaw, pitch, roll)) < 1e-22, "head roll transported");
		DVector3 up;
		require(HWFlashlightProjectionUp(frame.Direction, frame.Up, up), "valid projection basis");
		require(std::abs(up | frame.Direction) < 1e-12, "basis orthogonal to beam");
		require(std::abs(up.LengthSquared() - 1) < 1e-12, "basis normalized");
		// Replay the same displayed pose as a settled frame. The simulation
		// history must not alter where the receiver sees the lamp or its shadow.
		HWFlashlightFrame settled;
		require(HWBuildFlashlightFrame(eye, rotation(yaw, pitch, roll), mount, local, settled), "settled replay valid");
		require(settled.Position == frame.Position && settled.Direction == frame.Direction && settled.Up == frame.Up,
			"moving and settled displayed pose agree");
	}
}

void invalidCases()
{
	const auto nan = std::numeric_limits<double>::quiet_NaN();
	const auto inf = std::numeric_limits<double>::infinity();
	HWFlashlightFrame frame;
	const auto identity = DQuaternion::Identity();
	require(!HWBuildFlashlightFrame({inf, 0, 0}, identity, {0, 0, 0}, {1, 0, 0}, frame), "nonfinite eye rejected");
	require(!HWBuildFlashlightFrame({0, 0, 0}, identity, {0, nan, 0}, {1, 0, 0}, frame), "nonfinite mount rejected");
	for (const auto& invalid : {DVector3(0, 0, 0), DVector3(2, 0, 0), DVector3(nan, 0, 0), DVector3(0, inf, 0)})
		require(!HWBuildFlashlightFrame({0, 0, 0}, identity, {0, 0, 0}, invalid, frame), "invalid beam rejected");
	require(!HWBuildFlashlightFrame({0, 0, 0}, {0, 0, 0, 2}, {0, 0, 0}, {1, 0, 0}, frame), "nonunit rotation rejected");
	DVector3 up;
	require(!HWFlashlightProjectionUp({0, 0, 0}, {0, 0, 1}, up), "zero beam rejected");
	require(!HWFlashlightProjectionUp({1, 0, 0}, {1, 0, 0}, up), "parallel up rejected");
	require(!HWFlashlightProjectionUp({nan, 0, 0}, {0, 0, 1}, up), "nonfinite projection rejected");
	require(!HWFlashlightProjectionUp({1, 0, 0}, {0, inf, 1}, up), "nonfinite up rejected");
}

void budgetCases()
{
	HWShadowPuppetBudget budget;
	require(budget.Reserve(0, 0) && budget.Used == 0 && !budget.Exhausted, "empty scene budget");
	// A full 256-caster stencil regression with moderate masks must fit.
	for (int actor = 0; actor < 256; ++actor)
		require(budget.Reserve(96, 160), "256 complete masks fit exactly");
	require(budget.Used == HWShadowPuppetBudget::Limit && !budget.Exhausted, "exact bound is usable");
	require(!budget.Reserve(1, 0) && budget.Exhausted, "next whole mask falls back");
	require(budget.Used == HWShadowPuppetBudget::Limit, "overflow never partially appends");
	require(!budget.Reserve(0, 0), "overflowed scene cannot resume partial shadows");
	HWShadowPuppetBudget nextFrame;
	require(nextFrame.Reserve(128, 256) && nextFrame.Used == 384, "next frame owns independent budget");
	const auto maximum = std::numeric_limits<std::size_t>::max();
	for (const auto pair : {std::pair<std::size_t, std::size_t>(maximum, 1),
		std::pair<std::size_t, std::size_t>(1, maximum),
		std::pair<std::size_t, std::size_t>(maximum, maximum)})
	{
		HWShadowPuppetBudget malformed;
		require(!malformed.Reserve(pair.first, pair.second) && malformed.Exhausted && malformed.Used == 0,
			"malformed mask sizes cannot wrap capacity arithmetic");
	}
}

std::array<double, 3> cardBoundsCases()
{
	// Exercise the actual special-sprite transform: unstretch, roll, restretch.
	// The oracle is the distance to each separately transformed corner, not
	// the candidate's choice of diagonal.
	Matrix3x4 transform;
	transform.MakeIdentity();
	transform.Scale(1.f, 1.f / 1.2f, 1.f);
	transform.Rotate(-1.f, 0.f, 0.f, 45.f);
	transform.Scale(1.f, 1.2f, 1.f);
	const std::array<FVector3, 4> corners = {
		transform * FVector3(0.f, 0.f, 0.f),
		transform * FVector3(0.f, 0.f, 64.f),
		transform * FVector3(0.f, -64.f, 0.f),
		transform * FVector3(0.f, -64.f, 64.f)
	};
	const auto center = (corners[0] + corners[1] + corners[2] + corners[3]) * 0.25f;
	const auto across = corners[0] - corners[1]; // horizontal UV mirror
	const auto down = corners[2] - corners[0];
	const float radius = HWShadowPuppetCardRadius(across, down);
	const float oldRadius = float((across + down).Length() * 0.5);
	DVector3 farthest{};
	double maximumCornerDistance = -1;
	for (const auto& corner : corners)
	{
		const auto delta = corner - center;
		const auto distance = delta.Length();
		if (distance > maximumCornerDistance)
		{
			maximumCornerDistance = distance;
			farthest = DVector3(delta.X, delta.Y, delta.Z);
		}
	}
	require(maximumCornerDistance > oldRadius + 1.0, "old one-diagonal bound misses a real transformed corner");
	for (float flipX : {-1.f, 1.f})
	for (float flipY : {-1.f, 1.f})
	{
		const float mirroredRadius = HWShadowPuppetCardRadius(across * flipX, down * flipY);
		require(mirroredRadius == radius, "UV mirrors leave geometric radius unchanged");
		for (const auto& corner : corners)
			require((corner - center).Length() <= mirroredRadius + 1e-4,
				"candidate sphere contains every independently transformed corner");
	}
	const FVector3 uprightAcross(64.f, 0.f, 0.f), uprightDown(0.f, -96.f, 0.f);
	require(HWShadowPuppetCardRadius(uprightAcross, uprightDown) ==
		float((uprightAcross + uprightDown).Length() * 0.5), "ordinary upright radius is unchanged");

	// A non-edge-on card can reach the lamp even when its center is just
	// outside the old radius-plus-extent rejection boundary.
	const DVector3 relative = unit(farthest) * -405.0 + DVector3(5.0, 0.0, 0.0);
	double nearestCorner = std::numeric_limits<double>::infinity();
	for (const auto& corner : corners)
	{
		const auto delta = corner - center;
		nearestCorner = std::min(nearestCorner,
			(relative + DVector3(delta.X, delta.Y, delta.Z)).Length());
	}
	require(relative.Length() > 360.0 + oldRadius, "old range rejection loses the card");
	require(nearestCorner < 360.0, "an actual card corner remains inside the light range");
	require(relative.Length() <= 360.0 + radius, "conservative range bound retains the card");
	return {oldRadius, radius, nearestCorner};
}

std::pair<double, double> poleSweep()
{
	double candidateMinimum = 1, donorMinimum = 1;
	DVector3 previous{}, donorPrevious{};
	bool first = true;
	// Cross both old |pitch|=asin(.98) basis switches and the exact pole.
	// The camera-independent trigonometric oracle demands a continuous roll.
	for (int step = -10000; step <= 10000; ++step)
	{
		const double pitch = step * .01;
		HWFlashlightFrame frame;
		require(HWBuildFlashlightFrame({0, 0, 41}, rotation(47, pitch, 0), {0, 0, 12}, {1, 0, 0}, frame), "pole frame valid");
		DVector3 up;
		require(HWFlashlightProjectionUp(frame.Direction, frame.Up, up), "pole basis valid");
		const auto oracle = expectedRotation(DVector3(0, 0, 1), 47, pitch, 0);
		require(squaredDistance(up, oracle) < 1e-22, "continuous pole orientation");
		// Preserve the donor failure as an explicit negative control. This is
		// its world-up selection, expressed in Doom's Z-up coordinates.
		const auto donorReference = std::abs(frame.Direction.Z) < .98 ? DVector3(0, 0, 1) : DVector3(0, 1, 0);
		const auto donor = unit(donorReference - frame.Direction * (donorReference | frame.Direction));
		if (!first)
		{
			candidateMinimum = std::min(candidateMinimum, up | previous);
			donorMinimum = std::min(donorMinimum, donor | donorPrevious);
		}
		previous = up; donorPrevious = donor; first = false;
	}
	require(candidateMinimum > .999999, "adjacent candidate frame keeps depth grid orientation");
	require(donorMinimum < .90, "old basis discontinuity remains discriminating negative");
	return {candidateMinimum, donorMinimum};
}
}

int main()
{
	frameCases();
	invalidCases();
	budgetCases();
	const auto cardBounds = cardBoundsCases();
	const auto pole = poleSweep();
	std::cout.precision(12);
	std::cout << "{\"status\":\"PASS\",\"checks\":" << checks
		<< ",\"pole_adjacent_dot_min\":" << pole.first
		<< ",\"donor_pole_adjacent_dot_min\":" << pole.second
		<< ",\"card_bound_old_radius\":" << cardBounds[0]
		<< ",\"card_bound_radius\":" << cardBounds[1]
		<< ",\"card_bound_nearest_corner\":" << cardBounds[2]
		<< ",\"physical_gpu_acceptance\":false}\n";
}
