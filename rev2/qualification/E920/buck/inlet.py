"""Conditional U123, input and fuse challenge. No hardware connection."""
import csv
import hashlib
import math
import os
from pathlib import Path
import subprocess
import sys

HERE=Path(__file__).resolve().parent
D=HERE.parents[1]/"E912"


def require(x,msg):
    if not x:
        raise ValueError(msg)


def write(path,rows):
    with path.open('w') as f:
        table=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        table.writeheader()
        for row in rows:
            table.writerow({k:format(v,'.9g') if isinstance(v,float) else v for k,v in row.items()})


def prior():
    # Retain the actual installed input circuit from E912, without any old
    # U121 analog or pulse source. The prefix includes LTC4367 gate dynamics.
    path=D/'checks/protection/12V-6.3n-60u-fast-1.0us.cir'
    require(hashlib.sha256(path.read_bytes()).hexdigest()=='a13eac2f274ccc7a32ace07bf8fa8b6308b62a5d3fbc98550afd7cc4482e7589','unrecognised source deck')
    s=path.read_text().split('* Native undervoltage comparator')[0]
    require('LM5164' not in s and 'Iload ' not in s,'inlet scope')
    return s


def supervisor(delay=9.9,ratio=1.,cap='typ',threshold=1.4,leak=0.,kp=.060,sink=.005):
    # Approximate a source follower including reverse conduction. Vth at
    # Id=1mA, not the extrapolated zero-current model intercept.
    cg,cf,co={'typ':(20,2,10),'max':(54,6,9),'double':(108,12,18)}[cap]
    vt=threshold-math.sqrt(.002/kp)
    return f"""
R139 VIN5 BIAS 4.7k
C133 BIAS 0 {{100n*CAP_SCALE}}
B122 BIAS 0 I={{max((v(BIAS)-25.6)/70,0)}}
Bcmp BIAS 0 I={{11u*clip(v(BIAS)/1.8,0,1)}}
R132 BIAS RELEASE 10k
R125 RELEASE 0 18k
C141 RELEASE 0 {1000*ratio}p
M121 VIN5 RELEASE EN EN qf
.model qf NMOS(level=1 VTO={vt} KP={kp} RD=1 RS=1)
C121gs RELEASE EN {cg}p
C121gd RELEASE VIN5 {cf}p
C121ds VIN5 EN {co}p
Boff VIN5 EN I={{{leak}*clip((v(VIN5)-v(EN))/.30,0,1)}}
R126 EN 0 2k
C132 EN 0 {1500*ratio}p
R140 VIN5 EN 680k
R133 VIN5 SENSE 180k
R134 SENSE 0 11k
R135 RELEASE SENSE 1.5Meg
C134 SENSE 0 {1000*ratio}p
C135 RELEASE SENSE {22*ratio}p
Spick uvok 0 0 SENSE cmp_sw
.model cmp_sw SW(Ron=1 Roff=1e10 Vt=-.40275 Vh=.00275)
Rok one uvok {max(1.,(28.1/delay-1)*1000.)}
Rlag uvok lag 1k
Clag lag 0 {delay/math.log(2)}n
Rpor one POR 1k
Cpor POR 0 {155/math.log(2)}n
Spor POR 0 0 BIAS por_sw
.model por_sw SW(Ron=1 Roff=1e10 Vt=-1.80 Vh=.005)
Benabled enabled 0 V={{min(min(v(lag),v(POR)),v(BIAS)/3.6)}}
Breset RELEASE 0 I={{clip(v(RELEASE)/50,0,{sink})*clip((.5-v(enabled))/.001,0,1)}}
Senable one active EN 0 en_sw
.model en_sw SW(Ron=.01 Roff=1e10 Vt=1.175 Vh=.075)
Ridle active 0 10k
"""

