"""Bind U121 transient and ripple inputs to exact fitted BOM, schematic values and pin nets."""
import os
import csv
import json
import math
from pathlib import Path
import re
import subprocess
from xml.etree import ElementTree

HERE = Path(__file__).resolve().parent
E2 = Path(os.environ.get('ISSUED_CASES', HERE.parent/'ASC-R2D-power-eco'))
SCALE = {'':1,'R':1,'k':1000,'u':1e-6,'n':1e-9,'p':1e-12,'M':1e6}

def read(path):
    with Path(path).open() as f:return list(csv.DictReader(f))

def bind(xml,bom):
    doc=ElementTree.parse(xml)
    fitted={}
    for row in read(bom):
        for ref in row['Designator'].split(','):
            if ref in fitted:raise ValueError('Duplicate BOM reference '+ref)
            fitted[ref]=row
    pins={};values={}
    for net in doc.findall('nets/net'):
        for pin in net.findall('node'):pins.setdefault(pin.get('ref'),{})[pin.get('pin')]=net.get('name')
    for ref,spec in json.loads((HERE/'model-contract.json').read_text()).items():
        c=doc.find(f'components/comp[@ref="{ref}"]');row=fitted[ref]
        mpn=c.findtext('fields/field[@name="SupplierMPN"]');value=c.findtext('value')
        if (mpn!=row['MPN'] or c.findtext('fields/field[@name="MPN"]')!=mpn or row['Comment']!=value or
                row['Footprint']!=c.findtext('footprint') or pins[ref]!=spec['pins'] or
                spec['parts'].get(mpn)!=value.split()[0]):
            raise ValueError('Unsupported or mismatched fitted value, MPN, footprint or pins: '+ref)
        if ref[0] in 'RCL':
            m=re.fullmatch(r'([\d.]+)([RkunpM]?)',value.split()[0])
            values[ref]=float(m[1])*SCALE[m[2]]
        
        if ref=='L121':
            winding=spec['winding']
            if mpn!=winding['MPN']:raise ValueError('Unsupported winding DCR or current rating')
            values.update(winding)
    return values

def arguments(v,c,path_ohm=0):
    n=lambda k:float(c[k]);sign=-1 if n('reference_V')<1.2 else 1
    cf=n('C_fraction');load=n('step_A');ton=n('ton_scale')
    rsign=float(c.get('resistor_sign',-1 if ton<1 else 1 if ton>1 else 0))
    # ±125 K covers the component range used here. R121 is 0.1%, 25 ppm/K.
    # R110 is a 1%, 75 ppm/K current-sense resistor.
    ron=v['R121']*(1+rsign*(.001+125*25e-6))
    feed=v['R110']*(1+rsign*(.01+125*75e-6))+path_ohm
    # The issued 10 uH winding DCR endpoints are 16.5 mOhm times the archived
    # loss factors. The model contract rejects every other winding MPN.
    loss_factor={.012375:.75,.0165:1.,.0229845:1.393,.024605625:1.49125}[n('coil_DCR_ohm')]
    dcr=v['DCR_max_25C_ohm']*loss_factor
    inductance_factor={.8:1-v['tolerance'],1.2:1+v['tolerance']}[n('L_fraction')]
    L=v['L121']*inductance_factor
    # C127/C128 have their own combined bias and temperature envelope. Other ceramics use the issued fraction.
    out_cf=float(c.get('output_fraction', .25 if cf<=.35 else 1.47 if cf>=1.1 else .60))
    bank=['precharged','hard_connected','controlled_fast','controlled_slow'].index(c['bank_start'])
    # The issued fixture specifies total series resistance of the entire C131 branch.
    # R131 is included in that total. Impossible values require an explicitly shorted resistor control.
    branch_ohm=n('poly_ESR')
    if branch_ohm < v['R131']*(1-.01-125*75e-6):
        raise ValueError('C131 branch resistance below fitted R131 minimum')
    return [
        n('source_V'),n('reference_V'),n('bank_ohm'),n('dt_ns'),
        v['R122']*(1-sign*.000725),v['R123']*(1+sign*.000725),v['R124']*(1+n('RA_sign')*.005625),
        v['C125']*(1+n('CA_sign')*.013),v['C126']*(1+n('CB_sign')*.013),
        (v['C127']+v['C128'])*out_cf,L,ron,feed,sum(v['C'+str(i)] for i in (1401,1402,1408))*cf,
        sum(v['C'+str(i)] for i in (121,122,123,129))*cf,v['C401']*cf,int(c['model']=='constant_current'),
        .15 if load==.99 else .60,load,v['C131']*(n('poly_uF')/220),branch_ohm,0,
        dcr,n('diode_V'),n('switch_ohm'),bank,n('slew_us'),ton,
        4.096+sign*.016,v['R129'],.275,v['C130']*n('shunt_cap_nF')/10,n('shunt_delay_us'),130e-6,
        n('soft_start_ms'),n('loop_nH'),v['R125']*(1+(float(c.get('en_top',1e5))/1e5-1)*1.),
        v['R126']*(1+(float(c.get('en_bottom',27400))/27400-1)*1.),v['C132']*1e9*(1+(.054 if float(c.get('en_cap_nF',10))>10 else -.054 if float(c.get('en_cap_nF',10))<10 else 0)),
        c.get('en_rise',1.5),c.get('en_fall',1.4),c.get('en_bias_nA',0),v['C162'],v['R132'],v['R133'],v['R134'],v['R135'],v['C133'],v['C134'],v['C135'],v['R137']]

