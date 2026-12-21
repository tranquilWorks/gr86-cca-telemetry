"""Cross-check the actual C++ endpoint and streaming parser against the supplied Python wire contract."""
from pathlib import Path
import json
import random
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE / "protocol"))
import rev1_codec as ref

FIXTURE = r'''
#include "endpoint.h"
#include "live.h"
#include <cstdio>
#include <cstring>
#include <cassert>
using namespace wired;
void emit(const Packet& p){std::fwrite(p.bytes,1,p.length,stdout);}
int main(int,char** argv){
  const bool echo=!std::strcmp(argv[1],"echo");
  const bool rs=!std::strcmp(argv[1],"rs");
  Decoder d; Packet p; Endpoint link(rs);
  uint8_t status[20]{}; status[1]=1; uint8_t lap[28]{};rev1_put_u32(lap+24,UINT32_MAX);
  State state{0x8601,15,status,lap}; uint64_t now=UINT64_C(0x100000000);
  update(2,101325,now,REV1_VALID,0); update(9,15000,now-1100000); update(24,2250,now,REV1_VALID,1);
  link.attach();
  if(!echo){assert(link.next(now,state,p));emit(p);assert(link.next(now,state,p));emit(p);}
  int c;FrameView frame{};
  while((c=std::getchar())!=EOF){
    if(!d.feed(static_cast<uint8_t>(c),frame))continue;
    if(echo){assert(encode(p,frame));emit(p);}
    else{link.command(frame,state);if(link.next(++now,state,p))emit(p);}
  }
  if(!echo){
    if(link.next(++now,state,p))emit(p);
    if(rs && link.poll(123,++now,p))emit(p);
  }
  std::fprintf(stderr,"errors=%u\n",d.errors());
}
'''


class Transport(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.binary = Path(cls.temp.name) / "endpoint"
        src = BASE / "cca_telemetry/src/protocol"
        subprocess.run(["c++", "-std=c++17", "-Wall", "-Wextra", "-Werror", "-fsanitize=undefined",
                        "-I", str(src), str(src/"frame.cpp"), str(src/"live.cpp"), str(src/"endpoint.cpp"),
                        "-x", "c++", "-", "-o", str(cls.binary)], input=FIXTURE.encode(), check=True)

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def run_it(self, mode, data):
        return subprocess.run([str(self.binary), mode], input=data, capture_output=True, check=True)

    def test_all_vectors_and_lengths(self):
        vectors = json.loads((BASE / "protocol/golden_vectors.json").read_text())["vectors"]
        wire = b"".join(bytes.fromhex(v["wire_hex"]) for v in vectors)
        rng = random.Random(86)
        for n in range(257):
            for body in (bytes(n), b"\xff"*n, rng.randbytes(n)):
                wire += ref.encode_frame(ref.Frame(ref.MessageType.SAMPLE_BATCH, n, 17, body))
        result = self.run_it("echo", wire)
        self.assertEqual(result.stdout, wire)
        self.assertEqual(result.stderr, b"errors=0\n")

    def test_bad_stream_recovers_at_delimiter(self):
        good = ref.encode_frame(ref.Frame(ref.MessageType.COMMAND, 2, 6))
        raw = bytearray(ref.cobs_decode(good[:-1]))
        bad_crc = bytes(raw[:-1])+bytes([raw[-1]^1])
        raw[3] = 0xff
        struct.pack_into("<I",raw,len(raw)-4,zlib.crc32(raw[:-4]))
        noise = b"\x00\x05\x01\x00"+b"Q"*300+b"\x00"+ref.cobs_encode(bad_crc)+b"\x00"+ref.cobs_encode(raw)+b"\x00"
        result = self.run_it("echo", noise+good)
        self.assertEqual(result.stdout,good)
        self.assertEqual(result.stderr,b"errors=4\n")

    def test_native_catalog_subscriptions_and_samples(self):
        def cmd(number, op, b=b""):
            payload = struct.pack("<IHH", number, op, len(b))+b
            return ref.encode_frame(ref.Frame(ref.MessageType.COMMAND,number,0,payload,2))
        catalog = [cmd(i,3,struct.pack("<HH",i*10,10)) for i in (0,1,2)]
        request = cmd(4,2,struct.pack("<HHHHHH",100,4,2,9,24,31))
        invalid = cmd(5,2,struct.pack("<HHHH",50,2,2,2))
        unsupported = cmd(6,2,struct.pack("<HHH",50,1,6))
        result = self.run_it("usb",b"".join(catalog)+request+invalid+unsupported+cmd(7,1)+cmd(8,4))
        frames = [ref.decode_packet(raw) for raw in result.stdout.split(b"\0") if raw]
        self.assertEqual([f.sequence for f in frames], list(range(len(frames))))
        self.assertEqual([f.flags for f in frames],[0,0,1,1,1,1,1,1,1,1,0])
        data = [ref.decode_payload(f) for f in frames]
        self.assertEqual(data[0].schema_id,ref.SCHEMA_ID)
        entries = [ch for page in data[2:5] for ch in page.channels]
        self.assertEqual(len(entries),28)
        by_id = {c.channel_id:c for c in ref.CHANNELS}
        self.assertTrue(all(c==by_id[c.channel_id] for c in entries))
        self.assertEqual([data[i].status for i in (5,6,7,9)],[0,1,4,4])
        values = {v.channel_id:v for v in data[-1]}
        self.assertEqual(values[2].value,101325)
        self.assertEqual(values[9].validity,ref.Validity.STALE)
        self.assertEqual(values[24].quality,1)
        self.assertEqual(values[31].age_us,0)
        result = self.run_it("rs",cmd(3,1))
        frames = [ref.decode_packet(raw) for raw in result.stdout.split(b"\0") if raw]
        poll = ref.decode_payload(frames[-1])
        self.assertEqual((poll.opcode,poll.request_id),(ref.Opcode.POLL,123))
        self.assertEqual(struct.unpack("<IHH",poll.body),(12000,283,0))


if __name__ == "__main__":
    unittest.main()
