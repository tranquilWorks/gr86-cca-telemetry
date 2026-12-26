"""Independent CLK out, CMD and DAT0 back. Read the actual path before testing DIN.

The external card delay may refer to a threshold at the connector. Keep
that convention separate from an instantaneous die-launch interpretation.
No IC drive, receiver aperture or propagation minimum is implied.
"""
from collections import defaultdict
from hashlib import sha256
from heapq import heappop,heappush
from itertools import combinations,product
from math import dist
from pathlib import Path
from tempfile import TemporaryDirectory
import csv
import os
import re
import subprocess
import sys
from check import BASE,require,save

PINS={"SD_CLK_MCU":("U201.32","R807.1"),"SD_CLK_LINK":("R807.2","U806.3"),
      "SD_CLK":("U806.8","J801.5"),"SD_CMD_CARD":("J801.3","U802.6"),
      "SD_CMD":("U802.5","U201.31"),"SD_DAT0_CARD":("J801.7","U802.8"),
      "SD_DAT0":("U802.9","U201.34")}


def board_hash():
    return sha256((BASE.parent/"cad"/"GR86_Rev1.kicad_pcb").read_bytes()).hexdigest()


def line(d,name,a,b):
    from copper import cf
    from shapely.geometry import Point,Polygon
    graph=defaultdict(list)
    def join(u,v,length,c,jump):
        graph[u].append((length,v,c,jump))
        graph[v].append((length,u,c,jump))
    tracks=[m for m in d["t"] if m["n"]==name]
    pads=[m for m in d["p"] if m["n"]==name]
    vias=[m for m in d["v"] if m["n"]==name]
    all_c=all_l=0.
    for track in tracks:
        length=dist(track["a"],track["b"])
        l=track["l"]
        c=length*cf(track["w"],l)
        join((l,*track["a"]),(l,*track["b"]),length,c,0)
        all_c+=c
        all_l+=length
    points=sorted(graph)
    for via in vias:
        hits=[p for p in points if dist(p[1:],via["xy"])<.002]
        require(len(hits)>1,(name,"via contacts",via))
        for u,v in combinations(hits,2):
            join(u,v,0.,0.,int(u[0]!=v[0]))
    for pad in pads:
        key=(-1,pad["ref"]+"."+pad["num"])
        for p in points:
            if p[0] in pad['l'] and any(Polygon(poly).distance(Point(*p[1:]))<.002
                                         for poly in pad['poly']):
                join(key,p,0.,0.,0)
    # Credit zero flight across each pad and through barrels. Keep all
    # pad, stub and via loading. Apply package inductance separately.
    queue=[(0.,(-1,a),0.,0)]
    done=set()
    while queue:
        length,p,c,n=heappop(queue)
        if p in done:continue
        done.add(p)
        if p==(-1,b):break
        for dl,q,dc,dn in graph[p]:
            heappush(queue,(length+dl,q,c+dc,n+dn))
    else:raise ValueError((name,"missing route",a,b))
    require(0.<length<=all_l+1.e-6 and n<=len(vias),"native span")
    return dict(net=name,start=a,end=b,span_mm=length,span_pF=c,
      shunt_mm=max(0.,all_l-length),shunt_pF=max(0.,all_c-c),via_path=n,
      via_shunt=len(vias)-n,plate_pF=.00885419*4.4*sum(p["size"][0]*p["size"][1] for
      p in pads)/.203,board=board_hash())


def extract(write):
    from copper import native
    actual=native()
    save("din-routes",[line(actual,n,*p) for n,p in PINS.items()],write)


def load(name):
    with (BASE/(name+"-HOLD.csv")).open() as f:
        return list(csv.DictReader(f))