def simulate(exe,values,case,path_ohm=0,env=None):
    args=arguments(values,case,path_ohm)
    process=subprocess.run([exe,*map(str,args)],capture_output=True,text=True,check=True,env=env)
    rail=[list(map(float,l.split())) for l in process.stdout.splitlines()]
    metrics=[list(map(float,l.split())) for l in process.stderr.splitlines()]
    cycles,period,onmin,onmax,ripple,preMin,preMax,clipped=rail.pop(0)
    if len(rail)!=3 or any(len(r)!=12 for r in rail) or len(metrics)!=7:raise ValueError('Incomplete U121 measurements')
    phases=['startup','pre','loaded','unloaded','regulated','late']
    names=['starts','Hz','period_min_ns','period_max_ns','ton_min_ns','ton_max_ns','off_min_ns','off_slack_ns','zero_current_starts']
    record={phase+'_'+key:value for phase,data in zip(phases,metrics) for key,value in zip(names,data)}
    phases=['pre','loaded','unloaded']+(['late'] if case['bank_start'].startswith('controlled') else [])
    record.update(settled_max_Hz=max(record[p+'_Hz'] for p in phases),min_V=min(r[0] for r in rail),
                  max_V=max(r[1] for r in rail),cold_peak_V=rail[0][6],max_shunt_mA=rail[0][8]*1000,min_shunt_mA=rail[0][7]*1000,
                  whole_peak_A=rail[0][9],enables=int(rail[0][10]),resets=int(rail[0][11]),
                  VIN_min_V=min(r[3] for r in rail),VIN_max_V=max(r[4] for r in rail),
                  FB_min_V=metrics[-1][0],FB_max_V=metrics[-1][1],loaded_rms_A=metrics[-1][2])
    settings=env or os.environ
    peak=float(settings.get('I_PEAK',1.25))
    valley=float(settings.get('I_VALLEY',.95))
    blank_ns=float(settings.get('BLANK_NS',100))
    propagation_ns=float(settings.get('PROP_NS',100))
    dt_ns=float(case['dt_ns'])
    # Worst-case upward dI/dt is bounded by VIN/L, with zero switch losses and zero VOUT.
    # Include one integration tick each at the sense and turnoff edges. Delays are model assumptions.
    ceiling=peak+max(float(case['source_V']),record['VIN_max_V'])/args[10]*(blank_ns+propagation_ns+2*dt_ns)*1e-9
    record.update(peak_threshold_A=peak,valley_threshold_A=valley,model_blank_ns=blank_ns,
                  model_propagation_ns=propagation_ns,delayed_peak_ceiling_A=ceiling,
                  permissible_threshold_pair=1.25<=peak<=1.75 and .95<=valley<=1.4 and peak-valley>=.2-1e-12,
                  winding_Isat_A=values['Isat_A'],winding_Irms_A=values['Irms_A'])
    for phase,seconds in [('pre',.00015),('loaded',.001),('unloaded',.00025),('late',.001)]:
        record[phase+'_window_Hz']=record[phase+'_starts']/seconds
    record['pass']= (4.9<=record['min_V']<=record['max_V']<=5.1 and record['cold_peak_V']<=5.1 and
        record['permissible_threshold_pair'] and record['whole_peak_A']<=ceiling and
        record['whole_peak_A']<values['Isat_A'] and record['loaded_rms_A']<values['Irms_A'] and record['min_shunt_mA']>=.13 and record['max_shunt_mA']<=30 and record['enables']==1 and record['resets']==0 and
        all(record[p+'_starts']>=2 for p in phases) and record['settled_max_Hz']<=1e6 and
        50<record['regulated_ton_min_ns']<=record['regulated_ton_max_ns']<=10000 and record['regulated_off_slack_ns']>=-1e-4)
    from limits import checks
    record.update(pre_min_V=preMin,pre_max_V=preMax,current_limit_cutoffs=int(clipped))
    reasons=checks(min(record['min_V'],preMin),max(record['max_V'],preMax),period,onmin,onmax,ripple,dt_ns,0.5,0.5,0.5,cycles)
    record.update(original=record['pass'],cycles=int(cycles),short_ns=period,sw_min_ns=onmin,sw_max_ns=onmax,ripple_mV=ripple,reason=' '.join(reasons))
    record['pass']=record['pass'] and not reasons
    return record
