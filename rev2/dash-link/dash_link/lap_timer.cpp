#include "lap_timer.h"
#include <cmath>
#include <algorithm>

namespace dashlink {
namespace {
constexpr double halfWidth = 15, rearmMetres = 50;
constexpr uint64_t minLapUs = 10000000, maxGapUs = 400000;
constexpr int minSpeedMm = 4000;

bool coordinates(int32_t lat, int32_t lon) {
    return lat >= -900000000 && lat <= 900000000 && lon >= -1800000000 && lon <= 1800000000;
}
struct Point {
    double east, north;
    double norm() const { return std::hypot(east, north); }
};
Point offset(int32_t lat, int32_t lon, int32_t lat0, int32_t lon0) {
    constexpr double metres = 0.0111195; // 1e-7 degree at the equator
    const double east = std::remainder(double(lon) - lon0, 3600000000.0) *
                        std::cos(lat0*3.141592653589793/1800000000.0);
    return {east * metres, (double(lat) - lat0) * metres};
}
Point fromCentre(const Gate& gate, const Fix& fix) {
    return offset(fix.latitude,fix.longitude,gate.lat,gate.lon);
}
}  // namespace

bool Gate::valid() const {
    if (!coordinates(lat,lon) || !coordinates(fromLat,fromLon)) return false;
    const auto length = offset(fromLat,fromLon,lat,lon).norm();
    return length >= 3 && length <= 100;
}

bool LapTimer::restore(const Gate& gate) {
    if (!gate.valid()) return false;
    *this = {};
    gate_ = gate;
    marked_ = true;
    return true;
}

bool LapTimer::fresh(uint64_t now) const {
    return lastFix_.sourceUs && now >= received_ && now - received_ <= maxGapUs/1000;
}
bool LapTimer::mark(uint64_t now) {
    if (!fresh(now) || !heading_.sourceUs || lastFix_.speedMm < minSpeedMm) return false;
    Gate candidate{lastFix_.latitude,lastFix_.longitude,heading_.latitude,heading_.longitude};
    if (!candidate.valid()) return false;
    gate_ = candidate;
    marked_ = true;
    armed_ = away_ = false;
    completed_ = last_ = best_ = 0;
    delta_ = 0;
    start_ = lastFix_.sourceUs;
    return true;
}

// A fix can arrive while NVS commits. Start at the tap's epoch, retaining
// the newest position, provided the two fixes still form a continuous track.
void LapTimer::applySavedMark(const LapTimer& marked, uint64_t now) {
    if (!fresh(now) || !marked.fresh(now) || lastFix_.sourceUs < marked.start_ ||
        lastFix_.sourceUs - marked.start_ > maxGapUs || !heading_.sourceUs) {
        restore(marked.gate());
        return;
    }
    const auto latest = lastFix_;
    const auto received = received_;
    *this = marked;
    if (latest.sourceUs != lastFix_.sourceUs) receive(latest, received);
}

void LapTimer::clear() {
    marked_ = armed_ = away_ = false;
    gate_ = {};
    start_ = completed_ = last_ = best_ = 0;
    delta_ = 0;
}

void LapTimer::loseFix(const char* reason) {
    if (start_) { ++interrupted; lastLoss = reason; }
    lastFix_ = approach_ = heading_ = {};
    start_ = 0; // Never finish a lap across an unknown interval.
    armed_ = away_ = false;
}
uint32_t LapTimer::currentMs() const {
    return start_ ? uint32_t((lastFix_.sourceUs-start_)/1000) : 0;
}
void LapTimer::cross(uint64_t at) {
    if (start_ && at - start_ < minLapUs) return;
    if (start_) {
        last_ = uint32_t((at - start_ + 500)/1000);
        delta_ = best_ ? int32_t(last_) - int32_t(best_) : 0;
        if (!best_ || last_ < best_) best_ = last_;
        ++completed_;
    }
    start_ = at;
    armed_ = away_ = false;
}

void LapTimer::receive(const Fix& fix, uint64_t now) {
    if (!fix.sourceUs || !coordinates(fix.latitude,fix.longitude) || fix.speedMm < 0) {
        loseFix();
        return;
    }
    if (lastFix_.sourceUs) {
        if (now >= received_) maxArrivalMs = std::max(maxArrivalMs,now-received_);
        if (fix.sourceUs >= lastFix_.sourceUs) maxSourceUs = std::max(maxSourceUs,fix.sourceUs-lastFix_.sourceUs);
        if (fix.sourceUs < lastFix_.sourceUs) loseFix("reverse");
        else if (!fresh(now)) loseFix("arrival");
        else if (fix.sourceUs - lastFix_.sourceUs > maxGapUs) loseFix("epoch");
    }
    if (fix.sourceUs == lastFix_.sourceUs) return;
    const auto prev = lastFix_;
    lastFix_ = fix;
    received_ = now;
    if (!prev.sourceUs) { approach_ = fix; return; }

    const double dt = (fix.sourceUs - prev.sourceUs)/1e6;
    const double step = offset(fix.latitude,fix.longitude,prev.latitude,prev.longitude).norm();
    // Reject jumps far beyond either reported speed, with a margin for GNSS noise.
    if (step > 5 + 1.8*dt*std::max(fix.speedMm,prev.speedMm)/1000.0) {
        loseFix("jump");
        return;
    }
    if (fix.speedMm < minSpeedMm || prev.speedMm < minSpeedMm) {
        heading_ = {};
        approach_ = fix;
    } else if (fix.sourceUs - approach_.sourceUs >= 500000) {
        heading_ = approach_;
        approach_ = fix;
    }
    if (!marked_) return;
    const auto b = fromCentre(gate_,fix);
    if (b.norm() >= rearmMetres) away_ = true;
    const auto dir = offset(gate_.fromLat,gate_.fromLon,gate_.lat,gate_.lon);
    const double length = dir.norm();
    auto along = [&](Point p) { return -(p.east*dir.east + p.north*dir.north)/length; };
    const auto a = fromCentre(gate_,prev);
    const double before = along(a), after = along(b);
    if (away_ && after < -5) armed_ = true;
    if (!armed_ || before >= 0 || after < 0) return;
    armed_ = false;
    if (prev.speedMm < minSpeedMm || fix.speedMm < minSpeedMm || after-before < step*0.5) return;
    const double fraction = -before/(after-before);
    const Point hit{a.east + fraction*(b.east-a.east), a.north + fraction*(b.north-a.north)};
    if (hit.norm() <= halfWidth)
        cross(prev.sourceUs + uint64_t(std::llround(fraction*(fix.sourceUs-prev.sourceUs))));
}
}  // namespace dashlink
