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


def supervisor(revision,delay=10):
    # Delay is an approximate Schmitt crossing of a first order lag.
    # Hold OUTA in reset for undervoltage. POR itself is screened separately.
    c132,c134,c135={'slow':('4.7n','10n','470p'),'fast':('470p','470p','22p')}[revision]
    return f"""
R139 VIN5 BIAS 4.7k
C133 BIAS 0 {{100n*CAP_SCALE}}
B122 BIAS 0 I={{max((v(BIAS)-25.6)/70,0)}}
Bcmp BIAS 0 I={{11u*clip(v(BIAS)/1.8,0,1)}}
R132 BIAS RELEASE 10k
R125 RELEASE EN 10k
R126 EN 0 10k
C132 EN 0 {c132}
R133 VIN5 SENSE 180k
R134 SENSE 0 11k
R135 RELEASE SENSE 1.5Meg
C134 SENSE 0 {c134}
C135 RELEASE SENSE {c135}
Spick uvok 0 0 SENSE cmp_sw
.model cmp_sw SW(Ron=1 Roff=1e10 Vt=-.40275 Vh=.00275)
Rok one uvok 1.81k
Rlag uvok lag 1k
Clag lag 0 {delay/math.log(2)}n
Benabled enabled 0 V={{min(v(lag),v(BIAS)/3.6)}}
Sreset RELEASE 0 0 enabled reset_sw
.model reset_sw SW(Ron=50 Roff=1e10 Vt=-.5 Vh=.001)
Senable one active EN 0 en_sw
.model en_sw SW(Ron=.01 Roff=1e10 Vt=1.175 Vh=.075)
Ridle active 0 10k
"""


def build(case):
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
    return s+supervisor('fast')+f"""
Bdisplay RAW_12V 0 I={{.9*clip((v(RAW_12V)-8)/2,0,1)}}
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


def spice(folder):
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
    for i,case in enumerate(cases):
        vin,part,gate,scale,spike,dt=case
        code=build(case)
        inp=folder/f'input{i}.cir'
        inp.write_text(code)
        path=folder/'front.txt'
        if path.exists():
            path.unlink()
        run=subprocess.run([os.environ.get('NGSPICE','ngspice'),'-n','-b',inp.name],cwd=folder,
                           stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=90)
        (folder/f'input{i}.log').write_text(run.stdout)
        require(run.returncode==0 and 'aborted' not in run.stdout and path.is_file(),(i,run.stdout[-600:]))
        t0=a0=0.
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
            VDD_min=low_vdd,INA_min=low_ina,EN_low=low_en,VDD_max=ovb,OUTA_max=ovr,INA_max=ova,EN_minus_VIN=above,EN_abs_spare=.3-above,
            terminal_VIN_spare=60-over,terminal_U123_spare=36-ovb,terminal_U123_abs=40-ovb,
            condition='key cycle' if spike==1 else 'off-product pulse' if spike else 'reject drop control' if part=='reject' else 'installation screen'))
        print('front',i,*[round(v,4) for v in (peak,drop,above,over,ovb,low)])
    return table


if __name__=='__main__':
    scratch=Path(sys.argv[1])
    write(scratch/'inlet-HOLD.csv',spice(scratch))
