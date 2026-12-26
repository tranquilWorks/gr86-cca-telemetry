"""Independent readback of the retained E920 regulator windows under E921.
Keep the margins for the conditional screens distinct from the adverse rows.
No credit for unchanged geometry without the independent native copper delta.
"""
from pathlib import Path
from math import isfinite,fsum
import csv,io,json,sys

P=Path(__file__).resolve().parent
E=P.parent
B=E.with_name('E920')
def records(rel):
    with (B/(rel+'-HOLD.csv')).open() as f:return list(csv.DictReader(f))

def installed(f,r):
    def x(k):return float(r[k])
    if f in ('launch','tps'):
        if f=='tps' and (not 570<=x('pwm')<=1090 or r['style'] in {'aggressive','excess'}):return False
        return (r['contact_installed']=='True' and .1<=x('host_ms')<=35 and x('dwell_ms')>=20 and
                x('t90_ms')<=75.72640001 and x('expected_rush_mA')<=34.632*3.46/6.627+1e-6)
    if f=='storage':return x('ye')<=.080 and not x('additional_3V3_mA')
    if f=='shape':return r['scope'] in ('1900 x2','2300 x2')
    if f=='recovery':return x('dump_ohm')!=5.15
    if f=='ft':return r['profile']!='ftPeak'
    return f=='mix'

