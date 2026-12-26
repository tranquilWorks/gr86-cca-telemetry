"""Probe R164.1 with both reciprocal hot transfer rows on falling RUN."""
from overlay import HERE,ARMS,read,write,require
from functools import lru_cache
from itertools import product
from math import exp

FIELDS='onCharge offCharge onTime offTime onPeak offPeak onGate offGate sum lowCap lateCap peakDischarge lateDischarge route'.split()
MESH='tap floor finalV draw gain'.split()
COLS=['s_'+k for k in FIELDS]+['s_'+k+str(i)for i in range(2)for k in MESH]
FILES=['../'+arm+'-enable-HOLD.csv' for arm in ('mixed','paired')]

@lru_cache(maxsize=None)
def numbers(arm):
    route=ARMS[arm].arm
    records=read(HERE.parent/(route+'-enable-HOLD.csv'))
    ids={r['geometry']for r in records}
    require(len(ids)==1 and any(h.startswith('89a84d14' if route=='paired' else '21bc9228') for h in ids),'trial')
    bias=lambda k:max(float(r['mOhm'])*1.e-3 for r in records if r['route']==k)
    rows=[]
    for step in (.06,.05):
        data={r['sense']:1.e-3*float(r['mOhm']) for r in records if r['route']=='transfer'
              and float(r['pitch_mm'])==step}
        require(len(data)==(13 if route=='paired' else 12),'transfer inputs')
        for pin,labels in [('U151',['1','2','16']),('U152',['9','10'])]:
            r=[data[pin+'.'+p]for p in labels]
            require(max(r)-min(r)<1.e-6,'unmodeled sharing')
            data[pin]=max(r)
        rows.append([data[k] for k in ('C175.1','C151.1','C184.1'if route=='paired'else'C151.1',
                                    'C152.1','R415.1','U151','U152','R164.1','R160.1')])
    return rows,{k:bias(k)for k in ['FET','return','feed','signal']}

def text(arm):
    return ''.join(' '.join(format(r,'.17g')for r in row)+'\n'for row in numbers(arm)[0])

def instrument(put):
    put('struct Network {',(HERE/'tap.hpp').read_text()+'\nstruct Network {')
    put('Bridge bridge{};','Bridge bridge{};double pad162=0.;')
    put('Y=bridge.local;', 'pad162=bridge.observed(Y,0);Y=bridge.local;')
    put('double offY=99.', 'Probe taps;taps.read(branch.directory);\n    double offY=99.')
    put('offY=min(offY,w.Y);','offY=min(offY,w.Y);taps.sample(w.bridge,w.pad162,w.ycurrent,h,idle3,iso);')
    put('offY,offX,offRC,',','.join(COLS)+',offY,offX,offRC,')
    refs=FIELDS+[k+'['+str(i)+']'for i in range(2)for k in MESH]
    put('<<offY', ''.join("<<taps."+k+"<<','" for k in refs)+'<<offY')

def projected(summary,out):
    signed=[]
    for r in summary:
        arm=r['test_arm']
        rows,p=numbers(arm)
        f=lambda k:float(r['s_'+k])
        require(abs(f('onCharge')+f('offCharge')-float(r['offCharge']))<3e-7,'reverse ledger')
        require(4200.-1.e-5<f('sum')<4203. and abs(f('sum')-f('onGate')-f('offGate'))<3e-7,'RUN window')
        for kind,index,load in product(('mesh','motion','bounce'),range(2),(0.,4.25)):
            # Mesh is a local return sensitivity only. For motion and bounce
            # double all GND transfer bounds before adding a fixed disturbance.
            shift={'mesh':0.,'motion':.015,'bounce':.050}[kind]
            scale=1. if kind=='mesh' else 2.
            ground=load*p['return']*scale+shift
            delta=load*p['FET']*scale
            lookup=lambda k:f(k+str(index))
            floor=lookup('floor')-ground
            high=floor-2.738
            rg=4420.*1.0125
            # Keep the independent, measured gate threshold. Conductance and
            # Q153 Vgs here are projected limits, not a transistor fit.
            def gate(g):
                return (floor+delta-rg*11.e-6)/(1.+g*rg)-delta
            projected=gate(20.e-6)
            allowed=((floor+delta-rg*11.e-6)/(2.5+delta)-1.)/rg
            signed.append(dict(index=r['index'],arm=arm,tag=r['test_tag'],kind=kind,mesh_mm=(.06,.05)[index],GND_A=load,
                 ground_mV=1e3*ground,FET_mV=1e3*delta,raw_Y_V=r['offY'],min_bulk_V=f('lowCap'),
                 reciprocal_V=lookup('tap'),drop_mV=1e3*lookup('draw'),lift_mV=1e3*lookup('gain'),
                 R164_V=floor,R164_mV=1e3*high,R164_end_V=lookup('finalV')-ground,
                 spare_peak_V=floor-f('lowCap')+f('route')+ground,
                 Q152_20uS_mV=1.e3*(projected-2.5),Q153_limit_uS=1e6*allowed,
                 end_unloaded_V=f('lateCap'),reverse_on_uC=f('onCharge'),reverse_off_uC=f('offCharge'),
                 on_A=f('onPeak'),off_A=f('offPeak'),on_us=f('onTime'),off_us=f('offTime'),
                 joined_uC=f('onCharge')+f('offCharge'),independent_uC=.1*(5.+10.+1./.44)))
    write(out/'tap-HOLD.csv',signed)
    return signed
