"""Rebind hard-stop and favorable E912 transient cases to the actual E920 paths."""
from itertools import product
from math import sqrt
from common import BASE,E,require,read,sha


def current_controls(name,count,digest):
    path=BASE/(name+'.csv')
    require(sha(path)==digest,'historical stimulus '+name)
    data=read(path)
    require(len(data)==count,name)
    return data


def pulses():
    # Independent reconstruction rather than assignment of the old decision.
    # Retain square pulses, slow cutoff and stuck FET cases. Do not transfer
    # 10/1000, IFSM, device or fuse life ratings to a different waveform.
    data=current_controls('pulse',720,'961ce8bb91cceb9ad0acd509c86d1acdd863adbd44865ff823efb4c9ce88d22c')
    for i,r in enumerate(data):
        n=lambda key:float(r[key])
        early=r['branch']=='main'
        load,diode,melt=(.8,250.,.8)if early else(.9,100.,1.25)
        v,z,duration,wire=map(n,('source_V','Z_ohm','source_us','cable_uH'))
        held=duration if int(r['stuck']) else min(20.,duration)
        tail=duration-held
        active=max(v-26.7,0.)/z
        released=max(v-122.,0.)/z if tail else 0.
        switch=active+load
        peak=max(switch,released)
        fuse=(held*switch**2+tail*released**2)*1e-6
        energy=.5*wire*switch**2*1e-6
        on=38.9*active*held*1e-6+energy
        after=177.*released*tail*1e-6+energy
        for k,x in (('prospective_A2s',fuse),('series_peak_A',peak),('wire_J',energy),
                    ('rectangular_J',on),('raw_screen_J',after),('peak_bound_A',active),
                    ('IFSM_headroom_A',diode-peak),('nominal_fuse_ratio',fuse/melt)):
            require(abs(n(k)-x)<1.e-7,'fault arithmetic '+k)
        # Keep 200 V, 72 A and 18 A avalanche figures separate. Each
        # limit is waveform specific. A real VDS-ID path is mandatory.
        yield dict(case=i,branch=r['branch'],series=r['series'],TVS=r['TVS'],
              raw_TVS='D105'if early else'D1115',source_V=v,Z_ohm=z,
              cable_uH=wire,source_us=duration,held_us=held,stuck=int(r['stuck']),
              switch_A=switch,protected_TVS_A=active,raw_TVS_A=released,
              protected_Ipp_room_A=38.6-active,raw_Ipp_room_A=8.5-released,
              rectifier_IFSM_room_A=diode-peak,MOS_pulse_room_A=72.-switch,
              MOS_VDS_before_overshoot_V=200.-v,unclamped_cable_mJ=energy*1e3,
              TVS_rectangle_J=on,raw_rectangle_J=after,prospective_A2s=fuse,
              fuse_ratio=fuse/melt,clearing='requires actual waveform')


def reverse():
    rows=current_controls('reverse',40,'e0bba6bfc2e1bd3a423d161178ef1011501e192f44971b697cde22bf90458e1b')
    for r in rows:
        voltage=float(r['retained_rail_V'])-float(r['F1_V'])
        limit=150. if r['series']=='D101' else 600.
        require(voltage==float(r['stress_V']) and
                 abs(limit-voltage-float(r['series_reserve_V']))<1.e-8,'reverse calculation')
        yield dict(series=r['series'],F1_V=float(r['F1_V']),retained_V=float(r['retained_rail_V']),
             stress_V=voltage,rating_V=limit,raw_spare_V=limit-voltage,
             spare_to_80pct_V=.8*limit-voltage,original=r['original_cases'],
             forced_negative='avalanche'if r['branch_clamp']=='D1101'else'forward')