def routes():
    cap={row["net"]:row for row in load("copper") if row["fringe_ratio"]=="1"}
    entries=load("din-routes")
    require([r["net"] for r in entries]==list(PINS),"DIN copper count")
    out={}
    for row in entries:
        name=row["net"]
        q=cap[name]
        data=tuple(float(row[k]) for k in ("span_mm","span_pF","shunt_pF",
                "via_path","via_shunt","plate_pF"))
        mm,c,shunt,n,m,pad=data
        require(row["board"]==board_hash() and (row["start"],row["end"])==PINS[name] and
            not int(q["opens"]) and mm>0 and c>0 and n+m==int(q["via_count"]) and
            abs(mm+float(row["shunt_mm"])-float(q["copper_mm"]))<1.e-6 and
            abs(c+shunt-float(q["track_pF"]))<1.e-6 and
            abs(pad-float(q["pad_plate_pF"]))<1.e-6,
            (name,"DIN copper accounting"))
        out[name]=data
    return out


if __name__=="__main__" and "--extract" in sys.argv:
    extract("--write" in sys.argv)


def path(node,k,geometry,before,after,hyp):
    mm,c,branch,n,m,pad=geometry
    scale,flight,via_c,package=hyp
    z=flight*mm/(c*scale)
    section=mm*flight/2.
    # Retain every shunt and stub capacitance without adding stub
    # length to through flight. Split evenly at the exposed pads.
    pin=((branch+pad)*scale+via_c*m)/2.
    q=f"{node}{k}"
    lines=[f"C{q}a {before} 0 {pin}p",f"C{q}b {after} 0 {pin}p",
        f"T{q}a {before} 0 {q}x 0 z0={z} td={section}p",
        f"R{q}t {q}x {q}y {mm*.0025+.004*n}"]
    mid=q+'y'
    if n:
        mid=q+'z'
        lines.extend((f"L{q}v {q}y {mid} {n*(.6 if package<1. else 1.2)}n",
                      f"C{q}v {mid} 0 {n*via_c}p"))
    lines.append(f"T{q}b {mid} 0 {after} 0 z0={z} td={section}p")
    return lines,(c+branch+pad)*scale+via_c*(n+m)


def measurement(tag,node,departure,valid,up):
    name="rise" if up else "fall"
    return [f".meas tran {tag}_{j} when v({node})={v} {name}={occ}"
        for j,v,occ in (("depart",departure,"1"),("valid",valid,"1"),
                       ("stable",valid,"last"))]


