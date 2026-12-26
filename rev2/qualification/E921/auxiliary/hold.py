"""Check the assembled two-port GNSS pack directly. All numbers in SI except column labels."""
import csv,io,math,os,re,sys,subprocess,tempfile
from pathlib import Path
from xml.etree import ElementTree
from itertools import product

P=Path(__file__).resolve().parent
E=P.parent
B=E.with_name('E920')/'auxiliary'
PACK=(.2961,.423,.47,.611,.7943)
if not __debug__:raise SystemExit('assertions required')


def native():
    tree=ElementTree.parse(E/'checks/native.xml')
    pins={x.get('ref')+'.'+x.get('pin'):n.get('name') for n in tree.findall('nets/net') for x in n}
    for net,line in [('/GPS/GPS_STORE','C407.1 R413.2 R412.1'),('/GPS/VBACKUP','C406.1 R412.2 U401.4'),
                     ('GPS_CHARGE_3V6','C409.1 R414.1 R413.1 U405.5'),('GPS_EN','R416.1 U405.3 U406.4')]:
        assert {k for k in pins if pins[k]==net}==set(line.split())
    assert all(pins[k]=='GND' for k in 'C407.2 C406.2 R414.2 C409.2 U405.2 U401.3 U401.8 U401.12 U401.19'.split())
    values={x.get('ref'):x.findtext("fields/field[@name='MPN']") for x in tree.findall('components/comp')}
    for r,part in zip('U405 U401 C407 R412 R413 R414'.split(),('TPS70936DBVR','PA1616D','PHV-5R4V474-R',
                 'CRCW0603330RFKEA','RC1206FR-07180RL','TNPW08051M00BEEA')):
        assert values[r]==part
    assert .47*.9*.7>=PACK[0]-1e-12 and .47*1.3**2<=PACK[-1]+1e-12


def final(c,v=3.42,r=189,e=.8,rpin=340.89,rx=45,leak=150,board=10,on=298,off=1800.025,start=0):
    # Deliberately charge through R413 + ESR even for external drains.
    load=(rx+leak+board)*1e-6
    goal=v-load*(r+e)
    store=start+(goal-start)*(-math.expm1(-on/(c*(r+e))))
    return store-load*(off/c+e)-rx*1e-6*rpin


def threshold(lo,hi,fn):
    assert fn(lo)>0 and fn(hi)<0
    for _ in range(60):
        mid=(lo+hi)/2
        if fn(mid)>0:lo=mid
        else:hi=mid
    return lo


def independent(rows):
    # Real R414 (low), capacitive R412 outlet and local C409 leg.
    # A constant 6 uA extra local sink + the 990 kΩ bleeder consume
    # <10 uA total at 3.78 V. No internal battery feed. C407 leakage
    # drawn internally, VBACKUP load external, common ground.
    deck=['GNSS discharge sentinel E921','Vbus rail 0 3.42',
          'Vctl enable 0 PWL(0 1 298 1 298.000001 0 2100 0)',
          '.model contact sw(Ron=0.001 Roff=1e14 Vt=.5 Vh=.01)',
          '.options reltol=1e-7 abstol=1e-12 method=gear']
    for i,(c,rx,leak) in enumerate(rows):
        deck.extend([f'S{i} rail a{i} enable 0 contact',f'C409{i} a{i} 0 7.332u ic=0',
                  f'R414{i} a{i} 0 990k',f'Ioff{i} a{i} 0 6u',f'R413{i} a{i} s{i} 189',
                  f'Rpin{i} s{i} p{i} 340.89',f'C406{i} p{i} 0 .156u ic=0',f'Ipin{i} p{i} 0 {rx}u',
                  f'Resr{i} s{i} c{i} .8',f'C407{i} c{i} 0 {c} ic=0',f'Icap{i} c{i} 0 {leak}u',
                  f'.meas tran v{i} find v(p{i}) at=2098.025',f'.meas tran m{i} min v(p{i}) from=298 to=2098.025',
                  f'.meas tran a{i} max v(p{i}) from=298 to=2098.025'])
    deck.extend(['.tran .1 2098.025 0 .1 uic','.end',''])
    with tempfile.TemporaryDirectory() as work:
        fn=Path(work)/'track.cir'
        fn.write_text('\n'.join(deck))
        p=subprocess.run([os.getenv('NGSPICE','ngspice'),'-n','-b',fn],cwd=work,capture_output=True,text=True,check=True)
        assert not re.search('aborted|failed|fatal',p.stdout+p.stderr,re.I),(p.stdout+p.stderr)[-750:]
        got={key:float(x) for key,x in re.findall(r'^([vma]\d+)\s*=\s*([0-9.e+-]+)',p.stdout,re.M)}
        assert len(got)==3*len(rows),p.stdout[-600:]
        return got


