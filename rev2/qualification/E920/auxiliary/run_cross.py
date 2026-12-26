"""Independent hot copper and RUN retention with separated ground terminals.

For a single feed/sink pair on a passive mesh the voltage across A,B
is bounded by I*R(A,B). Drive 1 A through A,B, apply the nodal maximum
principle, then use reciprocity. Superpose the magnitudes of separate
power circuits. These bounds cover DC copper, not inductive ground bounce.
"""
import csv
from hashlib import sha256
from itertools import product
from math import exp
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from report import HERE,table,require
from handoff import CONFIG,actual
from run_monitor import TOP,LOW,BIAS
from board_readback import E

# The windows retain a margin around the terminals. Removing remote
# parallel current paths is pessimistic for two-terminal resistance.
CONTACTS=(
    ("FET","GND","Q152.2","Q153.2",(38,38,58,53),.060,.050),
    ("EN","GND","U154.1","R167.2",(28,-12,48,12),.080,.065),
    ("signal","GND","U154.1","Q153.2",(26,-3,61,55),.105,.090),
    ("return","GND","C162.2","Q152.2",(25,-10,66,57),.105,.090),
    ("feed","3V3_VIN","C162.1","R164.1",None,.060,.050),
)


PORTS=("R164.1","R415.1","R160.1","U403.3","C175.1","C151.1","C152.1",
       "U151.1","U151.2","U151.16","U152.9","U152.10")


def bind():
    files=(E/'cad/GR86_Rev1.kicad_pcb',E/'design/foil.py',E/'design/foil.cpp',HERE/'board_readback.py')
    return sha256(b"".join(sha256(p.read_bytes()).digest() for p in files)).hexdigest()


def capture(write):
    import shapely as sh
    from board_readback import native
    sys.path.insert(0,str(E/'design'))
    from foil import mesh,solve
    digest=bind()
    b=native()
    rows=[]
    with TemporaryDirectory() as td:
        exe=Path(td)/"foil"
        subprocess.run(["g++","-O3","-std=c++17","-ffp-contract=off",str(E/"design/foil.cpp"),"-o",str(exe)],check=True)
        for label,net,a,bpin,window,h1,h2 in CONTACTS:
            box=sh.box(*window) if window else None
            if box is not None:
                for q in (a,bpin):
                    part,=(p for p in b['p'] if p['ref']+'.'+p['num']==q)
                    require(box.buffer(-1.).contains(sh.Point(part['xy'])),"clipped RUN pad")
            for h,phase in ((h1,0.),(h2,.37)):
                n,edges=mesh(b,net,a,[bpin],h=h,temp=125,corner=True,stack='7628B',
                             offset=phase,clip=box,track_width=.8)
                r,detail=solve(exe,n,edges,1)
                print(label,h,r[0,0],flush=True)
                rows.append(dict(route=label,net=net,one=a,two=bpin,mesh_mm=h,phase=phase,
                       nodes=n,edges=len(edges),iterations=detail[0,0],mOhm=r[0,0],digest=digest))
        actual_pins={p["ref"]+"."+p["num"] for p in b["p"] if p["n"]=="3V3_VIN"}
        require(actual_pins==set(PORTS)|{"C162.1"},"Y terminals")
        # Probe the voltage at every terminal with R164 as a load. By
        # reciprocity this also gives the transfer from each to R164.
        for h,phase in ((.060,0.),(.050,.37)):
            n,edges=mesh(b,"3V3_VIN","C162.1",list(PORTS),h=h,offset=phase,track_width=.80)
            r,detail=solve(exe,n,edges,len(PORTS),runs=(0,))
            for j,contact in enumerate(PORTS):
                print(contact,h,r[0,j],flush=True)
                rows.append(dict(route="transfer",net="3V3_VIN",one="C162.1",two=contact,
                        mesh_mm=h,phase=phase,nodes=n,edges=len(edges),iterations=detail[0,0],
                        mOhm=r[0,j],digest=digest))
    table('RUN-returns',rows,write)


