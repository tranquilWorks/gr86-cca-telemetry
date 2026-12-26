"""Rising and falling switch-current edges at the excitation input.

Trapezoidal switching exposure with continuous inductor current. Preserve
the charge of the buck loading pulse. The additional equal switching
energy packets are pressure cases only. They do not describe measured
silicon. An optional third bypass is an ideal-location comparison.
"""
from pathlib import Path
from itertools import product
import sys,csv,math
from inlet import HERE,require
from run_filter import consume
from sensor_line import read,Network,coefficients,BANK,RC
from sensor_aperture import peak,conduction


def wave(c,ff,v0,L,scale,loss,nsec,frequency=None):
    hit=peak(c,ff,v0,400.,.70,L,'pulsed')
    cond=conduction(hit,scale)
    io=hit['output_A']
    vo=hit['V']
    d=cond['ratio']
    hz=cond['rate']if frequency is None else frequency
    start=nsec*.001
    period=1./hz
    idle=(1.-d)*period-start
    on=d*period-start
    require(min(on,idle)>0.,'edge overlap')
    delta=(4.65-vo)*d/(2.*L*hz)
    q=loss*.001/(2.*4.65*start)
    high=io+delta+.005
    low=io-delta+.005
    waveform=((start,.005+q,low+q),(on,low,high),
              (start,high+q,.005+q),(idle,.005,.005))
    # Additional charge is a flat overlay on each shoulder. For nonzero
    # energy, use bounded triangular packets instead of artificial steps.
    if q:
        waveform=((start*.5,.005,.5*(.005+low)+2*q),(start*.5,.5*(.005+low)+2*q,low),
             (on,low,high),(start*.5,high,.5*(.005+high)+2*q),(start*.5,.5*(.005+high)+2*q,.005),
             (idle,.005,.005))
    avg,rolling=moving(waveform)
    require(abs(avg-(.005+io*d+loss*.001*hz/4.65))<1.e-9,'charge conservation')
    return dict(C_uF=c,ff_nF=1000.*ff,residual=v0,L=L,fet_scale=scale,output_A=io,
       output_V=vo,frequency_MHz=hz,duty=d,energy_nJ=loss,edge_ns=nsec,cycle_A=avg,
       moving_A=rolling,window_ok=max(avg,rolling)<=.48),waveform


def moving(pieces):
    # Clip the 1 us integral against piece boundaries. Between any two
    # boundaries, dQ/dt = i(t+1)-i(t) is affine. Test both ends and its root.
    edges=[0.]
    period=sum(w[0]for w in pieces)
    charge=sum(t*.5*(a+b)for t,a,b in pieces)
    for t,_,_ in pieces:edges.append(edges[-1]+t)
    def at(time):
        n=math.floor(time/period)
        time-=n*period
        q=n*charge
        for t,a,b in pieces:
            if time<=t:
                i=a+(b-a)*time/t
                return q+time*.5*(a+i),i
            q+=.5*t*(a+b)
            time-=t
        require(abs(time)<1.e-8,'phase range')
        return q,pieces[-1][2]
    def kernel(x):
        q,i=at(x)
        t,k=at(x+1.)
        return t-q,k-i
    grid=sorted(set(edges+[(t-1.)%period for t in edges]))
    upper=charge/period
    for lo,hi in zip(grid,grid[1:]):
        a,b=kernel(lo)
        x,y=kernel(hi)
        upper=max(upper,a,x)
        if b>0.>y and hi-lo>1.e-12:
            upper=max(upper,kernel(lo+(hi-lo)*b/(b-y))[0])
    return charge/period,upper


POSITIONS=((173.,.2068,.35),(173.,.23324,.35),(173.,.26166,.35),(110.,.22,0.))
BANKS=(BANK[0],BANK[1],BANK[4])
LOCAL=(None,(.035,.02,.50),(.10,.02,1.))
SCALES=(('structural',RC[0]),('direct',RC[1]),('split',RC[2]),('penalty',RC[3]))
EDGES=(2.,5.,10.,20.,50.)
LEVELS=((1.20,1.,0.),(.70,1.25,0.),(1.20,1.,30.),(1.20,1.,75.))


def coupled():
    c=coefficients(read('matrix'),'fine')
    cache={}
    for pos,level,e in product(POSITIONS,LEVELS,EDGES):
        cache[pos,level,e]=wave(*pos,*level,e)
    for caps,helper,(name,res)in product(BANKS,LOCAL,SCALES):
        net=Network(c,caps,res,name,helper)
        for p in cache.values():
            q,s=p
            state=net.step(s,True)
            yield dict(**q,C1408=caps[0],C1402=caps[1],case=name,ESR=res[0],ESL=res[1],
               extra_uF=helper[0]if helper else 0.,extra_ESL=helper[2]if helper else 0.,
               **state,within_4p68=state['low']>=4.68,within_2p0=state['low']>=2.)


def check():
    with (HERE/'sensor-edge-HOLD.csv').open()as f:rows=list(csv.DictReader(f))
    keys=set()
    for q in rows:
        x=lambda n:float(q[n])
        pos=x('C_uF'),round(.001*x('ff_nF'),6),x('residual')
        level=x('L'),x('fet_scale'),x('energy_nJ')
        caps=x('C1408'),x('C1402')
        case=q['case'],(x('ESR'),x('ESL'))
        side=x('extra_uF')
        keys.add((pos,level,caps,case,side,x('edge_ns')))
        require(pos in POSITIONS and level in LEVELS and caps in BANKS and case in SCALES and
                side in (0.,.035,.1)and x('edge_ns')in EDGES,'edge key')
        target=.005+x('output_A')*x('duty')+x('energy_nJ')*.001*x('frequency_MHz')/4.65
        require(abs(x('cycle_A')-target)<1.e-7 and x('moving_A')>=x('cycle_A')and
            q['within_4p68']==str(x('low')>=4.68)and q['within_2p0']==str(x('low')>=2.)
            and q['window_ok']==str(x('moving_A')<=.480)and
            abs((x('high')-x('low')-.26)*1000.-x('ripple_mV'))<.00016,'edge charge')
    require(len(keys)==len(rows)==2880 and
         all(any(q[k]==z for q in rows)for k,z in product(('within_4p68','window_ok'),('True','False'))),
         'switch edge sensitivity')
    print('Excitation edges',len(rows),'of which',sum(q['within_4p68']=='False'for q in rows),
       'outside the 4.68 V screen. Raw edges are model-dependent.')


if __name__=='__main__':
    require(sys.argv[1:]in([],['--write']),'usage')
    consume('edge',list(coupled()),'--write'in sys.argv)
    check()