def build(case,monitor_mA=1.,display_A=.9):
    vin,part,gate,scale,spike,dt=case
    sys.path.insert(0,str(D/'tools'))
    import d101
    ignition_delay=spike==1
    if ignition_delay:
        # Turn ignition on after BAT, then remove it with BAT standing.
        waveform=f'0 0 1m 0 2m {vin} 69m {vin}'
    elif spike==0:
        # Ramp BAT upstream with IGN held. No forced local short.
        waveform=f'0 0 1m 0 2m {vin} 64m {vin} 64.01m 0 69m 0'
    else:
        # Off-product source-side sensitivity only. The local waveform is solved.
        waveform=f'0 0 1m 0 2m {vin} 64m {vin} 64.01m {spike} 64.03m {spike} 64.04m {vin} 69m {vin}'
    s=prior().replace('CAP_SCALE=1.56',f'CAP_SCALE={scale}').replace('INPUT_GATE_SLEW 0 6.3n',f'INPUT_GATE_SLEW 0 {gate}n')
    s=s.replace('.model d_input D(Is=1n N=1.3 Rs=.10 Cjo=1e-11)',d101.model(part))
    s=s.replace('0 0 1m 0 2m 12 56m 12)',waveform+')',1)
    if ignition_delay:
        s=s.replace('0 0 1m 0 2m 12 200m 12)','0 0 4m 0 5m 12 64m 12 64.01m 0 69m 0)')
    # Loaded cutoff stress is intentionally early. The artificial 5.8W step
    # occurs well before RUN. A ramp-state variable estimates worst 380uF draw.
    warn=f"Bwarning VIN5 0 I={{{monitor_mA*.001}*clip(v(VIN5)/3.5,0,1)}}" if monitor_mA else ''
    return s+supervisor()+f"""
{warn}
Bdisplay RAW_12V 0 I={{{display_A}*clip((v(RAW_12V)-8)/2,0,1)}}
Bramp 0 ramp I={{v(active)*1u*clip(101-100*v(ramp),0,1) - (1-v(active))*v(ramp)/10}}
Cramp ramp 0 9n IC=0
Rramp ramp 0 1e12
Bpower watts 0 V={{if(time>0.055,5.8,min(1,v(ramp))*(if(v(ramp)<1,2.3,1.15)))}}
Bbuck VIN5 0 I={{v(active)*clip(v(VIN5)/3.5,0,1)*(v(watts)/max(3.5,v(VIN5))+.01)}}
.options method=gear maxord=2 reltol=1e-5 abstol=1n vntol=1u
.tran {dt}u 69m 0 {dt}u
.control
run
set numdgt=11
set wr_singlescale
set wr_vecnames
wrdata front.txt v(raw_12v) v(vin5) v(bias) v(release) v(sense) v(en) v(active) i(vd101) v(fused_12v,rev_blocked_12v) v(input_gate,protected_12v) i(vq101) v(rev_blocked_12v,protected_12v)
quit
.endc
.end
"""