def main():
    native()
    # Recompute every earlier corner from unrounded arithmetic.
    prior=[]
    for table in ('retention','r414-retention'):
        rows=list(csv.DictReader((B/f'{table}-HOLD.csv').open()))
        for a in rows:
            c,v,r,e,leak,b,rx,on,off,pin=[float(a[k]) for k in (
                'C_F feed_V charge_ohm ESR_ohm leak_uA parasitic_uA receiver_uA powered_s off_s pin_ohm'.split())]
            computed=final(c,v,r,e,pin,rx,leak,b,on-2,off)
            assert abs(computed-float(a['pin_after_V']))<=1e-8
            prior.append(computed)
    assert len(prior)==1620
    minv=min(final(c) for c in (PACK[0],PACK[-1]))
    assert abs(min(prior)-minv)<1.e-8 and 2.1025<minv<2.1026
    # V(x) = Vinf*(1-exp(-k*x)) - I*t*x - drop, x=1/C.
    # Negative second derivative, hence extrema for the minimum are at endpoints.
    assert min(final(c) for c in PACK)==minv
    sets=list(product((PACK[0],PACK[-1]),(18,45,55),(13,150,165)))
    samples=independent(sets)
    out=io.StringIO()
    w=csv.writer(out,lineterminator='\n')
    w.writerow('C_F receiver_uA pack_uA in_budget analytic_V SPICE_end_V SPICE_min_V SPICE_max_V reserve_mV'.split())
    fmt=lambda x:f'{x:.8f}'
    for i,(cap,rx,leak) in enumerate(sets):
        low=final(cap,rx=rx,leak=leak)
        value,minimum,high=[samples[k+str(i)] for k in 'vma']
        assert low<=minimum<=value+1e-6 and high<=3.42,(i,low,minimum,value,high)
        if rx<=45 and leak<=150:assert minimum>2.05
        w.writerow([cap,rx,leak,int(rx<=45 and leak<=150),*map(fmt,(low,value,minimum,high,(low-2.05)*1e3))])
    assert samples['v5']<2.05 and samples['v4']>2.05
    fn=P/'retention-HOLD.csv'
    if sys.argv[1:]==['--write']:fn.write_text(out.getvalue())
    else:assert fn.read_text()==out.getvalue()
    cap=min(PACK)
    extra=threshold(150,200,lambda x:final(cap,leak=x)-2.05)-150
    receiver=threshold(45,60,lambda x:final(cap,rx=x)-2.05)
    blank=threshold(0,200,lambda x:final(cap,on=298-x)-2.05)
    low=threshold(.1,.9,lambda x:final(.4-x*.2)-2.05)
    assert 8.37<extra<8.39 and 52<receiver<53 and 79<blank<80
    assert final(cap,on=218)<2.05 and final(cap,on=219)>2.05
    # Repeated cranking cannot assume a fresh pack, or a fresh 298 s
    # of charge. Propagate state monotonically to the first miss.
    def repeats(on,off):
        store=0
        for i in range(101):
            t=298 if not i else max(0,on-2)
            v=final(cap,start=store,on=t,off=off)
            if v<2.05:return i
            store=v+45e-6*340.89+205e-6*.8
        return None
    assert repeats(300,1800.025) is None and repeats(60,1800.025)==1
    print('PASS 1620 retained cases and 18 SPICE, including negative controls')
    print(f'GNSS lower reserve {(minv-2.05)*1e3:.6f} mV, extra leakage {extra:.6f} uA OR '
          f'receiver ceiling {receiver:.6f} uA. Minimum C {.4-low*.2:.8f} F. Required charge {298-blank:.6f} s.')
    print('Full charge + 100 outages pass. 60 s recharge misses on the next outage.')


if __name__=='__main__':main()
