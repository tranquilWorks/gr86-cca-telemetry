#!/usr/bin/env python3
"""Build and run the dash against the E9.21 CCA publishers or replay a USB trace."""
import argparse
import sys
import os
from pathlib import Path
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
DASH = HERE.parent / "dash_link"
sys.path.insert(0, str(HERE.parent))
sys.dont_write_bytecode = True
from stage import LOGGER, stage_publisher, stage_target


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
        bench = HERE.parent / "bench_cca"
        issued = HERE.parents[1] / "display/dash"
        compiler.extend(["-I", str(HERE.parent), "-I", str(LOGGER / "src/protocol"), "-I", str(issued)])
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
        samples=work/'timing.csv'
        subprocess.run([three,'--cadence',samples],check=True)
        archived=HERE/'monitor-cadence-HOLD.csv'
        assert samples.read_bytes()==archived.read_bytes()
        subprocess.run([three,'--fast',samples],check=True)
        assert samples.read_bytes()==(HERE/'monitor-fast-HOLD.csv').read_bytes()

        # Fresh processes share only NVS. Hardware I/O is stubbed, Arduino entry points,
        # USB command/capture code, the radio client and the CCA publish functions are real.
        routes = [DASH / "routes.cpp", DASH / "route_io.cpp", DASH / "lap_timer.cpp", LOGGER / "src/protocol/frame.cpp"]
        boot = work / "boot"
        subprocess.run([*compiler, "-I", str(HERE / "boot"), *shared, *monitor, *routes, HERE / "boot/main.cpp",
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
        for scenario in ("monitor-usb", "cycle", "hybrid", "wired", "monitor-boot", "leave-monitor", "select-wired",
                         "wired-usb", "select-hybrid", "hybrid-usb"):
            subprocess.run([boot, scenario], env=env, check=True, stdout=subprocess.PIPE)
        # Old images only stored the 'direct' bool. An existing direct-mode installation must boot in Dash.
        (nvs / "gr86-dash/mode").unlink()
        (nvs / "gr86-dash/direct").write_bytes(b"\x01")
        assert "BOOT DASH" in subprocess.check_output([boot, "return"], env=env, text=True)
        print("PASS sketch boot, two-finger route cycle, double-tap/hold, USB modes, NVS migration, peer and trace")
        # Compile the second firmware against a mocked half-duplex UART, GAP and USB CDC.
        stage_target(work)
        pair = work / "pair"
        subprocess.run([*compiler, "-I", str(HERE / "boot"), "-I", str(bench),
                        *routes, *monitor, bench / "publisher.cpp", LOGGER / "src/monitor.cpp",
                        LOGGER / "src/protocol/endpoint.cpp", LOGGER / "src/protocol/live.cpp",
                        HERE / "pair.cpp", "-o", pair], check=True)
        for mode in ("ble", "hybrid", "wired", "restore", "usb", "usb-hybrid", "geometry"):
            subprocess.run([pair, mode], env=env, check=True)


if __name__ == "__main__":
    main()
