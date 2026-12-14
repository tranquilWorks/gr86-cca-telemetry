"""Full-path H2 trials. Count transitions during the entire ramp and dwell."""
import argparse,csv,os,re,sys,tempfile,subprocess
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
from itertools import product
import numpy as np
p=Path(__file__).resolve().parent
front=p/'control/front' if (p/'control/front').is_dir() else p/'front'
sys.path.insert(0,str(front))
import json
os.environ.update(json.loads((front/'config.json').read_text()))
import full_input
def replace(deck,old,new):
    if deck.count(old)!=1: raise ValueError(old)
    return deck.replace(old,new)
def deck(circuit,corner,amps,harness,ramp,direction,v,step,dwell):
    s=full_input.make((v,amps,harness,ramp,direction))
    if circuit=='gate':
        s=replace(s,'R102 REV_BLOCKED_12V INPUT_UV 536k','R102 REV_BLOCKED_12V INPUT_UV 1000k')
        s=replace(s,'R103 INPUT_UV INPUT_OV 36.5k','R103 INPUT_UV 0 51.1k\nR114 REV_BLOCKED_12V INPUT_OV 576k\nR115 INPUT_GATE_DRIVE INPUT_UV 12.1Meg')
    if circuit=='scaled':
        # Stack threshold errors against the two transitions. Independent UV pin bias.
        e={'stress':1,'low':-1,'high':0,'R135+1':0}[corner]
        rt=3320*(1+e*.005);rb=169*(1-e*.005);rf=40*(1+e*.02)
        s=replace(s,'R102 REV_BLOCKED_12V INPUT_UV 536k',f'R102 REV_BLOCKED_12V INPUT_UV {rt}k')
        s=replace(s,'R103 INPUT_UV INPUT_OV 36.5k',f'''R103 INPUT_UV 0 {rb}k
R114 REV_BLOCKED_12V INPUT_OV 576k
R115 INPUT_GATE_DRIVE UV_LINK {rf/2}Meg
R116 UV_LINK INPUT_UV {rf/2}Meg
Ileak INPUT_UV 0 {e*10}n''')
        s=replace(s,'IUP=6e-05','IUP='+os.getenv('PULL_U','20')+'u')
        s=replace(s,'+11-v(INPUT_GATE_DRIVE)','+'+('13.1' if e<0 else '7.2')+'-v(INPUT_GATE_DRIVE)')
    if circuit.startswith('article'):
        # Stack threshold errors against the two transitions. Independent UV pin bias.
        e={'stress':1,'low':-1,'high':0,'R135+1':0}[corner]
        if circuit.endswith('min'):e=-1
        if circuit.endswith('max'):e=1
        rt=3300*(1+e*.005);rb=float(os.getenv('RB_K','169'))*(1-e*.005);rf=40*(1+e*.025)
        s=replace(s,'R102 REV_BLOCKED_12V INPUT_UV 536k',f'R102 REV_BLOCKED_12V INPUT_UV {rt}k')
        s=replace(s,'R103 INPUT_UV INPUT_OV 36.5k',f'''R103 INPUT_UV 0 {rb}k
R114 REV_BLOCKED_12V INPUT_OV 576k
R115 INPUT_GATE_DRIVE UV_LINK {rf/2}Meg
R116 UV_LINK INPUT_UV {rf/2}Meg
Ileak INPUT_UV 0 {e*10}n''')
        s=replace(s,'IUP=6e-05','IUP='+os.getenv('PULL_U','20')+'u')
        s=replace(s,'R104 INPUT_OV 0 14.7k',f'R104 INPUT_OV 0 {14.7*(1-e*.005)}k')
        s=replace(s,'INPUT_OV 576k',f'INPUT_OV {576*(1+e*.005)}k')
        s=replace(s,'Cout rail 0 300u','Cout rail 0 '+os.getenv('OUT_U','200')+'u')
        s=replace(s,"C102 INPUT_GATE_SLEW 0 {10n","C102 INPUT_GATE_SLEW 0 {"+os.getenv("C102_N","4.7")+"n")
        s=replace(s,'+11-v(INPUT_GATE_DRIVE)','+'+('13.1' if e<0 else '7.2')+'-v(INPUT_GATE_DRIVE)')
    if circuit=='positive':
        s=replace(s,'R102 REV_BLOCKED_12V INPUT_UV 536k','R102 REV_BLOCKED_12V INPUT_UV 604k')
        s=replace(s,'R103 INPUT_UV INPUT_OV 36.5k','R103 INPUT_UV INPUT_OV 16.5k\nR115 PROTECTED_12V INPUT_UV 4.7Meg')
    if circuit.startswith('div'):
        s=replace(s,'R102 REV_BLOCKED_12V INPUT_UV 536k','R102 REV_BLOCKED_12V INPUT_UV 549k')
        s=replace(s,'R103 INPUT_UV INPUT_OV 36.5k',f'R103 INPUT_UV INPUT_OV {circuit[3:]}k')
    bleed=re.fullmatch(r'b(\d+)(?:-(\d+))?',circuit)
    if bleed:
        s=replace(s,'R111 PROTECTED_12V 0 100k',f'R111 PROTECTED_12V 0 {bleed[1]}')
        if bleed[2]:s=replace(s,'Rq101 qsrc PROTECTED_12V {0.075*RDS_SCALE}',f'Rq101 qsrc PROTECTED_12V {int(bleed[2])/1000}')
    if circuit in ('loss100','loss60'):
        resistance={'loss100':.10,'loss60':.06}[circuit]
        s=replace(s,'Rq101 qsrc PROTECTED_12V {0.075*RDS_SCALE}',f'Rq101 qsrc PROTECTED_12V {resistance}')
    tune = re.fullmatch(r't(\d+)-(\d+)(?:-(\d+))?',circuit)
    if tune:
        if tune[3]:s=replace(s,'Rq101 qsrc PROTECTED_12V {0.075*RDS_SCALE}',f'Rq101 qsrc PROTECTED_12V {int(tune[3])/1000}')
        s=replace(s,'R133 VIN5 SENSE 180k',f'R133 VIN5 SENSE {tune[2]}k')
    if circuit.startswith('uv'):
        top=int(re.search(r'(\d+)$',circuit)[1])
        s=replace(s,'R102 REV_BLOCKED_12V INPUT_UV 536k',f'R102 REV_BLOCKED_12V INPUT_UV {top}k')
        s=replace(s,'R103 INPUT_UV INPUT_OV 36.5k','R103 INPUT_UV 0 51.1k\nR114 REV_BLOCKED_12V INPUT_OV 576k\nR115 PROTECTED_12V INPUT_UV 4.7Meg')
        if 'fault' in circuit:
            switch='allow' if 'late' in circuit else 'pvalid'
            s=replace(s,'R115 PROTECTED_12V INPUT_UV 4.7Meg',f'''R115 INPUT_FAULT_N INPUT_UV 4.7Meg
R108 PROTECT_CTRL_VIN INPUT_FAULT_N 100k
Sfault INPUT_FAULT_N 0 0 {switch} s_fault_driver
.model s_fault_driver SW(Ron=35 Roff=1e10 Vt=-.5 Vh=.02)''')
        if 'raw' in circuit:
            s=replace(s,f'R102 REV_BLOCKED_12V INPUT_UV {top}k',f'D106 FUSED_12V UV_TAP Dtap\n.model Dtap D(Is=1n N=1.6 Rs=2 Cjo=2p)\nR102 UV_TAP INPUT_UV {top}k')
    if circuit in ('upstream_window','window_and_memory'):
        # Independent threshold error moves both the common mode and hysteresis.
        trip,release,cap={'high':(8.42,9.31,'15n'),'low':(8.08,9.69,'1.5n'),
                          'stress':(8.08,9.31,'15n'),'minH':(8.42,9.31,'1.5n')}.get(corner,(8.25,9.50,'6.8n'))
        monitor=(p/'monitor.cir').read_text().replace('MON_CAP',cap).replace('MON_CENTER',str(-(trip+release)/2)).replace('MON_HYS',str((release-trip)/2))
        s=replace(s,'Rshdn INPUT_SHDN 0 1e12','Rshdn INPUT_SHDN 0 1e12'+chr(10)+monitor)
    if circuit=='fast_window':
        trip,release,cap={'high':(8.45,9.05,'150n'),'low':(8.10,9.45,'15n'),
                          'stress':(8.10,9.05,'150n'),'minH':(8.45,9.05,'15n')}.get(corner,(8.275,9.25,'68n'))
        monitor=(p/'fast_monitor.cir').read_text().replace('MON_CAP',cap).replace('MON_CENTER',str(-(trip+release)/2)).replace('MON_HYS',str((release-trip)/2))
        s=replace(s,'Rshdn INPUT_SHDN 0 1e12','Rshdn INPUT_SHDN 0 1e12'+chr(10)+monitor)
    if circuit in ('restart_memory','window_and_memory'):
        # Behavioral proposal for correlation. This is a battery-backed latch, not a part model.
        # A low-going U123 OUTA after enable arms shutdown; the battery-side return threshold
        # resets that state. A fresh key cycle and power-on start with normal BASE-3 behavior.
        s=replace(s,'R125 RELEASE EN 10k',"""R125 RELEASE EN 10k
Bready latch_valid 0 V={if(v(RELEASE)>2,1,0)}
Rhistory latch_valid latch_previous 5k
Chistory latch_previous 0 1n
Bset latch_set 0 V={if(v(latch_previous)>.65,if(v(latch_valid)<.1,1,0),0)}
Brefresh latch_reset 0 V={if(v(FUSED_12V)>9.8,1,if(v(IG)<2,1,0))}
Bmemory 0 memory I={if(v(latch_reset)>.5,-v(memory)/10,if(v(latch_set)>.5,(1-v(memory))/10,0))}
Cmemory memory 0 1n
Rmemory memory 0 1e14
Slock EN 0 memory 0 hold_switch
.model hold_switch SW(Ron=15 Roff=1e12 Vt=.50 Vh=.05)""")
    corners={'nominal':(.400,.4055,1.5,10,470,.5,.5,.025,22),'R135+1':(.400,.4055,1.515,10,470,.5,.5,.025,22),'minH':(.400,.402,1.5,10,470,.5,.5,.025,22),
             'stress':(.400,.402,1.534,10.13,496,.35,.4925,.020,22),'high':(.403,.413,1.534,10.13,496,.35,.4925,.020,22),'low':(.397,.400,1.466,9.87,444,1.1,.5075,.032,45)}
    fall,rise,rf,cs,cp,scale,uv,hys,delay=corners[corner]
    if tune:rf*=int(tune[1])/1500
    for old,new in [('Vt=-.40275 Vh=.00275',f'Vt=-{(fall+rise)/2:.9f} Vh={(rise-fall)/2:.9f}'),('R135 RELEASE SENSE 1.5Meg',f'R135 RELEASE SENSE {rf}Meg'),('C134 SENSE 0 10n',f'C134 SENSE 0 {cs}n'),('C135 RELEASE SENSE 470p',f'C135 RELEASE SENSE {cp}p'),('CAP_SCALE=0.5',f'CAP_SCALE={scale}'),('UVREF=.5 HYS=.025',f'UVREF={uv} HYS={hys}'),('TON=22m',f'TON={delay}m')]:
        s=replace(s,old,new)
    # Delay the stimulus until all modeled sources and soft start can settle; retain the issued ramp.
    extra=0.055;arrive=.060+extra;restore=.14+extra+dwell
    def move(m):
        pts=m[2].split()
        for k in range(0,len(pts),2):
            val=pts[k];num=float(val[:-1])*1e-3 if val.endswith('m') else float(val)
            if num>=.140-1e-8:num+=extra+dwell
            elif num>=.049-1e-8:num+=extra
            pts[k]=str(round(num,9))
        return m[1]+'PWL('+' '.join(pts)+')'
    s=re.sub(r'^(VBAT .*?|VIGN .*?)PWL\(([^)]+)\)',move,s,flags=re.M)
    stop=restore+.105
    s=replace(s,'.tran 5u 200m 0 5u',f'.tran {step}u {stop} 0 {step}u')
    s=replace(s,'v(rail) i(vsense)','v(rail) i(vsense) v(allow) v(release) v(rev_blocked_12v) v(input_gate,protected_12v) i(VBAT) v(breturn) v(fused_12v) v(input_uv) v(sense) v(protect_ctrl_vin)')
    return s,arrive,restore,stop
