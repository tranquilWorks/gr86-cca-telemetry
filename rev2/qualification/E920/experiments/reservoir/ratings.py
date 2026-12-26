"""Device-level secondary screens. Independent of the issue decision."""
from itertools import product
from math import exp,log
from pathlib import Path
from tempfile import TemporaryDirectory
import shutil
from score import fr,read,ROOT,require

def capacitor():
    for value,n,nV,esr,leak,pt in [('PXTE',470.,10.,40.,470.,105.),
        ('T591/598',470.,10.,25.,470.,125.),('parallel',940.,10.,12.5,940.,125.),
        ('small',680.,6.3,25.,428.4,125.),('680 requested',680.,10.,25.,680.,125.),
        ('1000 requested',1000.,10.,25.,1000.,125.)]:
        for temp in (-40.,25.,85.,105.,110.,111.,125.):
            derate=1. if value=='PXTE' else .9-max(0.,temp-105.)*.015
            maximum=1. if value=='PXTE' else 1.-max(0.,temp-105.)*.0165
            # In addition to the graph interpolation, retain the high
            # temperature table endpoint across the entire >105 C range.
            safe=derate if temp<=105. or value=='PXTE' else .60
            yield dict(type=value,C_uF=n,V=nV,ESR_milliohm=esr,DCL_uA=leak,
                rated_max_C=pt,test_degC=temp,Vgraph=nV*derate,Vrated_interp=nV*maximum,Vtable=safe*nV,
                graph_margin=derate*nV-5.10,margin=safe*nV-5.10,allow_voltage_only=(temp<=pt and safe*nV>=5.10),
                max_leakage_mW=5.10*leak*.010,status='unfitted pressure')

def corrected_minimum(rows,part,temp,voltage):
    data=[r for r in rows if float(r['degC'])==temp and float(r['V'])==voltage
          and 100<=float(r['Hz'])<=1e5 and r['MPN']==part]
    require(sorted(float(r['Hz']) for r in data)==[100.,1e3,1e4,25e3,5e4,1e5],'bias coverage')
    return min(data,key=lambda item:float(item['series_uF']))

def bias():
    src=read(ROOT/'experiments/ten-HOLD.csv')
    old=read(ROOT/'experiments/bias-HOLD.csv')
    for temp in (-55,-40,0,25,60,85,125):
        for voltage in (3.46,5.1):
            row=corrected_minimum(src,'MCAST32MSB7106KPNA01',temp,voltage)
            previous=corrected_minimum(old,'MCAST32MSB7226KPNA01',temp,voltage)
            c=float(row['series_uF'])
            c0=float(previous['series_uF'])
            yield dict(MPN=row['MPN'],temperature=temp,V=voltage,min_Hz=row['Hz'],typical_uF=c,
                at10_age10_uF=2.*c*.9*.9,at10_age15_uF=2.*c*.9*.85,at10_age30_uF=2.*c*.9*.70,
                ten10pct_if_unity_uF=2.*10.*1.10*1.15,charge_screen_uF=31.20,
                previous=previous['MPN'],prev_min_Hz=previous['Hz'],prior_typical_uF=c0,
                prior_age10_uF=c0*.9*.90,prior_age15_uF=c0*.9*.85,prior_age30_uF=c0*.9*.70)


def ratings():
    films=[r for r in read(ROOT/'thermal/temperature-HOLD.csv') if r['ref']=='U152' and r['profile']=='screen']
    observation={h:max(float(r['at_60_C']) for r in films if float(r['h_W_m2K'])==h)
                 for h in (10.,20.,35.,60.)}
    # Keep the same ambient observation with no subtraction of existing
    # junction heat. Also inspect the full allowable operating ambient.
    observation[0]=105.
    banks=[('issued',564.,.47),('single-stress',733.2,4.7),('pair-fresh',1128.,.94),
           ('pair-temperature',1466.4,9.4),('pair-stack',1613.04,18.8),
           ('680',1060.8,4.284),('1000',1560.,10.)]
    for (name,b,leak),ml,rate,(h,ta) in product(banks,(34.32,31.2),
            (16883.25,23820.,31411.25),observation.items()):
        c=b+.3432+4.*ml
        charge=c*1000./rate
        standing=1.5+leak
        imax=standing+charge
        ramp=5.10*rate*.001
        high=5.10*imax
        p=high/2.
        # Linear Vds, constant current envelope (including standing loads
        # at zero volts) for all of the CT ramp. Source/control circuits
        # outside the switch are excluded. No heat spreading credit.
        energy=p*ramp*.001
        z=(125.-ta)*1000./high
        # If the composite device+board were a single RC thermal pole,
        # the peak of this triangular dissipation is a closed form.
        def peak(temp_ms):
            u=temp_ms/ramp
            return high*(1.-u*log(1.+1./u))
        lo,hi=.000001,100000.
        for _ in range(64):
            m=(hi+lo)*.5
            if ta+peak(m)*.0652>125.:lo=m
            else:hi=m
        yield dict(name=name,bulk_uF=b,ML_uF=ml,total_uF=c,leak_mA=leak,
            time_us_per_V=rate,ambient_source=h,ambient_C=ta,charge_mA=charge,
            upper_mA=imax,R151_peak_mW=.159*imax*imax*.001,R151_energy_mJ=.159*imax**2*ramp*1.e-6,
            R415_max_mA=2.*ml*1000./rate,ramp_ms=ramp,Q_mC=imax*ramp*.001,
            energy_mJ=energy,peak_mW=high,mean_mW=p,Ztheta_required=z,
            ambient_room=105.-ta,if_held_J_room=125.-ta-.0652*high,
            impulse_10ms_J_room=125.-ta-.0652*peak(10.),impulse_50ms_J_room=125.-ta-.0652*peak(50.),
            thermal_pole_needed_ms=hi if ta<125. else '',
            default_140ms_mW=energy*1000./max(140.,ramp),
            X_drop_if_sustained_mV=.23*imax,isolated_min_V=4.87-.23*imax*.001,
            test_status='HOLD')

