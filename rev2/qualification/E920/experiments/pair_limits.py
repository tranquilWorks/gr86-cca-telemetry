"""Hot mounted resistance limits, without collapsing returns into a single ideal node."""
from itertools import product
import csv
import math
import io
from ten_stage import HERE


def read(name):
    with name.open(newline='') as h:
        return list(csv.DictReader(h))


def triage(tag,width,label,rows):
    pos=[r for r in rows if r['trial']==tag and float(r['width'])==width and
         r['case']==label and r['net']!='GND']
    neg=[r for r in rows if r['trial']==tag and float(r['width'])==width and r['net']=='GND']
    ports={(r['port1'],r['port2']):float(r['mOhm']) for r in pos}
    pair=tag=='paired'
    assert len(ports)==len(pos)==(135 if pair else 109)
    for (a,b),v in ports.items():
        assert math.isclose(ports[b,a],v,abs_tol=6.e-6)
    hp={a:max(float(r['mOhm']) for r in neg if r['port1']==a==r['port2'])
         for a in {r['port1'] for r in neg}}
    assert len(hp)==(13 if pair else 11) and len(neg)==2*len(hp)**2
    def d(a):return ports[a,a]
    def delta(a,b):return d(a)+d(b)-2*ports[a,b]
    def ret(a,b):
        h=[float(r['between_mOhm']) for r in neg if r['port1']==a and r['port2']==b]
        assert len(h)==2
        return max(h)
    def limit(name,value,lo,hi,family='copper'):
        assert math.isfinite(value)
        return dict(trial=tag,width=width,case=label,group=family,path=name,
            mOhm=format(value,'.10g'),min_mOhm=lo,max_mOhm=hi,
            spare_mOhm=format(min(value-lo,hi-value),'.10g'),within=lo<=value<=hi,
            status='HOLD')
    vin=max(('U151.1','U151.2','U151.16'),key=d)
    yield limit('X to GPS',d('R401.1')+d('U403.1'),0,55.5)
    yield limit('X to sensor',d('U1401.12'),10,110)
    yield limit('X mutual',ports['R151.1','R401.1'],0,1.5)
    yield limit('C162',delta(vin,'C162.1')+hp['C162.2'],0,20)
    route=delta(vin,'C175.1')+d('R176.1')+hp['R176.2']
    for device in (31.02,34.98,55.,59.):
        yield limit('C175 '+str(device),route+device,35,65,'pressure' if device==59 else 'mounted')
    # Preserve the existing path allowance. The separate film and
    # qualification tests are still needed on the resistor itself.
    for p in ('C408','C411','U405')+(('C412',) if pair else ()):
        r=d('R415.1')+d(p+'.1')+hp[p+'.2']
        yield limit('R415 route to '+p,r,0,136)
        yield limit('R415 to '+p+' plus 80 joints',3300*1.08+r+80,3000,3700,'mounted')
    q=delta('C408.1','C411.1')+hp['C408.2']+hp['C411.2']
    yield limit('C411 feed and distal return',q,0,60)
    # Conservative two-terminal U405.2 to C409.2 return is recorded
    # separately as well. This estimate uses the full observed self
    # terms, rather than subtracting a possibly beneficial mutual.
    yield limit('C409 portion of 200',d('C409.1')+hp['U405.2']+hp['C409.2'],0,200,'allowance')
    yield limit('C409 via mutual',d('C409.1')+ret('U405.2','C409.2'),0,200,'diagnostic')
    for n in ('C151',)+(('C184',) if pair else ()):
        yield limit(n+' portion of 120',delta(vin,n+'.1')+hp[n+'.2'],0,120,'allowance')
    if pair:
        yield limit('C412 portion of 120',delta('U405.1','C412.1')+hp['U405.2']+hp['C412.2'],
                      0,120,'allowance')


def encoded(rows):
    s=io.StringIO()
    writer=csv.DictWriter(s,list(rows[0]),lineterminator='\n')
    writer.writeheader()
    writer.writerows(rows)
    return s.getvalue().encode()


def test():
    output=[]
    for tag,size in [('mixed',1138),('paired',1486),('precision',1138)]:
        r=read(HERE/(tag+'-paths-HOLD.csv'))
        assert len(r)==size
        for w,k in product((.80,.90),('hot','fine','shift')):
            output.extend(triage(tag,w,k,r))
    bad=[r for r in output if not r['within']]
    assert len(output)==348 and len(bad)==18
    assert {r['path'] for r in bad}=={'C175 59.0'}
    assert -3.14<min(float(r['spare_mOhm']) for r in bad)<-3.12
    for name,lo,hi in [('X to GPS',46.,46.2),('R415 route to U405',29.,29.5),
                       ('C162',19.,19.3),('C409 portion of 200',12.,13.)]:
        assert lo<max(float(r['mOhm']) for r in output if r['path']==name)<hi
    print('Hot terminal paths',len(output),'outside',len(bad),'at 59 mOhm. Keep all pressure tests.')
    return output


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Enable assertions')
    out=test()
    assert encoded(out)==(HERE/'pair-limits-HOLD.csv').read_bytes()
