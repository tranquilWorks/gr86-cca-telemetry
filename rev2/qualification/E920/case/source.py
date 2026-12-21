"""Extra F1 experiments on the issued circuit with both branches energized.

Deliberately no preregulator.  Run the *entire* trajectory at the load used in
the independent inlet screen. The source is defined upstream of the wire.
"""
from pathlib import Path
from itertools import product
import sys
import os
import subprocess
import tempfile
import numpy as np
from stand import E, T, require, read, write, inputs
B=E/'buck'
sys.path.insert(0,str(B))
import input_tps
import input_condition as condition
import input_display as display
from input_protected import PROFILES
protected=display.protected

MODELS=(('full','hot'),('short','normal'),('fast','delay'))


def program(shape,peak,half):
    td=20.
    if shape=='sine':
        period=2.*half
        require(peak<1.,'ripple peak')
        pairs=f'SIN(12.6 {peak} {1.e6/period:.12g} {td}u)'
        end=td+max(5.,np.ceil(500./period))*period
        return pairs,end,end-period
    points=[(0.,12.6),(td,12.6)]
    up,down=half,half
    hold=2000.
    if shape=='dip':down=20.
    if shape=='recover':up=20.
    if shape=='wide':
        points.append((td+2000.,12.20))
        td+=4000.
        points.append((td,12.20))
    require(peak>1.,'source')
    points.extend(((td+up,peak),(td+up+hold,peak)))
    if shape=='wide':points.extend(((td+up+hold+down,12.20),(td+up+2*hold+down,12.20)))
    else:points.extend(((td+up+hold+down,12.60),(td+up+2*hold+down,12.60)))
    if shape=='repeat':
        t=points[-1][0]
        points.extend(((t+up,peak),(t+up+hold,peak),(t+up+hold+down,12.60),
                       (t+up+2*hold+down,12.60)))
    return 'PWL('+' '.join(f'{t:.12g}u {v}'for t,v in points)+')',points[-1][0],points[-1][0]-2*hold-up-down


def test(solve,folder,lead,spec,repeated=None):
    shape,tag,profile,kind,peak,half,amps,cap,step=spec
    text,end,start=program(shape,peak,half) if repeated is None else repeated[:3]
    ledger={}
    def collector(*args,adjust,observe,**kwargs):
        def new_source(s):
            s=adjust(s)
            def line(key,repl):
                nonlocal s
                line,=[r for r in s.splitlines()if r.startswith(key)]
                s=s.replace(line,repl)
            line('VBAT BAT breturn ','VBAT BAT breturn '+text)
            if repeated is not None:
                wire=repeated[3]
                if wire:
                    line('Bdisplay display_box 0 ',f'Bdisplay display_box 0 I={{v(local_load)*clip(v(display_box)/6.,0,1)}}\nVload local_load 0 {wire}')
            line('.tran ',f'.tran {step}u {end:.12g}u 0 {step}u')
            require('6.02875/max(3.5,v(VIN5))+.01' in s and
                    'Cbox display_box 0' in s and 'Bdisplay display_box 0' in s and
                    'Bservo'not in s and 'Bhyp'not in s and 'Rentry RAW_12V' in s,
                    'fitted topology')
            return s
        def scope(*a):
            q=observe(*a)
            t,raw,blocked,out,vin,vgs,bias,gate,sense,en,active,main,ava,stage,fet,ov,tvs,box,remote,rect,node,efuse,post=a
            require(end>start>0 and abs(t[-1]*1.e6-end)<.005 and all(np.diff(t)>0.),'source duration')
            mask=t*1.e6>start
            require(mask.sum()>50,'last cycle')
            cut=start*1.e-6
            tt=np.r_[cut,t[mask]]
            def cycle(x):return np.r_[np.interp(cut,t,x),x[mask]]
            def rms(x):return float(np.sqrt(np.trapezoid(cycle(x)**2,tt)/(tt[-1]-cut)))
            # Current budget applies once per path. Calculate allowable
            # spacing only for a pulsed trajectory returning to its
            # original steady operating point.
            def spacing(x,limit):
                margin=limit**2-x[0]**2
                if margin<=0. or shape=='sine'or repeated is not None:return ''
                return 1.e6*max(0.,np.trapezoid(cycle(x)**2-limit**2,tt))/margin
            ledger.update(cycle_ms=(end-start)*.001,points=len(t),cycles_checked=1,
                 D101_V=float(np.max(node-blocked)),active_min=float(active.min()),
                 EN_low=float(en.min()),EN_below_VIN=float(np.min(vin-en)),
                 F101_initial_A=main[0],F1101_initial_A=remote[0],F1_initial_A=main[0]+remote[0],
                 F101_cycle_A=rms(main),F1101_cycle_A=rms(remote),F1_cycle_A=rms(main+remote),
                 F101_periodic_peak_A=float(np.max(abs(cycle(main)))),
                 F1101_periodic_peak_A=float(np.max(abs(cycle(remote)))),
                 F1_periodic_peak_A=float(np.max(abs(cycle(remote+main)))),
                 main_spacing_us=spacing(main,.590) if shape!='wide'else '',
                 display_spacing_us=spacing(remote,.740) if shape!='wide'else '',
                 F101_uA2s=1.e6*np.trapezoid(main**2,t),F1101_uA2s=1.e6*np.trapezoid(remote**2,t),
                 cycle_box_delta_mV=1000.*(box[-1]-cycle(box)[0]),
                 cycle_VIN_delta_mV=1000.*(vin[-1]-cycle(vin)[0]))
            return q
        return solve(*args,adjust=new_source,observe=scope,**kwargs)
    try:
        protected.solve=display.fitter(collector,'native',kind,cap)
        # The protected fixture's 20-us pulse is replaced exactly once
        # above. Keep its end-time assertion active for short waveforms.
        r=protected.run_case(folder,lead,4.,profile,16.,1.,amps,step)
    finally:protected.solve=solve
    return dict(shape=shape,family=tag,profile=profile,scenario=kind,
        high_or_amp_V=peak,rise_or_half_us=half,display_A=amps,box_uF=cap,dt_us=step,
        loop_ohm=PROFILES[profile][0],loop_uH=PROFILES[profile][1],
        **ledger,**{k:r[k]for k in ('seed','op_attempts','source_interval_us','raw_min','raw_max','F1101',
        'room_1101','peak_F101','F101_800mA','peak_both','room_both','rms_both','rms_1101',
        'therm_1101','F101_RMS','low_rect','high_rect','low_switch','high_switch','low_box','high_box',
        'input_slope','VIN5_min','peak_U121','slew_up','slew_down','active_peak','clipped_us',
        'FLT_typ_spare_us','fast_spare_A','U1101_W','peak_bypass_A','negative_delta_V')},status='HOLD')


