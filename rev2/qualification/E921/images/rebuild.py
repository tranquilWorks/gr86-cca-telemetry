"""Compare two isolated GR86_E9 outputs and two Waveshare builds with both sealed images."""
import argparse
import csv
import io
from hashlib import sha256
from pathlib import Path

from verify import HERE, LOGGER, PROFILES, bundle, challenge, check, read_bundle, source, validate


def fingerprint(raw):
    return sha256(raw).hexdigest()


def proof(a, b, display, display_b, init):
    source()
    roots=[p.resolve(strict=True) for p in (a,b,display,display_b)]
    check(len(set(roots))==len(roots),"supply distinct build directories")
    out=io.StringIO()
    report=csv.writer(out,lineterminator="\n")
    report.writerow(("target","file","bytes","first_build_sha256","rebuild_sha256","issued_input_sha256"))
    issued={**bundle(a,init),**bundle(display,init,"display")}
    check(issued=={**bundle(b,init),**bundle(display_b,init,"display")},"two fresh packages differ")
    check(all(raw==(HERE/name).read_bytes() for name,raw in issued.items()),"package mismatch")
    for target,root in (("logger",a),("display",display)):
        name,mib,stem,*_=PROFILES[target]
        data=read_bundle(HERE/(target+"-blank-HOLD.zip"))
        _,flash=validate(target,name,mib,data)
        inputs={stem+".merged.bin":flash}
        for suffix in (".bootloader.bin",".partitions.bin",".bin"):
            inputs[stem+suffix]=data[stem+suffix]
        if target=="logger":
            inputs["flash_args"]=data["flash_args"]
        elf=(root/(stem+".elf")).read_bytes()
        check(fingerprint(elf)==data[stem+".bin"][176:208].hex(),"embedded ELF ID")
        inputs[stem+".elf"]=elf
        for item,expected in inputs.items():
            actual=(root/item).read_bytes()
            check(actual==expected,"fresh build mismatch "+item)
            peer=b if target=="logger" else display_b
            check(not (root/item).samefile(peer/item),"reused build output "+item)
            checked=(peer/item).read_bytes()
            check(checked==actual,"independent rebuild mismatch "+item)
            second=fingerprint(checked)
            report.writerow((target,item,len(actual),fingerprint(actual),second,fingerprint(expected)))
        print("PASS",target,"including full merged flash, loader, partitions and ELF ID")
    challenge()
    check(LOGGER[:16] in (HERE/"build-check-HOLD.txt").read_text(),"stale logger build record")
    return out.getvalue().encode()


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("logger_a","logger_b","display","display_b","boot_app0"):
        p.add_argument(name,type=Path)
    p.add_argument("--record",action="store_true",help="update comparison only after every binary matches")
    opt=p.parse_args()
    raw=proof(opt.logger_a,opt.logger_b,opt.display,opt.display_b,opt.boot_app0)
    doc=HERE/"rebuild-parity-HOLD.csv"
    if opt.record:
        doc.write_bytes(raw)
    check(raw==doc.read_bytes(),"stale comparison")
    print("HOLD offline builds only. No devices or release.")
