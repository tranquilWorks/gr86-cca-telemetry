"""Energy and RMS comparisons. No thermal or repetitive-pulse qualification."""
import csv
from itertools import product
from math import sqrt
from retention import ROOT,check


def read(file):
    with (ROOT/'thermal'/(file+'-HOLD.csv')).open() as f:
        return list(csv.DictReader(f))


def resistors(groups):
    limits={d['ref']:d for d in read('derating') if d['ambient_C']=='125'}
    for group in groups:
        for ref,current,ohm,energy in (
                ('R128','raw_A',.04324,'e128_uJ'),
                ('R151','peak151_A',.159,'e151_uJ'),
                ('R176','peak175_A',.035,'e175_uJ'),
                ('R415','peak415_A',float(group['R415']),'e415_uJ')):
            limit=limits[ref]
            p=float(limit['assumed_P70_mW'])*(float(limit['zero_at_C'])-125.)/(float(limit['zero_at_C'])-70.)
            check(abs(p-float(limit['limit_mW']))<1e-6,'125 C reference')
            i=float(group[current])
            peak=i*i*ohm*1.e3
            avg=float(group[energy])/180.
            # Add whole-window energy at an illustrative 180 ms repetition
            # to the retained standing load. This is an upper comparison
            # for separated re-arms, not a lower bound on raw PG spacing.
            old=float(limit['applied_mW'])
            yield dict(sweep=group['name'],ref=ref,series_ohm=ohm,abs_peak_A=i,peak_mW=peak,
                       R128_bound_A=group['shunt_A'],baseline_mW=old,
                       event_uJ=group[energy],if_180ms_mW=avg,limit_125C_mW=p,
                       if_held_room_mW=p-peak,periodic_room_mW=p-old-avg,
                       conditional_terminal_room_mW=(1500.-peak if ref=='R415' else ''),
                       status='HOLD')


def hot(groups):
    bank=[d for d in read('capacitor') if d['ref']=='C162' and d['study']=='write']
    room={float(d['film']):float(d['pad_C']) for d in bank}
    write=max(float(d['worst_write_A']) for d in bank)
    crest=max(float(d['event_peak_A']) for d in bank)
    check(max(float(d['leak_uA']) for d in bank)==470. and len(room)==5,'published reference')
    for leak,esr in product((.47,4.7,9.4),(20,25,40,50,80,120,200)):
        same=[g for g in groups if g['panel']=='ripple' and
              abs(float(g['leakage'])*1000-leak)<1e-8 and abs(float(g['esrY'])*1e3-esr)<1e-8]
        check(len(same)==2,'matched C162 bins')
        i=max(float(g['rms162_A']) for g in same)
        pk=max(float(g['peak162_A']) for g in same)
        energy=max(float(g['i2t162_A2us']) for g in same)
        at180=sqrt(write*write+energy/180000.)
        check(pk>=i and energy>0.,'positive event RMS')
        for film,theta,(label,current) in product((5.,10.,20.,35.,60.),(30.,100.,200.),
                [('repetitive',at180),('event-RMS',i),('held peak',max(crest,pk)),('1A',1.)]):
            leak_heat=5.10*leak
            ripple_heat=esr*current*current
            temp=room[film]+theta*(leak_heat+ripple_heat)*.001
            yield dict(esr_mOhm=esr,leak_mA=leak,h_W_m2K=film,theta_K_W=theta,
                excitation=label,reference_write_A=write,reference_peak_A=crest,
                peak162_A=pk,rms162_A=i,periodic_A=at180,applied_A=current,
                PXTE25_room_A=2.350-current,T530_125_room_A=.9175-current,
                T598_125_room_A=1.1175-current,leak_mW=leak_heat,ripple_mW=ripple_heat,
                local_pad_C=room[film],estimated_C=temp,
                room_105_K=105.-temp,room_125_K=125.-temp,status='HOLD')
