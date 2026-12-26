"""Offline witnesses only, in a disposable waveform vault."""
from copy import deepcopy
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import random
import sys
import tempfile

import launch as g
sys.path[:0]=[str(g.E/x)for x in ("tools","images","../E9/bench","../E9/station")]
import dry_unit

refusals=[]


def reject(why,fn):
    try:
        fn()
    except ValueError as exc:
        assert why in str(exc),(str(exc),why)
        refusals.append(why)
    else:
        raise AssertionError("accepted "+why)


def arithmetic():
    # In these signed piecewise-linear witnesses the only maximum lies
    # strictly between two knots. Reject even a single uA beyond the guard.
    x=[478900]*21+[478900]
    x[0]-=20000
    x[-1]-=20000
    assert g.windows(x,50,[2,11],1,1)["sliding_upper_ua"]>478401
    x=[479999]*60
    assert g.windows(x,50,[1,11,21],1,1)["cycle_upper_ua"]==480000
    reject("sliding demand",lambda:g.windows(x,50,[1,11,21],2,1))
    # A short high cycle and a low adjacent one can average out in 1 us.
    x=[150000]*61
    x[20:26]=[530000]*6
    reject("switch cycle demand",lambda:g.windows(x,50,[2,20,25,51],1,1))
    x=[479300]*22
    x[0]-=30000
    x[-1]-=30000
    # Worst unsampled interior: 478925 vs knot 478550. Bring only the
    # interior over 480000 by using 1200 uA of independent error.
    reject("sliding demand",lambda:g.windows(x,50,[1,20],1200,1))
    reject("timing uncertainty",lambda:g.windows([100000]*22,50,[1,2],1,25))
    reject("sample period",lambda:g.windows(x,51,[4,6],1,1))
    assert g.full_ramp(390004,20600,800200,200,2)==400000
    reject("feedback ramp",lambda:g.full_ramp(390003,20600,800200,200,2))
    # Independent check: exact antiderivative at sub-sample positions on
    # a 1/64 grid. A rational interior maximum dominates every grid point.
    rng=random.Random(253)
    for _ in range(96):
        x=[rng.randrange(-1,3)*1024 for _ in range(47)]
        best=-10**9
        for j in range(26):
            q=sum(x[j:j+20])+sum(x[j+1:j+21])
            for z in range(65):
                a=x[j+20]-x[j]
                b=x[j+21]-x[j+1]
                best=max(best,(q*4096+2*z*a*64+z*z*(b-a)))
        exact=g.windows(x,50,[1,11,21],1,1)["sliding_upper_ua"]
        measured=g.ceil(best,4096*40)+g.margin(1,max(x)-min(x),1000,1)
        assert measured<=exact<=measured+1
    print("PASS 96 signed sub-sample launch integrations, cycle and sliding boundaries")


