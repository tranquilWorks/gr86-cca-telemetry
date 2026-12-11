"""Evaluate the protected-input SEPIC bias budget and inject a startup envelope into the original feedback model."""
import argparse,csv,hashlib,itertools,json,math,re,shutil
from pathlib import Path
def budget(out, top_ohm=422000, bottom_ohm=101000,max_load=.100):
    out.mkdir(parents=True,exist_ok=True);rows=[]
    for vin,ref,rt,rb,ib,eta,load,f,l in itertools.product([3.8,5.8,6.5,8,12,16,20.173],[1.568,1.632],[.998,1.002],[.998,1.002],[-10e-9,10e-9],[.65,.85],sorted({.035,.065,.100,max_load}),[1.85e6,2.15e6],[7.2e-6,12e-6]):
        # Include feedback temperature/tolerance at each arm and the line-regulation error from the 24 V test.
        line=.00015*abs(24-vin);direction=-1 if ref<1.6 else 1
        vo=ref*(1+direction*line)*(1+top_ohm*rt/(bottom_ohm*rb))+ib*top_ohm*rt
        vf=.6;vs=.22
        duty=(vo+vf)/(vin-vs+vo+vf)
        dv=(vin-vs)*duty/f/l
        iin=vo*load/(eta*vin);pk=iin+load+dv
        rows.append(dict(vin_V=vin,feedback_V=ref,top_scale=rt,bottom_scale=rb,FB_leak_A=ib,efficiency=eta,load_A=load,freq_Hz=f,each_L_H=l,target_V=vo,duty=duty,command_on_ns=1e9*duty/f,command_off_ns=1e9*(1-duty)/f,input_average_A=iin,estimated_peak_switch_A=pk,max_diode_PIV_V=vin+vo,calculated_switch_V=vin+vo+vf,below_min_current_limit_10pct=pk<=.9,nominal_CCM_timing_screen=(1e9*duty/f>=105 and 1e9*(1-duty)/f>=65)))
    with (out/'budget.csv').open('w') as h:
        w=csv.DictWriter(h,list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
    summary=dict(top_ohm=top_ohm,bottom_ohm=bottom_ohm,tolerance_plus_drift_per_resistor=.002,regulator='LT8330HDDB#WTRPBF',inductors=['XGL4030-103MEC']*2,rows=len(rows),target_low_V=min(v['target_V'] for v in rows),target_high_V=max(v['target_V'] for v in rows),max_switch_peak_A=max(v['estimated_peak_switch_A'] for v in rows),current_limit_margin_failures=sum(not v['below_min_current_limit_10pct'] for v in rows),ccm_timing_flags=sum(not v['nominal_CCM_timing_screen'] for v in rows),notes='CCM estimate with independent inductors. Soft-start and loop dynamics require separate tests. Light load may enter burst operation.')
    (out/'budget.json').write_text(json.dumps(summary,indent=2)+'\n');print(summary)
def cold(src,stage,out,target,ramp_ms,cap_u):
    out.mkdir(parents=True,exist_ok=True);p=src/'cold.cir';s=p.read_text();t=(stage/'trial.cir').read_text()
    assert s.count('vcc vin LM5146-Q1_TRANS')==1 and s.count('Rgl lo gl 4')==1 and s.count('Cshunt rail za 1.02e-10')==1
    assert 'B_U3_LDO VIN VCC' in (src/'controller.lib').read_text()
    s=s.replace('vcc vin LM5146-Q1_TRANS','vcc ctlvin LM5146-Q1_TRANS').replace('Rgl lo gl 4','Rgl padgate gl 4')
    gate=t[t.index('Rrise lo padgate 47'):t.index('.options ')];assert 'Rcap_land padgate cap_trace 1.62' in gate
    # The characterized LT8330 current soft start is represented as a rising available output current.
    # The 0.12 A output guard is deliberately conservative relative to calculated steady switching limits.
    block=f"""Dauxin vin ctlvin auxinterface
Cauxin ctlvin 0 100n
Dreverse vcc ctlvin auxinterface
Daux auxreg vcc auxinterface
.model auxinterface D(Is=2n N=1.15 Rs=.32 Cjo=20p)
Dexternal_boot vcc bst dout
Cready ready 0 1u
Bready 0 ready I={{v(vin)>3.8 ? (v(ready)<1 ? {1e-3/ramp_ms:g} : 0) : -max(0,v(ready))*.10}}
Rready ready 0 100Meg
Vconverter 0 returnaux 0
Baux returnaux auxreg I={{min(.12*max(0,min(1,v(ready))),max(0,({target:g}-v(auxreg))/.50))}}
Cauxreserve auxreg 0 {cap_u:g}u
Vboostload vin boostin 0
Cboostinput boostin 0 4.7u
Bconsume boostin 0 I={{v(boostin)>3 ? max(0,i(Vconverter))*v(auxreg)/(.65*max(3,v(boostin)))+.0012 : 0}}
"""
    s=s.replace('.options ',block+gate+'.options ');s=s.replace('v(zcurrent) v(vcc)','v(auxreg) i(Vconverter) i(Vboostload) v(padgate) v(gl) v(ls) v(zcurrent) v(vcc)')
    assert s.count('v(auxreg) i(Vconverter) i(Vboostload)')==1
    (out/'cold.cir').write_text(s);shutil.copyfile(src/'controller.lib',out/'controller.lib')
    (out/'binding.json').write_text(json.dumps(dict(bootstrap_source_sha256=hashlib.sha256(p.read_bytes()).hexdigest(),gate_source_sha256=hashlib.sha256(t.encode()).hexdigest(),deck_sha256=hashlib.sha256(s.encode()).hexdigest(),target_V=target,soft_start_current_ramp_ms=ramp_ms,protected_input_feeds_bias=True,assumed_efficiency=.65,output_current_limit_A=.12,effective_output_uF=cap_u),indent=2)+'\n')
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest='cmd',required=True)
    b=sub.add_parser('budget');b.add_argument('out',type=Path);b.add_argument('--max-load',type=float,default=.100);b.add_argument('--top-ohm',type=float,default=422000);b.add_argument('--bottom-ohm',type=float,default=101000)
    c=sub.add_parser('cold')
    for n in ['src','stage','out']:c.add_argument(n,type=Path)
    c.add_argument('--target',type=float,required=True);c.add_argument('--ramp-ms',type=float,required=True);c.add_argument('--cap-u',type=float,required=True)
    a=vars(p.parse_args());f=a.pop('cmd');globals()[f](**a)
