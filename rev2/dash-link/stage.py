"""Stage the pinned E9.20 publishers for native tests and the independent S3 bench target."""
import hashlib
from pathlib import Path
import shutil
import sys

HERE = Path(__file__).resolve().parent
LOGGER = HERE.parent / "qualification/E920/firmware-source/firmware/rev1/cca_telemetry"
PROTOCOL = LOGGER / "src/protocol"


def checked(path, digest):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError(f"Review E9.20 source boundaries before importing {path.name}")
    return raw.decode()


def between(source, start, end):
    pos = source.index(start)
    return source[pos:source.index(end, pos + len(start))]


def stage_publisher(work, device=False):
    source = checked(LOGGER / "cca_telemetry.ino",
                     "acd3aaa2b20b5b16be9922d2a9ff48f308856ca8f74838f4f853aacf4cad9a13")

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
                'static void publishOilBlock(uint32_t now) {\n' +
                # A bench call represents a new ADC observation. Keep the issued
                # age/fault and publishing logic, excluding startup instrumentation.
                '    const bool valid = !g_oilFlags && isfinite(g_oilPsi);\n' +
                section('    const uint64_t timeUs = esp_timer_get_time();\n    const uint32_t age = oilInputs.age',
                        '    if (fresh && reportedValid') +
                section('    const uint8_t faults = fresh ?', '    if (fresh && !firstPressure.doneUs)') +
                '}\n'])
    (work / "cca_publishers.inc").write_text('\n'.join(out))


def stage_ports(work):
    # Use the original poll, turnaround, TX-complete and RX window service on the physical bus.
    ports = checked(PROTOCOL / "ports.cpp", "8437c72ad20a4ff0ba6778e302d37c3f8c4ccc634fca157dc2783d31911c3e9d")
    code = between(ports, "enum Phase { Own", "void resetUsb()")
    code += between(ports, "void receiveWindow(", "\n}\n\nuint64_t bootIdentity")
    (work / "cca_ports.inc").write_text(code + '\n')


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
