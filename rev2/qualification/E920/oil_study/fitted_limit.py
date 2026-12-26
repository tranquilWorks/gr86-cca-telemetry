"""Advisory, individual installed-fit budgets. Never replace the station gate."""
from itertools import product
from math import ceil
from gain import loom
from oil_ratio import AL

MAX_FIT = .00130
TOTAL = .00570
# operator/fit_limits.py bounds each channel in [1,000, 25,000] µV.
# This is an overlay on the guard. The real station keeps its own rule.
FLOOR_UV = 1000
MINIMUM = (1.+.94)*FLOOR_UV/(4900000-FLOOR_UV)
PARTS = (20000., 499., 16000., 499.)
SIGNS = tuple(product((-1., 1.), repeat=4))


def spread(drift):
    # Preserve the same initial resistor at both excursions. Enumerate all
    # tolerance and drift signs independently of the monotone shortcut.
    result = 1.
    for tolerance in SIGNS:
        a,b,c,d = (r*(1.+s*.0001) for r,s in zip(PARTS,tolerance))
        ta,tb,tc,td = drift
        gains = [b*(1.+y*tb)/(a*(1.+x*ta)+b*(1.+y*tb))
                 *(1.+c*(1.+z*tc)/(d*(1.+w*td))) for x,y,z,w in SIGNS]
        result = max(result,max(gains)/min(gains))
    return result


def allowance(temp, tcr, extra, perturbation, return_ppm):
    drift = [temp*float(t)*1e-6+e for t,e in zip(tcr,extra,strict=True)]
    bounds = [1.0001*(1.+d)-1. for d in drift]
    a,b,c,d = [(r*(1.-e),r*(1.+e)) for r,e in zip(PARTS,bounds)]
    noise_gain = 1.+c[1]/d[0]
    z = a[1]*b[1]/(a[1]+b[1])+c[1]*d[1]/(c[1]+d[1])
    dc_loss = (1.+noise_gain/AL)*(1.+b[1]/40.e6)
    excursion = spread(drift)*dc_loss*dc_loss
    cm = 5.10*b[1]/(a[0]+b[1])
    input_error = .6e-9*z+.5e-9*b[1]+temp*.05e-6+5.e-6*.25+2.*cm/AL+1.e-6
    output_error = noise_gain*input_error+3.*.000125+.6e-6*temp+.00001+perturbation
    low = b[0]/(a[1]+b[0])*(1.+c[0]/d[1])/dc_loss
    eq = output_error/min(.800,low)
    drift_ratio = .94*(excursion-1.+2e-6*temp+.001/4.899)
    sampling = (1.+.94*excursion)*eq/(4.9-eq)
    other = return_ppm*1.e-6+loom+.00038*10./4.9
    return TOTAL-drift_ratio-sampling-other


def limits(emit,data):
    primary = {(r["delta_K"],r["n_sigma"]):r for r in data["four-reserve"]
               if r["primary"] and r["start"]=="floating" and r["TCR"]=="2222"}
    rows = []
    for key in ("four-reserve","four-aging","four-surface","four-insulation"):
        reserve = key=="four-reserve"
        fields = ("spare_ppm","full_wear_ppm") if reserve else ("spare_ppm",)
        for index,r in enumerate(data[key],1):
            k = r["delta_K"]
            p = r if reserve else primary[k,r.get("sigma",3.)]
            for field in fields:
                add = [0.]*4
                extra = 0.
                if field=="full_wear_ppm":
                    add = [.0005+.01/x for x in PARTS]
                elif key=="four-aging":
                    add = [r[arm+"_ppm"]*1.e-6 for arm in "ABCD"]
                elif key=="four-surface":
                    add = [r["added_ppm"]*1.e-6]*4
                    extra = r["extra_output_uV"]*1.e-6
                elif key=="four-insulation":
                    add = [r[arm+"_extra_ppm"]*1.e-6 for arm in "ABCD"]
                    extra = 33.2*(980.*r["extra_bias_nA"]*1.e-9+r["extra_GND_uV"]*1.e-6)
                perturbation = p["n_sigma"]*p["white_uV"]*1e-6+extra
                limit = allowance(k,p["TCR"],add,perturbation,p["ground_ppm"])
                original = r[field]
                assert abs(limit-(MAX_FIT+original*1.e-6))<1.e-12
                assert (original>=0.) == (limit>=MAX_FIT)
                # Use the station ceiling even when there is excess budget.
                # A negative raw bound has no physically achievable fit.
                cap = min(MAX_FIT,limit)
                strict = min(1300000,ceil((limit-2.e-13)*1.e9)-1)
                if strict>=0:
                    assert strict*1.e-9<limit and strict<=1300000
                    assert strict==1300000 or (strict+1)*1.e-9>=limit-2.01e-13
                # The circuit can allow a positive residual below the
                # operator guard’s minimum accepted inputs. Count that case
                # separately. Both channels grow the ratio monotonically.
                possible = (1_000_000_000+940_000_000)*FLOOR_UV <= strict*(4_900_000-FLOOR_UV)
                assert possible==(strict*1e-9>=MINIMUM)
                axis = (strict*(4_900_000-FLOOR_UV)-940_000_000*FLOOR_UV)//1_000_000_000
                assert possible==(axis>=FLOOR_UV)
                if possible:
                    assert axis<=25000
                    def use(x):
                        return 1_000_000_000*x+(940_000_000+strict)*FLOOR_UV
                    assert use(axis)<=4_900_000*strict<use(axis+1)
                    if strict==1_300_000:
                        # Exact cross-check against the integer fit_limits rule.
                        assert 10000*axis+9413*FLOOR_UV<=63700000<10000*(axis+1)+9413*FLOOR_UV
                rows.append(dict(source=key,data_row=index,margin_field=field,
                    TCR=p["TCR"],start=p["start"],primary=p["primary"],
                    delta_K=k,n_sigma=p["n_sigma"],ground_ppm=p["ground_ppm"],
                    disturbance_uV=extra*1.e6,
                    **{a+"_extra_ppm":x*1.e6 for a,x in zip("ABCD",add)},
                    allocated_fit_ratio=MAX_FIT,original_spare_ppm=original,
                    original_fits=original>=0.,nonfit_ratio=TOTAL-limit,
                    raw_limit=limit,maximum_ratio=("%.15g"%cap if cap>=0. else ""),
                    impossible=limit<0.,max_strict_ppb=strict if strict>=0 else "",
                    minimum_operator_ratio=MINIMUM,operator_floor_possible=possible,
                    max_signal_at_min_excitation_uV=axis if possible else ""))
    assert len(rows)==2520
    assert any(not r["operator_floor_possible"] and not r["impossible"] for r in rows)
    assert {r["impossible"] for r in rows}=={True,False}
    emit("four-fit",rows)
