"""Four-position variant at the existing U502 lands. Units in table headings."""
from itertools import product
from gain import TINY, bisect, noise, result, test, lin, shutdown
from selected import returns

FOUR=(20000.,499.,16000.,499.)
GRADES=(TINY,(5,2,2,2),(2,2,5,2))


def compare(emit):
    out=emit
    saved={}
    def emit(name, rows):
        saved[name]=rows
        out(name,rows)
    # Only the ratio in front of the differential ground error changes.
    # The common 0.21 bound, separate coefficient extremes and ratio
    # denominator carry forward with the *actual*, separate B and D lands.
    ratio=FOUR[2]/FOUR[3]
    m=ratio*1.002/.998
    profiles=returns(lambda n,r:None, ratio=ratio)
    emit("four-ground",profiles)
    rows=[]
    white=noise(FOUR,TINY,1000.)["white_output_RMS_uV"]
    for k,g,label,primary,z in product((60.,65.,85.,125.),GRADES,
            ("floating","acquire","no-display"),(True,False),(0.,3.,6.)):
        points=[p for p in profiles if p["primary"]==primary and p["start"]==label]
        assert len(points)==4
        sx,ex=[max(p["upper_"+coord+"_uV"] for p in points) for coord in ("sig","ref")]
        denominator=.8*4.890-ex*1.e-6
        debit=(sx+.9457*ex)/denominator
        def run(temp=k,extra=0.,wear=0.):
            return result(FOUR,g,temp,aging=wear,fnoise=z*white*1.e-6,
                extra=extra,quick=True)["spare_ppm"]-debit
        base=run()
        d=bisect(lambda v:run(extra=v),0.,1.e-3)*1.e6 if base>0 else 0.
        split=max(0.,base)*denominator/(m*(1.9457+max(0.,base)*1.e-6))
        load=lin(FOUR,g,k)
        # The midrail test is a reference for current only. It cannot
        # certify operation under a different termination or real ADC.
        current=load["peak_ref_current_uA"]
        rows.append(dict(TCR="".join(map(str,g)),start=label,delta_K=k,
            n_sigma=z,primary=primary,signal_uV=sx,reference_uV=ex,
            ground_ppm=debit,white_uV=white,spare_ppm=base,
            each_more_ppm=d,extra_split_uV=split,full_wear_ppm=run(wear=1.),
            thermal_limit_K=bisect(lambda t:run(temp=t),0.,125.),
            copper_only_mOhm=d*.001*499./(.00393*k),
            reference_output_uA=current,midrail_delta_uA=217.5-current,
            output_headroom_mV=load["swing_high_mV"]))
    emit("four-reserve",rows)
    import fitted
    fitted.tolerance(emit,rows)
    fitted.insulation(emit,rows)
    fitted.settling(emit)
    from selected import dynamics
    dynamics(emit, FOUR, "four")
    direct=[r for r in rows if r["start"]=="floating" and r["primary"] and r["n_sigma"]==3.]
    assert len(rows)==216 and len(direct)==12
    for r in direct:
        assert (r["spare_ppm"]>0)==(r["TCR"]=="2222" and r["delta_K"]<=65.)
        assert r["midrail_delta_uA"]<0 and r["output_headroom_mV"]>200. and r["full_wear_ppm"]<0.
    # Keep leakage, copper, unmodelled terminal asymmetry and additional
    # independent drift simultaneous. A large positive temperature-only
    # number cannot waive the installed measurement.
    pressure=[]
    for r in direct:
        if r["TCR"]!="2222" or r["delta_K"]>65.:continue
        k=r["delta_K"]
        for ohm,ins,age,asym,extra_nA in product((.0,.010,.025,.050),(.0,100.,1000.,2000.,10000.),
                                                (0.,5.),(0.,2.,5.),(0.,1.,5.)):
            copper=.00393*k*ohm/499.
            film=20200./(ins*1.e6+20200.) if ins else 0.
            extra=((1.+copper)*(1.+film)*(1.+age*1.e-6)-1.)*(1.+k*2.e-6)
            # 980 ohm exceeds both Thevenin impedances summed at ±0.2%.
            # 33.2 covers 1+C/D at the same corners.
            assert 1+m<33.2
            distortion=33.2*(980.*extra_nA*1.e-9+asym*1.e-6)
            q=result(FOUR,TINY,k,fnoise=white*3.e-6+distortion,extra=extra,quick=True)
            spare=q["spare_ppm"]-r["ground_ppm"]
            pressure.append(dict(delta_K=k,extra_contact_ohm=ohm,
                insulation_Mohm=ins if ins else "open",unallocated_ppm=age,
                imbalance_uV=asym,bias_increment_nA=extra_nA,
                added_ppm=extra*1.e6,extra_output_uV=distortion*1.e6,spare_ppm=spare))
    assert len(pressure)==720 and min(r["spare_ppm"] for r in pressure)<0<max(r["spare_ppm"] for r in pressure)
    emit("four-surface",pressure)
    import fitted_limit
    fitted_limit.limits(out,saved)
    q=test(FOUR)
    assert q["series_uA"]<380 and q["meter_mV"]<40 and q["droop_uV"]>500
    assert shutdown(FOUR)["dead_mV_cap_return_step"]<300