def packet(shift,n):
    t=n*50
    z=min(395000,max(0,t-4000))
    en=100000 if t<0 else (800000 if t<2000 else 1070000)
    v=125000+4875000*z//395000
    fb=20000+780000*z//395000
    load=84100 if v>4200000 else 2000
    ic=60000 if n%2 else -60000
    i=500 if t<0 else (620000 if n%8==0 else 300000)
    return [str(v)for v in (shift+t,i+ic,ic//2,ic//2,710000,load,v,v-fb,fb,en,int(t>=500 and n%8==0))]


def row(v):
    return (",".join(v)+"\n").encode()


def fixture(path,shift):
    first=-40
    last=240081
    with path.open("xb") as f:
        f.write(g.HEADER+b"\n")
        for n in range(first,last+1):
            f.write(row(packet(shift,n)))
    return sum(n%8==0 for n in range(10,last+1))


def shot(shift=0):
    return dict(bottom_leg_uohm=1014300000,catch_ns=4000+shift,settled_ns=399000+shift,cycle_count=30009,
                error=dict(edge_ns=2,alignment_ns=20,uv=200,feed_ua=50,c1402_ua=25,
                           c1408_ua=25,r128_ua=100,load_ua=70,return_uv=50,bottom_leg_uohm=100000),
                checks=dict.fromkeys(g.FLAGS,True))


def columns():
    for col,v,why in [(4,929901,"R128 raw"),(4,-929901,"R128 raw"),
                      (9,1300000,"EN range"),(5,85000,"sensor demand"),
                      (7,-105000,"differential reference"),(0,-1949,"sample period"),
                      (1,"2.0","sample format"),(10,"2","cycle marker")]:
        change=packet(0,-39)
        change[col]=str(v)
        data=g.HEADER+b"\n"+row(packet(0,-40))+row(change)
        reject(why,lambda:g.inspect(iter(io.BytesIO(data)),shot(),{}))
    reject("header",lambda:g.inspect(iter([g.HEADER.replace(b'feed',b'sink')]),shot(),{}))
    for k in g.ERR:
        d=shot()
        d["error"][k]=0
        reject("budget",lambda:g.limits(d["error"]))
    g.lower_leg(1013231975,100000)
    g.lower_leg(1015418025,100000)
    reject("lower leg",lambda:g.lower_leg(1013231974,100000))
    reject("lower leg",lambda:g.lower_leg(1015418026,100000))
    # Recompute the fitted bounds with integer micro-ohms. Include both
    # history terms, a 50 mΩ contact and a 0…50 mΩ copper path.
    drift=14300000*(500+125*10+2*5000)//1000000+2*50000+50000
    assert drift==318025 and 1014300000-850000-drift==1013131975
    assert 1014300000+850000+drift+50000==1015518025
    # Preserve the old 14 Ω lower edge and the wider adverse paths.
    for measured in (1012752250,1013081975,1011810000,1011602000):
        reject("lower leg",lambda:g.lower_leg(measured,1))
    expected=(800000+shot()["error"]["uv"]+shot()["error"]["return_uv"])*10**6
    assert g.feedback(800000,shot()["error"])==150+(expected+1011809)//1011810
    assert g.feedback(-1000,shot()["error"])==150
    assert 790000<g.feedback(800000,shot()["error"])<792000
    # External demand alone clears 85 mA. Add the separately
    # reconstructed FB contribution and reject a 1 uA excess.
    change=packet(0,-39)
    change[5]=str(85000-70-g.feedback(20000,shot()["error"])//1000+1)
    data=g.HEADER+b"\n"+row(packet(0,-40))+row(change)
    reject("sensor demand",lambda:g.inspect(iter(io.BytesIO(data)),shot(),{}))
    for which in ("early","residual","late","recross"):
        samples=[packet(0,q) for q in range(-40,84)]
        if which=="early":
            samples[71][5]="2001"
            why="early load"
        if which=="residual":
            samples[70][6:9]=["349801","329801","20000"]
            why="residual voltage"
        if which=="late":
            why="startup coverage"
        if which=="recross":
            samples[82][9]="660000"
            why="enable recross"
        data=g.HEADER+b"\n"+b"".join(map(row,samples))
        reject(why,lambda:g.inspect(iter(io.BytesIO(data)),shot(),{}))


def edge_cases():
    # Equalities pass. A one-microvolt shift in the adjacent sample can
    # exceed the interpolated endpoint by only 80 nV. No float rounding.
    interp=lambda a,b,t:g.at_cut(a,b,50,50,t)
    g.residual(interp(349760,350260,4),0,50,200)
    reject("residual voltage",lambda:g.residual(interp(349760,350261,4),0,50,200))
    reject("residual voltage",lambda:g.residual(0,interp(-349760,-350261,4),50,200))
    g.settled(interp(4899740,4900240,46),800000*50,900200*50,50,200)
    reject("settled output",lambda:g.settled(interp(4899739,4900240,46),
                                              800000*50,900200*50,50,200))
    reject("settled enable",lambda:g.settled(5000000*50,800000*50,
                                              interp(899739,900240,46),50,200))

    # Reconstruct actual ramps at 50 ns intervals. All stored samples
    # up to catch meet the old residual test. The first subsequent
    # interval exceeds it once the edge and sample errors are applied.
    def packet_stream(which):
        yield g.HEADER+b"\n"
        for n in range(-40,8000):
            v=packet(0,n)
            z=min(395000,max(0,50*n-4000))
            if which in ("catch","settle"):
                start,end=(349800,5000000) if which=="catch" else (125000,4900200)
                reg=start+(end-start)*z//395000
                v[6]=str(reg)
                v[7]=str(reg-int(v[8]))
                v[5]="84100" if reg>4200000 else "2000"
            if which=="steady" and n==7980:
                v[9]="900199"
            if which=="low" and n==50:
                v[9]="720000"
            if which=="exact" and n==50:
                v[9]="730200"
            if which=="premature" and n==-1:
                v[10]="1"
            yield row(v)
    for case,reason in (("catch","residual voltage"),("settle","settled output"),
                        ("steady","settled enable"),("low","enable recross"),
                        ("exact","enable recross"),("premature","switch before enable")):
        reject(reason,lambda:g.inspect(packet_stream(case),shot(),{}))


def complete(root):
    os.environ["GR86_A08_RAW"]=str(root)
    boots={"A":"A"*16,"B":"B"*16}
    token="4"*32
    meta=dict(g.design(),serial="TEST",unit="DRY",lot="OFFLINE",instrument_record="DISPOSABLE",
              harness="SYNTHETIC",channels={"reset_and_rail":"fixture"},cycle_ids=list(boots))
    key=dry_unit.supply(meta,token,boots)
    index=root/(key+".json")
    post=root/"postflash"
    p={k:meta[k]for k in ("serial","unit","lot","harness")}
    post.write_text(json.dumps(dict(p,acquisition_id=token,load_index=key,boots=boots)))
    uart=root/"startup_uart"
    packets={}
    for i,c in enumerate(boots):
        shift=i*10**9
        stamp=dict(cycle=c,acquisition_id=token,clock="fixture")
        q=dict(stamp,en_lo=shift,en_hi=shift+2000,en_err_ns=5,dump_cold=1-i,
               dump_residual_uv=125000,error_uv=200)
        packets[c]=dict(boot_reply="BOOT "+boots[c],bus=dict(stamp,excitation=q))
    uart.write_text(json.dumps(packets))
    def publish(s):
        b=json.dumps(s,sort_keys=True).encode()
        path=root/(sha256(b).hexdigest()+".json")
        path.write_bytes(b)
        return path
    info=g.audit(index,post,uart)
    for i,d in enumerate(info["windows"]):
        f=root/"scope"
        n=fixture(f,i*10**9)
        k=sha256(f.read_bytes()).hexdigest()
        f.rename(root/(k+".launch"))
        d.update(shot(i*10**9))
        d.update(scope=k,cycle_count=n)
    launch=publish(info)
    owners=[]
    for i,d in enumerate(info["windows"]):
        f=root/(d["scope"]+".owner.json")
        f.write_text(json.dumps(dict(slot=i,index=launch.stem,parent=key,step="A01-U1401")))
        owners.append(f)
    check=lambda f:g.audit(index,post,uart,f)
    report=check(launch)
    assert report["disposition"]=="HOLD"
    for r in report["checked"]:
        assert r["tracking_ns"]==395000 and r["equivalent_ramp_floor_ns"]>=400000
        assert r["raw_upper_ua"]==620100 and r["r128_upper_ua"]==710100
        assert r["sliding_upper_ua"]<480000 and r["cycle_upper_ua"]<480000
    print("PASS cold and warm launch, signed displacement and a full 12 ms after each EN")
    # Before the first guaranteed high, 0.80 V may already enable a
    # low-threshold converter. A 450 ns dip to 0.66 V can interrupt it.
    # Give the modified trace and BOTH owner files their proper hashes.
    altered=deepcopy(info)
    chunk=b"".join(row(packet(0,n))for n in range(13,22))
    src=root/(info["windows"][0]["scope"]+".launch")
    original=src.read_bytes()
    assert original.count(chunk)==1
    dropped=chunk.replace(b",800000,",b",660000,")
    assert dropped.count(b",660000,")==9
    data=original.replace(chunk,dropped)
    altered_hash=sha256(data).hexdigest()
    (root/(altered_hash+".launch")).write_bytes(data)
    altered["windows"][0]["scope"]=altered_hash
    negative=publish(altered)
    preserved=owners[1].read_bytes()
    for i,entry in enumerate(altered["windows"]):
        target=root/(entry["scope"]+".owner.json")
        target.write_text(json.dumps(dict(slot=i,index=negative.stem,parent=key,step="A01-U1401")))
    reject("enable recross",lambda:check(negative))
    owners[1].write_bytes(preserved)
    print("PASS reindexed pre-830 mV dropout, edge cuts and steady EN guards")
    # Coherently rebound data still have to pass timing and boot checks.
    for change,reason in ((dict(catch_ns=50000),"residual voltage"),
                          (dict(cycle_count=1),"tracking markers"),
                          (dict(cycle_count=3),"cycle coverage")):
        changed=deepcopy(info)
        changed["windows"][0].update(change)
        f=publish(changed)
        original=owners[0].read_bytes()
        owners[0].write_text(json.dumps(dict(json.loads(original),index=f.stem)))
        reject(reason,lambda:check(f))
        owners[0].write_bytes(original)
    for prop,v in [("references",dict(g.REFERENCE,r128="R128.2-.1")),("load_index","9"*64),
                  ("startup_uart_sha256","b"*64),("disposition","PASS")]:
        reject("candidate",lambda:check(publish(dict(info,**{prop:v}))))
    for prop,v,reason in [("scope","","empty capture"),("boot",boots["B"],"wrong boot"),
                           ("checks",dict.fromkeys(g.FLAGS,1),"wrong boot"),
                           ("cycle","B","wrong boot"),("parent","5"*64,"wrong boot"),
                           ("scope",info["windows"][1]["scope"],"waveform owner")]:
        m=deepcopy(info)
        m["windows"][0][prop]=v
        reject(reason,lambda:check(publish(m)))
    prior=post.read_bytes()
    post.write_text(json.dumps(dict(json.loads(prior),unit="alien")))
    reject("parent acquisition",lambda:check(launch))
    post.write_bytes(prior)
    wave=root/(info["windows"][0]["scope"]+".launch")
    renamed=root/"moved"
    wave.rename(renamed)
    wave.symlink_to(renamed)
    reject("waveform name",lambda:check(launch))
    wave.unlink()
    wave.write_bytes(g.HEADER+b"\n100,2,")
    reject("partial record",lambda:check(launch))
    wave.write_bytes(renamed.read_bytes().replace(b",710000,",b",710001,",1))
    reject("waveform digest",lambda:check(launch))
    before=owners[0].read_bytes()
    owners[0].write_text(json.dumps(dict(json.loads(before),slot=False)))
    reject("waveform owner",lambda:check(launch))


if __name__=="__main__":
    arithmetic()
    columns()
    edge_cases()
    with tempfile.TemporaryDirectory(prefix="synthetic-scope-") as d:
        complete(Path(d).resolve())
    print("PASS",len(refusals),"supplementary sensor refusals. Engineering HOLD only.")
