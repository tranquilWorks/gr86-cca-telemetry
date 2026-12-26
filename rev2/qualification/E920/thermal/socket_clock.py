"""U806 and clock path heat sources. SI, CL and contact remain measured gates."""
from itertools import product
from common import require
from loads import profiles

# R807 and R822 have independent signs. The 22 ohm alternative and ordinary
# 100 mW clamp are negative controls. ±3.3% includes board and lifetime.
def cases():
    for res,rate,C,scale,ron,temp,upper,fault in product(
            (22.,47.),(10.05,20.1),(40.,50.),(.967,1.033),(0.,3.,16.,32.),
            (85.,125.),(.10,.33),('normal','overlap','held','source-ground')):
        v=3.46
        source=res*scale
        clamp=150.*(2.-scale)
        watts=.10*min(1.,(155.-temp)/85.)
        climit=upper*min(1.,(155.-temp)/85.)
        # Full CV² dissipated per high/low pair. No source resistance
        # or driver loss credited. CL must include both switched terminals.
        charge=v**2*C*1.e-12*rate*1.e6
        switch=charge*ron/(source+ron)+v*.000050
        host=charge*source/(source+ron)
        through=v/(source+ron)
        # Clamp receives 1.01 pF from a switching neighbor at every edge.
        # Add disconnection energy and a full 80 ns overlap against
        # an ideal 3.46 V source. Re-entry cannot be periodic at this
        # rate in normal firmware. Test fast chatter independently.
        edges=1000. if fault=='normal'else 5.e5
        coupled=1.01e-12*v*v*rate*1.e6
        sink=coupled+edges*(.5*C*1.e-12*v*v+80.e-9*v*v/clamp)
        if fault=='held':
            sink=v*v/clamp
            switch=ron*(v/(ron+clamp))**2+v*.000050
            through=v/(ron+clamp)
            host=0.
        if fault=='source-ground':
            host=v*v/source
            through=v/source
            sink=switch=0.
        selected=(res==47. and C<=40. and ron<=16. and upper==.33 and fault=='normal')
        yield dict(R807_ohm=res,R807_factor=scale,R822_ohm=clamp,R822_P70_W=upper,
            switch_ohm=ron,CL_pF=C,f_MHz=rate,ambient_C=temp,state=fault,selected=selected,
            R807_mW=host*1000.,U806_mW=switch*1000.,R822_mW=sink*1000.,
            U806_thetaJA_proxy_K=switch*179.9,
            abs_current_spare_mA=120.-through*1.e3 if fault!='source-ground'else'',
            R807_spare_mW=(watts-host)*1.e3,R822_spare_mW=(climit-sink)*1.e3,
            scope='measure waveform, dissipation, temperature and power sequence')


def check(rows):
    selected=[r for r in rows if r['selected']]
    require(len(rows)==1024 and len(selected)==24,'socket clock coverage')
    power=dict(profiles())['fitted']
    for ref in ('R807','U806','R822'):
        require(max(r[ref+'_mW']for r in selected)<=power[ref]*1.e3,'clock allocation '+ref)
    require(all(min(q[k]for k in ('R807_spare_mW','R822_spare_mW','abs_current_spare_mA'))>0.
                for q in selected),'clock limits')
    require(any(r['R807_ohm']==22. and r['state']=='normal'and r['abs_current_spare_mA']<0. for r in rows),
            'source current refusal')
    for power,ok in ((.10,False),(.33,True)):
        hot=[q for q in rows if q['state']=='held'and q['ambient_C']==125 and q['R822_P70_W']==power]
        require(hot and all((r['R822_spare_mW']>=0.)==ok for r in hot),'clamp grade')
    require(any(q['R807_ohm']==47 and q['state']=='source-ground'and q['R807_spare_mW']<0.
                for q in rows),'shorted host')
