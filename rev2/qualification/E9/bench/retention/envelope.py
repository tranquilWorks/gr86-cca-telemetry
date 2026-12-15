"""Conservative RC screening bounds, SI units. No silicon or leakage guarantee."""
import csv,math,itertools
from pathlib import Path
from xml.etree import ElementTree
here=Path(__file__).resolve().parent
parts={x.get('ref'):x.findtext('value') for x in ElementTree.parse(here/'nets.xml').findall('./components/comp')}
assert [parts[r] for r in ('U1','U2','U3','C1','C2')]==['LM66100DCKR']*3+['2200u 6V3','330m 3V6']
rf,rs,rh=(int(parts[r].split('R')[0]) for r in ('R1','R2','R3'))
assert (rf,rs,rh)==(150,220,100)
def charge(v,t,c,r,i,start=0):
    target=v-r*i
    return max(0,target+(start-target)*math.exp(-t/(c*r)))
def trial(v,f,s,ef,es,total,tol,delay):
    # Ignore favorable internal 470 ohm path entirely. Full drain budget on
    # each independent path during charge. Allow 20 mV feed path loss.
    i=total*1e-6
    a,b,h=[r*tol+.25 for r in (rf,rs,rh)]
    rail=v-.02
    fast=charge(rail,2-delay,f,a+ef,i)
    short=fast-i*(10/f+ef)
    slow=charge(rail,600-delay,s,b+es,i)
    # No credit for C1 energy. Reserve maximum CE differential, 1 ms
    # assumed handover latency and full discharge path losses simultaneously.
    loss=.250+i*(.001/f+es+h+ef)
    long=slow-i*1800/s-loss
    full=charge(rail,600-delay,f,a+ef,i)-i*ef
    # Both can supply the load when the other is depleted. For the
    # handover bound the fast stage must start at least as high as STORE.
    assert full>=slow-.01
    # Worst initial branch current under an ideal step, without ESR credit.
    peak=v/(rf*tol)+v/(rs*tol)+v/470
    return [max(0,short),max(0,long),1000*peak,short>=2 and long>=2 and v<=3.6]
def write(name,head,rows):
    with (here/name).open('w',newline='') as f:
        w=csv.writer(f)
        w.writerow(head.split())
        for row in rows:w.writerow([round(x,8) if isinstance(x,float) else x for x in row])
def main():
    rows=[]
    for vs in itertools.product([3.15,3.30,3.465],[.0022*k for k in (.8*.7,1,1.2)],
                                [.33*k for k in (.8*.7,1,1.8)],[.2,5],[50,200],
                                [28,75,100,150,300],[.99,1.01],[0,.2]):
        rows.append([*vs,*trial(*vs)])
    write('corners.csv','rail_V fast_F slow_F fast_ESR slow_ESR combined_uA R_scale delay_s first_V long_V peak_mA both',rows)
    for u in [28,75,100,150,300]:
        r=[a for a in rows if a[5]==u]
        print(u,'uA',sum(a[-1] for a in r),'of',len(r),'minimum first/long',*(round(min(a[j] for a in r),5) for j in [-4,-3]))
    assert all(a[-1] for a in rows if a[5]<=75)
    assert not any(a[-1] for a in rows if a[5]==300 and a[2]<.19)
    print('Peak mA excluding normal GNSS load',round(max(a[-2] for a in rows),4))
    repeat=[]
    for v,f,s,ef,es,u,tol,delay in [r[:8] for r in rows if r[5]==75]:
        vf=vs=0
        i=u*1e-6
        for n in range(1,6):
            vf=charge(v-.02,2-delay,f,ef+rf*tol+.25,i,vf)
            vs=charge(v-.02,2-delay,s,es+rs*tol+.25,i,vs)
            vf=max(0,vf-10*i/f)
            vs=max(0,vs-10*i/s)
            repeat.append([v,f,s,ef,es,u,tol,delay,n,vf-ef*i,vs])
    assert all(x[-2]>2 for x in repeat)
    write('repeated.csv','rail_V fast_F slow_F fast_ESR slow_ESR combined_uA R_scale delay_s cycle fast_V slow_V',repeat)
    print(len(repeat),'repeated interruption checks, minimum',round(min(r[-2] for r in repeat),5))
    accepted=[]
    for u in range(1,301):
        if all(trial(*a[:5],u,*a[6:8])[-1] for a in rows if a[5]==75):accepted.append(u)
    print('Largest all-corner combined current, 1 uA resolution',max(accepted))
if __name__=='__main__':main()