def deck(layout,p):
    v=p["Vlogic"]
    card=v-p["loss_V"]
    up=p["up"]==1
    heavy=p["heavy"]==1
    package=2.5 if heavy else .65
    f=p["C_factor"]
    via=1. if heavy else .60
    field=(f,p["flight_ps_mm"],via,package)
    r=p["driver_ohm"]
    current=p["driver_mA"]
    slew=p["slew_ns"]
    signals=["Linked launches independent load challenge",
        ".options method=trap reltol=0.00005 abstol=1e-11 vntol=1e-7",
        f"Vcard rail 0 {card}"]
    c={}
    for tag,span in (("clk",("SD_CLK_MCU","SD_CLK_LINK","SD_CLK")),
                     ("cmd",("SD_CMD_CARD","SD_CMD")),
                     ("dat",("SD_DAT0_CARD","SD_DAT0"))):
        clock=tag=="clk"
        # Preserve physical clock order and reverse card data order.
        # The U201 aperture is observed behind the package impedance.
        high=v if clock else p["VOH"]*card
        low=0. if clock else p["VOL"]*card
        begin,end=(low,high) if clock or up else (high,low)
        muxcap=(7.5 if clock else 6.)*p["switch_factor"]
        ron=p["Rclk"] if clock else p["Rdata"]
        lines=[(tag+"tx",tag+"a"),(tag+"b",tag+"c"),(tag+"d",tag+"pad")] if clock else [
                   (tag+"pad",tag+"c"),(tag+"d",tag+"tx")]
        total=5.+muxcap+.5
        for k,(name,(i,j)) in enumerate(zip(span,lines,strict=True)):
            terms,load=path(tag,k,layout[name],i,j,field)
            total+=load
            signals.extend(terms)
        # A 40 pF hypothesis fills any remaining allowance. Other
        # loads are directly assigned to the card-side contact.
        cc=p["card_pF"]
        if cc==40.:cc=max(1.,cc-total)
        c[tag+"_pF"]=total+cc
        c[tag+"_media_pF"]=cc
        output=tag+("host" if clock else "socket")
        signals.extend((
          f"V{tag} {tag}ref 0 pwl(0 {begin} 1n {begin} {1.+slew}n {end})",
          f"B{tag} 0 {output} i=max(-{current}m,min({current}m,(v({tag}ref)-v({output}))/{r}))",
          f"C{tag}host {tag}host 0 3p",f"R{tag}chip {tag}host {tag}die .2",
          f"L{tag}pkg {tag}die {tag}tx {package}n",f"C{tag}pin {tag}tx 0 2p",
          f"C{tag}in {tag}c 0 {muxcap*.5}p",f"R{tag}mux {tag}c {tag}mid {ron}",
          f"V{tag}probe {tag}mid {tag}bridge 0",f"L{tag}switch {tag}bridge {tag}d {package}n",
          f"C{tag}out {tag}d 0 {muxcap*.5}p",f"C{tag}esd {tag}pad 0 .5p",
          f"L{tag}sock {tag}pad {tag}contact {package}n",
          f"R{tag}sock {tag}contact {tag}socket .2",f"C{tag}card {tag}socket 0 {cc}p",
          f".meas tran {tag}_i1 max i(V{tag}probe)",
          f".meas tran {tag}_i2 min i(V{tag}probe)"))
        if clock:
            signals.extend((f"R807 clka clkar {p['R807']}",f"L807 clkar clkb {package*.6}n",
                         "R818 clkpad 0 22317.5"))
        else:
            signals.append(f"R{tag}pull {tag}pad rail {9670 if up else 10330}")
            signals.extend(measurement(tag+"in",tag+"host",(.25 if up else .75)*v,
                                     (.75 if up else .25)*v,up))
        positive=up or clock
        signals.extend(measurement(tag,tag+"socket",(.25 if positive else .625)*card,
                                   (.625 if positive else .25)*card,positive))
    signals.extend((f".tran {p['step_ps']}p 20n 0 {p['step_ps']}p",".end"))
    return "\n".join(signals)+"\n",c


def simulate(net):
    with TemporaryDirectory() as d:
        (Path(d)/"receiver.cir").write_text(net)
        job=subprocess.run([os.environ.get("NGSPICE","ngspice"),"-n","-b","receiver.cir"],
            cwd=d,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=90)
    data={k:float(x) for k,x in re.findall(r"^(\w+)\s+=\s+([-+.0-9eE]+)",job.stdout,re.M)}
    names={p+"_"+v for p in ("clk","cmd","dat","cmdin","datin")
           for v in ("depart","valid","stable")}
    amps={p+"_i"+v for p in ("clk","cmd","dat") for v in ("1","2")}
    require(names|amps<=data.keys() and job.returncode==0,
            ("receiver launch or return",job.stdout[-950:]))
    out={k+"_ns":data[k]*1.e9-1. for k in sorted(names)}
    out.update({k+"_mA":data[k]*1.e3 for k in sorted(amps)})
    return out


