"""Conditional guard for the six-part candidate after wiring and hot transfer.

The additional errors below are signed changes after fitting. DC leakage
in the filter capacitors is already charged in the base transfer model.
"""
from itertools import product
from math import sqrt

from gain import choice, TINY, result, noise, test
from selected import bisect


def surface(emit, reference):
    hot = [r for r in reference if r['primary'] and r['start']=='floating' and
           r['delta_K']==60 and r['additional_split_uV']==0 and r['standard_deviations']==3]
    assert len(hot)==1
    ground_ppm=hot[0]['stop_ppm']
    rms=noise(choice,TINY,1000)['white_output_RMS_uV']
    rows=[]
    for temp, contact, insulation, asym, drift in product(
            (60.,65.),(0.,.010,.025,.050),(0.,100.e6,1.e9,2.e9,10.e9),
            (0.,2.,5.),(0.,5.)):
        # Upper fractional change of each passive. Convert maximum
        # copper movement to a common fraction using the smallest part.
        # Treat the largest 20k as the most sensitive shunted leg.
        c=contact*.00393*temp/499.
        w=20200./(insulation+20200.) if insulation else 0.
        age=drift*1.e-6
        # Product of the adverse changes includes mixed terms. The
        # 0.1% envelope here applies only to weak, extra perturbations.
        e=((1.+c)*(1.+w)*(1.+age)-1.)*(1.+temp*2.e-6)
        assert 0<=e<.001
        # Bound a per-terminal input bias excursion in addition to
        # amplifier and filter leakage. 1100 ohms covers +0.2% of
        # both Thevenin impedances. 33.14 covers C/D at ±0.2%.
        n=33.14
        z=1100.
        def remaining(i):
            quota=3*rms*1.e-6+n*(z*i+asym*1.e-6)
            return result(choice,TINY,temp,extra=e,fnoise=quota,
                          quick=True)['spare_ppm']-ground_ppm
        rem=remaining(0.)
        limit=1.e9*bisect(remaining,0.,50.e-9) if rem>0 else 0.
        rows.append(dict(delta_K=temp,series_copper_ohm=contact,
            parallel_Mohm=insulation*1.e-6 if insulation else 'open',
            unassigned_uV=asym,drift_extra_ppm=drift,surface_per_arm_ppm=1.e6*w,
            copper_per_arm_ppm=1.e6*c,total_extra_ppm=1.e6*e,
            reserve_ppm=rem,more_each_input_nA=limit,spare_plus_1nA_ppm=remaining(1.e-9),
            spare_plus_5nA_ppm=remaining(5.e-9)))
    assert rows[0]['reserve_ppm']>140 and any(r['reserve_ppm']<0 for r in rows)
    emit('six-surface',rows)
    terms=[]
    for temp,noise_level,width in product((60.,65.,85.),(0.,3.,6.),(500.,967.6,1000.,1500.,2000.,5000.)):
        sigma=rms*sqrt(width/1000.)
        per_channel=noise_level*sigma
        gain=result(choice,TINY,temp,fnoise=per_channel*1.e-6,quick=True)
        spare=gain['spare_ppm']-ground_ppm
        # Deterministic signal perturbations during station calibration
        # have their own two-endpoint guard. Never credit run-time fit.
        span=test(choice)["droop_uV"]-2.*per_channel
        terms.append(dict(delta_K=temp,n_sigma=noise_level,white_bw_Hz=width,rms_uV=sigma,
             endpoint_uV=per_channel,opposed_spare_ppm=spare,
             span_after_1mV_and_white_uV=span,extra_at_each_endpoint_uV=span*.5))
    emit('six-spectral',terms)
