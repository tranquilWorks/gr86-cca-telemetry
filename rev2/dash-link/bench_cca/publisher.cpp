// Bench inputs enter at the same boundaries as accepted CAN, ADC and GNSS observations.
// The build imports the E9.20 serializers, event handlers and rate limits from the pinned sketch.
#include <Arduino.h>
#include <NimBLEDevice.h>
#include <esp_timer.h>
#include <atomic>
#include <cmath>
#include <ctime>
#include "bench.h"
#include "config.h"
#include "src/racechrono_codec.h"
#include "src/io_budget.h"
#include "src/gjp_flex.h"
#include "src/runtime_timing.h"
#include "src/oil_model.h"
#include "src/recording/session_record.h"
#include "src/monitor.h"

#undef DEVICE_NAME
#define DEVICE_NAME "GR86 Bench"
using std::isfinite;
namespace recording {
static void captureOil(const Record&, const oil::Calibration&, uint32_t, const OilInputs*, float) {}
}
namespace gjp { bool selected() { return false; } }

namespace cca {
static auto& g_log = Serial;
static bool isDenied(uint32_t) { return false; }
static uint8_t customDividerFor(uint32_t) { return 0; }
static bool g_profileEnabled = true;
static uint16_t g_oilPublishPeriodMs = 20;
static uint32_t g_canCacheCoalesced = 0, g_canSlotEvictions = 0, g_canStaleDropCount = 0;
static bool g_gpsValidFix = false, g_gpsDateAvailable = false, g_gpsLastForwardedFixValid = false;
static uint32_t g_gpsLastTimeNotifyMs = 0, g_gpsLastNotifyMs = 0;
static uint32_t g_gpsRmcSequence = 0, g_gpsLastForwardedRmcSequence = 0, g_rmcMillisSinceMidnight = 0;
static uint8_t g_gpsSyncBits = 0;
static int g_lastDateHourPacked = -1, g_gpsYear = 2000, g_gpsMonth = 1, g_gpsDay = 1;
static double g_rmcLatitudeDeg, g_rmcLongitudeDeg, g_rmcSpeedKmh, g_rmcCourseDeg;
static gps::SolutionEpoch g_gpsSolutionEpoch;
static gps::GgaEpoch g_ggaEpoch;
constexpr unsigned MILLIS_PER_HOUR = 3600000;
static uint8_t g_oilFlags;
static float g_oilPsi;
static oil::Calibration g_oilCalibration;
static recording::OilInputs oilInputs;
static uint32_t g_oilCalibrationRevision = 0;
#include "cca_publishers.inc"
}  // namespace cca

