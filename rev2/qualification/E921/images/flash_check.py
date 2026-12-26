#!/usr/bin/env python3
"""Offline only. Validate a blank build, print an unexecuted plan or compare a supplied readback."""
import argparse
from hashlib import sha256
import json
import struct
from pathlib import Path
import zipfile

ROOT=Path(__file__).resolve().parent
PROFILES={
    "logger":("ESP32-S3-N8R2/profile7/H2",8,"cca_telemetry.ino",
              "9e9078593c33ac52247bede6d055714b4847bf07298f870f4d43b48880b973ae",
              "f96b0924b33989a8bafb6ad7449f7c83a5541b2e0785c8cad572a3907bed05fd",
              "74ec8024b6e73ee94c856a592dca56e933908c9b5b26b538500fa345cb5823b1"),
    "display":("28141/ESP32-S3/OPI",16,"dash_link.ino",
               "5acf9449717c27478684b89b86cebeb08f5d82d6e0d88c2b0e455d0c33797f46",
               "d4de4a82b5bb75231586e500ab80a1037303117de73babc8bf62276ef307b6da",
               "ea098b4c3e3cc7cd50a78a7f1574fb38f128162fad3fe607844c9f5a51187b3e"),
}
PART="1d9cca96de0fe07ad7fc0648b9878ddecd9ce565e38b589ad20fea698ed4c80c"
INIT="f94c5d786a7a8fab06ac5d10e33bf37711a6697636dc037559ea19cc410a17f0"


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def read_bundle(zpath):
    with zipfile.ZipFile(zpath) as z:
        check(len(z.namelist())==len(set(z.namelist()))==6 and z.testzip() is None,"bad inventory or CRC")
        return {n:z.read(n) for n in z.namelist()}


def validate(target, identity, capacity, data, readback=None):
    label,mb,stem,app,boot,merged=PROFILES[target]
    check((identity,capacity)==(label,mb),"wrong assembly or flash capacity")
    names=[stem+".bootloader.bin",stem+".partitions.bin","boot_app0.bin",stem+".bin"]
    check(set(data)==set(names+["flash_args","manifest.json"]),"unexpected/missing image or target")
    lines=data["flash_args"].decode("ascii").splitlines()
    check(len(lines)==5 and lines[0].split()==["--flash-mode","dio","--flash-freq","80m","--flash-size",f"{mb}MB"],
          "flash arguments")
    flash=bytearray(b"\xff"*(mb<<20))
    end=0
    rows=[]
    for line,expect,offset,limit,pin in zip(lines[1:],names,[0,0x8000,0xe000,0x10000],
                                          [0x8000,0x9000,0x10000,0x340000],[boot,PART,INIT,app],strict=True):
        start,name=line.split()
        a=int(start,0)
        check(name==expect and a==offset and a>=end,"offset, target or overlap")
        payload=data[name]
        end=a+len(payload)
        check(a<end<=limit<=len(flash) and ((end+4095)&~4095)<=limit,"image or erase range")
        check(sha256(payload).hexdigest()==pin,"image hash mismatch "+name)
        if a in (0,0x10000):
            check(payload[0]==0xe9 and payload[2]==2 and payload[3]==(0x3f if mb==8 else 0x4f)
                  and int.from_bytes(payload[12:14],"little")==9,"ESP32-S3 header")
        if a==0x8000:
            for i,(label0,base,size) in enumerate([("nvs",0x9000,0x5000),("otadata",0xe000,0x2000),
                        ("app0",0x10000,0x330000),("app1",0x340000,0x330000),
                        ("spiffs",0x670000,0x180000),("coredump",0x7f0000,0x10000)]):
                magic,typ,sub,b,n,title=struct.unpack_from("<HBBII16s",payload,32*i)
                check(magic==0x50aa and title.rstrip(b"\0").decode()==label0
                      and (b,n)==(base,size) and b+n<=len(flash),"partition range")
        flash[a:end]=payload
        rows.append(dict(offset=hex(a),file=name,bytes=len(payload),sha256=pin))
    check(sha256(flash).hexdigest()==merged,"full build comparison")
    manifest=dict(status="HOLD",identity=label,capacity_MiB=mb,profile=target,
                  args_sha256=sha256(data["flash_args"]).hexdigest(),images=rows,merged_sha256=merged)
    check(json.loads(data["manifest.json"])==manifest,"manifest mismatch")
    # Full blank readback is meaningful only before first boot. A boot changes NVS and OTA state.
    if readback is not None:
        check(len(readback)==len(flash) and readback==flash,"blank pre-boot readback mismatch")
    return manifest,flash


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("target",choices=PROFILES)
    cli.add_argument("--assembly",required=True)
    cli.add_argument("--mib",required=True,type=int)
    cli.add_argument("--readback",type=Path,help="offline, full pre-first-boot raw dump")
    args=cli.parse_args()
    data=read_bundle(ROOT/(args.target+"-blank-HOLD.zip"))
    manifest,_=validate(args.target,args.assembly,args.mib,data,
                        args.readback.read_bytes() if args.readback else None)
    print("HOLD • verified offline plan only",manifest["identity"])
    for item in manifest["images"]:
        print(item["offset"],item["file"],item["bytes"],item["sha256"])
    print("Pre-boot file compared" if args.readback else "No hardware readback supplied")


if __name__=="__main__":
    main()
