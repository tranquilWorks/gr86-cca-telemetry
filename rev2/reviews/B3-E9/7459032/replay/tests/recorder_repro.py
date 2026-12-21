#!/usr/bin/env python3
"""Reproduce E9.19 same-boot loss and terminal retry defects on a trusted checkout.
Run python3 -B /path/to/recorder_repro.py from rev2/qualification/E919.
Zero means the historical defects reproduced. No device, target writes or repo edits.
"""
import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile
from textwrap import dedent

if not __debug__ or sys.argv[1:]:
    sys.exit("Run without -O or arguments")
sys.dont_write_bytecode = True
fixture = Path("recorder/dropouts.py").resolve()
fw = Path("firmware-source/firmware/rev1")
src = fw / "cca_telemetry/src/recording"
for path, digest in [
    (fixture, "1cb51464ad3aa56d79d1e26a2b8f87b17bff5e142ac4b11c1098497bad23d7cf"),
    (fw/"tests/test_storage_worker.py", "5c42082b727a6f9360b924c4886d60994cb4af36fa7e6b8da7ac90aa3349ccbb"),
    (src/"recorder.cpp", "6cc773eb85864fc68b58ecc2a27078b7883eb3d8d91e3e0529d39d4d15bc377f"),
    (src/"media_gate.h", "b50dcea2272e966a2f04e20cbd04c42b4c8edc27b886545da5408882c6d22b8d"),
]:
    assert hashlib.sha256(path.read_bytes()).hexdigest() == digest, path

# Reuse the pinned setup and compiler flags. Change only the host fixture in memory.
source = fixture.read_text()
ns = {"__file__": str(fixture)}
exec(source[:source.index("\ncases=")], ns)
edit = ns["edit"]
edit("fifo.push_back(Pending{event('P',0,1),id-1});", "")  # no artificial stale entry
edit('if(session.load() && scenario!="short-pulse"', 'if(session.load() && scenario!="after-sync" && scenario!="short-pulse"')
edit(' checkAccess("write");++writeCount;', r"""
   checkAccess("write");++writeCount;
   if(scenario=="ioerror" && writeCount==3){errno=EIO;return -1;}
""")
edit('if(now()>5300)throw Finished{};', r"""
   if(scenario!="after-sync"){
      if(now()>1950)throw Finished{};
      if(now()==1150)assert(cardState==REV1_SD_IO_ERROR && writeErrors==1 && !socketPower);
      continue;
   }
   if(now()==1999){
      uint8_t hb[32];storageStatus(hb,0);
      assert(hb[1]==2 && rev1_get_u32(hb+8)==0 && !offline && healthyUs);
   }
   if(now()>2010 && now()<2090 && now()%10==5){
      twai_message_t can{}; can.identifier=0x321; capture(can);
   }
   if(now()>3490)throw Finished{};
""")
ns["adapter"] = ns["adapter"].split(' if(scenario=="retry-failed"){\n   assert(mountAttempts==2')[0] + r"""
 if(scenario!="after-sync"){
    assert(!media::contacts.load() && digitalRead(board::sdDetectN)==LOW);
    assert(media::trips.load()==unsigned(drop!=0));
    if(scenario=="ioerror")assert(lastMediaError==EIO);
    return 0;
 }
 uint8_t hb[32]{},logging=99,sd=99; uint32_t dropped=999,space=999;
 storageStatus(hb,0);
 assert(wireStatus(logging,sd,dropped,space));
 assert(activeSession()==2 && attempts[0].sync==1950000 && attempts[1].sync==3521000);
 assert(offline==8 && abandoned==0 && overflow==0 && recordsWritten==100);
 assert(hb[1]==2 && logging==REV1_LOG_RECORDING && dropped==0 && rev1_get_u32(hb+8)==0);
 printf("boot_us=%u first_sync=%u remount_sync=%u offline=%u reported=%u wire=%u state=%u\n",
        bootStamp(),attempts[0].sync.load(),attempts[1].sync.load(),offline,
        rev1_get_u32(hb+8),dropped,unsigned(hb[1]));
 return 0;
}
"""
with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp).resolve()
    ns["root"] = root
    setup = source[source.index("    for name,source in storage.HEADERS"):source.index("    for name,low,high in cases")]
    exec(dedent(setup), ns)
    # No contact opening, one process per case. Compare terminal waits with and
    # without a GPIO48 pulse. In the retry-failed case every mount still fails.
    for scenario in ("retry-failed","ioerror"):
        for low,high in ((0,0),(1200,1220)):
            folder = root/f"{scenario}-{low}"
            folder.mkdir()
            run = subprocess.run([root/"worker",scenario,str(low),str(high)],cwd=folder,
                                 text=True,stdout=subprocess.PIPE,timeout=10,check=True)
            rows = [line.split(",") for line in run.stdout.splitlines()]
            mounts = [int(r[0]) for r in rows if r[1].startswith("mount")]
            print(scenario, "PG low ms", (low,high), "contact edges 0", "mounts ms", mounts)
            expected = {
                "retry-failed": [734,1019] + ([1501,1786] if low else []),
                "ioerror": [734] + ([1530] if low else []),
            }
            assert mounts == expected[scenario]
    print("Reproduced E9.19 retry after terminal failure without removal.")
    (root/"AABBCCDD.GR1").write_bytes(b"previous session")
    run = subprocess.run([root/"worker","after-sync","2010","2090"],cwd=root,
                         text=True,stdout=subprocess.PIPE,timeout=10,check=True)
    print(run.stdout.splitlines()[-1])
    # Check sequence numbers on both sides of the gap in the real host files.
    families = sorted(root.glob("0000*.GR1"))
    assert len(families)==2, families
    for f, start in zip(families, (0,58)):
        data = f.read_bytes()
        assert len(data)==52*32
        seq = [int.from_bytes(data[i+4:i+8],"little") for i in range(64,len(data),32)]
        assert seq == list(range(start,start+50)), seq
        print(f.name, "sequence", seq[0], "through", seq[-1])
    print("Reproduced E9.19 defect. Missing sequences 50 through 57, zero losses reported.")
