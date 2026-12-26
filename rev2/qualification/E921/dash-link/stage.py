"""Stage the pinned E9.21 publishers for native tests and the independent S3 bench target."""
import hashlib
from pathlib import Path
import shutil
import sys

HERE = Path(__file__).resolve().parent
LOGGER = HERE.parent / "firmware-source/firmware/rev1/cca_telemetry"
PROTOCOL = LOGGER / "src/protocol"


def checked(path, digest):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError(f"Review E9.21 source boundaries before importing {path.name}")
    return raw.decode()


def between(source, start, end):
    pos = source.index(start)
    return source[pos:source.index(end, pos + len(start))]


def stage_publisher(work, device=False):
    source = checked(LOGGER / "cca_telemetry.ino",
                     "db44cfa6fa88e7c61f9f7aab7b16dccffb2f01e3085f3034ebee46a947560acb")

    def section(start, end):
        return between(source, start, end)

    def function(name):
        return section(name, '\n}') + '\n}\n'

    out = [section('static constexpr uint16_t RC_SERVICE_UUID', '// ----'),
           function('static inline float clampFloat'),
           section('struct RequestedPid', 'static size_t requestedPidCount'),
           section('static uint8_t profileDividerFor', 'static void loadRuntimeConfig')]
    if device:
        # Retain GATT setup and callbacks. Skip the CCA-specific bond cleanup and radio power check.
        out.extend([function('static inline bool timeReached'),
                    section('static NimBLEServer* g_bleServer', '  NimBLEDevice::init(DEVICE_NAME);'),
                    '  if (!NimBLEDevice::init(DEVICE_NAME)) return;\n',
                    section('  g_bleServer = NimBLEDevice::createServer();', '// ----')])
    else:
        out.extend([function('static void handleRaceChronoFilterWrite'),
                    'static NimBLECharacteristic can{RC_CHAR_CAN_UUID}, gps{RC_CHAR_GPS_UUID}, timeChar{RC_CHAR_GPS_TIME_UUID};\n'
                    'static auto *g_canCharacteristic=&can, *g_gpsCharacteristic=&gps, *g_gpsTimeCharacteristic=&timeChar;\n',
                    section('static uint32_t g_bleNotifySuccesses', 'static bool isBleConnected'),
                    function('static bool takeBleToken'), function('static bool notifyCharacteristic')])
    out.extend([section('static constexpr uint32_t CAN_MAX_CACHE_AGE_MS', 'static uint32_t g_virtualIdCollisionCount'),
                section('struct CanSlot {', '// The DIY BLE packet ID'),
                section('static bool sendCanSlot', '// ----'), function('static void serviceGpsNotifications'),
                section('static constexpr float ADC_IIR_ALPHA', ';') + ';\n',
                section('struct FirstPressure {', 'static void sampleOil()'),
                # The simulator injects one completed ADC pair for each requested
                # dispatch. The logger owns freshness, faults and admission.
                'static void publishOilBlock(uint32_t now) {\n'
                '  const bool due=true, timingFault=false, invalidateNow=false;\n'
                '  const bool g_oilHaveValidSample=oilInputs.signal.present;\n' +
                section('  static bool reportedValid = false;', '\n  }\n}') + '\n  }\n}\n'])
    (work / "cca_publishers.inc").write_text('\n'.join(out))
    # Retain a second boundary at the actual import. GPIO and USB changes
    # must not move the GATT or scheduler sections with a source repin.
    checked(work / "cca_publishers.inc",
            "dff49dd325f673771eeb61ab5977ece12749c3d7d844bf79a1304372c7b9647e" if device else
            "e2a04866515ebe44250911b94039f8e8d18228011ed6d4e6a105a91c39c7fc8a")


def stage_ports(work):
    # Use the original poll, turnaround, TX-complete and RX window service on the physical bus.
    ports = checked(PROTOCOL / "ports.cpp", "d8d6f1df2d5111e12567389726828bec964004b226358af395fc0bdbbb36957f")
    code = between(ports, "enum Phase { Own", "void resetUsb()")
    code += between(ports, "void receiveWindow(", "\n}\n\nuint64_t bootIdentity")
    (work / "cca_ports.inc").write_text(code + '\n')
    checked(work / "cca_ports.inc", "bdfcb88e59f20cb27e7ee0a218276216a528f221bf6904ce723c7b5324df4813")


def stage_target(work):
    stage_publisher(work, device=True)
    stage_ports(work)
    for name in ("config.h", "pidmaps/gr86_2022.h", "pidmaps/pidmap_defs.h",
                 "src/board.h", "src/edge_queue.h", "src/analog_scan.h", "src/gjp_flex.h",
                 "src/gps_solution_epoch.h", "src/gps_nmea.h", "src/io_budget.h", "src/oil_model.h",
                 "src/racechrono_codec.h", "src/runtime_timing.h", "src/recording/session_record.h",
                 "src/recording/can_record.h", "src/monitor.h", "src/monitor.cpp",
                 "src/protocol/frame.cpp", "src/protocol/frame.h", "src/protocol/rev1_wire.h",
                 "src/protocol/live.cpp", "src/protocol/live.h", "src/protocol/endpoint.cpp",
                 "src/protocol/endpoint.h"):
        target = work / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(LOGGER / name, target)


if __name__ == "__main__":
    stage_target(Path(sys.argv[1]))
