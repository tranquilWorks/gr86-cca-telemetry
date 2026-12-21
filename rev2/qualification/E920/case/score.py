"""Independent arithmetic on the installed F1 source events and stress runs."""
from itertools import product
from collections import defaultdict
from stand import read,write,require,E


def signature(r):
    return tuple(r[k] for k in ('shape','family','high_or_amp_V','rise_or_half_us',
                               'display_A','box_uF','dt_us'))


def checks(rows):
    for i,r in enumerate(rows):
        n=lambda k:float(r[k])
        for col,a,b in (('room_1101',.890,'F1101'),('F101_800mA',.790,'peak_F101'),
                        ('room_both',1.790,'peak_both'),('therm_1101',.740,'rms_1101')):
            require(abs(a-n(b)-n(col))<2.e-8,'current allowance')
        require(n('points')>50. and n('cycles_checked')==1.,'cycle')
        for col,tag in (('F101_RMS','F101_uA2s'),('rms_1101','F1101_uA2s')):
            require(abs(n(col)**2-n(tag)/n('source_interval_us'))<1.e-7,'fuse energy')
        voltage=min(n('raw_min')-12.,16.-n('raw_max'))
        rail=min(n('VIN5_min')-10.,16.-n('peak_U121'))
        display=min(n('low_box')-7.,36.-n('high_box'))
        up,down=.020-n('slew_up'),.250-n('slew_down')
        main=.790-n('peak_F101')
        far=.890-n('F1101')
        combined=1.790-n('peak_both')
        steady=.590-max(n('F101_cycle_A'),n('F101_RMS'))
        other=.740-max(n('F1101_cycle_A'),n('rms_1101'))
        initial=.740-n('F1101_initial_A')
        low=.700-n('D101_V')
        active=min(n('EN_low'),n('EN_below_VIN'),n('active_min')-.5)
        # The periodic residual is a diagnostic. A long recovery cannot
        # be ruled out just because the rate and current probes agree.
        residual=max(abs(n('cycle_box_delta_mV')),abs(n('cycle_VIN_delta_mV')))
        gates=dict(source_V=voltage,local_V=rail,display_V=display,EN_active=active,
            rise_V_us=up,fall_V_us=down,main_peak_A=main,remote_peak_A=far,F1_peak_A=combined,
            main_RMS_A=steady,remote_RMS_A=other,D101_V=low,
            FLT_typ_us=n('FLT_typ_spare_us'),fast_trip_A=n('fast_spare_A'))
        misses=[k for k,v in gates.items()if v<0.]
        yield dict(index=i,profile=r['profile'],scenario=r['scenario'],family=r['family'],
            **gates,remote_initial_A=initial,cycle_residual_mV=residual,below_1mV=residual<1.,
            source_inside=voltage>=0.,peak_clear=min(main,far,combined)>=0.,
            RMS_clear=min(steady,other)>=0.,slew_clear=min(up,down)>=0.,
            missed=' '.join(misses),within=not misses,status='HOLD')


def common(rows,scores):
    buckets=defaultdict(list)
    for r,q in zip(rows,scores,strict=True):buckets[signature(r)].append(q)
    for key,group in buckets.items():
        require(len(group)==3 and {q['profile']for q in group}=={'full','short','fast'},key)
        shape,family,v,half,current,box,dt=key
        yield dict(shape=shape,family=family,high_or_amp_V=v,half_us=half,display_A=current,
            box_uF=box,step_us=dt,tested=len(group),source_inside=sum(q['source_inside']for q in group),
            residual_low=sum(q['below_1mV']for q in group),joint=sum(q['within']for q in group),
            **{k:min(q[k]for q in group)for k in ('source_V','local_V','main_peak_A',
                'remote_peak_A','F1_peak_A','main_RMS_A','remote_RMS_A','rise_V_us','fall_V_us','D101_V')},
            max_residual_mV=max(q['cycle_residual_mV']for q in group),status='HOLD')


def resolution(rows):
    for a in rows:
        if a['family']!='convergence':continue
        b,=[r for r in rows if r['family']in ('reference','ripple')and
            all(r[k]==a[k]for k in ('shape','high_or_amp_V','rise_or_half_us','profile','display_A','box_uF'))]
        require(float(a['dt_us'])<float(b['dt_us']),'refinement')
        yield dict(kind=a['shape'],profile=a['profile'],high_or_amp_V=a['high_or_amp_V'],
            half_us=a['rise_or_half_us'],coarse_us=b['dt_us'],fine_us=a['dt_us'],
            **{'delta_'+k:float(a[k])-float(b[k])for k in ('peak_F101','F1101','peak_both','slew_up',
                'slew_down','F101_RMS','rms_1101','D101_V')},status='HOLD')


def duty(rows):
    # Illustrative mixes of two measured-duration model trajectories.
    # They are separate runs. Any additional transition in real use
    # consumes more RMS/inrush margin and needs its own waveform.
    for profile in ('full','short','fast'):
        pair=[r for r in rows if r['family']=='aperture' and r['profile']==profile]
        hi,=[r for r in pair if r['display_A']=='0.75']
        for lo in sorted([r for r in pair if r!=hi],key=lambda r:r['display_A']):
            a,b=(float(q['F1101_cycle_A'])for q in (lo,hi))
            require(a<.74<b,'branch duty range')
            fraction=(.740**2-a**2)/(b**2-a**2)
            for value in (0.,.50,.75,.90,.95,1.,fraction):
                rms=lambda k:((1.-value)*float(lo[k])**2+value*float(hi[k])**2)**.5
                yield dict(profile=profile,low_A=lo['display_A'],high_A=.75,
                    high_share=value,boundary_share=fraction,display_RMS_A=rms('F1101_cycle_A'),
                    F101_RMS_A=rms('F101_cycle_A'),main_spare_A=.590-rms('F101_cycle_A'),
                    display_spare_A=.740-rms('F1101_cycle_A'),status='HOLD')


def generate(dest,base):
    rows=read(base/'feed-HOLD.csv')
    scores=list(checks(rows))
    for tag,items in [('source-check',scores),('common-feed',common(rows,scores)),
                      ('source-step',resolution(rows)),('duty',duty(rows))]:
        write(dest,tag,items)