def run(args):
    circuit,corner,amps,harness,ramp,di,v,step,dwell=args
    source,start,end,stop=deck(*args)
    method="gear"
    with tempfile.TemporaryDirectory() as d:
        folder=Path(d);(folder/'s.cir').write_text(source)
        proc=subprocess.run([os.environ['NGSPICE'],'-b','s.cir'],cwd=folder,capture_output=True,text=True)
        if not (folder/'trace.dat').exists():raise ValueError(proc.stderr[-450:])
        a=np.loadtxt(folder/'trace.dat',skiprows=1)
        if a[-1,0]<stop-1e-7:
            # Refine integration and record the method in addition to the requested step.
            source=source.replace(f'.tran {step}u {stop} 0 {step}u',f'.tran {step/2}u {stop} 0 {step/2}u')
            (folder/'s.cir').write_text(source)
            proc=subprocess.run([os.environ['NGSPICE'],'-b','s.cir'],cwd=folder,capture_output=True,text=True)
            a=np.loadtxt(folder/'trace.dat',skiprows=1)
            if a[-1,0]<stop-1e-7:
                method='trap'
                source=replace(source,'.options method=gear maxord=2','.options method=trap maxord=2')
                (folder/'s.cir').write_text(source)
                proc=subprocess.run([os.environ['NGSPICE'],'-b','s.cir'],cwd=folder,capture_output=True,text=True)
                a=np.loadtxt(folder/'trace.dat',skiprows=1)
                if a[-1,0]<stop-1e-7:
                    return dict(circuit=circuit,corner=corner,load_A=amps,harness_ohm=harness,ramp_ms=ramp,direction=di,battery_V=v,step_us=step,integration=method,extra_dwell_s=dwell,u121_edges='',hold_edges='',u101_edges='',hold_on='',VIN_min='',VIN_max='',max_input_A='',approach_edges='',recovery_edges='',recovered=False,pass_case=False,solved=False)
            step=step/2
    t=a[:,0];en=a[:,7]>.5;allow=a[:,10]>.5
    startmask=(t>0.008)&(t<0.1)
    if os.getenv("SAVE_EDGES"):
        file=Path(os.environ["SAVE_EDGES"])
        np.savetxt(file,a[::8,[0,1,3,5,7,8,10,13,14,17]],delimiter=",",header="s,battery,protected,VIN,enable,rail,allow,Vgs,IBAT,UV",comments="")
    full=(t>=start-1e-5)&(t<end);hold=(t>=end-.03)&(t<end);ready=(t>=stop-.015)
    edges=lambda signal,mask:int(np.count_nonzero(np.diff(signal[mask])))
    state=bool(en[hold][-1]);recovered=bool(np.all(en[ready]) and np.min(a[ready,8])>4.90)
    recovering=(t>=end-.00001)&(t<=stop)
    return_edges=edges(en,recovering)
    approach=edges(en,(t>=start-.0111)&(t<start))
    good=approach<=(1 if di=="rising" else 0) and return_edges==(0 if state else 1) and edges(en,full)<=1 and edges(en,hold)==0 and edges(allow,full)<=1 and edges(allow,hold)==0 and recovered
    return dict(circuit=circuit,corner=corner,load_A=amps,harness_ohm=harness,ramp_ms=ramp,direction=di,battery_V=v,step_us=step,integration=method,extra_dwell_s=dwell,u121_edges=edges(en,full),hold_edges=edges(en,hold),u101_edges=edges(allow,full),hold_on=state,VIN_min=min(a[hold,5]),VIN_max=max(a[hold,5]),max_input_A=max(a[full,9]),approach_edges=approach,recovery_edges=return_edges,recovered=recovered,pass_case=good,solved=True,initial_peak_A=max(-a[startmask,14]),initial_Vgs=max(a[startmask,13]),initial_protected_peak_V=max(a[startmask,3]),initial_VIN_peak_V=max(a[startmask,5]),initial_regulation=min(a[(t>.095)&(t<.1),8])>4.9)
def emit(rows,file):
    with file.open('w') as f:
        for n,row in enumerate(rows):
            if n==0:w=csv.DictWriter(f,row);w.writeheader()
            w.writerow(row);f.flush()
if __name__=='__main__':
    ca=sys.argv[1];dst=Path(sys.argv[2])
    voltages=(7.9,8.15,8.20,8.23,8.25,8.26,8.27,8.3,8.4,8.5,8.75,9,9.25,9.5,10,11)
    jobs=[(ca,k,.99,.25,1,d,v,5,.02) for k,d,v in product(('stress','high'),('falling','rising'),voltages)]
    with ProcessPoolExecutor(3) as pool:emit(pool.map(run,jobs),dst)

