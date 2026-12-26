// The generator imports the code between the acquisition/cache and the CCA's ATT notify.
// Only time, sensor stimuli, the storage sink and the radio/board peripherals are simulated.
#include "NimBLEDevice.h"
#include "link.h"
#include "config.h"
#include "src/gps_solution_epoch.h"
#include "src/racechrono_codec.h"
#include "src/io_budget.h"
#include "src/gjp_flex.h"
#include "src/runtime_timing.h"
#include "src/oil_model.h"
#include "src/recording/session_record.h"
#include <cmath>
#include <cstdio>
#include <cstring>

using std::isfinite;
static uint64_t esp_timer_get_time() { return dashlink::nowMs() * 1000; }
namespace recording {
static void captureOil(const Record&, const oil::Calibration&, uint32_t, const OilInputs*, float) {}
}
namespace gjp { bool selected() { return false; } }
namespace {
using namespace cca;
struct Log {
    void println(const char*) {}
    template<class... T> void printf(const char*, T...) {}
} g_log;
struct NimBLECharacteristic {
    uint16_t id;
    std::vector<uint8_t> bytes{};
    void setValue(const uint8_t* p, size_t n) { bytes.assign(p, p+n); }
    bool notify() {
        auto* ch = NimBLEDevice::client.service.getCharacteristic(NimBLEUUID(id));
        if (!sim::connected || !ch || !ch->callback) return false;
        ch->callback(ch, bytes.data(), bytes.size(), true);
        return true;
    }
};
static bool isBleConnected() { return sim::connected; }
static bool isDenied(uint32_t) { return false; }
static uint8_t customDividerFor(uint32_t) { return 0; }
static bool g_profileEnabled = true;
static uint16_t g_oilPublishPeriodMs = 20;
static uint32_t g_canCacheCoalesced = 0, g_canSlotEvictions = 0, g_canStaleDropCount = 0;
static bool g_canSubscribed = false, g_gpsSubscribed = false, g_gpsTimeSubscribed = false;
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
}  // namespace

void ccaFilter(const uint8_t* bytes, size_t size) { handleRaceChronoFilterWrite(bytes, size); }
void ccaResetFilters() { clearRaceChronoFilter(); discardCanCache(); }
void ccaTick() {
    g_canSubscribed = bool(NimBLEDevice::client.service.can.callback);
    g_gpsSubscribed = bool(NimBLEDevice::client.service.gps.callback);
    serviceGpsNotifications(dashlink::nowMs());
    serviceCanForwarding(dashlink::nowMs());
}
void ccaCan(uint32_t id, const uint8_t* data, uint8_t dlc) {
    if (routeDecision(id).allowed) cacheCanFrame(id, false, data, dlc, dashlink::nowMs());
}
void ccaOil(float psi, uint8_t flags) {
    oilInputs.calculated = esp_timer_get_time();
    oilInputs.signal.present = true;
    oilInputs.signal.startUs = uint32_t(oilInputs.calculated);
    oilInputs.reference = oilInputs.signal;
    g_oilFlags = flags;
    g_oilPsi = psi;
    publishOilBlock(dashlink::nowMs());
}
void ccaNmea(const std::string& body) {
    unsigned checksum = 0;
    for (char c : body) checksum ^= static_cast<unsigned char>(c);
    char suffix[4];
    std::snprintf(suffix, sizeof(suffix), "*%02X", checksum);
    std::string sentence = "$" + body + suffix;
    if (body.substr(2,3) == "GGA") {
        gps::GgaData gga{};
        assert(gps::parseGgaSentence(sentence.data(), gga));
        g_ggaEpoch.observe(gga, esp_timer_get_time());
        return;
    }
    gps::RmcData rmc{};
    assert(gps::parseRmcSentence(sentence.data(), rmc));
    const auto result = g_gpsSolutionEpoch.observe(rmc, esp_timer_get_time());
    assert(result == gps::EpochResult::First || result == gps::EpochResult::Advanced);
    g_gpsDateAvailable = rmc.has_date;
    g_gpsYear = rmc.year; g_gpsMonth = rmc.month; g_gpsDay = rmc.day;
    g_rmcMillisSinceMidnight = ((rmc.hour * 60 + rmc.minute) * 60 + rmc.second) * 1000 + rmc.millis;
    g_rmcLatitudeDeg = rmc.latitude_deg; g_rmcLongitudeDeg = rmc.longitude_deg;
    g_rmcSpeedKmh = rmc.speed_kmh; g_rmcCourseDeg = rmc.course_deg;
    g_gpsValidFix = rmc.valid;
    ++g_gpsRmcSequence;
}
