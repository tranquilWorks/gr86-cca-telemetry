"""Differential transmission and firmware guard challenges on the specified J705 loom."""
from itertools import product
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import math
import os
import re
import subprocess
import sys
import tempfile
import numpy as np
from results import HOME,BASE,require,table,output,fitted,read,sha
p,n=fitted()
folder=HOME/'checks/display'
logger=BASE/'firmware-source/firmware/rev1/cca_telemetry/src/protocol'
device=BASE/'display/dash'
require(p["U1102"]["MPN"]=="THVD2410DR" and p["R1111"]["MPN"]=="CRCW0805120RFKEA",'485 BOM')
for r,entries in {'U1102':dict(enumerate(['DISPLAY_R','DISPLAY_DE','DISPLAY_DE','DISPLAY_TX','GND','RS485_A','RS485_B','+3V3'],1)),
   'R1111':{1:'RS485_A',2:'RS485_B'},'J705':{2:'GND',3:'RS485_A',4:'RS485_B'},
   'R1109':{1:'DISPLAY_DE',2:'GND'},'R1110':{1:'DISPLAY_R',2:'DISPLAY_RX'}}.items():
    require(all(n[r][str(k)]==v for k,v in entries.items()),r)
require([p[r]["Value"].split()[0] for r in ('R1109','R1110','R1111')]==['100k','1k','120R'],'termination')

def firmware():
    inputs={}
    for f,phrases in [(logger/'ports.cpp',['UART_MODE_RS485_HALF_DUPLEX','UART_DATA_8_BITS','windowEnd=now+12000',
              'uart_wait_tx_done(port,0)','usedWindow','REV1_MAX_WIRE_FRAME','uart_flush_input(port)']),
            (logger/'rev1_wire.h',['REV1_RS485_BAUD 250000u']),
            (device/'dash.ino',['Serial1.begin(250000,SERIAL_8N1,43,44)','delayMicroseconds(240)','Serial1.flush()',
                         'response.length*40+400','late>1500','Serial1.available()==0']),
            (device/'dash.h',['reply.length*40+600','m.flags!=REV1_FLAG_REQUEST_REPLY']),
            (BASE/'bench/first-article/rs485.py',['min(guards)>=200','wire CRC','BYTE_US=40','MAX_FRAME=283'])]:
        require(all(t in f.read_text() for t in phrases),f)
        inputs[str(f.relative_to(BASE))]=sha(f)
    rows=read(BASE/'checks/240/display.csv')
    keep=[r for r in rows if r['result']=='pass']
    reject=[r for r in rows if r['result']=='reject']
    require(len(keep)==324 and len(reject)==2 and min(int(r['wire_min']) for r in keep)>=20
            and min(int(r['visible_min']) for r in keep)>=20 and max(int(r['violations']) for r in keep)==0,'rate')
    require(all(int(r['visible_min'])<20 for r in reject),'rejected controls')
    guard=min(int(r['guard_lower_us']) for r in keep if int(r['reply_bus_us'])>0)
    require(guard>=200,'guard')
    return dict(files=inputs,passed=len(keep),legacy=len(rows)-len(keep)-len(reject),rejected=len(reject),
               min_visible=min(int(r['visible_min']) for r in keep),min_wire=min(int(r['wire_min']) for r in keep),
               responding_guard_us=guard,trace_report=sha(BASE/'checks/240/display.csv'))

def cases():
    # Effective differential Thevenin drivers. A 3 V, 54 ohm model gives 1.5 V at 54 ohms.
    for length,z,f,edge,part,k,terminal in product((1.95,2.05),(108,132),(.5,.78),(5.,240.,600.),
             ('logger','peer'),(0,1),("both","far_off","near_open")):
        if edge==5 and part=='logger':label='rejected_fast_reference'
        elif part=='logger':label='THVD2410'
        else:label='active_peer_sensitivity'
        for sections in (10,20):
            yield label,part,length,z,f,edge,k,terminal,sections