def cases():
    # Independent lower and upper charge, load, clock damping and media
    # swing assumptions. Keep small-signal and degraded low-speed cases.
    def choice(mode,up,v,loss,heavy,ron,load,current,r,slew,ratio,step=5.):
        return dict(mode=mode,up=up,Vlogic=v,loss_V=loss,heavy=heavy,
             C_factor=(1.5 if heavy else .8) if mode=="fringe" else 1.,
             flight_ps_mm=7.2 if heavy else 5.5,
             switch_factor=.7 if mode=="fast" else 1.,
             R807=47.*(1.033 if ron else .967),Rclk=16. if ron else 2.,
             Rdata=4.5 if ron else .5,
             card_pF=load,driver_mA=current,driver_ohm=r,slew_ns=slew,
             VOH=ratio,VOL=.125 if ratio<.99 else 0.,step_ps=step)
    for up,v,heavy,ron,load,current in product((0,1),(3.11605,3.46),(0,1),(0,1),
            (1.,5.,10.,40.),(20.,25.)):
        yield choice("nominal-line",up,v,.05,heavy,ron,load,current,10.,1.25,
                    1. if current==25. else .80)
    for up,v,r,loss in product((0,1),(3.11605,3.46),(10.,50.),(0.,.05)):
        for mode,h,ron,load,i,edge,ratio in (
                 ("slow",1,1,40.,20.,3.,.80),
                 ("fringe",1,1,10.,20.,1.25,.80),
                 ("fringe",0,0,1.,25.,.25,1.),
                 ("fast",0,0,1.,40.,.25,1.)):
            for step in (5.,2.5):
                yield choice(mode,up,v,loss,h,ron,load,i,r,edge,ratio,step)


def settle(layout,emit,full,write):
    name="din-decks"
    proposals=list(cases())
    if full:
        sims=[]
        for n,p in enumerate(proposals):
            text,loadings=deck(layout,p)
            if n==0:
                witness=BASE/"DIN.cir"
                if write:witness.write_text(text)
                require(witness.read_text()==text,"DIN example")
            values=simulate(text)
            sims.append(dict(index=n,**p,**loadings,deck=sha256(text.encode()).hexdigest(),**values))
            if n%64==63:print("Receiver",n+1,len(proposals),flush=True)
        emit(name,sims)
    rows=[]
    for n,(p,r) in enumerate(zip(proposals,load(name),strict=True)):
        text,c=deck(layout,p)
        require(r["deck"]==sha256(text.encode()).hexdigest() and int(r["index"])==n and
             r["mode"]==p["mode"] and all(float(r[k])==float(format(v,".10g")) for k,v in p.items() if k!="mode")
             and all(abs(float(r[k])-x)<1.e-6 for k,x in c.items()),"DIN launch input mismatch")
        if not n:require((BASE/"DIN.cir").read_text()==text,"receiver example mismatch")
        values={k:float(v) for k,v in r.items() if k not in ("mode","deck")}
        require(all(0.<values[k+"_depart_ns"]<values[k+"_valid_ns"]<=values[k+"_stable_ns"]<19.
                   for k in ("clk","cmd","dat","cmdin","datin")),
                (n,"DIN thresholds"))
        rows.append(dict(values,mode=p["mode"]))
    return rows


