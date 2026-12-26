"""Stress a continuously regulating element after D103. No assembly alternate.

Use the same simultaneous 5 V loads, carry every F101 duty and account for
the routing on each side separately. An optimistic DC rejection is sufficient
to withhold selection. Nonnegative headroom confers no transient pass.
"""
from pathlib import Path
import sys
import csv
import math
import io
import json
import hashlib

E=Path(__file__).resolve().parents[1]

def read(name):
    with (E/'thermal'/name).open() as f:return list(csv.DictReader(f))

def digest(n):
    return hashlib.sha256((E/n).read_bytes()).hexdigest()

def save(target,rows,write):
    if target.endswith('.json'):
        wanted=json.dumps(rows,indent=2,sort_keys=True,allow_nan=False)+'\n'
    else:
        output=io.StringIO()
        wr=csv.DictWriter(output,list(rows[0]),lineterminator='\n')
        wr.writeheader()
        for row in rows:
            wr.writerow({k:round(v,9) if isinstance(v,float) else v for k,v in row.items()})
        wanted=output.getvalue()
    p=E/'checks'/target
    if write:p.write_bytes(wanted.encode())
    assert p.read_bytes()==wanted.encode(),p

# Test installed output error and differential independently. Leave the
# programming resistor and added bypass/leakage loss ideal for the IC screens.
# 235 mV at 500 mA is only a sensitivity. It is not warranted above 500 mA.
STAGES={
    'ideal':(0.,0.,0.),
    'tracking target DC only':(.0025,.15,.0003),
    'LT3065 current only':(0.,0.,0.),
    'LM2941':(.064/1.275,1.,0.),
    'LT3081':(.025,1.50,0.),
    'LT3086 low load extrapolation':(.02,.235,0.),
    'LT3086 interpolated 0.8 A no burden':(.02,.292,0.),
    'LT3086 interpolated 0.8 A and 4.5 mA':(.02,.292,.0045),
    'LT3086 interpolated 0.8 A and 9 mA':(.02,.292,.009),
    'LT3086 interpolated 0.8 A and 20.1 mA':(.02,.292,.0201),
    'LT3086 1.5 A envelope':(.02,.425,0.),
    'LT3086 added burden':(.02,.425,.009)
}

def trial(d,R,model):
    e,drop,iq=STAGES[model]
    f=lambda k:float(d[k])
    V=f('F1_V')
    g=f('stress')
    duty=f('peak_duty')
    ripple=f('ripple_RMS_A')
    p=f('load_A')*5.1/f('eta')+f('extra_power_W')
    c=f('total_aux_A')
    # Align with the thermal envelope current allocation. Charge all
    # existing auxiliaries to the regulated path, new ground current upstream.
    common=.1+g*R['F101.1']
    before=.12+.24+g*(R['D101.2']+R['Q101.2'])
    after=.05+.035+g*(R['R109.1']+R['R110.1']+R['U121.21'])
    a=V-.005-f('drop_V')-common
    rated=math.sqrt((.60**2-duty*.80**2)/(1-duty)-ripple**2)
    assert abs(rated-(p/f('required_min_VIN_V')+c))<1.e-7
    peak_input=V-.005-f('drop_V')-1.8*common-.8*before
    assert abs(peak_input-.8*after-f('peak_loaded_VIN_V'))<1.e-7
    res=before+common
    # Low-set output needed for VIN≥10 and F101 RMS at this duty.
    need=max(10.,p/(rated-c-iq))
    i=c+p/need
    assert math.sqrt(((i+iq)**2+ripple**2)*(1-duty)+.8**2*duty)<=.600000005
    low_set=(need+after*i)/(1.-e)
    # High-set maximum, solving VIN=Vsource−R*I−drop. Use the stable
    # constant-power root. The absolute ceiling is a feasibility test,
    # not a proposal to operate at dropout during fast steps.
    z=a-res*iq-(res+after)*c-drop
    max_local=(z+math.sqrt(z*z-4.*(res+after)*p))*.5
    high_i=c+p/max_local
    high_set=(max_local+after*high_i)/(1.+e)
    assert abs(a-(high_i+iq)*res-high_set*(1+e)-drop)<1.e-8
    if model=='ideal':
        assert abs(max_local-f('equilibrium_VIN_V'))<1.e-7
    # Re-use the same target at 16 V. Lower-bound heat at the highest
    # available regulated rail and the full simultaneous harness drop.
    out_max=high_set*(1+e)
    heat_in=peak_input+16.-V
    heat=max(0.,heat_in-out_max)*(p/out_max+c)+heat_in*iq
    return dict(option=model,main_drop_V=f('drop_V'),foil=g,load_A=f('load_A'),
        efficiency=f('eta'),duty=duty,ripple_A=ripple,aux_A=c,increment_A=iq,
        power_W=p,required_U121_V=need,max_local_hot_V=max_local,
        min_program_V=low_set,max_program_V=high_set,steady_window_mV=1e3*(high_set-low_set),
        simultaneous_window_mV=1e3*((peak_input-drop)/(1.+e)-low_set),
        current_for_10V_A=p/10+c,spare_500mA_at_high_mA=1e3*(.5-high_i),
        minimum_heat_16V_W=heat,max_theta_to_125C_no_neighbors_K_W=65/heat,
        disposition='stress only',status='HOLD')

def main(write):
    s=read('supply-HOLD.csv')
    R={k:max(float(t['self_mOhm'])for t in s if t['port']==k)/1000 for k in sorted({j['port']for j in s})}
    rows=read('additional-HOLD.csv')
    assert len(rows)==1296
    relevant=[d for d in rows if d['method']=='full burden' and float(d['F1_V'])==12.]
    records=[trial(d,R,m)for d in relevant for m in STAGES]
    assert len(records)==144*len(STAGES)
    summary=[]
    for model in STAGES:
        matching=[r for r in records if r['option']==model]
        # Keep 930 mA, 1.15 V, 75 ms/s peak duty and lighter cases separately in the ledger.
        sample=[r for r in matching if r['duty']==0 and r['ripple_A']==.1 and r['efficiency']==.80
                and r['main_drop_V']==.75 and r['foil']==1.65 and .84<r['load_A']<.90]
        assert len(sample)==2
        limiting=min(sample,key=lambda r:r['steady_window_mV'])
        if model.startswith(('LM2941','LT3081','LT3086 1.5 A')):
            assert limiting['steady_window_mV']<0
        if model=='LT3065 current only':
            assert limiting['spare_500mA_at_high_mA']<0
        if model=='tracking target DC only':
            assert limiting['steady_window_mV']>0 and limiting['minimum_heat_16V_W']>1.8
        summary.append(limiting)
        print(model,'DC window mV',round(limiting['steady_window_mV'],4),'500mA margin',round(limiting['spare_500mA_at_high_mA'],3))
    save('prereg-HOLD.csv',records,write)
    save('prereg-summary-HOLD.csv',summary,write)
    save('prereg-HOLD.json',dict(rows=len(records),sha256={n:digest(n) for n in
        ('thermal/supply-HOLD.csv','thermal/additional-HOLD.csv','cad/GR86_Rev1.kicad_pcb','parts.json')},
        after_D103='no substitute approved',status='HOLD'),write)

if __name__=='__main__':
    assert __debug__ and sys.argv[1:] in ([],['--write'])
    main(len(sys.argv)>1)