def channel(job):
    label,part,length,z,velocity,edge,k,terminal,sections=job
    near=120*(.967 if k==0 else 1.033)
    far=120*(.95 if k==0 else 1.05)
    if terminal=='far_off':far=1.e9
    if terminal=='near_open':near=1.e9
    v,rs,cfar,wire=[(3.,54,1200,.50),(3.46,12,80,.20)][k]
    delay=1e9*length/299792458/velocity
    rise=edge/.8
    src='a' if part=='logger' else 'b'
    dest=2 if src=='a' else 1
    # Include the terminating switch, a series loop, high-capacitance peer,
    # two input loads and 50 pF differential loading at THVD2410.
    # Symmetric pi cells preserve low-frequency velocity and impedance.
    # Each section has L=Z0*td/N and C=td/(Z0*N). Repeat at twice the spatial resolution.
    line=[]
    for i in range(sections):
        left='a' if i==0 else f'port{i}'
        right='b' if i==sections-1 else f'port{i+1}'
        line.extend([f'Cleft{i} {left} 0 {delay/z/sections/2}n',f'Rseg{i} {left} m{i} {wire/sections}',
                     f'Lseg{i} m{i} {right} {delay*z/sections}n',f'Cright{i} {right} 0 {delay/z/sections/2}n'])
    wiremodel='\n'.join(line)
    maxstep=.20 if edge==5 else 1.
    deck=f"""J705 differential stress, 250000 baud
Vd ideal 0 PWL(0 {-v} 100n {-v} {100+rise}n {v} 4100n {v} {4100+rise}n {-v})
Rd ideal {src} {rs}
R1111 a 0 {near}
Rbus a 0 96k
Cin a 0 50p
{wiremodel}
Rend b 0 {far}
Rbox b 0 12k
Cf b 0 {cfar}p
.options method=gear maxord=2 reltol=5e-5
.tran {maxstep}n 8.1u 0 {maxstep}n
.control
run
set wr_singlescale
wrdata wave v(a) v(b)
quit
.endc
.end
"""
    with tempfile.TemporaryDirectory() as td:
        Path(td,'loom.cir').write_text(deck)
        r=subprocess.run([os.environ['NGSPICE'],'-b','loom.cir'],cwd=td,text=True,capture_output=True,timeout=60,check=True)
        tr=np.loadtxt(Path(td,'wave'))
        require(tr.shape[1]==3 and tr[-1,0]>8.09e-6,r.stderr[-200:])
    t=tr[:,0]*1e9-100
    y=tr[:,dest]
    sample=min(min(y[(t>=1300)&(t<=2700)]),-max(y[(t>=5300)&(t<=6700)]))
    w=max(abs(y))
    def settle(sign,off):
        m=(t>=off)&(t<off+3999)
        ix=np.flatnonzero(m & (y*sign<.30))
        return t[ix[-1]]-off+1 if len(ix) else 0.
    a,b=settle(1,0),settle(-1,4000)
    return dict(sections=sections,step_ns=maxstep,driver=label,direction=part,m=length,ohm=z,speed_fraction=velocity,edge_ns=edge,
           supply_V=v,driver_ohm=rs,remote_pF=cfar,loop_ohm=wire,termination=terminal,
           delay_ns=delay,edge_over_roundtrip=edge/(2*delay),
           rise_300mV_ns=a,fall_300mV_ns=b,eye_min_V=sample,receiver_guard_V=sample-.300,
           peak_V=w,overshoot_pct=100*(w/sample-1) if sample>0 else None,emission_proxy_V_ns=1.6*v/edge,
           R1111_static_mW=1e3*max(abs(tr[(t>=1300)&(t<=2700),1]))**2/near,
           reach=sample>.30 and max(a,b)<1300)