def inputs():
    with (HERE/'RUN-returns-HOLD.csv').open() as f:
        rows=list(csv.DictReader(f))
    digest=bind()
    out={}
    for j,(label,net,a,b,window,h1,h2) in enumerate(CONTACTS):
        block=rows[2*j:2*j+2]
        require(all(q['route']==label and q['one']==a and q['two']==b and q['net']==net and
             q['digest']==digest and float(q['mesh_mm'])==h and float(q['phase'])==phase
             and float(q['mOhm'])>0. for q,(h,phase) in zip(block,((h1,0.),(h2,.37)),strict=True)),
             'return probe identity')
        out[label]=max(float(q['mOhm']) for q in block)
    require(len(rows)==2*(len(CONTACTS)+len(PORTS)),'return count')
    for j,contact in enumerate(PORTS):
        q,r=[rows[2*len(CONTACTS)+j+k*len(PORTS)] for k in range(2)]
        require(all(d['digest']==digest and d['route']=='transfer' and d['two']==contact and
                    d['net']=='3V3_VIN' and d['one']=='C162.1' and 0.<float(d['mOhm'])<=out['feed']*1.01
                    for d in (q,r)), 'R164 transfer '+contact)
        out[contact]=max(float(d['mOhm']) for d in (q,r))
    return out


def bias(injection,level,off,orphan):
    """Upper DC residual with U154 actively low or high impedance.

    Drive separate Thevenin sources into the divider and RUN net.
    Positive leakage at EN and the gate increases both terminal voltages,
    so the same sign is worst for every passive network in this sweep.
    Keep the adverse 50 uA sourcing along with the new input branch.
    """
    raw_max=gs_max=-1.
    for signs in product((-1,1),repeat=6):
        p,q,t,_=actual(CONFIG,(*signs[:3],1))
        lead=(TOP+1000.)*(1.+.0125*signs[3])
        r=LOW*(1.+.0125*signs[4])
        b=BIAS*(1.+.025*signs[5])
        net=(off+10.e-6*t)/(t+q)+2.e-6
        # Upper terminal at the gate with RUN detached.
        open_gate=net*(t+q)
        div=1./(1./r+1./b)
        source=.080+div*(level/b+1.e-6)
        total=1./(lead+div)+1./(p+q+t)
        floating=(injection+source/(lead+div)+open_gate/(p+q+t))/total
        pin=floating if orphan else max(.30,floating)
        gate=(net+pin/p)/(1./p+1./(t+q))
        gs_max=max(gs_max,gate)
        raw_max=max(raw_max,pin)
    return raw_max,gs_max


def support():
    def read(name):
        with (HERE/(name+'-HOLD.csv')).open() as f:
            return list(csv.DictReader(f))
    original=[r for r in read('run-retention') if r['case']=='selected']
    require(original and float(original[-1]['right_us'])==4200.,'RUN time')
    result=[('no_ceramic',min(float(r['Y_lower_V']) for r in original))]
    split=read('R415-split')
    for label,active,extra in (
           ('absent_C175',False,1.5),('loaded',True,0.),('loaded_extra',True,1.5)):
        block=[r for r in split if r['empty_control']=='False' and
                   bool(float(r['C175_uF']))==active and float(r['extra_mA'])==extra]
        require(len(block)==(2025 if active else 405),'support count')
        result.append((label,min(float(r['Y4200_V']) for r in block)))
    return result


def released(emit):
    # The original split trial debits peak direct Y current at every
    # time, even well after the last permitted U151 pulse. Preserve
    # that pressure. Separately constrain a *second* peak after 80 us.
    # For a nonuniform mode let m be its coefficient in Y from Y.
    # m>=0 (square of a projection). Reducing the sink from .942 A to
    # I_2 after t=80 cuts the drop at t>=150 by at least
    #    (.942-I_2) [z00 + sum m (1-exp(-70 lambda))/lambda].
    # Keep all total-charge, RC tail, maximum GPS and ESR penalties.
    # For 0..150 us use the unmodified minimum over that interval.
    from split import network,dot
    with (HERE/"R415-split-HOLD.csv").open() as f:
        split=list(csv.DictReader(f))
    data=[]
    for j,r in enumerate(split):
        if r["empty_control"]!="False" or not float(r["C175_uF"]) or float(r["extra_mA"])!=1.5:
            continue
        cc=[210.56]+[float(r[c+"_uF"]) for c in ("C408","C411","C175")]
        rr=[.12]+[float(r[c+"_ohm"]) for c in ("C408","C411","C175")]
        roots,w,z=network(cc,rr,float(r["R415_ohm"]))
        response=[(lam,dot(w[0],v)**2/lam) for lam,v in roots[1:]]
        gain=z[0][0]+sum(x*(1.-exp(-70.*lam)) for lam,x in response)
        full=z[0][0]+sum(x for lam,x in response)
        require(abs(full*1000.-float(r["effective_Y_mOhm"]))<1.e-6 and
                0.<gain<=full+1.e-10,"Y hold kernel")
        before=float(r["Y150_V"])
        peak=float(r["Y4200_V"])
        # Subtract another microvolt after CSV round-trip.
        def low(i):
            return min(before,peak+(.942-i)*gain)-1.e-6
        data.append(dict(split_index=j,R415_ohm=float(r["R415_ohm"]),Y150_V=before,
           full_mOhm=1000.*full,after70_mOhm=1000.*gain,unrestricted_V=peak,
           second500mA_V=low(.500),second100mA_V=low(.100),second50mA_V=low(.050)))
    require(len(data)==2025,"Y hold counts")
    emit("RUN-second",data)
    return [(label,min(r[k] for r in data)) for label,k in
        (("second500","second500mA_V"),("second100","second100mA_V"),("second50","second50mA_V"))]


