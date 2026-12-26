"""Separate a driven power warning from an unpowered output on RUN."""
from csv import DictReader
from hashlib import sha256
from itertools import product
from handoff import DIRECT240 as CONFIG,OLD238,deck
from report import HERE,require,materialize


def challenge(emit,spice,write):
    # Preserve all 64 primary cases from each exercised netlist, including
    # 2.8 nF at Q153. The X supervisor is forced either high-Z in 20 ns
    # or driven low from the same opposing a priori high. Oppose VDD and
    # ground in the .82 V comparison and also measure MR pin-referenced
    # thresholds at 70% and 30%. The 20 us sensor cutoff is separate
    # from the later shunt enhancement allowance.
    checks=[]
    results=[]
    points=list(product((3.,3.11605,3.46),(.0,.08),(3.30,5.10),((1000,2800),)))
    points+=list(product((3.,3.11605,3.46),(.08,),(3.30,5.10),((339,1200),(1400,1600),(1800,2000))))

    # The former 4.53k strategy misses with early supervisor loss.
    # Keep its full 30 grids and repeat them on the revised network.
    # Cross every resistor at both ends, with maximum lead and gate
    # capacitance, source-side 3 V and the opposing positive offset.
    grid=[("issued",CONFIG,(1,1,1,1),1012.5,*edge) for edge in points]
    grid.extend(("238",OLD238,(1,1,1,1),4586.625,*edge) for edge in points)
    grid.extend(("cross",CONFIG,signs,series,3.,.08,y,(1000,2800))
                for signs,series,y in product(product((-1,1),repeat=4),(987.5,1012.5),(3.3,5.1)))
    for index,(kind,parts,signs,rs,v,delta,y,ordered) in enumerate(grid):
        args=(parts,signs,y,10.,3.001,(rs,45000.,30.,60.,.0125))
        text,_,cases=deck(*args)
        for j,case in enumerate(cases):
            original=case[-1]
            revised=ordered[int(original==2800)]
            text=text.replace(f"Cgs{j} far{j} r{j} {original}p",f"Cgs{j} far{j} r{j} {revised}p")
            require(f"Cgs{j} far{j} r{j} {revised}p" in text,"Q153 substitution")
        text=text.replace("60.1u 3.54",f"60.1u {v+delta}")
        core,tail=text.rsplit(".tran ",1)
        labels=[]
        for j in range(len(cases)):
            for label,node,level in (("mh","input",.7*v+delta),("ml","input",.3*v-delta),
                                     ("rh","raw",.7*v+delta),("rl","raw",.30),("re","raw",.82)):
                core+=f".meas tran {label}{j} WHEN v({node}{j})={level:.12g} FALL=1\n"
                if label!="rl":labels.append(f"{label}{j}")
            for name,vector in (("fg","gate"),("fd","vb")):
                for anchor,val in (("p",.7*v+delta),("n",.3*v-delta)):
                    core+=f".meas tran {name}{anchor}{j} FIND v({vector}{j}) WHEN v(input{j})={val:.12g} FALL=1\n"
        text=core+".tran "+tail
        # A .30 V source with a nonzero series resistance may settle
        # slightly above .30 V. Treat that as unresolved, never success.
        import re,subprocess,tempfile,os
        from pathlib import Path
        checks.append((index,sha256(text.encode()).hexdigest()))
        if index==11:materialize("mr-near.cir",text,write)
        if not spice:continue
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"mr.cir"
            path.write_text(text)
            proc=subprocess.run([os.getenv("NGSPICE","ngspice"),"-n","-b",str(path)],cwd=tmp,
                       capture_output=True,text=True,timeout=80,check=True)
        values={k:1.e6*float(n)-85. for k,n in re.findall(
                r"^(mh[0-9]+|ml[0-9]+|rh[0-9]+|rl[0-9]+|re[0-9]+)\s*=\s*([0-9eE.+-]+)",proc.stdout,re.M)}
        require(set(labels)<=set(values),"sensor edge incomplete")
        q={k:float(n) for k,n in re.findall(r"^(f[gd][pn][0-9]+)\s*=\s*([0-9eE.+-]+)",proc.stdout,re.M)}
        for j,case in enumerate(cases):
            orphan,polarity,threshold,cgd,source,load=case
            load=ordered[int(load==2800)]
            vg0,vg1,vd0,vd1=(q[k+str(j)] for k in ("fgp","fgn","fdp","fdn"))
            charge=.001*(load*(vg0-vg1)+100.*(vg0-vg1+vd1-vd0))
            a,b,c,e=(values[key+str(j)] for key in ("mh","ml","rh","re"))
            d=values.get("rl"+str(j),"")
            results.append(dict(group=index,case=j,network=kind,vertices=" ".join(map(str,signs)),
                 R827_ohm=rs,orphan=orphan,VDD_V=v,offset_V=delta,
                 Y_V=y,sign=polarity,threshold_V=threshold,shunt_pF=cgd,RUN_initial_V=source,
                 Q153_pF=load,gate_start_V=vg0,gate_stop_V=vg1,drain_start_V=vd0,drain_stop_V=vd1,
                 estimated_charge_nC=charge,MR70_us=a,MR30_us=b,RUN70_us=c,RUN300mV_us=d,RUN820mV_us=e,
                 edge_gap_us=b-a,RUN_gap_us=b-c,primary_assert_us=4.1+b-a,
                 primary_after4us1=20.-4.1-(b-a),RUN70_after4us1=20.-4.1-(b-min(a,c)),provisional_after7us=20.-7.-(b-min(a,c)),
                 local_after7us=20.-7.-(b-min(a,d)) if d!="" else ""))
    emit("mr-hash",[dict(group=i,hash=b) for i,b in checks])
    if results:emit("mr-physical",results)
    with (HERE/"mr-physical-HOLD.csv").open() as source:
        read=list(DictReader(source))
    require(len(read)==len(checks)*64 and len({(r["group"],r["case"]) for r in read})==len(read),
            "MR physical set")
    require(all((int(r["group"]),int(r["case"]))==divmod(i,64) and
          r["network"]==grid[i//64][0] and float(r["R827_ohm"])==grid[i//64][3] and
          abs(float(r["MR30_us"])-float(r["MR70_us"])-float(r["edge_gap_us"]))<1.e-6 and
          abs(float(r["MR30_us"])-float(r["RUN70_us"])-float(r["RUN_gap_us"]))<1.e-6 and
          abs(15.9-max(float(r["edge_gap_us"]),float(r["RUN_gap_us"]))-float(r["RUN70_after4us1"]))<1.e-6
          for i,r in enumerate(read)),"missing or inconsistent MR trajectory")
    prior=[r for r in read if r["network"]=="238"]
    require(len(prior)==1920 and any(float(r["primary_after4us1"])<0 for r in prior)
            and any(r["RUN300mV_us"]=="" for r in prior),"lost MR controls")
    selected=[r for r in read if r["network"]!="238"]
    require(min(float(r["RUN70_after4us1"]) for r in selected)>0. and
            min(float(r["provisional_after7us"]) for r in selected)<0.,
            "MR band crossing and forced ENG preload")
    for flag in ("False","True"):
        keep=[r for r in selected if r["orphan"]==flag]
        print("MR gap",flag,max(float(d["MR30_us"]) for d in keep),
              max(float(d["edge_gap_us"]) for d in keep),
              max(float(d["RUN_gap_us"]) for d in keep),
              sum(d["RUN300mV_us"]=="" for d in keep))