def timing(rows,emit):
    def late(q,name):
        return q[name+"_stable_ns"]
    def early(q,name):
        return q[name+"_depart_ns"]
    def one(r,name,definition):
        if definition=="drive":
            return early(r,name+"in"),late(r,name+"in")
        if definition=="valid":
            rel=r[name+"_valid_ns"]
            return early(r,name+"in")-rel,late(r,name+"in")-rel
        # At 0ns release the lower bound is a prior-level change at
        # the socket. Use the first controlled transition to estimate
        # the remaining loaded flight. Do not permit a negative bound
        # to give late credit to the launch skew on the upper interval.
        return (early(r,name+"in")-early(r,name),
            max(0.,late(r,name+"in")-early(r,name)))

    out=[]
    for domain,aperture,signal,sampling,skew in product(
            ("nominal-line","loaded","all"),("drive","valid","depart"),
            ("cmd","dat"),("next","half","early"),(2.,5.)):
        def keep(r):
            if domain=="all":return True
            return r["mode"]=="nominal-line" and max(r[k+"_pF"] for k in ("clk",signal))<=40.000001 and (
                   domain=="nominal-line" or min(r[k+"_media_pF"] for k in ("clk",signal))>=5.)
        valid=[r for r in rows if keep(r)]
        # Take clock and response independently with the same regulator
        # voltage, but opposite switch, output, delay and port conditions.
        for v in (3.11605,3.46):
            group=[r for r in valid if r["Vlogic"]==v]
            require(group,"empty return group")
            c0,x0=min((early(r,"clk"),int(r["index"])) for r in group)
            c1,x1=max((late(r,"clk"),int(r["index"])) for r in group)
            d0,y0=min((one(r,signal,aperture)[0],int(r["index"])) for r in group)
            d1,y1=max((one(r,signal,aperture)[1],int(r["index"])) for r in group)
            for khz,ratio in ((320,10),(10000,16),(20000,8)):
                cycle=1.e6/(khz*1.005)
                source=1.e6*ratio/(160000.*1.005)
                offset={"next":0.,"half":-cycle/2.,"early":-source/4.}[sampling]
                maximum=50. if khz==320 else 14.
                setup=cycle+offset-c1-maximum-d1-skew
                hold=c0+d0-offset-skew
                out.append(dict(group=domain,reference=aperture,wire=signal,rx_index=sampling,
                  Vlogic=v,kHz=khz,offset_ns=offset,skew_ns=skew,clock_early_case=x0,
                  clock_late_case=x1,data_early_case=y0,data_late_case=y1,
                  clock_min_ns=c0,clock_max_ns=c1,data_min_ns=d0,data_max_ns=d1,
                  card_valid_max_ns=maximum,cycle_ns=cycle,setup_ns=setup,hold_ns=hold,
                  extra_min_hold_needed_ns=max(0.,-hold),max_abs_skew_ns=min(setup,hold)+skew,
                  max_phase_error_fraction=min(setup,hold)/source))
    emit("din-aperture",out)
    selected=[q for q in out if q["group"]=="nominal-line" and q["skew_ns"]==2. and
                q["rx_index"]=="next"]
    for reference in ("drive","depart","valid"):
        sub=[q for q in selected if q["reference"]==reference]
        print("DIN return aperture",reference,"setup/hold ns",min(q["setup_ns"] for q in sub),
              min(q["hold_ns"] for q in sub))
    require(min(q["setup_ns"] for q in selected)>0. and
            min(q["hold_ns"] for q in selected if q["reference"]=="drive")<0. and
            min(q["hold_ns"] for q in selected if q["reference"]=="depart")<0.,
            "minimum card delay and receiver skew remain unresolved")


def accuracy(rows,emit):
    out=[]
    for r in rows:
        if r["step_ps"]!=2.5:continue
        old=rows[int(r["index"])-1]
        changes={k:abs(old[k]-v) for k,v in r.items() if k.endswith("_ns") and k!="slew_ns"}
        require(r["mode"]==old["mode"] and old["step_ps"]==5.,"DIN grid pairing")
        out.append(dict(case=int(r["index"]),mode=r["mode"],max_delta_ns=max(changes.values()),
           worst=max(changes,key=changes.get),**changes))
    emit("din-grid",out)
    print("DIN largest 5/2.5 ps response difference ns",max(q["max_delta_ns"] for q in out))
    require(len(out)==64 and max(q["max_delta_ns"] for q in out)<.05,"receiver-grid variation")


def verify(emit,full,write):
    if full:
        subprocess.run([os.environ["CAM"],"-B",str(Path(__file__).resolve()),"--extract"]+
          (["--write"] if write else []),env=dict(os.environ,OPENBLAS_NUM_THREADS="1"),check=True)
    rows=settle(routes(),emit,full,write)
    timing(rows,emit)
    accuracy(rows,emit)
    damping(emit)


