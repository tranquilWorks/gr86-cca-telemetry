"""Independent, read-only U1401 startup / A01 waveform check. See LAUNCH.md."""
import argparse
from array import array
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import stat
import sys

E=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(E/"operator"))
from interlock import digest,read
import fuse_sweep

# Positive source into U1401 and bypass, positive capacitor charging,
# positive load out of SENSOR_REG. Capture both ends of the feed-forward cap.
REFERENCE=dict(feed="U1401.12+.13+C1402.1+C1408.1",c1402="C1402.1-.2",
               c1408="C1408.1-.2",r128="R128.1-.2",reg="U1401.7-GND",
               c1409="C1409.1-.2",fb="U1401.5-GND",en="U1401.14-GND",
               load="SENSOR_REG external and standing, excluding FB",fb_leg="R1403.1-R1404.2",cycles="U1401.11+.9")
HEADER=b"t_ns,feed_ua,c1402_ua,c1408_ua,r128_ua,load_ua,reg_uv,c1409_uv,fb_uv,en_uv,cycle_start"
ERR="edge_ns alignment_ns uv feed_ua c1402_ua c1408_ua r128_ua load_ua return_uv bottom_leg_uohm".split()
FLAGS="calibrated simultaneous all_cycles analog_coverage no_clipping polarities reference_fit no_branch_taps cold_or_warm_verified".split()
NUMBER=re.compile(rb"(?:0|-?[1-9][0-9]{0,14})")
W=1000


def must(ok,why):
    if not ok:
        raise ValueError("U1401 "+why)