def receive():
    rows=[]
    # Failure if a driver releases the bus to obtain a data '1' with weak bias.
    for vadj,load,volt,ohm,leak in product((0.,.2),('both','far_off','open'),(3.,3.46),
                    (0,330,390,560,1000,4700,10000),(0,125e-6,500e-6)):
        eq=1/(1/12000+1/96000+(.0 if load=='open' else 1/116.04)+(.0 if load!='both' else 1/114.))
        source=2*ohm if ohm else 1e12
        bias=(volt/source-leak)/(1/source+1/eq)
        # vadj is an additional differential noise stress. Failsafe time is 7..18 us.
        delay=18/4.
        rows.append(dict(diff_noise_V=vadj,termination=load,V=volt,bias_per_leg=ohm,
            leakage_uA=leak*1.e6,across_AB_ohm=eq,high_V=bias,reserve_mV=1000*(bias-.2-vadj),
            max_failsafe_bits=delay,passive_mark=bias-.2>vadj))
    table(folder/'idle.csv',rows)
    weak=[r for r in rows if r['termination']=='both' and r['bias_per_leg']==4700]
    require(not any(r['passive_mark'] for r in weak),'released mark')
    return max(r['high_V'] for r in weak)

def guards(fw):
    data=[]
    for turn,off,cable,skew,edge in product((240,fw['responding_guard_us'],200,175),(.095,4,40,240),
                               (.009,.014),(.0,.01,.02,.03,.04),(240,600)):
        # No claim that every auto-direction implementation drives both levels.
        usable=turn-off-2*cable
        # Conservative UART test at stop bit, include path delay as independent skew,
        # one 16x phase, differential crossing uncertainty and edge spread.
        margin=2-.25-9.5*4*skew-.35-.08-cable-edge/2000
        data.append(dict(turn_us=turn,release_us=off,oneway_us=cable,baud_mismatch=skew,edge_ns=edge,
                         guard_us=usable,pass_200us=usable>=200,eye_us=margin,stop_ok=margin>0))
    table(folder/'guards.csv',data)
    require(all(r['pass_200us'] and r['stop_ok'] for r in data if r['turn_us']>=232 and
                r['release_us']<=4 and r['baud_mismatch']<=.01),'handoff')
    require(any(not r['pass_200us'] for r in data) and any(not r['stop_ok'] for r in data),'guard controls')
    fault=[]
    for volts,amb,r in product((1.5,3.,3.46,5.,7.,12.,16.,24.,70.),(60,85,105,125),(116.04,120.,123.96)):
        w=volts**2/r
        # Standard mode 0.125 W reference with linear derating. No pulse allowance.
        cont=.125*min(1.,(155-amb)/85)
        fault.append(dict(differential_V=volts,local_C=amb,R1111=r,W=w,continuous_W=cont,margin_W=cont-w,
                      bus_pin_rating_is_not_termination_rating=True))
    table(folder/'termination.csv',fault)
    require(any(r['margin_W']<0 for r in fault if r['differential_V']==12),'termination fault')
    return min(r['margin_W'] for r in fault if r['differential_V']<=3.46 and r['local_C']==60)

if __name__=='__main__':
    fw=firmware()
    with ThreadPoolExecutor(int(os.environ.get("JOBS",4))) as pool:
        data=list(pool.map(channel,cases()))
    table(folder/'differential.csv',data)
    installed=[r for r in data if r['termination']=='both' and r['driver']!='rejected_fast_reference']
    require(all(r['reach'] for r in installed),'active cable path')
    require(len(data)==576 and all(a['sections']==10 and b['sections']==20 for a,b in zip(data[::2],data[1::2])),'solver controls')
    deltas=dict(sample_mV=1000*max(abs(a['eye_min_V']-b['eye_min_V']) for a,b in zip(data[::2],data[1::2])),
               peak_mV=1000*max(abs(a['peak_V']-b['peak_V'])for a,b in zip(data[::2],data[1::2])),
               rise_ns=max(abs(a['rise_300mV_ns']-b['rise_300mV_ns'])for a,b in zip(data[::2],data[1::2])))
    summary=dict(mesh_sensitivity=deltas,fw=fw,channels=len(data),fitted_hypotheses=len(installed),min_sample_V=min(r['eye_min_V']for r in installed),
             peak_V=max(r['peak_V']for r in installed),latest_ns=max(max(r['rise_300mV_ns'],r['fall_300mV_ns']) for r in installed),
             guessed_4k7_max_V=receive(),continuous_60C_margin_W=guards(fw))
    output("checks/display/summary.json",summary)
    print({k:v for k,v in summary.items() if k!='fw'})