def spice(folder,legacy=False,subset=None,power=None,overlay=None,monitor_mA=1.,display_A=.9):
    import runpy
    if legacy:
        old=runpy.run_path(str(HERE.parents[1]/"E917/buck/inlet.py"))
    traces=[]
    edges=[]

    folder=Path(folder)
    folder.mkdir(parents=True,exist_ok=True)
    table=[]
    cases=[(vin,part,gate,bank,0,.5) for vin,part in ((12.2,'cold'),(15.9,'low'))
           for gate,bank in ((6.3,.35),(6.3,1.56),(6.8,1.),(7.3,.35),(7.3,1.56))]
    cases+=[(14,'nominal',6.8,1,peak,.5) for peak in (24,40,60,-12,-32,1)]
    cases+=[(12.6,'cold',gate,bank,1,.5) for gate,bank in ((6.3,.35),(7.3,1.56))]
    cases+=[(12.2,'cold',6.3,1.56,0,.125),(15.9,'low',6.3,.35,0,.125),
            (12.2,'reject',6.3,1.56,0,.5)]
    cases+=[(12.6,"cold",gate,bank,0,.5) for gate,bank in ((6.3,.35),(6.8,1.),(7.3,.35))]
    cases += [(12.6,'cold',6.3,.35,1,res) for res in (.125,.03125)]
    for i,case in enumerate(cases):
        if subset and i not in subset:
            continue
        if overlay is not None and i==5:
            case=(16,*case[1:])
        vin,part,gate,scale,spike,dt=case
        code=old["build"](case) if legacy else build(case,monitor_mA,display_A)
        if overlay is not None:
            require(code.count(supervisor())==1,'inlet overlay')
            code=code.replace(supervisor(),overlay)
        if power is not None:
            require(not legacy and "time>0.055,5.8," in code,"power override")
            code=code.replace("time>0.055,5.8,",f"time>0.055,{power},")
        inp=folder/f'input{i}.cir'
        inp.write_text(code)
        path=folder/'front.txt'
        if path.exists():
            path.unlink()
        run=subprocess.run([os.environ.get('NGSPICE','ngspice'),'-n','-b',inp.name],cwd=folder,
                           stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=240)
        (folder/f'input{i}.log').write_text(run.stdout)
        require(run.returncode==0 and 'aborted' not in run.stdout and path.is_file(),(i,run.stdout[-600:]))
        t0=a0=0.
        prev=None
        window=[]
        center=1e99
        vgmin=0.
        opmin=99.
        maxFall=maxRise=maxIO=maxRate=0.
        vgmax=heat=0.
        opmax=-1e9
        local=[]; analog=[]
        peak=qenergy=i2t=pkRun=full_peak=0.
        drop=0.
        low=100.
        d101_reverse=0.
        above=-99.
        over=ovb=ovr=ova=0.
        negative=low_ina=low_vdd=low_en=100.
        starts=stops=0
        pick=fall=None
        fmin=fmax=None
        with path.open() as f:
            next(f)
            for line in f:
                t,f1,p,bias,outa,ina,en,state,current,d101,gate_v,drain,vds=map(float,line.split())
                h=t-t0
                vgmin=min(vgmin,outa-en)
                vgmax=max(vgmax,outa-en)
                if prev and h>0:
                    rate=(p-prev[1])/(1e6*h)
                    maxRate=max(maxRate,-rate)
                    if p>=3.5:
                        maxFall=max(maxFall,-rate)
                        maxRise=max(maxRise,rate)
                    if .055<=t<.064:
                        maxIO=max(maxIO,p)
                if p>=3.5:
                    opmin=min(opmin,en)
                    opmax=max(opmax,en-p)
                if .055<=t<.064:
                    heat+=current*current*h
                vec=(t*1e6,p,ina,bias,outa,en,state,current)
                if prev and (state>.5)!=(a0>.5):
                    kind='up' if state>.5 else 'down'
                    local.append(dict(row=i,step_us=dt,edge=kind,sample_us=t*1e6,
                                      sample_V=p,EN_at_switch=en))
                    if kind=='down':center=t*1e6
                if prev and ((prev[5]<1.25<=en) or (prev[5]>1.10>=en)):
                    kind='up' if en>prev[5] else 'down'
                    level=1.25 if kind=='up' else 1.10
                    r=(level-prev[5])/(en-prev[5])
                    require(0<=r<=1,(i,prev,vec,level,r))
                    at=[x+r*(y-x) for x,y in zip(prev,vec)]
                    analog.append(dict(edge=kind,cross_us=at[0],VIN_cross=at[1],sense=at[2],VDD=at[3],
                        OUTA=at[4],EN_cross=at[5],bracket_ns=1e9*h,bracket_mV=1e3*abs(p-prev[1])))
                if i in (16,24,25):
                    if t>.064 and t*1e6<center+20:window.append(vec)
                prev=vec
                require(0<h<=dt*1.0001e-6 or t==0,'time resolution')
                if state>.5 and a0<=.5:
                    starts+=1;pick=pick if pick is not None else t*1e3
                if state<=.5 and a0>.5:
                    stops+=1;fall=p
                if .004<t<.06399:
                    fmin=f1 if fmin is None else min(fmin,f1)
                    fmax=f1 if fmax is None else max(fmax,f1)
                    if t<.055:
                        peak=max(peak,current)
                    else:
                        pkRun=max(pkRun,current);low=min(low,p)
                    drop=max(drop,d101)
                qenergy+=max(0.,drain*vds)*h
                d101_reverse=max(d101_reverse,-d101)
                i2t+=current*current*h
                above=max(above,en-p)
                negative=min(negative,p)
                low_ina=min(low_ina,ina)
                low_vdd=min(low_vdd,bias)
                low_en=min(low_en,en)
                full_peak=max(full_peak,abs(current))
                over=max(over,p);ovb=max(ovb,bias);ovr=max(ovr,outa);ova=max(ova,ina)
                t0=t;a0=state
        require(t0>.068999 and starts>0,(case,t0,starts))
        table.append(dict(row=i,source_V=vin,fit=part,C102_nF=gate,bank=scale,spike_V=0 if spike==1 else spike,max_us=dt,
            F1_min_V=fmin,F1_max_V=fmax,F1_spare_V=min(fmin-12,16-fmax),all_peak_A=full_peak,on_ms=pick,off_at_V=fall,starts=starts,stops=stops,
            early_A=peak,loaded_A=pkRun,start_spare_mA=(.8-.01-peak)*1000,D101_peak_reverse_V=d101_reverse,D101_drop_V=drop,D101_spare_mV=1000*(.700-drop),
            Q101_mJ=qenergy*1000,integral_A2s=i2t,steady_min_V=low,VIN_low=negative,VIN_high=over,
            VDD_min=low_vdd,INA_min=low_ina,EN_low=low_en,VDD_max=ovb,OUTA_max=ovr,INA_max=ova,EN_minus_VIN=above,EN_abs_spare=.3-max(above,-low_en) if not legacy else .3-above,
            terminal_VIN_spare=60-over,terminal_U123_spare=36-ovb,terminal_U123_abs=40-ovb,
            condition='key cycle' if spike==1 else 'off-product pulse' if spike else 'reject drop control' if part=='reject' else 'installation screen'))
        for x in local:
            nearest=min([e for e in analog if e['edge']==x['edge']],
                        key=lambda e:abs(e['cross_us']-x['sample_us']))
            x.update(nearest)
            x.update(sample_error_mV=1e3*(x['sample_V']-x['VIN_cross']),
                     switch_lag_ns=1e3*(x['sample_us']-x['cross_us']))
        edges.extend(local)
        if window:
            require(len(local)==2,'key edges')
            edge=local[-1]['cross_us']
            for vec in window:
                if abs(vec[0]-edge)<=18:
                    traces.append(dict(row=i,step_us=dt,offset_us=vec[0]-edge,
                                       **dict(zip('us VIN INA VDD OUTA EN active fuse_A'.split(),vec))))
        if not legacy:
            table[-1].update(vgs_min=vgmin,vgs_max=vgmax,EN_low_VIN_ge3V5=opmin,
                             EN_minus_VIN_ge3V5=opmax,fuse_RMS_55_64=math.sqrt(heat/.009),
                             fuse_69ms_RMS=math.sqrt(i2t/.069),max_fall_V_us=maxRate,
                             active_fall_V_us=maxFall,active_rise_V_us=maxRise,loaded_max_V=maxIO)
        if power is not None:
            table[-1]['power_W']=power
        print('front',i,*[round(v,4) for v in (peak,drop,above,over,ovb,low)])
    return table,edges,traces


