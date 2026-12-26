"""Finite-edge pulse check on the *unchanged* candidate high-frequency path."""
from plant import BASE,launch,root
from itertools import product
from functools import lru_cache
import csv,sys
sys.path.insert(0,str(BASE/'hf_study'))
import solve as hf
from inlet import require


@lru_cache(None)
def pressure(ff,vf,residual,inductance,width,carrier,energy):
    ramp=launch(ff,start=residual)
    # Sample the end of the slew or the passive-diode boundary, whichever
    # is earlier. Subtract a tiny time to retain the passive state.
    when=400.
    if ramp(when)[0]>=1.2:
        when=root(lambda t:ramp(t)[0]-1.2,0.,400.)-1.e-8
    v,i,_=ramp(when)
    up=4.65-v-vf-.110*i
    down=v+.030*i+2.*vf
    duty=down/(up+down)
    f=carrier or 2.+duty
    w=width*.001
    on=duty/f-w
    idle=(1.-duty)/f-w
    half=up*duty/(2.*inductance*f)
    require(v<1.2 and min(on,idle,i-half)>0.,'CCM endpoints')
    h=energy*.001/(4.65*w)
    bot=.005
    lo,hi=i-half+bot,i+half+bot
    left,right=(bot+lo)/2.+h,(bot+hi)/2.+h
    seq=((w/2.,bot,left),(w/2.,left,lo),(on,lo,hi),
         (w/2.,hi,right),(w/2.,right,bot),(idle,bot,bot))
    cycle,sliding=hf.moving(seq)
    require(abs(cycle-(bot+i*duty+f*energy*.001/4.65))<1.e-9,'charge')
    return dict(ff_uF=ff,diode_V=vf,residual_V=residual,inductance_uH=inductance,
                shoulder_ns=width,f_MHz=f,packet_nJ=energy,t_us=when,vo=v,
                io=i,duty=duty,cycle_A=cycle,sliding_A=sliding),seq


def rows():
    with (BASE/'hf_study'/'wave-HOLD.csv').open()as fp:
        choices={(int(q['case']),q['path'],int(q['width']),q['copper'],int(q['index']),
                  float(q['common_nH']))for q in csv.DictReader(fp)}
    require(len(choices)==6,'HF cases')
    for i,tag,width,label,index,link in sorted(choices):
        for (ff,vf,pre,loss),ell,w,carrier in product(
                ((.2068,1.,0.,20.),(.392,.7,0.,20.),(.392,1.,.0109,20.),
                 (.408,1.,0.,20.),(.392,1.,.0109,50.)),(.7,1.2),(5.,10.,20.),(None,*hf.CARRIERS)):
            data,seq=pressure(ff,vf,pre,ell,w,carrier,loss)
            f,a=hf.harmonics(seq)
            z,h=hf.source(width,label,index,f,link)
            m=hf.metric(data,a,z,h,f,hf.BRANCHES[i],seq,(width,label,index,link,'base'))
            yield dict(case=i,path=tag,width=width,copper=label,index=index,
                       common_nH=link,**data,**m)


def reference():
    # Compare with the exact 0.1 nH example in hf_study/README.md.
    # Restrict the shape, not the total extra energy, in the flat controls.
    width,label,index,link=90,'cold',1825,.1
    paths=(('fine',(.012,.8),'split'),('cold',(.001,.2),'split'),
           ('cold',(.001,.2),'direct'),('fine',(.030,2.),'penalty'))
    for (ff,vf,pre),ell,width_ns,f,edge_loss in product(
           ((.2068,.70,0.),(.392,.70,0.),(.392,1.,.0109)),(.70,1.20),
           (5.,10.,20.),hf.CARRIERS,(0.,20.)):
        data,seq=pressure(ff,vf,pre,ell,width_ns,f,edge_loss)
        shift=(20.-edge_loss)*1.e-3*f/4.65
        seq=tuple((u,a+shift,b+shift)for u,a,b in seq)
        data=dict(data,cycle_A=data['cycle_A']+shift,sliding_A=data['sliding_A']+shift,
                  flat_nJ=20.-edge_loss)
        freq,amp=hf.harmonics(seq)
        z,h=hf.source(width,label,index,freq,link)
        for case,pair,mode in paths:
            t=case,(4.7,3.5),pair,mode,None
            m=hf.metric(data,amp,z,h,freq,t,seq,(width,label,index,link,'base'))
            yield dict(copper=case,path=mode,ESR=pair[0],ESL_nH=pair[1],**data,**m)