namespace bench {
using namespace cca;
namespace {
bool failedOil = false, lostFix = false;
uint64_t nextEngine = 0, nextFix = 0;
constexpr uint32_t lapMs = 30000;
constexpr double pi = 3.141592653589793;
constexpr double speed = 26.8224;   // 60 mph in m/s
constexpr double radius = speed * (lapMs/1000) / (2*pi);
struct Engine { uint16_t rpm; float psi; uint8_t oilC, coolantC; };
constexpr Engine stages[] = {
    {1786,42.3f,100,85}, {3420,57.0f,102,86}, {5630,68.5f,105,87},
    {6500,74.2f,108,89}, {5300,63.1f,106,88}, {2950,49.8f,103,86}
};
void vehicle(uint32_t id, const uint8_t (&data)[8], uint64_t now) {
    pidmaps::observeVehicleFrame(ACTIVE_PID_MAP, true, id, false, false, data, 8, now);
    if (routeDecision(id).allowed) cacheCanFrame(id, false, data, 8, now/1000);
}
void engine(uint64_t now) {
    const auto& e = stages[(now/1000 % lapMs) / 5000];
    const uint8_t rpm[] = {0x10,0x0d,uint8_t(e.rpm),uint8_t(e.rpm >> 8),0,0,0,0xc3};
    const uint8_t temps[] = {0,0,0,uint8_t(e.oilC+40),uint8_t(e.coolantC+40),0,0,0};
    vehicle(0x040, rpm, now);
    vehicle(0x345, temps, now);
    oilInputs.calculated = now;
    oilInputs.signal.present = true;
    oilInputs.signal.startUs = uint32_t(now);
    g_oilPsi = failedOil ? NAN : e.psi;
    g_oilFlags = failedOil ? 0x10 : 0;
    publishOilBlock(now/1000);
}

void position(uint64_t now) {
    const uint64_t ms = now/1000;
    const double angle = 2*pi*(ms % lapMs) / lapMs;
    constexpr double lat = 33.75, lon = -112.0;
    const double north = radius * std::sin(angle), east = radius * std::cos(angle);
    const time_t utc = 1767268800ULL + ms/1000; // Synthetic 2026-01-01 12:00 UTC at boot.
    tm date{};
    gmtime_r(&utc, &date);
    gps::RmcData r{};
    r.has_date = r.has_time = true;
    r.year = date.tm_year + 1900;
    r.month = date.tm_mon + 1;
    r.day = date.tm_mday;
    r.hour = date.tm_hour;
    r.minute = date.tm_min;
    r.second = date.tm_sec;
    r.millis = ms % 1000;
    r.valid = r.has_latitude = r.has_longitude = !lostFix;
    r.latitude_deg = lat + north / 111195.0;
    r.longitude_deg = lon + east / (111195.0 * std::cos(lat*pi/180));
    r.speed_kmh = speed * 3.6;
    r.course_deg = std::fmod(360.0 - angle*180/pi, 360.0);
    const auto epoch = g_gpsSolutionEpoch.observe(r, now);
    wired::updateRmc(r, epoch, now);
    g_rmcMillisSinceMidnight = (uint64_t(utc)%86400)*1000 + r.millis;
    const gps::GgaData gga{g_rmcMillisSinceMidnight, int(r.valid), true, r.valid ? 10 : 0,
                           true, 0.9, true, 251};
    g_ggaEpoch.observe(gga, now);
    wired::update(REV1_CH_GNSS_FIX_QUAL, gga.fix_quality, now);
    wired::update(REV1_CH_SATELLITES, gga.sats, now);
    wired::update(REV1_CH_HDOP, gga.hdop*100, now);
    wired::update(REV1_CH_ALTITUDE, gga.altitude_m*1000, now);
    g_gpsDateAvailable = true;
    g_gpsYear = r.year;
    g_gpsMonth = r.month;
    g_gpsDay = r.day;
    g_rmcLatitudeDeg = r.latitude_deg;
    g_rmcLongitudeDeg = r.longitude_deg;
    g_rmcSpeedKmh = r.speed_kmh;
    g_rmcCourseDeg = r.course_deg;
    g_gpsValidFix = r.valid;
    ++g_gpsRmcSequence;
}
}  // namespace
void begin() { initBle(); }
void oilFault(bool enabled) { failedOil = enabled; }
void gpsLoss(bool enabled) { lostFix = enabled; }
bool connected() { return isBleConnected(); }
RadioStatus radioStatus(uint64_t nowUs) {
    const auto& e = stages[(nowUs/1000 % lapMs) / 5000];
    return {connected(),g_gpsSubscribed,g_canSubscribed,g_raceChronoFilterActive,
            routeDecision(0x710).allowed,routeDecision(0x040).allowed,
            g_bleConnectCount,g_bleNotifySuccesses,g_bleNotifyFailures,
            e.rpm,failedOil ? 0u : unsigned(std::lround(e.psi*10))};
}
void monitor(uint64_t nowUs, uint8_t (&lap)[28]) { g_monitor.snapshot(connected(), nowUs, lap); }
void step(uint64_t now) {
    const uint32_t ms = now/1000;
    serviceBleEvents(ms);
    if (now >= nextFix) {
        position(now);
        nextFix = (now/100000 + 1)*100000;
    }
    if (now >= nextEngine) {
        engine(now);
        nextEngine = (now/20000 + 1)*20000;
    }
    serviceGpsNotifications(ms);
    serviceMonitor(ms);
    serviceCanForwarding(ms);
    startAdvertisingIfNeeded(ms);
}
}  // namespace bench
