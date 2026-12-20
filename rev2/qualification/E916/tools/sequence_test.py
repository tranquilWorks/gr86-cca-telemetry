"""Exercise the staged inspector on discarded captures. No bench, no authority."""
import copy
import hashlib
import io
import json
import zipfile

from review_test import reviews


def challenge(folder,run,cli):
    errors=[]
    def trial(k,data,why):
        path=folder/k
        original=path.read_bytes()
        path.write_bytes(data)
        run["artifacts"][k]["sha256"]=hashlib.sha256(data).hexdigest()
        try:
            # Recompute both downstream review receipts. Exercise evidence validation itself.
            reviews(folder,run)
            answer=cli(False,why)
            assert not answer["automatic_release"]
            errors.append(answer["reason"])
            print("REFUSED",k,answer["reason"])
        finally:
            path.write_bytes(original)
            run["artifacts"][k]["sha256"]=hashlib.sha256(original).hexdigest()
            reviews(folder,run)

    def doc(k):
        return json.loads((folder/k).read_bytes())
    with zipfile.ZipFile(folder/"provision") as z:
        raw={k:z.read(k) for k in z.namelist()}
    journal=json.loads(raw["journal.json"])

    def flash(why,discard=None,flip=None,log=None):
        out=io.BytesIO()
        with zipfile.ZipFile(out,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=1) as z:
            for k,data in raw.items():
                if k==discard:
                    continue
                if k==flip:
                    data=data[:-1]+bytes([data[-1]^1])
                if k=="journal.json" and log:
                    data=json.dumps(log).encode()
                z.writestr(k,data)
        trial("provision",out.getvalue(),why)

    for k in ("logger","display"):
        flash("missing or ambiguous readback",discard=k+"-readback.bin")
        flash("pre-boot readback mismatch",flip=k+"-readback.bin")
        flash("nonblank flash",flip=k+"-initial.bin")
    for field,value,why in (
            ("identity",journal["targets"]["display"]["identity"],"wrong target"),
            ("mac",journal["targets"]["display"]["mac"],"target MAC"),
            ("capacity_MiB",16,"wrong target"),
            ("app_sha256",run["display_sha"],"wrong target"),
            ("first_read_utc",run["utc_date"]+"T07:10:00Z","sequence clock"),
            ("released_utc",journal["targets"]["logger"]["verified_utc"],"sequence clock")):
        data=copy.deepcopy(journal)
        data["targets"]["logger"][field]=value
        flash(why,log=data)
    for flag in journal["targets"]["display"]["checks"]:
        data=copy.deepcopy(journal)
        data["targets"]["display"]["checks"][flag]=False
        flash("unapproved target",log=data)
    flash("premature receipt",log=dict(journal,power_removed_utc=doc("station")["started_utc"]))
    a=doc("blank_currents")
    a["upper"]["F101_A"]=.800001
    trial("blank_currents",json.dumps(a).encode(),"blank branch limits")
    a=doc("blank_currents")
    a["checks"]["off"]=False
    trial("blank_currents",json.dumps(a).encode(),"blank interlocks")
    a=doc("blank_currents")
    a["off_utc"]=run["utc_date"]+"T07:01:00Z"
    trial("blank_currents",json.dumps(a).encode(),"blank shutdown receipt")
    a=doc("postflash")
    for change,why in (
            (dict(boots={}),"postflash identity"),
            (dict(boots=dict(a["boots"],A=doc("station")["after_boot"])),"postflash identity"),
            (dict(after_i05="0"*32),"postflash identity"),
            (dict(observations={}),"missing postflash observation"),
            (dict(checks=dict(a["checks"],independent_bus=False)),"missing postflash setup"),
            (dict(trigger_utc=run["utc_date"]+"T07:12:00Z"),"sequence clock"),
            (dict(finished_utc=a["power_on_utc"][:19]+".000002Z"),"capture exceeds powered interval"),
            (dict(finished_utc=run["utc_date"]+"T07:16:00Z"),"premature receipt")):
        trial("postflash",json.dumps(dict(a,**change)).encode(),why)
    a=doc("startup_uart")
    for token in [doc("station")["before_boot"],doc("station")["after_boot"],
                  run["installed_boot"],a["A"]["boot_reply"].split()[-1]]:
        b=copy.deepcopy(a)
        raw_reply=b["B"]["boot_reply"]
        b["B"]["boot_reply"]=raw_reply.replace(raw_reply.split()[-1],token)
        trial("startup_uart",json.dumps(b).encode(),"SD boot identity or replay")
    del a["B"]
    trial("startup_uart",json.dumps(a).encode(),"SD UART cycle coverage")
    trial("ble_events",b"t_us,cycle,automatic\n1000000,A,1\n4998980,C,1\n","missing BLE cycle")
    trial("ble_events",b"t_us,cycle,automatic\n1000000,A,1\n8000000,B,1\n","late or unsupported BLE")
    old=run["artifacts"].pop("postflash")
    try:
        cli(False,"evidence scope")
        print("REFUSED missing postflash artifact")
    finally:
        run["artifacts"]["postflash"]=old
    old=run["artifacts"].pop("gap_proof")
    try:
        cli(False,"evidence scope")
        print("REFUSED missing gap archive")
    finally:
        run["artifacts"]["gap_proof"]=old
    with zipfile.ZipFile(folder/"gap_proof") as z:
        parts={k:z.read(k) for k in z.namelist()}
    def altered(why,changes):
        tmp=io.BytesIO()
        with zipfile.ZipFile(tmp,"w") as z:
            for name,item in dict(parts,**changes).items():
                if item is not None:
                    z.writestr(name,item)
        trial("gap_proof",tmp.getvalue(),why)
    w=json.loads(parts["scope.json"])
    bound=w["outages"][0]
    for change,reason in [
        (dict(acquisition_id="0"*32),"gap acquisition"),
        (dict(clock="unrelated"),"gap acquisition"),
        (dict(edge_us=False),"gap scope fields"),
        (dict(alignment_error_us=0),"gap scope fields"),
        (dict(outages=[]),"gap scope fields"),
        (dict(outages=[dict(bound,before="B")]),"gap cycle order"),
        (dict(outages=[dict(bound,utc_start=bound["utc_start"]-1000000)]),"outside verified gap"),
        (dict(outages=[dict(bound,utc_end=bound["utc_end"]-100000)]),"guarded F1 recovery"),
        (dict(zero_utc_us=w["zero_utc_us"]-10000),"GPS and scope clock disagreement")]:
        altered(reason,{"scope.json":json.dumps(dict(w,**change))})
    segment=next(k for k in parts if k.endswith(".GR1"))
    altered("gap archive members",{"trip.json":None})
    altered("gap archive format",{"../other":b"test"})
    altered("fresh decode or clock join",{segment:parts[segment][:-1]})
    # Regenerate the trip digests after changing a valid GB1 field and CRC.
    # The fresh join alone would accept these bytes. The bus must disagree.
    import struct,zlib
    changed=bytearray(parts[segment])
    changed[35]=3
    changed[60:64]=struct.pack("<I",zlib.crc32(changed[32:60]))
    trip=json.loads(parts["trip.json"])
    for session in trip["sessions"]:
        if session["folder"].endswith(segment[:8]):
            session["sha256"]=[hashlib.sha256(changed).hexdigest()]
    altered("does not match first SD bus bytes",{segment:changed,"trip.json":json.dumps(trip)})
    prewrite_cases(folder,trial)
    ok=cli(True,"MANUAL REVIEW REQUIRED")
    print("PASS representative blank -> two targets -> station -> A01 -> installed phase,",
          len(errors)+2,"refusals, automatic release",ok["automatic_release"])


