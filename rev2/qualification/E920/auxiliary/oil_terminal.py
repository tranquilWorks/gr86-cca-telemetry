"""Independent U502 powered-down input sensitivity with the two pins coincident."""
import csv
from hashlib import sha256
from itertools import product
from pathlib import Path
import os
import re
import subprocess
import tempfile
from report import HERE,materialize,require


def trials():
    for current,level,clamp,gamma,res in product((10.,50.,100.,930.),(.60,.40),
                                (0.,.2,.3,.40),(.35,1.56),(0.,1000.)):
        yield ("redistributed" if level>.5 else "late-load",current,level,clamp,gamma,res)
    for fall,clamp,gamma,res in product((.05,.5,5.,50.,500.),(0.,.20,.30,.40),
                                           (.35,1.56),(0.,1000.)):
        yield ("forced-X-short",fall,.60,clamp,gamma,res)


def net(item):
    label,amt,start,knee,cf,series=item
    dt=.02 if label=="forced-X-short" else .05
    text=["U502 terminal ride-down sensitivity, local precharge from active OIL bank",
        ".options method=gear reltol=.00001 vntol=1e-8 abstol=1e-11"]
    if label=="forced-X-short":
        finish=amt+40.
        text.append(f"Vx x 0 PWL(0 {start} 1u {start} {amt+1:.9g}u 0)")
    else:
        # Initial terminal plateau at the entire P bank. No new
        # converter operation. The applied sink rolls off near zero.
        finish=1.3*start*180.e3/amt+100.
        dt=max(.02,finish/10000.)
        text+=[
          "Cp p 0 41.2u","Rbp p b .11","Cb b 0 128u",
          "R128 p x .04534","Cx x 0 6.65u",
          "Vevent e 0 PWL(0 0 1u 0 1.05u 1)",
          f"Bload x 0 I=v(e)*{amt}m*max(0,min(1,v(x)/.050))",
          f".ic v(p)={start} v(x)={start} v(b)={start}"]
    # R906 and analog bypasses retained even for a terminal short.
    # The direct 1 ohm resistance in the diode branch is a pressure
    # hypothesis. No clamp knee or pulse rating is guaranteed here.
    text+=["R906 x a .95","Ca a 0 2.135u",f".ic v(a)={start}","Vs sig 0 5.30"]
    for n in (1,2):
        text+=[f"Rt{n} sig ref{n} 12573",f"Rb{n} ref{n} 0 1010",f"Cf{n} ref{n} 0 {cf}u",
               f"Rleg{n} ref{n} pin{n} {max(.001,series)}",
               f"Bdiode{n} pin{n} sense{n} I=max(0,v(pin{n})-v(a)-{knee})",
               f"Vi{n} sense{n} a 0"]
    text+=[f".tran {dt:.10g}u {finish:.10g}u 0 {dt:.10g}u",
           ".meas tran peak max i(Vi1) from=1u",
           ".meas tran second max i(Vi2) from=1u",
           ".meas tran charge integ i(Vi1) from=1u",
           ".meas tran final find v(a) at="+format(finish*.99,'.10g')+"u",
           ".meas tran t1 when v(a)=.300 fall=1",
           ".meas tran t2 when v(a)=.050 fall=1",
           ".end"]
    return "\n".join(text)+"\n"


def run(item):
    label,amt,start,knee,cf,series=item
    deck=net(item)
    with tempfile.TemporaryDirectory() as w:
        p=Path(w)/"analog.cir"
        p.write_text(deck)
        data=subprocess.run([os.environ.get("NGSPICE","ngspice"),"-n","-b",str(p)],
                            cwd=w,timeout=45,capture_output=True,text=True,check=True)
    m={k:float(v) for k,v in re.findall(
       r"^([a-z0-9]+)\s*=\s*([0-9eE.+-]+)",data.stdout,re.M)}
    require({'peak','second','charge','final','t1','t2'}<=m.keys() and
           m['t2']>m['t1'] and abs(m['peak']-m['second'])<1.e-7,(item,data.stdout[-400:]))
    return dict(condition=label,current_mA_or_short_us=amt,initial_V=start,
        assumed_knee_V=knee,each_filter_uF=cf,unfitted_isolator_ohm=series,
        peak_each_mA=1000.*m['peak'],pin_spare_uA=1.e6*(.001-m['peak']),
        total_charge_uC=2.e6*m['charge'],terminal_V=m['final'],
        fall_300_to_50_V_ms=.00025/(m['t2']-m['t1']),deck=sha256(deck.encode()).hexdigest())


def verify(emit,spice,write):
    jobs=list(trials())
    materialize("oil-terminal.cir",net(("redistributed",50.,.60,.3,1.56,0.)),write)
    if spice:
        emit('oil-terminal',[run(job) for job in jobs])
    with (HERE/'oil-terminal-HOLD.csv').open() as stream:
        data=list(csv.DictReader(stream))
    for job,row in zip(jobs,data,strict=True):
        require(row['deck']==sha256(net(job).encode()).hexdigest() and
                job==(row['condition'],*(float(q) for q in tuple(row.values())[1:6])),
                'terminal trial binding')
    def choose(label,loaded=False):
        return [r for r in data if r['condition']==label and (float(r['unfitted_isolator_ohm'])>0.)==loaded]
    def worst(rows):
        return max(float(r['peak_each_mA']) for r in rows)
    normal=[q for q in choose('redistributed') if float(q['current_mA_or_short_us'])<=50.]
    short=choose('forced-X-short')
    require(worst(normal)<1. and worst(short)>1. and worst(choose('forced-X-short',True))<1. and
       worst(choose('late-load'))>1. and len(data)==208,'input clip sensitivity')
    print("Local U502 terminal tail up to 50 mA, pin mA",worst(normal),
       'forced short',worst(short),'unfitted limiter',worst(choose('forced-X-short',True)))