def ceil(n,d):
    return -(-n//d)


def margin(error,span,period,edge):
    # Moving either endpoint by e can change the covered charge by
    # 2e*(max-min). Remaining duration is at least period-2e.
    must(period>2*edge,"timing uncertainty")
    return error+ceil(2*edge*span,period-2*edge)


def windows(x,dt,cycles,error,edge):
    """Integrate signed, linearly interpolated current. No edge snapping."""
    must(dt>0 and dt<=50 and W%dt==0 and len(x)>W//dt,"sample period")
    n=W//dt
    span=max(x)-min(x)
    initial=sum(x[:n])+sum(x[1:n+1])
    charge=best=initial
    for j in range(len(x)-n-1):
        # Derivative of the moving integral at the two knots. Interior
        # maxima are at its positive-to-negative zero. Doubled extra
        # area there = a**2/(a-b), in uA times one sampling interval.
        a=x[j+n]-x[j]
        b=x[j+n+1]-x[j+1]
        if a>0>b:
            best=max(best,charge+ceil(a*a,a-b))
        charge+=a+b
        best=max(best,charge)
    guard=margin(error,span,W,edge)
    moving=ceil(best,2*n)+guard
    must(moving<=480000,"sliding demand")
    whole=0
    pressure=0
    def mean(i,j):
        return ceil(x[i]+x[j]+2*sum(x[i+1:j]),2*(j-i))
    for i,j in zip(cycles,cycles[1:]):
        period=(j-i)*dt
        upper=mean(i,j)+margin(error,span,period,edge)
        if 2100000*(period+2*edge)>10**9 or 2700000*(period-2*edge)<10**9:
            pressure+=1  # startup need not be periodic
        whole=max(whole,upper)
    must(whole<=480000,"switch cycle demand")
    return dict(raw_upper_ua=max(x)+error,sliding_upper_ua=moving,
                cycle_upper_ua=whole,first_partial_ua=mean(0,cycles[0]),
                last_partial_ua=mean(cycles[-1],len(x)-1),outside_active_band=pressure)


def limits(err):
    must(type(err)is dict and set(err)==set(ERR) and
         all(type(x)is int and 0<x<=10**6 for x in err.values()),"error budget")
    must(err["edge_ns"]<=25 and err["uv"]<8000,"edge or voltage resolution")


def full_ramp(interval,initial,end,u,e):
    rise=end-initial+2*u
    must(rise>0 and (interval-2*e)*(end-u)>=400000*rise,"feedback ramp")
    return (interval-2*e)*(end-u)//rise


def feedback(uv,err):
    # KCL includes current at C1409.1 once. Widen the lower leg to the
    # secondary stress. Debit local offset, lead movement and 150 nA bias.
    # Do not give the load credit for a negative FB excursion.
    v=max(0,uv+err["uv"]+err["return_uv"])
    return ceil(v*10**6,1011810)+150


def lower_leg(measured,err):
    must(type(measured)is int and 1013131975+err<=measured<=1015518025-err,
         "lower leg outside fitted envelope")


def residual(v,cap,scale,u):
    must(max(abs(v),abs(cap))<=(350000-u)*scale,"residual voltage")


def settled(v,fb,en,scale,u):
    must((792000+u)*scale<=fb<=(808000-u)*scale and
         (4900000+u)*scale<=v<=(5100000-u)*scale,"settled output")
    must(en>=(900000+u)*scale,"settled enable")


def at_cut(left,right,t,dt,at):
    """Scaled value at a cut strictly between the adjacent sample times."""
    return left*(t-at)+right*(dt-t+at)


def inspect(lines,d,window):
    err=d["error"]
    limits(err)
    lower_leg(d["bottom_leg_uohm"],err["bottom_leg_uohm"])
    u,e=err["uv"],err["edge_ns"]
    catch,settle,count=(d[k]for k in ("catch_ns","settled_ns","cycle_count"))
    must(all(type(x)is int for x in (catch,settle,count)) and
         count>=2 and catch+2*e<settle,"tracking markers")
    must(next(lines,b"").rstrip(b"\r\n")==HEADER,"header or polarity")
    x=array("q")
    cycles=[]
    gate=last_gate=first=dt=initial=end=None
    early=-10**9
    peak=raw=total=0
    minimum=0
    # Independent marker and sample errors are paid on both sides of
    # each cut. Guard the interpolated point, not just the nearest knot.
    before=catch+2*e
    after=settle-2*e
    previous_load=previous_v=previous_cap=previous_fb=previous_en=None
    for i,line in enumerate(lines):
        cells=line.rstrip(b"\r\n").split(b",")
        must(len(cells)==11 and all(NUMBER.fullmatch(c)for c in cells),"sample format")
        t,feed,a,b,r128,load,v,cap,fb,en,k=map(int,cells)
        must(all(abs(y)<=20000000 for y in (feed,a,b,r128,load)),"current range")
        if i==0:
            first=t
            must(en+u<670000,"initial enable")
        elif i==1:
            dt=t-first
            must(0<dt<=50 and W%dt==0,"sample period")
        must(i==0 or t==first+i*dt,"time discontinuity")
        must(k in (0,1),"cycle marker")
        if k:
            must(not cycles or cycles[-1]<i-1,"duplicate switch edge")
            cycles.append(i)
        must(-300000+u<=fb<=12000000-u and -u<=v<=5100000-u and
             abs((v-fb)-cap)<=3*u,"differential reference")
        must(-u<=en<=1300000-u,"EN range")
        if gate is None and en+u>=770000:
            gate=t-dt
        if en-u>=830000 and last_gate is None:
            last_gate=t
        # A low-threshold unit can already be switching at 770 mV.
        # A high falling threshold can interrupt at 730 mV, including
        # during the interval before the 830 mV guarantee is reached.
        if gate is not None:
            must(en-u>730000,"enable recross")
        must(not k or gate is not None,"switch before enable")
        if t==catch:
            initial=fb
        if t==settle:
            end=fb
        if t>=after:
            settled(v,fb,en,1,u)
            if i and t-dt<after<t:
                settled(at_cut(previous_v,v,t,dt,after),
                        at_cut(previous_fb,fb,t,dt,after),
                        at_cut(previous_en,en,t,dt,after),dt,u)
        if t<=before:
            residual(v,cap,1,u)
        elif i and t-dt<before:
            residual(at_cut(previous_v,v,t,dt,before),
                     at_cut(previous_cap,cap,t,dt,before),dt,u)
        previous_cap,previous_fb,previous_en=cap,fb,en
        # A load jump needs a prior qualified 3.90 V. Cover the entire
        # straddling interval in either direction, including voltage error.
        total=max(total,(load+err["load_ua"])*1000+feedback(fb,err))
        must(-err["load_ua"]<=load and total<=85000000,"sensor demand")
        if min(v,previous_v if previous_v is not None else v)<3900000+u:
            early=max(early,load,previous_load if previous_load is not None else load)
        previous_v,previous_load=v,load
        must(abs(r128)+err["r128_ua"]<=930000,"R128 raw")
        peak=max(peak,r128)
        minimum=min(minimum,r128)
        raw=max(raw,feed)
        x.append(feed-a-b)
    must(early+err["load_ua"]<=2070,"early load")
    must(gate is not None and last_gate is not None and first+W+2*e<=gate and
         last_gate+2*e<=catch and end is not None and initial is not None and
         settle+W+2*e<=t and t-last_gate>=12000000+2*e,"startup coverage")
    must(len(cycles)==count and 0<cycles[0]<cycles[-1]<len(x)-1 and
         first+cycles[0]*dt>=gate-e and first+cycles[0]*dt<settle and
         first+cycles[-1]*dt>settle,"cycle coverage")
    must(peak>err["r128_ua"] and raw>err["feed_ua"] and
         sum(x)>len(x)*sum(err[k] for k in ("feed_ua","c1402_ua","c1408_ua")),"polarity")
    align=err["alignment_ns"]+e+window["time_error_ns"]
    must(first>=window["first_ns"]+align and t<=window["last_ns"]-align,"parent timing")
    # A residual FB can delay first tracking. Charge only the observed
    # positive rise against a guarded *equivalent full* ramp.
    ramp_floor=full_ramp(settle-catch,initial,end,u,e)
    error=sum(err[k]for k in ("feed_ua","c1402_ua","c1408_ua"))
    result=windows(x,dt,cycles,error,e)
    guard=margin(error,max(x)-min(x),W,e)
    def first_us(trigger):
        n=(trigger-first)//dt
        return ceil(sum(x[n:n+W//dt])+sum(x[n+1:n+1+W//dt]),2*(W//dt))+guard
    result.update(aggregate_upper_na=total,local_early_upper_ua=early+err["load_ua"],
                  first_enable_us_ua=first_us(gate),first_tracking_us_ua=first_us(catch),
                  switch_markers=len(cycles),peak_feed_descriptive_only=True,
                  r128_upper_ua=peak+err["r128_ua"],
                  r128_lower_ua=minimum-err['r128_ua'],branch_upper_ua=raw+err["feed_ua"],onset_ns=gate,high_ns=last_gate,dt_ns=dt,
                  tracking_ns=settle-catch,through_ns=t,
                  equivalent_ramp_floor_ns=ramp_floor)
    return result


def hashed(root,name):
    file=root/name
    must(file.is_file() and not file.is_symlink(),"missing or linked capture")
    with file.open("rb") as f:
        before=os.fstat(f.fileno())
        must(stat.S_ISREG(before.st_mode) and before.st_nlink==1,"capture link count")
        h=sha256()
        for block in iter(lambda:f.read(1024*1024),b''):
            h.update(block)
        after=os.fstat(f.fileno())
    state=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
    must(state(before)==state(after)==state(file.stat(follow_symlinks=False)),"changing capture")
    return h.hexdigest()


def validate_wave(root,key,d,w):
    # Verify the same acquisition that is decoded, even if an untrusted
    # extractor races the verification. No digest-only substitution.
    name=key+".launch"
    file=root/name
    must(digest(key) and file.is_file() and not file.is_symlink(),"waveform name")
    with file.open("rb") as stream:
        before=os.fstat(stream.fileno())
        must(stat.S_ISREG(before.st_mode) and before.st_nlink==1,"linked waveform")
        h=sha256()
        def records():
            while line:=stream.readline(512):
                must(line.endswith(b'\n'),"partial record")
                h.update(line)
                yield line
        it=records()
        result=inspect(it,d,w["samples"])
        must(h.hexdigest()==key,"waveform digest")
        after=os.fstat(stream.fileno())
    state=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
    must(state(before)==state(after)==state(file.stat(follow_symlinks=False)),"changed waveform")
    return result


def design():
    return {k:sha256((E/f).read_bytes()).hexdigest() for k,f in (
        ("board_sha","cad/GR86_Rev1.kicad_pcb"),("logger_sha","images/cca_telemetry.ino.bin"),
        ("display_sha","images/dash_link.ino.bin"),("design_sha256","inspection/binding-HOLD.json"))}


def audit(index,postflash,uart,launch=None):
    root=index.parent
    key=index.stem
    must(index.suffix==".json" and digest(key) and root.is_absolute() and
         root.resolve()==root,"load index path")
    p=read(root,index.name,key)
    identity=p["identity"]
    must(all(identity[k]==v for k,v in design().items()),"wrong candidate")
    token=identity["acquisition_id"]
    boots=identity["boots"]
    names=[w["phase"][6:]for w in p["windows"]if w["phase"].startswith("cycle/")]
    must(type(token)is str and re.fullmatch("[0-9a-f]{32}",token) and int(token,16)
         and type(boots)is dict and len(set(names))==len(names)==len(boots)>=2 and
         set(names)==set(boots) and len(set(boots.values()))==len(names) and
         all(type(v)is str and re.fullmatch("[0-9A-F]{16}",v) and int(v,16)
             for v in boots.values()),"acquisition or boots")
    meta=dict(identity,cycle_ids=names,channels=dict(reset_and_rail=identity["clock"]))
    must(all(meta[k]for k in (*fuse_sweep.BIND,"display_sha","harness","clock")),"identity")
    fuse_sweep.verify_files(root,meta,token,boots,key)
    ph=hashed(postflash.parent,postflash.name)
    uh=hashed(uart.parent,uart.name)
    post=read(postflash.parent,postflash.name,ph)
    packets=read(uart.parent,uart.name,uh)
    must(post["load_index"]==key and all(post[k]==identity[k]for k in
         ("acquisition_id","serial","lot","unit","harness","boots")) and
         set(packets)==set(boots),"parent acquisition")
    for cycle,w in packets.items():
        bus=w["bus"]
        q=bus["excitation"]
        must(w["boot_reply"].split()[-1]==boots[cycle] and
             all(bus[k]==q[k]==v for k,v in (("cycle",cycle),("clock",identity["clock"]),("acquisition_id",token)))
             and all(type(q[k])is int for k in ("en_lo","en_hi","en_err_ns","dump_cold","dump_residual_uv","error_uv"))
             and q["en_lo"]<=q["en_hi"] and q["en_err_ns"]>0 and
             q["dump_cold"] in (0,1) and (not q["dump_cold"] or cycle==names[0])
             and q["error_uv"]>0 and 0<=q["dump_residual_uv"]<=350000-q["error_uv"],
             "startup identity or residual")
    template=dict(load_index=key,postflash_sha256=ph,startup_uart_sha256=uh,references=REFERENCE)
    fields=dict(scope="",error=dict.fromkeys(ERR),checks=dict.fromkeys(FLAGS),
                catch_ns=None,settled_ns=None,cycle_count=None,bottom_leg_uohm=None)
    rows=[dict(cycle=c,boot=boots[c],parent=p["windows"][i]["scope"])for i,c in enumerate(names)]
    if launch is None:
        return dict(template,windows=[dict(r,**fields)for r in rows],disposition="HOLD")
    must(launch.parent==root and launch.suffix==".json" and digest(launch.stem),"launch index path")
    data=read(root,launch.name,launch.stem)
    windows=data["windows"]
    must(type(windows)is list and len(windows)==len(rows) and
         data==dict(template,windows=windows,disposition="HOLD"),"candidate, index or reference")
    seen={w["scope"]for w in p["windows"]}
    checked=[]
    for i,(r,d) in enumerate(zip(rows,windows)):
        check=d["checks"]
        must(set(d)==set(r)|set(fields) and all(d[k]==v for k,v in r.items())
             and type(check)is dict and set(check)==set(FLAGS)
             and all(v is True for v in check.values()),"missing channels or wrong boot")
        raw=d["scope"]
        must(digest(raw) and raw not in seen,"duplicate or empty capture")
        seen.add(raw)
        owner=read(root,raw+".owner.json")
        must(type(owner.get("slot"))is int and owner==dict(slot=i,index=launch.stem,
             parent=key,step="A01-U1401"),"waveform owner")
        result=validate_wave(root,raw,d,p["windows"][i])
        q=packets[r["cycle"]]["bus"]["excitation"]
        align=d["error"]["alignment_ns"]+d["error"]["edge_ns"]+q["en_err_ns"]
        must(abs(result["onset_ns"]-q["en_lo"])<=align+result["dt_ns"] and
             abs(result["high_ns"]-q["en_hi"])<=align+result["dt_ns"],"alien enable")
        checked.append(dict(result,**r,scope=raw))
    return dict(load_index=key,launch=launch.stem,checked=checked,disposition="HOLD")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("load_index",type=Path)
    parser.add_argument("postflash",type=Path)
    parser.add_argument("startup_uart",type=Path)
    parser.add_argument("launch_index",type=Path,nargs="?")
    a=parser.parse_args()
    print(json.dumps(audit(a.load_index,a.postflash,a.startup_uart,a.launch_index),
                     indent=2,sort_keys=True))
