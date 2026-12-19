"""Compare feedback capacitance on identical loads. The TPS63070 internal controller is not disclosed."""
import itertools
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
import os
from loop import study,paths,folder,table,require
import excitation

FF=(0, .0001,.00047,.001,.0022,.0047,.010,.022,.047,.100,.200,.220,.44,1.,1.47,2.2,3.234)

def steps():
    for ff,te,k,ext,f,sign,damping in itertools.product(FF,(.02,.21),(.2,1.47),(0,100),(2500,8000,40000),(-1,1),(.5,1.)):
        yield .20,k,.64,ext,.25 if sign<0 else .001,f,damping,.096,.075,sign,True,1.,ff*1e3,'option',.512,te

def screen():
    excitation.res={h:paths['copper'][str(h)] for h in (True,False)}
    excitation.limits=paths['bounds_V']
    with ThreadPoolExecutor(int(os.environ.get('JOBS','4'))) as pool:
        cases=list(pool.map(excitation.stage,steps()))
    table(folder/'C1409-step.csv',cases)
    rows=[]
    for fixed in (False,True):
        groups=defaultdict(list)
        for r in study(FF,fixed):
            groups[(r['C1409_uF'],r['controller_Hz'],r['delay_cycles'])].append(r)
        for (ff,f,delay),a in sorted(groups.items()):
            # Match step frequency, except 15k, for which a separate AC challenge is kept.
            b=[m for m in cases if m['bandwidth_Hz']==f and m['C1409_nF']==ff*1e3] if not fixed else []
            rows.append(dict(C1409_nF=ff*1000,controller_Hz=f,delay_cycles=delay,nominal_fixed=fixed,
                cases=len(a),below_guard=sum(not r['meets_45deg_6dB'] for r in a),
                nonpositive=sum(r['negative_margin'] for r in a),
                min_deg=min(r['phase_margin_deg'] for r in a),
                min_dB=min((r['gain_margin_dB'] for r in a if r['gain_margin_dB'] is not None),default=None),
                max_Hz=max(r['worst_cross_Hz'] for r in a),undelayed_step_count=len(b),
                undelayed_min_mV=min((r['raw_guard_mV'] for r in b),default=None)))
    table(folder/'C1409.csv',rows)
    brief=[]
    for ff in FF:
        a=[r for r in rows if r['C1409_nF']==ff*1e3]
        stepset=[r for r in cases if r['C1409_nF']==ff*1e3]
        def score(fixed):
            s=[r for r in a if r['nominal_fixed']==fixed]
            key='fixed' if fixed else 'scaled'
            return {key+'_'+k:sum(r[k] for r in s) for k in ('cases','below_guard','nonpositive')}
        brief.append(dict(nF=ff*1e3,**score(False),**score(True),steps=len(stepset),
            voltage_miss=sum(r['raw_guard_mV']<0 for r in stepset),
            under_5mV=sum(not r['with_5mV_reserve'] for r in stepset),
            min_mV=min(r['raw_guard_mV'] for r in stepset)))
    table(folder/'C1409-options.csv',brief)
    print('C1409 options',len(brief),'hypothetical controllers',sum(r['cases'] for r in rows),'steps',len(cases))
if __name__=='__main__':screen()