def retained(emit,regen,write):
    if regen:
        cmd=[os.environ['CAM'],'-B',str(Path(__file__).resolve())]
        subprocess.run(cmd+(['--write'] if write else []),check=True,
                       env=dict(os.environ,OPENBLAS_NUM_THREADS="1"))
    links=inputs()
    banks=support()+released(emit)
    other=max(links[p] for p in PORTS[3:])
    tests=[]
    for factor,level,amps,src in product((1.,1.25),(0.,1.6,3.49),
                        (1.,2.50,4.25,6.,12.),(50.,75.)):
        dr=lambda label:.001*factor*links[label]*amps
        control=dr('EN')
        returned=dr('return')
        pair=dr('FET')
        for case,delta in (
                ('copper',dr('signal')),
                ('plus15mV',dr('signal')+.015),
                ('pinned50mV',.050)):
            for orphan in (False,True):
                pin,gate=bias(src*1.e-6,level,control,orphan)
                gs=gate+delta
                g=2.e-8+min(2.,.000625*exp((gs-.4)/.035))
                # If Q152 is offset above Q153 by the maximum pair
                # difference, both the inverting gate and Q152 Vgs
                # move unfavorably. No 50 mV source credit at C162.
                rg=CONFIG[3]*1.0125
                gain=1./(1.+g*rg)
                required=(2.50+pair)/gain+11.e-6*rg-pair
                for label,v in banks:
                    for additional in (.05,1.25):
                        # Keep the full .525 A on GPS concurrently with
                        # demand or internal exchange at other Y terminals.
                        pos=.001*factor*(.0012*links["feed"]+
                                      .001*links['R160.1']+
                                      .525*links["R415.1"]+
                                      other*additional)
                        y=v-pos-returned
                        actual=(y-required)*gain
                        tests.append(dict(case=case,storage=label,V3_V=level,Y_cap_V=v,
                                scale=factor,GND_A=amps,other_Y_A=additional,high_Z=orphan,
                                extra_uA=src,raised_EN_mV=control*1.e3,Q153_shift_mV=delta*1.e3,
                                pair_mV=pair*1.e3,FET_return_mV=returned*1.e3,
                                Y_feed_mV=pos*1.e3,Y_at_R164_V=y,source_spare_mV=1.e3*(y-2.738),
                                RUN_max_V=pin,Q153_gate_V=gs,Q153_uS=g*1.e6,
                                Q152_requirement_V=required,Q152_spare_mV=actual*1.e3))
    emit('RUN-separate',tests)
    require(len(tests)==5040,'holder crossing count')
    for case,storage in product(('copper','plus15mV','pinned50mV'),("loaded_extra","second500","second100")):
        fit=[r for r in tests if r['GND_A']<=4.25 and r['extra_uA']==50.
            and r['case']==case and r['storage']==storage]
        require(len(fit)==72 and max(q['RUN_max_V'] for q in fit)<=.30 and
                max(q['Q153_uS'] for q in fit)<20. and min(q['source_spare_mV'] for q in fit)>0.,
                "RUN high-Z/Y transfer")
        lowest=min(q['Q152_spare_mV'] for q in fit)
        require(lowest<0. if case=='pinned50mV' and storage=='loaded_extra' else lowest>0.,
                ("Vgs guard or mandatory simultaneous-corner failure",case,storage,lowest))
        print("RUN separate returns",case,storage,"bounded",len(fit),
             *(min(q[k] for q in fit) for k in ('Q152_spare_mV','source_spare_mV')),
             *(max(q[k] for q in fit) for k in ('Q153_uS','Q153_shift_mV')))

    require(any(r["RUN_max_V"]>.30 and r["extra_uA"]==75. for r in tests)
         and any(r["Q152_spare_mV"]<0. and r["case"]=="pinned50mV" and r["storage"]=="second500"
                 and r["GND_A"]==12. and r["extra_uA"]==50. for r in tests),
            "RUN distortion controls")


if __name__=='__main__':
    capture('--write' in sys.argv)