def responses():
    refs=tuple(fr.gps_loop.probes('80'))
    with TemporaryDirectory() as tmp:
        path=Path(tmp)
        for k in ('native','terminals','returns'):
            shutil.copyfile(ROOT/'buck'/('pwm80-'+k+'-HOLD.csv'),path/('pwm-'+k+'-HOLD.csv'))
        p=fr.circuit.Ports(path,'hot')
        original=fr.loop.plant
        try:
            fr.loop.plant=p.plant
            for (metric,index),(cap,r),ml,g in product(refs,(
                    (210.56,.040),(210.56,.080),(421.12,.0125),(421.12,.025),
                    (752.,.0125),(1466.4,.0125),(1613.04,.025),(1060.8,.025),
                    (1560.,.025)),(7.7,11.,12.71,31.2,34.32),(-.15,.15)):
                tag,ff,bank,leg,_,fs,tau,gain,delay=fr.circuit.grid()[index]
                b=list(bank)
                require(tag=='connected' and len(b)==24,'active bank')
                b[3:6]=[6.65,cap,ml+(.3432 if ml>30. else .077)]
                b[14]=ml
                b[21]=r
                b.extend([ml,3.,.002])
                p.extra_gps=ml,.002,2.
                args=(ff,tuple(b),leg,g,fs,tau,gain,delay)
                val=fr.loop.measure(*args)
                val['RHP_at_plus6dB']=fr.loop.contour(p.plant(*args),fs,scale=10**.3)[1]
                yield dict(source=metric,index=index,esr_mOhm=r*1000,bulk_control_uF=cap,ML_uF=ml,
                       incremental_S=g,fs_control_Hz=fs,gain_control=gain,within=fr.installed.passes(val),**val)
        finally:
            fr.loop.plant=original


def mixed():
    """Evaluate the board-derived port model at asymmetric bank values."""
    from paired import positions
    subset=[s for s in positions() if s.name.split('_')[1] in ('life','cross','low','loss')
                                      and s.name.split('_')[-1] in ('5','7','15')]
    refs=tuple(fr.gps_loop.probes('80'))
    require(len(subset)==12 and len(refs)==4,'mixed-site grid')
    with TemporaryDirectory() as tmp:
        path=Path(tmp)
        for k in ('native','terminals','returns'):
            shutil.copyfile(ROOT/'buck'/('pwm80-'+k+'-HOLD.csv'),path/('pwm-'+k+'-HOLD.csv'))
        p=fr.circuit.Ports(path,'hot')
        original=fr.loop.plant
        try:
            fr.loop.plant=p.plant
            for (metric,index),s,g in product(refs,subset,(-.15,.15)):
                tag,ff,bank,leg,_,fs,tau,gain,delay=fr.circuit.grid()[index]
                b=list(bank)
                require(tag=='connected' and len(b)==24,'mixed bank')
                b[3:6]=[s.xcap,s.bulkY,s.ycer]
                b[14]=s.c175
                b[21]=s.esrY
                b.extend([s.C408,s.R415,s.ESR408])
                p.extra_gps=s.C411,s.ESR411,s.L411*1000.
                args=(ff,tuple(b),leg,g,fs,tau,gain,delay)
                val=fr.loop.measure(*args)
                val['RHP_at_plus6dB']=fr.loop.contour(p.plant(*args),fs,scale=10**.3)[1]
                yield dict(name=s.name,source=metric,index=index,esr_mOhm=s.esrY*1000,C175_uF=s.c175,
                           C408_uF=s.C408,C411_uF=s.C411,ESR408_mOhm=s.ESR408*1000,
                           ESR411_mOhm=s.ESR411*1000,L411_nH=s.L411*1000,
                           damping_ohm=b[16],incremental_S=g,within=fr.installed.passes(val),**val)
        finally:
            fr.loop.plant=original