def challenge(dest,folder):
    # Preserve the 5.8 W reference and challenge the front end again at
    # the 930 mA ceiling, 5.1 V, 80% and 100 mW, in addition to 10 mA.
    rows,_,_=spice(folder/'ceiling',subset=(0,1,5,6,16,17,20,21,22,23),
                    power=.930*5.10/.8+.100)
    write(dest/'ceiling-HOLD.csv',rows)


def run(dest,folder):
    cmd=os.environ.get("NGSPICE","ngspice")
    version=subprocess.check_output([cmd,"--version"],text=True).strip()
    require("ngspice-39" in version,("pinned solver required",version))
    for legacy,label in [(False,'inlet')]:
        rows,edges,traces=spice(folder/label,legacy)
        if legacy:
            ref=HERE.parents[1]/'E917/buck/inlet-HOLD.csv'
            copy=folder/'inlet-HOLD.csv'
            write(copy,rows[:24])
            require(ref.read_bytes()==copy.read_bytes(),"historical table differs")
        write(dest/f'{label}-HOLD.csv',rows)
        write(dest/f'{label}-edges-HOLD.csv',edges)
        write(dest/f'{label}-trace-HOLD.csv',traces)


if __name__=='__main__':
    run(Path(sys.argv[1]),Path(sys.argv[2]))
    challenge(Path(sys.argv[1]),Path(sys.argv[2]))