def routine_cases(unit, changed):
    prewrite_cases(unit,changed)
    start=json.loads((unit/"startup").read_bytes())
    for patch,why in [
        (dict(synced=False),"routine BLE or sync deadline"),
        (dict(ble_automatic=False),"routine BLE or sync deadline"),
        (dict(ble_us=5000981),"routine BLE or sync deadline"),
        (dict(ble_boot="0"*16),"routine BLE or sync deadline"),
        (dict(ble_clock="other"),"routine BLE or sync deadline"),
        (dict(sync_us=5000981),"startup or automatic sync"),
        (dict(automatic=False),"startup or automatic sync")]:
        changed("startup",json.dumps(dict(start,**patch)).encode(),why)
    status=json.loads((unit/"postflash").read_bytes())
    for patch,why in [
            (dict(observations={}),"missing postflash observation"),
            (dict(checks=dict(status["checks"],no_recharge=False)),"missing postflash setup"),
            (dict(finished_utc=start["captured_utc"]),"premature receipt"),
            (dict(power_on_utc=start["captured_utc"][:10]+"T10:23:00Z"),"functional boot chronology")]:
        changed("postflash",json.dumps(dict(status,**patch)).encode(),why)
    print("PASS 11 routine BLE, failed or late sync, receipt, charge and setup refusals")


def prewrite_cases(folder, test):
    # Recompute outer archives and reviews to exercise the inner control.
    with zipfile.ZipFile(folder/"provision") as z:
        members={n:z.read(n) for n in z.namelist()}
    count=0
    def alter(why, name, contents):
        nonlocal count
        out=io.BytesIO()
        with zipfile.ZipFile(out,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=1) as z:
            for key,value in members.items():
                data=contents if name==key else value
                if data is not None:
                    z.writestr(key,json.dumps(data) if isinstance(data,dict) else data)
        test("provision",out.getvalue(),why)
        count+=1

    j=json.loads(members["journal.json"])
    for k,other in (("logger","display"),("display","logger")):
        p=k+"-preflight.json"
        c=k+"-claim.json"
        i=k+"-initial.bin"
        alter("missing or ambiguous readback",p,None)
        alter("missing or ambiguous readback",c,None)
        alter("full dump length",i,members[i][1:])
        alter("nonblank flash",i,members[i][:-1]+b"\x7f")
        alter("stale or swapped preflight",p,members[other+"-preflight.json"])
        alter("write claim mismatch",c,members[other+"-claim.json"])
        stale=json.loads(members[p])
        stale["request"]["roster"]["acquisition_id"]="0"*32
        alter("stale or swapped preflight",p,stale)
        bad=json.loads(members[p])
        bad["capture"]["initial_sha256"]="0"*64
        alter("capture identity or dump mismatch",p,bad)
        bad=json.loads(members[p])
        bad["checked_utc"]=j["targets"][k]["write_utc"]
        alter("sequence clock",p,bad)
        bad=copy.deepcopy(j)
        bad["targets"][k]["claim_sha256"]="f"*64
        alter("write not bound to claim","journal.json",bad)
    alter("I04/I05 binding","journal.json",{k:v for k,v in j.items() if k!="logger_power_removed_utc"})
    for at in (j["targets"]["logger"]["released_utc"],j["targets"]["display"]["first_read_utc"],j["power_removed_utc"]):
        alter("sequence clock","journal.json",dict(j,logger_power_removed_utc=at))
    alter("sequence clock","journal.json",dict(j,power_removed_utc=j["targets"]["display"]["released_utc"]))
    alter("premature receipt","journal.json",dict(j,power_removed_utc=json.loads((folder/"station").read_bytes())["started_utc"]))
    print("PASS",count,"prewrite, raw and shutdown refusals")
