"""Run with CAM. Verify path centers against native CAD and solve common copper."""
import os,sys,subprocess,json,csv
from pathlib import Path
home=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(home.parent))
import rails
from bulk import caps,branch
geo=json.load(open(sys.argv[1]))
out=home/'checks/46c'
# The shared solver inherits its pad library from E6. Check all +3V3
# consumer locations and nets against the current board before using it.
pins=json.loads(subprocess.check_output([os.environ['PY'],'-c',"""
import pcbnew as p,json
b=p.LoadBoard('cad/GR86_Rev1.kicad_pcb')
print(json.dumps({f.GetReference()+'.'+a.GetNumber():[a.GetNetname(),[x/1e6 for x in a.GetPosition()]] for f in b.GetFootprints() for a in f.Pads() if a.GetNumber()}))
"""],cwd=home))
ref={p['ref']+'.'+p['num']:p for p in rails.reference['p']}
loads={'U201.2':.36,'U801.1':.18,'U153.1':.00344,'U1001.14':.040,'U301.3':.04,'U1002.3':.04,'U1102.8':.065,'U601.16':.045,'U202.5':0}
for name in [*loads,'R153.2','R153.1','L151.2','U202.2']:
    assert pins[name]==[ref[name]['n'],ref[name]['xy']],(name,pins[name],ref[name]['xy'])
assert abs(sum(loads.values())-.77344)<1e-9
# TI LM63625-Q1 Rev J p8. Include 100 K drift, both signs of FB
# leakage and a 50 mOhm zero-link allowance. R155 senses 3V3_SOURCE.
parts=json.load(open(home/'parts.json'))
assert pins['R155.1'][0]=='3V3_SOURCE' and pins['R156.2'][0]==pins['R180.1'][0]
assert all(parts[k]['Value'].startswith(v) for k,v in [('R155','11.8k'),('R156','4.99k'),('R180','0R')])
def setpoint(e):
    upper=11800*(1+e*.002)
    lower=4990*(1-e*.0006)+(.05 if e<0 else 0)
    return 1000*((1+.015*e)*(1+upper/lower)+e*100e-9*upper)
minimum,nominal,maximum=map(setpoint,[-1,0,1])
assert maximum+30<3460
print('U151 feedback static bounds mV',minimum,nominal,maximum)
with (out/'sense.csv').open('w') as f:
    w=csv.writer(f)
    w.writerow('stack phase distribution total_A path_mOhm common_mV shared_mV ripple_mV return_mV sense_floor_V falling_mV rising_mV minimum_required_source_mV feedback_floor_mV feedback_fall_margin_mV feedback_rise_margin_mV'.split())
    for stack,kwargs in [('E9',{}),('7628B',dict(inner_scale=30/35,z=[0,.253,.433,1.087,1.267,1.520]))]:
        for phase,amps,ripple,ret in [('review',loads,30,0),('write',dict(loads,**{'U153.1':.005}),30,5),
            ('E95-settled',dict(loads,**{'U201.2':.240,'U153.1':.005}),30,5),
            *[(f'E95-overlap-{cap}uF',dict(loads,**{'U201.2':.240,'U153.1':branch(cap)/1000}),30,5) for cap in caps],
            *[(f'pre-release-{cap}uF',dict(loads,**{'U201.2':.02,'U801.1':0,'U153.1':branch(cap)/1000,'U1102.8':.005}),30,5) for cap in caps],
            ('pre-release-clean',dict(loads,**{'U201.2':.02,'U801.1':0,'U153.1':.005,'U1102.8':.005}),2,1)]:
            total=sum(amps.values())
            rails.LOADS={'3V3_SOURCE':('L151.2',{'R153.1':total}),'+3V3':('R153.2',amps)}
            rows,_=rails.solve(geo,125,True,**kwargs)
            sense=rows[-1]
            assert sense[2]=='U202.5' and abs(sense[4]-(42.06642 if stack=='E9' else 45.97582))<.0001
            common=rows[0][5]+12*total
            for model,drop in [('single',sense[4]*total),('distributed',sense[5])]:
                floor=3200-common-drop-ripple-ret
                falling=3070*1.015
                # Subtract all common copper even though some is inside the loop.
                fb=floor-3200+minimum
                if phase!='review':assert fb>falling*(1.025 if phase.startswith('pre-release') else 1)
                w.writerow([stack,phase,model,total,sense[4],common,drop,ripple,ret,floor/1000,floor-falling,floor-falling*1.025,3200-floor+falling*(1.025 if phase.startswith("pre-release") else 1),fb,fb-falling,fb-falling*1.025])
                if phase=='review':
                    target=([2.46,24.24] if stack=='E9' else [-.56,22.73])[model=='distributed']
                    assert abs(floor-falling-target)<.01,(stack,model,floor-falling)
                print(stack,phase,model,'fall/rise mV',round(floor-falling,3),round(floor-falling*1.025,3))
