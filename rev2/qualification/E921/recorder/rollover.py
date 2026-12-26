"""Unchanged v1 wire semantics. Challenge a continuously latched and newly attached listener."""
import csv
from fractions import Fraction
import io
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

import recovery as worker
from rev1_codec import StorageHeartbeat, ProtocolError, decode_status

HERE=Path(__file__).resolve().parent
BOOT=1<<32


def edit(source,needle,replacement):
    assert source.count(needle)==1,needle
    return source.replace(needle,replacement)


def program():
    # Add listeners to the host fixture. The actual worker, wired endpoint,
    # framing decoder, dash state and BLE publisher are linked without edits.
    value=edit(worker.adapter,"Dash screen;",'''#include <cstdlib>
int shift(){return std::atoi(std::getenv("COUNTER_SHIFT"));}
Dash screen,late;''')
    value=edit(value,"overflow=UINT32_MAX-7;","overflow=UINT32_MAX-7+shift();")
    value=edit(value,"present(wrap?0:losses,!pre,true);","present(wrap?uint32_t(shift()):losses,!pre,true);")
    value=edit(value,"assert(!screen.frame(msg,t,reply));","""assert(!screen.frame(msg,t,reply));
    if(end)assert(!late.frame(msg,t,reply));""")
    value=edit(value,"  ++state.bootId;",'''  assert(late.losses==expected && late.lossWarning==(expected!=0));
  printf("OBSERVED,%u,%u,%u\\n",screen.losses,unsigned(screen.lossWarning),unsigned(late.lossWarning));
  ++state.bootId;''')
    value=edit(value,"  assert(!screen.lossWarning && !screen.losses && !screen.storage);",
               """  assert(!screen.lossWarning && !screen.losses && !screen.storage);
  assert(!late.lossWarning && !late.losses && !late.storage);""")
    return value


def ble(rows):
    assert len(rows)==5
    h=StorageHeartbeat()
    for label,pid,payload in rows:
        assert label=="BLE"
        h.accept(int(pid),bytes.fromhex(payload),0.)
    return h.latest(0.)["dropped"]


def listeners(work,write):
    worker.build(work,program())
    for shift in (-1,0,1):
        d=work/str(shift)
        d.mkdir()
        (d/"AABBCCDD.GR1").write_bytes(b"untouched")
        proc=subprocess.run([work/"worker","gap-wrap","2010","2090"],cwd=d,
            check=True,capture_output=True,text=True,timeout=10,env=dict(os.environ,COUNTER_SHIFT=str(shift)))
        rows=list(csv.reader(proc.stdout.splitlines()))
        before_after=[row for row in rows if row[0]=="BLE"]
        assert len(before_after)==10
        before=ble(before_after[:5])
        after=ble(before_after[5:])
        observed,=[row for row in rows if row[0]=="OBSERVED"]
        assert (before,after)==(BOOT-8+shift,shift%BOOT)
        assert observed[1:]==[str(after),"1",str(int(bool(after)))]
        assert (d/"AABBCCDD.GR1").read_bytes()==b"untouched"
        a,b=sorted(d.glob("0000*.GR1"))
        last,=struct.unpack_from("<I",a.read_bytes(),len(a.read_bytes())-28)
        first,=struct.unpack_from("<I",b.read_bytes(),68)
        assert (first-last-1)%BOOT==8
        write(["observers",shift,before,after,*observed[2:],last,first,"","","",
               "HOLD. Fresh observer alias" if not after else "HOLD. Prior loss visible"])


def protocol():
    for bit in range(5,16):
        try:
            decode_status(struct.pack("<BBH4I",1,1,1<<bit,0,0,0,0))
        except ProtocolError:
            pass
        else:
            raise AssertionError("unexpected v1 health extension")
    for index in range(3):
        beat=bytearray(struct.pack("<4B7I3x",1,2,1,0,1,0,1,500,0,4,2))
        beat[32+index]=1
        rows=[["BLE",str(0x778+i),(bytes([3])+beat[7*i:7*i+7]).hex()] for i in range(5)]
        try:
            ble(rows)
        except ProtocolError:
            pass
        else:
            raise AssertionError("unexpected v1 BLE byte")


def rate(write):
    root=worker.d.F/"cca_telemetry"
    main=(root/"cca_telemetry.ino").read_text()
    loop=main[main.index("void loopImpl()"):main.index("}  // namespace cca",main.index("void loopImpl()"))]
    assert loop.count("serviceOil(millis())")==12 and loop.count("delay(1);")==1
    assert loop.count("can2::service(millis())")==1 and "framesThisPass < 96" in main
    assert "rate < 10u" in main and "g_gpsCurrentBaud, SERIAL_8N1" in main
    can=(root/"src/can2.cpp").read_text()
    assert "for (unsigned i=0;i<3;++i)" in can and "recording::Record group[7]" in can
    assert "available && i < 4" in (root/"src/imu.cpp").read_text()
    assert "for (unsigned i=0;i<12;++i)" in (root/"src/flex_input.cpp").read_text()
    # Distinct continuous-loss sensitivity cases. These nominal sums do not
    # assert simultaneous achievable bus rates or measured scheduler timing.
    minimum_can=Fraction(500000,47)
    traffic=minimum_can+3*7*1000+2000+442+10*5+1+3*100+2
    service=(96+21+13+4+12+12*8+1)*1000+2+115200//10//8*5
    for label,hz in (("1 krec/s",1000),("CAN1 ideal",minimum_can),
                     ("CAN2 service",21000),("normal stress",traffic),("loop overcount",service)):
        secs=float(BOOT/hz)
        write([label,"","","","","","","",f"{float(hz):.6f}",f"{secs:.6f}",f"{secs/3600:.6f}",
               "HOLD. Sensitivity only"])


if __name__=="__main__":
    output=io.StringIO()
    write=csv.writer(output,lineterminator="\n").writerow
    write("case shift_from_2pow32 loss_before loss_after retained_warning new_warning last_sequence first_sequence records_per_s seconds hours disposition".split())
    protocol()
    with tempfile.TemporaryDirectory()as temp:
        listeners(Path(temp),write)
    rate(write)
    receipt=HERE/"rollover-HOLD.csv"
    if sys.argv[1:]==["--write"]:
        receipt.write_text(output.getvalue())
    assert receipt.read_bytes()==output.getvalue().encode()
    print("PASS retained and late listeners at 2^32 ± 1. Fresh exact-zero alias remains. HOLD.")
