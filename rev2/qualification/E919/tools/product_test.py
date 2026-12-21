"""Challenge native identity and exact inclusive electrical boundaries in scratch."""
import copy
import json
from decimal import Decimal as D
from pathlib import Path
import shutil
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"operator"))
import product as p
import rails


def fails(func,why):
    try:
        func()
    except ValueError as exc:
        assert str(exc)==why,(exc,why)
    else:
        raise AssertionError("accepted "+why)


def native():
    old=p.ROOT.with_name("E917")
    frozen={k:getattr(p,k) for k in ("BOM","STENCIL","BIND","BOARD","NETS","PARTS")}
    try:
        with tempfile.TemporaryDirectory() as name:
            for k,v in frozen.items():
                setattr(p,k,Path(name)/v.name)
                shutil.copyfile(v,getattr(p,k))
            data=p.load()
            for key,stale in (("factory_qty",363),("factory_qty",364),("factory_qty",365),("factory_qty",366),("factory_qty",376),("factory_qty",str(data["factory_qty"])),
                              ("reference_sha","f"*64),("counts",{})):
                p.BIND.write_bytes(p.serial(dict(data,**{key:stale})))
                fails(p.load,"stale reference identity")
            for key,val in (("logger_board","B3-E9.13"),("inspection","E9.17"),("backup_part","FMR0H104ZF"),
                             ("owner_refs","C407 U401"),("status","PASS")):
                p.BIND.write_bytes(p.serial(dict(data,**{key:val})))
                fails(p.load,"wrong inspection design")
            for k in ("logger","display"):
                b=copy.deepcopy(data)
                b["images"][k]["app_sha"]="0"*64
                p.BIND.write_bytes(p.serial(b))
                fails(p.load,"stale image "+k)
            p.BIND.write_bytes(p.serial(data))
            for key,why in (("BOARD","board_sha"),("PARTS","source_parts_sha"),("NETS","netlist_sha"),
                            ("BOM","parts"),("STENCIL","stencil")):
                path=getattr(p,key)
                if key in ("BOM","STENCIL"):
                    path.write_bytes(path.read_bytes()+b" ")
                else:
                    shutil.copyfile(old/frozen[key].relative_to(p.ROOT),path)
                fails(p.load,"stale "+why)
                shutil.copyfile(frozen[key],path)
            # Same-count MPN changes on a live fitted reference must fail parity.
            x=json.loads(p.PARTS.read_bytes())
            x["R155"]["MPN"]="RNCF0603TKY4K70"
            p.PARTS.write_bytes(p.serial(x))
            fails(p.design,"wrong power or GNSS design")
            x=json.loads(frozen["PARTS"].read_bytes())
            x["C802"]["MPN"]="GRM1885C1H102JA01D"
            p.PARTS.write_bytes(p.serial(x))
            fails(p.design,"wrong power or GNSS design")
            x=json.loads(frozen["PARTS"].read_bytes())
            del x["C805"]
            p.PARTS.write_bytes(p.serial(x))
            fails(p.design,"native reference mismatch")
            x=json.loads(frozen["PARTS"].read_bytes())
            x["R156"]["MPN"]="RNCF0603TKY4K70"
            p.PARTS.write_bytes(p.serial(x))
            fails(p.design,"wrong power or GNSS design")
            shutil.copyfile(frozen["PARTS"],p.PARTS)
            lines=p.BOM.read_bytes()
            p.BOM.write_bytes(lines+lines.splitlines(keepends=True)[1])
            p.BIND.write_bytes(p.serial(dict(data,parts=p.pin(p.BOM))))
            fails(p.load,"stale reference population")
            print("PASS 25 stale or internally inconsistent board, population, image and release identities refused")
    finally:
        for k,v in frozen.items():
            setattr(p,k,v)
    assert p.load()==data