def damping(emit):
    # Evaluate the original lower-C envelope, then force more clock
    # capacitance. Even an unsupported perfect fixed 40 pF case remains
    # as a control. Test both interpretations of the card's tODLY origin.
    from limits_io import charge_ns
    from phases import times
    data=[times(v,drop,c,i,r,"data") for v,drop,c,i,r in
          product((3.11605,3.46),(0.,.05),(16.,40.),(20.,25.),(10.,50.))]
    dmin=min(x[0] for x in data)
    dmax=max(x[1] for x in data)
    out=[]
    for R,c0,ron,mode in product((0.,10.,22.,33.,47.,56.,68.,75.,82.,91.,100.,120.,
                     150.,180.,200.,220.,270.,330.,390.,470.,560.),
                     (16.,24.,32.,38.,40.),(16.,25.),("fitted","all180")):
        tmax=tclk=edge=0.
        tmin=float("inf")
        for v,drop,r,drive in product((3.11605,3.46),(0.,.05),(10.,50.),(20.,25.)):
            lo=r+R*.967
            hi=r+R*1.033+ron
            # Independent endpoint resistances and 0.55 mA opposing bias.
            speed=v+.00055*lo
            slow=v-.00055*hi
            fri=.25*(v-drop)
            tmin=min(tmin,charge_ns(speed,fri/speed,c0,lo,drive+.55))
            tclk=max(tclk,charge_ns(slow,.625*(v-drop)/slow,40.,hi,drive-.55))
            tmax=max(tmax,charge_ns(slow,(v-fri)/slow,40.,hi,drive-.55))
            mid=.625*(v-drop)
            for a,b in ((fri,mid),(v-mid,v-fri)):
                edge=max(edge,charge_ns(slow,b/slow,40.,hi,drive-.55)-
                            charge_ns(slow,a/slow,40.,hi,drive-.55))
        hold=setup=rx=1.e6
        for khz,divisor in ((320,10),(10000,16),(20000,8)):
            phase=.5 if khz==20000 or mode=="all180" else .25
            offset=1.e6*divisor*phase/(160000.*1.005)
            period=1.e6/(khz*1.005)
            hold=min(hold,offset+dmin-tmax-7.)
            setup=min(setup,period-offset+tmin-dmax-7.)
            rx=min(rx,period-tclk-dmax-(50. if khz==320 else 14.)-2.)
        dwell=500./20.1-tmax+tmin-10.
        valid45=450./20.1-tmax+tmin-10.
        out.append(dict(series_ohm=R,minimum_pF=c0,maximum_pF=40.,
           ideal_dwell_spare_ns=dwell,duty45_spare_ns=valid45,edge_spare_ns=10.-edge,
           all_with_dwell_ns=min(setup,hold,rx,tmin-2.,dwell,10.-edge),
           topology=mode,switch_max_ohm=ron,early_clock_ns=tmin,
           late_clock_ns=tmax,TX_hold_ns=hold,TX_setup_ns=setup,RX_setup_ns=rx,
           RX_hold_if_launch_ns=tmin+dmin-2.,RX_hold_if_contact_ns=tmin-2.,
           ideal_card_hold_needed_ns=max(0.,2.-tmin),
           all_launch_ns=min(setup,hold,rx,tmin+dmin-2.),
           all_contact_ns=min(setup,hold,rx,tmin-2.)))
    emit("din-options",out)
    primary=[r for r in out if r["minimum_pF"]==16.]
    require(max(r["all_launch_ns"] for r in primary)<0 and
            max(r["all_contact_ns"] for r in primary)<0 and
            min(r["TX_hold_ns"] for r in primary if r["series_ohm"]==47.)>0. and
            any(r["TX_hold_ns"]<0 for r in primary if r["series_ohm"]==100.),
            "full loading trade")
    print("Best 16 to 40 pF setup and hold including all180",max(
          r["all_launch_ns"] for r in primary),max(r["all_contact_ns"] for r in primary))