def assess():
    out=[]
    def bound(test,screen,vals,limit,unit,minimum=False):
        vals=list(map(float,vals))
        assert vals and all(map(isfinite,vals))
        extreme=(min if minimum else max)(vals)
        signed=(extreme-limit) if minimum else (limit-extreme)
        out.append((test,screen,len(vals),sum(x<limit if minimum else x>limit for x in vals),
                    extreme,limit,unit,signed,'floor' if minimum else 'ceiling'))
        return signed
    prod=[]
    for prefix in ('pwm-','pwm80-'):
        for f,n in zip(('launch','storage','tps','mix','recovery','shape','ft'),(110,128,230,112,80,96,40)):
            allr=records('buck/'+prefix+f)
            q=[r for r in allr if installed(f,r)]
            assert len(q)==n,(prefix,f,len(q))
            prod+=q
            if f in ('ft','shape'):
                bound(prefix+f,'forced front', (1000*float(r['inclusive128_A']) for r in allr if r not in q),930,'mA')
    assert len(prod)==1592
    for r in prod:
        v=lambda k:float(r[k])
        # The 10 mA is already injected on the load side in switched.cpp.
        # Extra shunt term is the divider and is under 0.5 mA.
        assert v('currentError')==.010 and 0<v('inclusive128_A')-v('raw128_A')<.0005
        assert abs(930-1000*v('inclusive128_A')-v('shunt_spare_mA'))<.00002
        assert abs(1250-1000*v('IL_high_A')-v('winding_spare_mA'))<.00002
        assert all(v(x)<=v('inclusive128_A')+1e-6 for x in ('cycle128_A','sd128_A','write128_A'))
    for k,lim in [('raw128_A',930),('inclusive128_A',930),('cycle128_A',930),('sd128_A',930),
                  ('write128_A',930),('IL_high_A',1250)]:
        assert bound(k,'conditional',(1000*float(r[k]) for r in prod),lim,'mA')>0
    for k,lim,unit in [('minimum_guard_mV',0,'mV'),('minimum_effective_off_spare_ns',0,'ns'),
                       ('demand_minX',4.87,'V'),('demand_minY',4.70,'V')]:
        assert bound(k,'conditional',(r[k] for r in prod),lim,unit,True)>0
    q=[r for r in records('buck/independent-R128') if
       [float(r[k]) for k in ('T-X_mOhm','X_uF','P_uF','VIN','ns')]==[22,16.44,28,16,5]]
    assert len(q)==1
    assert bound('22 mOhm','retired',(r['core_incl'] for r in q),930,'mA')<0
    assert bound('22 mOhm write','retired',(r['write_incl'] for r in q),930,'mA')>0
    family={}
    for name,n in [('ac',4264),('step',8688)]:
        tab=records('auxiliary/extended-'+name)
        assert sum(int(r['count']) for r in tab if r['required']=='True')==n
        assert all(int(r['misses'])==0 for r in tab if r['required']=='True')
        family[name]=records('auxiliary/extended-'+name+'-extrema')
        assert all(r['required']=='True' for r in family[name])
    for field,minimum,unit in [('phase_margin_deg',45,'deg'),('gain_margin_dB',6,'dB')]:
        assert bound(field,'AC extrema',(r[field] for r in family['ac']),minimum,unit,True)>0
    for s,edge in [('lo','low'),('hi','high')]:
        margins=[]
        for r in family['step']:
            v=[float(r[t+s]) for t in ('source_','pre','post','c156','c157','c179')]
            m=((min(v)-3.25) if s=='lo' else (3.46-max(v)))*1000-5
            assert abs(m-float(r[edge+'_mV']))<1e-5
            margins.append(m)
        assert bound(edge,'step extrema after 5 mV',margins,0,'mV',True)>0
        assert bound(edge,'pickup after 5 mV',(((float(r['picklo'])-3.25) if s=='lo' else
                   (3.46-float(r['pickhi'])))*1000-5 for r in family['step']),0,'mV',True)>0
        for severe in (False,True):
            q=[r for r in records('auxiliary/remote-partition') if (r['trial']=='severe')==severe]
            assert (bound(edge,'severe' if severe else 'redistributed',
                          (r[edge+'_mV'] for r in q),0,'mV',True)<0)==severe
    q=[r for r in records('auxiliary/shutdown') if r['topology']=='two-life']
    assert len(q)==8
    for f in ('logic4p2_V','logic_max_V','SD140_V','SD140_to560max_V'):
        assert bound(f,'two shunts',(r[f] for r in q),.30,'V')>0
    assert bound('early restart 80 ms','early',(r['logic80_max_V'] for r in q),.1,'V')<0
    assert bound('socket wait 150 ms','separate off',(r['logic150_max_V'] for r in q),.1,'V')>0
    # Geometry-independent paired small-signal and charge counterexample.
    # No inference from nameplate or squared application of temperature.
    pn='MCAST32MSB7226KPNA01'
    parts=json.loads((E/'parts.json').read_bytes())
    assert {k for k,v in parts.items() if v.get('MPN')==pn}=={
        'C151','C155','C156','C157','C175','C179','C201','C204','C408','C411','C803'}
    spectrum=records('experiments/bias')
    curves={}
    for r in spectrum:
        if r['MPN']==pn and int(r['Hz'])<=100000 and float(r['V'])<=3.46:
            curves.setdefault((int(r['degC']),int(r['Hz'])),[]).append((float(r['V']),float(r['series_uF'])))
    assert len(curves)==42
    q=[r for r in records('experiments/bias-floor') if r['age']=='0.9' and
       r['small']=='0.95' and r['k801']=='1' and r['local47']==r['remote47']=='0']
    assert len(q)==42
    for j,(k,limit) in enumerate([('local_uF',53),('remote_uF',38),('switched_uF',12)]):
        def compute(r):
            c=max(curves[int(r['degC']),int(r['Hz'])])[1]*.9*.9
            other=.80*.85*.90*.95
            a=(4*c+.10*other,2*c+6.4*other+float(r['adjacent_uF']),c+.1*other)[j]
            assert abs(a-float(r[k]))<1e-6
            return a
        for label,trim in (('all temperatures',q),('-40 C 1 kHz',[r for r in q if r['degC']=='-40' and r['Hz']=='1000'])):
            assert bound(k,label,map(compute,trim),limit,'uF',True)<0
    for case in ('reference','initial-and-temperature','upper-stress'):
        q=[r for r in records('experiments/bias-ramp') if r['total47']=='0' and
           r['scenario']==case and r['rise_ms']=='1.5']
        assert len(q)==42
        for r in q:
            curve=sorted(curves[int(r['degC']),int(r['Hz'])])
            assert len(curve)==8 and curve[0][0]==0 and curve[-1][0]==3.46
            if case=='reference':
                # Independent nodal integration weights from the two
                # surrounding voltage intervals for each C sample.
                qv=fsum((6*1.10*c+15.6+11.871834)*
                        (curve[min(i+1,7)][0]-curve[max(0,i-1)][0])/2 for i,(_,c) in enumerate(curve))
            else:
                qv=(142*(1.265 if case.startswith('initial') else 1.56)+11.871834)*3.46
            assert abs(qv-float(r['charge_uC']))<.00001
        bound('Q/V',case,(float(r['charge_uC'])/3.46 for r in q),235,'uF')
        bound('peak dQ/dV',case,(r['peak_uF'] for r in q),235,'uF')
        bound('startup 1.5 ms',case,(1000*float(r['peak_A']) for r in q),930,'mA')
    alt=[r for r in records('experiments/bias-ramp') if r['total47']=='2' and
         r['scenario']=='upper-stress' and r['rise_ms']=='1.5']
    assert bound('two 47 uF','not fitted',(1000*float(r['peak_A']) for r in alt),930,'mA')<0
    return out

if __name__=='__main__':
    if not __debug__ or sys.argv[1:] not in ([],['--write']):raise SystemExit('assertions required')
    f=P/'rails-HOLD.csv'
    buf=io.StringIO()
    w=csv.writer(buf,lineterminator='\n')
    w.writerow('test,window,n,miss,extreme,limit,unit,spare,sense'.split(','))
    for row in assess():w.writerow([format(x,'.10g') if type(x) is float else x for x in row])
    if sys.argv[1:]:f.write_text(buf.getvalue())
    assert f.read_text()==buf.getvalue()
    print('1,592 selected primary records, 4,264 AC and 8,688 step cases represented, 42 curves. Conditional only.')
