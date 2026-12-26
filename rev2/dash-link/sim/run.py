#!/usr/bin/env python3
"""Build and run the dash against the E9.20 CCA publishers or replay a USB trace."""
import argparse
import hashlib
import os
from pathlib import Path
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
DASH = HERE.parent / "dash_link"
LOGGER = HERE.parents[1] / "qualification/E920/firmware-source/firmware/rev1/cca_telemetry"
SKETCH_SHA256 = "ecbc5f546fc07e4311c3cf58a56960b441237e2eb67ad1599d6e7f2b8133633f"


def stage_publisher(work):
    path = LOGGER / "cca_telemetry.ino"
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != SKETCH_SHA256:
        raise ValueError("CCA sketch differs from E9.20. Review publisher boundaries before replay.")
    source = raw.decode()
    out = []

    def between(start, end):
        pos = source.index(start)
        stop = source.index(end, pos + len(start))
        return source[pos:stop]

    def function(name):
        return between(name, '\n}') + '\n}\n'

    # Keep complete CCA functions. Only serviceOil's publication block is separated
    # from its physical ADC scheduler. No test-side encoder constructs those bytes.
    out.append(between('static constexpr uint16_t RC_SERVICE_UUID', '// ----'))
    out.append(function('static inline float clampFloat'))
    out.append(between('struct RequestedPid', 'static size_t requestedPidCount'))
    out.append(between('static uint8_t profileDividerFor', 'static void loadRuntimeConfig'))
    out.append(function('static void handleRaceChronoFilterWrite'))
    out.append('static NimBLECharacteristic can{RC_CHAR_CAN_UUID}, gps{RC_CHAR_GPS_UUID}, timeChar{RC_CHAR_GPS_TIME_UUID};\n'
               'static auto *g_canCharacteristic=&can, *g_gpsCharacteristic=&gps, *g_gpsTimeCharacteristic=&timeChar;\n')
    out.append(between('static uint32_t g_bleNotifySuccesses', 'static bool isBleConnected'))
    out.append(function('static bool takeBleToken'))
    out.append(function('static bool notifyCharacteristic'))
    out.append(between('struct CanSlot {', '// The DIY BLE packet ID'))
    out.append(between('static constexpr uint32_t CAN_MAX_CACHE_AGE_MS', 'static uint32_t g_virtualIdCollisionCount'))
    out.append(between('static bool sendCanSlot', '// ----'))
    out.append(function('static void serviceGpsNotifications'))
    out.append(between('static constexpr float ADC_IIR_ALPHA', ';') + ';\n')
    out.append('static void publishOilBlock(uint32_t now) {\n' +
               between('    const uint16_t pressureTenths =', '\n  }\n}') + '\n}\n')
    (work / "cca_publishers.inc").write_text('\n'.join(out))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--trace-out", type=Path, help="write raw notifications emitted by the compiled CCA")
    group.add_argument("--replay", type=Path, help="read RX records from an actual dash USB serial capture")
    parser.add_argument("--monitor-trace-out", type=Path, help="write three-node ATT traffic from the phone simulation")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="gr86-dash-") as tmp:
        work = Path(tmp)
        stage_publisher(work)
        binary = work / "replay"
        compiler = [os.environ.get("CXX", "c++"), "-std=c++17", "-Wall", "-Wextra", "-Werror",
                    "-fsanitize=undefined", "-fno-sanitize-recover=all", "-DGR86_E9", "-pthread",
                    "-I", str(DASH), "-I", str(HERE), "-I", str(LOGGER), "-I", str(work)]
        cca = [HERE / "cca.cpp", LOGGER / "src/gps_nmea.cpp", LOGGER / "src/protocol/live.cpp"]
        shared = [DASH / "link.cpp", DASH / "radio.cpp", *cca]
        subprocess.run([*compiler, *shared, HERE / "main.cpp", "-o", binary], check=True)
        opts = ["--replay", args.replay] if args.replay else ["--trace-out", args.trace_out] if args.trace_out else []
        subprocess.run([binary, *opts], check=True)
        if args.replay:
            return

        monitor = [DASH / "phone_monitor.cpp", DASH / "monitor_text.cpp"]
        three = work / "three-node"
        subprocess.run([*compiler, *monitor, *cca, HERE / "three_node.cpp", "-o", three], check=True)
        subprocess.run([three, *([args.monitor_trace_out] if args.monitor_trace_out else [])], check=True)

        # Fresh processes share only NVS. Hardware I/O is stubbed, Arduino entry points,
        # USB command/capture code, the radio client and the CCA publish functions are real.
        boot = work / "boot"
        subprocess.run([*compiler, "-I", str(HERE / "boot"), *shared, *monitor, HERE / "boot/main.cpp",
                        "-x", "c++", DASH / "dash_link.ino", "-o", boot], check=True)
        nvs = work / "nvs"
        env = dict(os.environ, DASH_TEST_NVS=str(nvs))
        for scenario in ("cold", "return", "cold", "attach", "pinned", "phone", "hold", "monitor-boot",
                         "leave-monitor", "monitor-usb", "leave-monitor", "phone"):
            log = subprocess.check_output([boot, scenario], env=env, text=True)
            if scenario in ("attach", "pinned"):
                assert "psi=51.20" in log and "BOOT DASH" in log
                usb = work / "boot-usb.txt"
                usb.write_text(log)
                subprocess.run([binary, "--replay", usb], check=True)
        assert (nvs / "gr86-dash/mode").read_bytes() == b"\0"
        assert not (nvs / "gr86-dash/peer").exists()
        # Old images only stored the 'direct' bool. An existing direct-mode installation must boot in Dash.
        (nvs / "gr86-dash/mode").unlink()
        (nvs / "gr86-dash/direct").write_bytes(b"\x01")
        assert "BOOT DASH" in subprocess.check_output([boot, "return"], env=env, text=True)
        print("PASS sketch boot, double-tap/hold, USB mode selection, NVS reboot and migration, peer and trace")


if __name__ == "__main__":
    main()