def cases(pilot):
    for base in MODELS:
        for half,peak,step in ((20.,16.,.25),(4000.,16.,.5),(1000.,12.2,.50)):
            yield ('step','reference',*base,peak,half,.70,120.,step)
        for half in (5.,50.,500.):
            yield ('sine','ripple',*base,.10,half,.70,120.,.005 if half==5. else .050)
        if pilot:continue
        for half,voltage in product((20.,2000.),(12.13,12.15,12.20,11.8,10.5,14.,15.8)):
            yield ('step','service',*base,voltage,half,.70,120.,.125 if half<100. else .5)
        for amps in (.5,.7,.75):
            yield ('wide','aperture',*base,15.8,5000.,amps,120.,.5)
        for half,amplitude in product((5.,50.,500.,5000.),(.025,.05,.10,.25)):
            if amplitude==.1 and half!=5000.:continue
            yield ('sine','ripple',*base,amplitude,half,.70,120.,min(.50,half/400.))
        for mode,rise,voltage in [('dip',4000.,16.),('recover',4000.,16.),
                    ('repeat',2000.,16.),('repeat',4000.,16.),
                    ('wide',4000.,16.),('wide',8000.,16.),('wide',8000.,15.5)]:
            yield (mode,'modulated',*base,voltage,rise,.70,120.,.25)
        for cap,amps,half in product((47.,120.,470.),(.50,.70,.75),(1000.,4000.)):
            if cap==120. and amps==.7 and half==4000.:continue
            yield ('step','capacitance',*base,16.,half,amps,cap,.5)
        for rise,voltage in ((20.,16.),(4000.,16.),(1000.,12.2)):
            yield ('step','convergence',*base,voltage,rise,.70,120.,.125 if rise>=1000. else .025)
        for half in (50.,500.):
            yield ('sine','convergence',*base,.1,half,.70,120.,.025)


def run(folder,pilot):
    inputs()
    cmd=os.environ.get('NGSPICE','ngspice')
    banner=subprocess.check_output([cmd,'-v'],text=True)
    require('ngspice-39' in banner,'ngspice')
    lead,=[t for t in read(B/'watch-tvslead-HOLD.csv')if t['candidate']=='candidate' and t['width']=='0.8']
    solver=protected.solve
    data=[]
    for i,spec in enumerate(cases(pilot)):
        with tempfile.TemporaryDirectory()as work:
            item=test(solver,Path(work),lead,spec)
            print(i,*spec,*(round(item[k],5) for k in ('raw_min','raw_max','peak_F101','F1101','peak_both',
                'F101_cycle_A','F1101_cycle_A','slew_up')),flush=True)
            data.append(item)
    write(folder,'feed',data)


if __name__=='__main__':run(Path(sys.argv[1]),'pilot' in sys.argv)