def gate():
    # Q101 output is 2.2 uF on PROTECTED_12V, two 10 uF, 2.2 uF and
    # 0.1 uF on 5V_VIN. Retain old 24.6 and failed 40.2 uF controls.
    main=2.2+2*10+2.2+.1
    for device,c,bank,kind in (('Q101',6.8,main,'fitted'),('Q1103',10.,1.1,'fitted'),
           ('Q101',6.8,24.6,'previous'),('Q101',4.7,40.2,'large load')):
        for vin,k,cfrac,drive in product((10.,12.,16.,24.),
               ((6.3/6.8,1.,7.3/6.8)if c==6.8 else (.35,.60,.80,1.,1.30,1.56)),
               (.35,1.,1.56),(20.,35.,60.)):
            cgate=c*k
            cout=cfrac*bank
            t=vin*cgate/drive
            amps=cout*drive*.001/cgate
            energy=.5*cout*vin**2*.001
            charge=39.+cgate*(vin+13.1)
            require(abs(.5*t*vin*amps-energy)<1e-8,'constant ramp energy')
            yield dict(ref=device,study=kind,Vin_V=vin,nominal_uF=bank,actual_uF=cout,
                gate_nF=cgate,pull_uA=drive,assumed_nC=charge,charge_ms=charge/drive,
                slew_ms=t,discharge_us_at_30mA=2.+charge/30.,
                gate_tau_us=5.1*1.033*cgate,capacitive_A=amps,FET_loss_mJ=energy,
                FET_peak_W=vin*amps,FET_Zth_limit_105C_K_W=20./(vin*amps),
                spare_before_live_load_A=(.8 if device=='Q101'else .9)-amps)


def display():
    # Linear load active throughout the ramp is an adverse pass-element
    # scenario. A constant-power load can draw more current at low voltage.
    rows=current_controls('display-ramp',720,'babcf1ec8f0eb08b4fd3b022db8ee0d53014e805d8a926f6d7d0863441644643')
    for r in rows:
        n=lambda k:float(r[k])
        slew=n('gain')*n('pull_uA')/(.47*n('dvdt_fraction'))
        amps=n('load_A')+(n('remote_uF')+.156)*1.e-6*slew
        v=n('volts')
        t=v/slew
        require(abs(amps-n('branch_A'))<1.e-10 and abs(t*1000-n('ideal_ramp_ms'))<1.e-8,
                'display charge')
        peak=v*amps
        yield dict(input_V=v,remote_uF=n('remote_uF'),CT_fraction=n('dvdt_fraction'),
              gain=n('gain'),pull_uA=n('pull_uA'),load_A=n('load_A'),current_A=amps,
              owner_peak_spare_A=.90-amps,min_limiter_spare_A=.95/1.0052-amps,
              headroom_to_hot_RMS_A=.75-amps,ideal_ramp_ms=t*1000,
              F1101_event_A2s=amps**2*t,peak_U1101_W=peak,linear_U1101_energy_mJ=500.*t*peak,
              U1101_Zth_limit_105C_K_W=20./peak,
              gate_RMS70_mA=1.e3*sqrt(.7**2*max(0.,1-t/2.)+amps**2*min(1.,t/2.)),
              within_current=amps<=.9 and amps<.95/1.0052)


def controller():
    # Same independent extents as the existing film and overvoltage
    # screens. At 177 V the crest only persists in an approved test.
    rows=current_controls('voltage-stress',40,'27fca78cad7a57b195882d3d69ad1a1da44a22b1b2d99cead8e433fe63abb905')
    for r in rows:
        v=float(r['Vrect_V'])
        i=max(v-33.3,0.)/(12.1*.967)
        p=max(v-33.3,0.)*i
        require(abs(float(r['max_clamped_feed_mW'])-p)<1.e-8,'controller clamp feed')
        for dt in (.020,1.,100.,400.):
            yield dict(option=r['option'],Vrect_V=v,duration_ms=dt,controller_feed_mA=i,
              controller_power_mW=p,feed_energy_mJ=p*dt*.001,
              OV_max_V=float(r['max_OV_pin_V']),max_top_mW=float(r['max_top_mW']),
              top_energy_mJ=float(r['max_top_mW'])*dt*.001,
              OV_room_mV=float(r['min_OV_pin_reserve_mV']),
              film_room_V=float(r['min_margin_V']),static_rating_only=r['rating_screen'])
