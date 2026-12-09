"""Re-export the native design and simulate the selected ASC-R2D power circuits."""
import argparse
from itertools import product
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
MODELS = ROOT / 'tools/system_models'
sys.path.insert(0, str(MODELS))
from check_circuits import Circuit
import accessory_feed
import asc_ignition
import asc_supply
import downstream
import display_window
from reset_screen import trim
import core_events
import display_divider
import display_startup
import csv
import core_corners
import sensors

def check_parts(c, parts):
    for ref, (mpn, pins) in parts.items():
        if c.parts[ref].findtext("fields/field[@name='MPN']") != mpn:
            raise ValueError(f"Model part mismatch at {ref}")
        c.pins(ref, pins)

def excitation(c):
    feedback = [('R1401','RNCF0603TKY4K99',4990,.0001,5,'SENSOR_REG','EXC_DIV_TOP'),
                ('R1402','PTFR0603B360RN9',360,.001,10,'EXC_DIV_TOP','EXC_FB'),
                ('R1403','PTFR0603Q1K00N9',1000,.0002,10,'EXC_FB','EXC_DIV_BOT'),
                ('R1404','RT0603BRD0712RL',12,.001,25,'EXC_DIV_BOT','GND')]
    check_parts(c,{ref:(mpn,{1:a,2:b}) for ref,mpn,_,_,_,a,b in feedback})
    check_parts(c,{'U1401':('TPS63070RNMR',{1:'GND',3:'EXC_VAUX',4:'GND',5:'EXC_FB',7:'SENSOR_REG',8:'SENSOR_REG',9:'EXC_L2',10:'GND',11:'EXC_L1',12:'+5V',13:'+5V',14:'CORE_RAILS_GOOD',15:'GND'}),
                   'L1401':('XFL4020-152MEC',{1:'EXC_L1',2:'EXC_L2'}),
                   'U501':('TPS26600PWPR',{1:'SENSOR_REG',2:'SENSOR_REG',14:'PORT_FAULT_N'}),
                   'C1401':('GRM32ER71H106KA12L',{1:'+5V',2:'GND'}),
                   'C1402':('GRM32ER71H106KA12L',{1:'+5V',2:'GND'})})
    check_parts(c,{r:('GRM32ER71E226KE15L',{1:'OIL_EFUSE_OUT',2:'GND'}) for r in ('C504','C505','C506')})
    for i in range(701,705): c.pins(f'J{i}',{1:'OIL_5V',2:'GND'})
    check_parts(c,{'R507':('HoRS2512-1W-300mR-1%',{1:'OIL_EFUSE_OUT',2:'OIL_5V'}),
                   'C503':('GRM21BZ71A226ME15L',{1:'OIL_5V',2:'GND'})})
    c.value('R507','0.30R /1%')
    copper=json.loads((ROOT/"verification/power-paths.json").read_text())["sensor_forward"]
    cases={}
    for delta in (0,100):
        board=[];remote=[];no_load=[]
        for signs in product((-1,1),repeat=6):
            resistors=[v*(1+s*(tol+ppm*1e-6*delta)) for (_,_,v,tol,ppm,_,_),s in zip(feedback,signs)]
            top=sum(resistors[:2]);bottom=sum(resistors[2:])
            reg=.8*(1+signs[4]*.01)*(1+top/bottom)+signs[5]*100e-9*top
            no_load.append(reg)
            for current in (0,.0065,.075):
                # U501 limit for >=100 mA extended as a sensitivity to this lower-current application.
                for ohms in (0,.25+.30*1.01+copper["worst_ohm_100C"]):
                    v=reg-current*ohms;board.append(v)
                    remote.extend([v-.095,v])
        cases[f'delta_T_{delta}K']=dict(corners=64,regulator_V=[min(no_load),max(no_load)],
                board_V=[min(board),max(board)],remote_V=[min(remote),max(remote)],
                board_dc_in_window=min(board)>=4.90 and max(board)<=5.10,
                remote_dc_in_window=min(remote)>=4.75 and max(remote)<=5.25)
    return dict(nominal_V=.8*(1+(4990+360)/(1000+12)),positive_leg_copper=copper,cases=cases,
                scope='Static sensitivity includes one positive copper path per port at 100 C. Ground rise, contact losses, actual stack/plating, converter dynamics, eFuse resistance and wiring require simultaneous Kelvin measurement.',
                sensor_signal=sensors.evaluate())

def display(c,doc):
    result=display_window.evaluate(doc)
    result["efuse_thresholds"]=display_divider.thresholds([137000,16900,10000])
    result["startup"]=display_startup.evaluate(doc,json.loads((MODELS/'power-allocation.json').read_text()))
    return result