def firmware():
    # Mutate only copied manifests or image packages. The operator subprocess
    # also calls load() before every receipt, preflight, claim and archive.
    image,binding=p.FW,p.BIND
    prior=p.ROOT.with_name("E914")/"operator/logger-blank-HOLD.zip"
    try:
        with tempfile.TemporaryDirectory() as scratch:
            p.FW=p.ART=Path(scratch)/"images"
            p.BIND=Path(scratch)/"binding.json"
            shutil.copytree(image,p.FW)
            shutil.copyfile(binding,p.BIND)
            original=p.load()
            for target in ("logger","display"):
                other="display" if target=="logger" else "logger"
                for file,wrong in ((target+"-blank-HOLD.zip",image/(other+"-blank-HOLD.zip")),
                                   (p.IMAGE_IDS[target],image/p.IMAGE_IDS[other])):
                    shutil.copyfile(wrong,p.FW/file)
                    fails(p.load,"stale image "+target)
                    shutil.copyfile(image/file,p.FW/file)
                for key in ("bootloader_sha","init_sha","readback_sha","args_sha"):
                    bad=copy.deepcopy(original)
                    bad["images"][target][key]="0"*64
                    p.BIND.write_bytes(p.serial(bad))
                    fails(p.load,"stale package "+target)
                p.BIND.write_bytes(p.serial(original))
            shutil.copyfile(prior,p.FW/prior.name)
            fails(p.load,"stale image logger")
            shutil.copyfile(image/prior.name,p.FW/prior.name)
            logger=p.FW/p.IMAGE_IDS["logger"]
            shutil.copyfile(p.ROOT.with_name("E9")/"checks/images"/logger.name,logger)
            fails(p.provenance,"source ID absent or stale logger app")
            shutil.copyfile(image/logger.name,logger)
            for key in original["logger_inputs"]:
                bad=copy.deepcopy(original)
                bad["logger_inputs"][key]="0"*64
                p.BIND.write_bytes(p.serial(bad))
                fails(p.load,"stale logger provenance")
            print("PASS stale logger bundle, swapped applications and packages, historical GR1 ID and altered readback or source receipts refused")
    finally:
        p.FW=p.ART=image
        p.BIND=binding


def limits():
    valid=dict(zip(rails.FIELDS,"3.281 3.459 3.117051 -4 29 1".split(),strict=True))
    assert rails.ready(rails.envelope(valid))
    for key,value in zip(rails.FIELDS,"3.280999 3.459001 3.11705 -4.0001 29.0001 1.0001".split(),strict=True):
        assert not rails.ready(rails.envelope(dict(valid,**{key:value})))
    sample=dict(u202_lower_V="3.116051",return_upper_mV="5",en_over_vin_upper_V="0",en_lower_V=0,vin_upper_V=16)
    for name in "PAST":
        sample.update({"v5"+name+"_lower_V":"4.9005","v5"+name+"_upper_V":"5.0995"})
    rails.operating(sample)
    for name in "PAST":
        for key,x in (("lower","4.9004999"),("upper","5.0995001")):
            fails(lambda:rails.operating(dict(sample,**{"v5"+name+"_"+key+"_V":x})),"5V service "+name)
    # t=4180 us is the last guard with two independent 10-us edge errors.
    def cuts(t):
        for phase in rails.CUTS:
            times=[*range(0,4101,100),t,*range(4200,5001,100)]
            for at in times:
                v="3.34" if at<t else ".29"
                yield dict(phase=phase,t_us=at,source_max_V=v,bus_max_V=v,error_V=".01",
                           reset_n="0",sd_active="0",sd_max_V=v,sd_io_backfeed="0",en_over_vin_upper_V=".3",en_lower_V="-.30",vin_upper_V=2,restore_next=str(int(at==5000)))
    m=dict(time_uncertainty_ms=".01")
    rails.discharge(cuts(4180),m)
    fails(lambda:rails.discharge(cuts(4181),m),"late discharge")
    rails.enable(dict(en_lower_V="-.3",en_over_vin_upper_V=".3",vin_upper_V=2),True)
    for low,upper,why in (("-.300001","0","EN absolute minimum"),("-.01","0","powered EN outside recommendation"),
                          ("0",".0001","powered EN outside recommendation"),("0",".30001","shutdown EN limit")):
        fails(lambda:rails.enable(dict(en_lower_V=low,en_over_vin_upper_V=upper,vin_upper_V="3.5"),True),why)
    print("PASS guarded electrical equalities, strict U202 floor, inclusive four-node bounds and 4180/4181 us discharge")


if __name__=="__main__":
    p.require(__debug__,"disable optimization")
    native()
    firmware()
    limits()
