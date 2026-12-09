"""Run the POSIX CDC client through a PTY against the production C++ endpoint."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import tty
import unittest

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE / "tools"))
import read_live as client

DEVICE = r'''
#include "endpoint.h"
#include "live.h"
#include <chrono>
#include <cstring>
#include <poll.h>
#include <unistd.h>
using namespace wired;
int main(int argc,char** argv) {
    const bool reboot=argc>1 && !std::strcmp(argv[1],"reboot");
    const bool busy=argc>1 && !std::strcmp(argv[1],"busy");
    Endpoint device(false); Decoder decoder; Packet packet;
    uint8_t status[20]{}; status[1]=REV1_SD_READY;
    uint8_t lap[28]{}; rev1_put_u32(lap+24,UINT32_MAX);
    State state{8601,15,busy ? nullptr : status,lap}; device.attach();
    uint64_t now=UINT64_C(0x100010000);
    update(2,101325,now,REV1_VALID,0);
    update(24,2250,now,REV1_VALID,1);
    update(9,15000,now-2000000);
    pollfd input{STDIN_FILENO,POLLIN,0};
    while(true) {
        update(24,2250,now,REV1_VALID,1);
        if(device.next(now,state,packet)) {
            if(write(STDOUT_FILENO,packet.bytes,packet.length)!=static_cast<ssize_t>(packet.length))return 1;
        }
        const int ready=poll(&input,1,1);
        if(ready<0)return 2;
        if(ready) {
            uint8_t buf[512]; const ssize_t n=read(STDIN_FILENO,buf,sizeof(buf));
            if(n<=0)return 0;
            for(ssize_t i=0;i<n;++i) {
                FrameView frame{};
                if(!decoder.feed(buf[i],frame))continue;
                device.command(frame,state);
                if(busy)state.status=status;
                if(reboot){state.bootId++;device.attach();}
            }
        }
        now+=1000;
    }
}
'''


class LiveClient(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.binary = Path(cls.temp.name) / "device"
        src = BASE / "cca_telemetry/src/protocol"
        subprocess.run(["c++", "-std=c++17", "-Wall", "-Wextra", "-Werror", "-I", str(src),
                        str(src / "frame.cpp"), str(src / "live.cpp"), str(src / "endpoint.cpp"),
                        "-x", "c++", "-", "-o", str(cls.binary)], input=DEVICE.encode(), check=True)

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def client(self, *args, mode="normal", ok=True):
        master, slave = os.openpty()
        try:
            tty.setraw(slave)
            device = subprocess.Popen([str(self.binary), mode], stdin=master, stdout=master)
            try:
                program = BASE / "tools/read_live.py"
                result = subprocess.run([sys.executable, str(program), os.ttyname(slave),
                                         "--timeout", "2", *args], capture_output=True, timeout=5)
            finally:
                device.terminate()
                device.wait(timeout=3)
        finally:
            os.close(master)
            os.close(slave)
        self.assertEqual(result.returncode == 0, ok, result.stderr)
        return [json.loads(line) for line in result.stdout.splitlines()], result.stderr.decode()

    def test_live_catalog_and_transient_card_status(self):
        rows, _ = self.client("catalog")
        self.assertEqual(rows[0]["boot_id"], 8601)
        self.assertEqual(len(rows[1:]), 28)
        self.assertEqual(len({row["channel_id"] for row in rows[1:]}), 28)
        rows, _ = self.client("status", mode="busy")
        self.assertEqual(rows[1]["sd_state"], "READY")
        self.assertEqual(rows[1]["logging_state"], "STOPPED")

    def test_live_scaled_and_stale_data(self):
        rows, _ = self.client("stream", "oil_pressure", "24", "9", "--batches", "1")
        a, b, c = rows[-1]["samples"]
        self.assertEqual((a["value"], a["unit"]), (101325, "PASCAL"))
        self.assertEqual((b["raw"], b["value"], b["quality"]), (2250, 2.25, 1))
        self.assertEqual((c["value"], c["validity"]), (None, "STALE"))

    def test_reset_and_unknown_channel(self):
        self.assertIn("rebooted", self.client("catalog", mode="reboot", ok=False)[1])
        self.assertIn("absent", self.client("stream", "brake_pressure", ok=False)[1])
        self.assertIn("duplicate", self.client("stream", "2", "oil_pressure", ok=False)[1])

    def test_lap_mask_and_age(self):
        lap = client.wire.MonitorLap(7, 4, 0, 0, -120, 0, 0, 50000)
        fields = client.monitor_fields(lap)
        self.assertEqual((fields["lap_number"], fields["delta_ms"], fields["refresh_age_us"]), (None, -120, 50000))
        silent = client.monitor_fields(client.wire.MonitorLap(0, 0))
        self.assertIsNone(silent["refresh_age_us"])
        self.assertIsNone(silent["delta_ms"])


if __name__ == "__main__":
    unittest.main()