def sim_display(work,exe):
    work.mkdir()
    # Fitted core and display share the LTC4367/STD25NF20 cell. Change the display-specific ladder,
    # input capacitor, bidirectional TVS and powered load. The surrogate stops at the eFuse IN pin.
    deck=(MODELS/'keycycle.cir').read_text()
    deck=deck.replace('R102 REV_BLOCKED_12V INPUT_UV 549k','R102 REV_BLOCKED_12V INPUT_UV 590k')
    deck=deck.replace('R104 INPUT_OV 0 14.7k','R104 INPUT_OV 0 17.71k')
    deck=deck.replace('C103 PROTECTED_12V 0 {2.2u*CAP_SCALE}','C103 PROTECTED_12V 0 {1.1u*CAP_SCALE}')
    begin=deck.index('R111 PROTECTED');end=deck.index('VD105',begin)
    deck=deck[:begin]+deck[end:]
    deck=deck.replace('D103f 0 tvs103 d_small','Bneg103 0 tvs103 I={max((-v(tvs103)-29.5)/.244,0)}')
    deck=deck.replace('Bload5 VIN5 0 I={0.40*clip(v(VIN5)/5,0,1)}','Ralias PROTECTED_12V VIN5 .001\nBload5 VIN5 0 I={.62*clip(v(VIN5)/5,0,1)}')
    base=work/'display-reference.cir';base.write_text(deck);core_events.BASE=base
    cases=core_events.run(work,exe)
    return dict(cases=cases,scope='Two switch/cap/TVS sensitivity sets for six supply events on an isolated source. Model ends at DISPLAY_LIMITED. No vendor switch macromodel, screen converter, fuse clearing curve or repetitive SOA qualification.')

def run(out):
    out.mkdir(parents=True,exist_ok=False)
    net=out/'native.xml'
    subprocess.run([os.environ.get('KICAD_CLI','kicad-cli'),'sch','export','netlist','--format','kicadxml','-o',str(net),str(ROOT/'cad/GR86_Rev1.kicad_sch')],check=True)
    doc=ET.parse(net);c=Circuit(doc)
    d=display(c,doc);e=excitation(c)
    core_corners.inputs(doc)
    # Run the active design from its native schematic and retain its full interval evidence.
    target=ROOT/'verification/core-corners.csv'
    stage=subprocess.run([sys.executable,str(ROOT/'tools/core_corners.py'),str(ROOT/'cad/GR86_Rev1.kicad_sch'),str(target)],
                         text=True,stdout=subprocess.PIPE,check=False)
    if stage.returncode not in (0,1):raise ValueError("Core interval solver did not run")
    core_summary=json.loads(stage.stdout)
    if core_summary["csv_sha256"]!=hashlib.sha256(target.read_bytes()).hexdigest():
        raise ValueError("Core output hash mismatch")
    core_summary["normal_design_pass"]=stage.returncode==0
    (ROOT/"verification/core-corners.json").write_text(json.dumps(core_summary,indent=2)+"\n")
    exe=os.environ.get('NGSPICE','ngspice')
    core=out/'core';core.mkdir()
    core_cases=core_events.run(core,exe)
    power=json.loads((MODELS/'power-allocation.json').read_text())
    asc_ignition.check_candidate(doc)
    paths=json.loads((ROOT/"verification/power-paths.json").read_text())["sections"]
    before_switch=sum(paths[name]["resistance_mohm_100C"] for name in (
        "F1.3 to F1101.1","F1101.2 to D1111.2","D1111.1 to Q1103.2","Q1103.3 to U1101.1"))/1000
    full_copper=before_switch+paths["U1101.15 to J705.1"]["resistance_mohm_100C"]/1000
    supply=accessory_feed.evaluate(doc,power,full_copper)
    d.update(display_window.evaluate(doc,full_copper))
    d["positive_copper_before_efuse_ohm_100C"]=before_switch
    d["positive_copper_to_display_ohm_100C"]=full_copper
    # Compare eFuse startup at the modeled minimum loaded MAIN after the series diode.
    amps=supply['low_corner']['core_and_display']['display_A']
    before_efuse=.078+accessory_feed.PASS_R_HOT+before_switch
    loaded=9.5-accessory_feed.SERIES_DIODE_DROP-amps*before_efuse
    d['low_line_efuse_IN_V']=loaded
    d['low_line_uv_start_margin_V']=loaded-d['efuse_thresholds']['uv_rise']['minus40_to_125C']['max_V']
    for ref in ('C1401','C1402','C1408'):
        c.pins(ref,{1:'+5V',2:'GND'})
    for ref in ('C1401','C1402'):
        c.value(ref,'10u /50V X7R')
    c.pins('R128',{1:'5V_SOURCE',2:'+5V'})
    c.value('R128','0R 5V ISOLATION')
    c.value('C1408','10u /10V X7R')
    result=dict(netlist_checks=c.checks,excitation=e,display=d,core_active=core_summary,
                core_events=core_cases,switched_rails=downstream.run(out,exe,trim_ohm=trim(doc)),
                accessory=supply,returns=asc_supply.budget(supply),ignition=asc_ignition.corner_screen(),
                display_events=sim_display(out/'display',exe),
                antenna=sensors.antenna(c))
    (ROOT/"verification/display-window.json").write_text(json.dumps(display_window.evaluate(doc,full_copper),indent=2)+"\n")
    return result

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('scratch',type=Path);ap.add_argument('json',type=Path)
    a=ap.parse_args();a.json.write_text(json.dumps(run(a.scratch.resolve()),indent=2,allow_nan=False)+'\n')
