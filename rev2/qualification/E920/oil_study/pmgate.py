"""Independent high-side discharge trials. Neither switch is fitted.

A P-channel source faces OIL_5V. Its drain has the proposed shunt to ground.
No credit for the existing 100k load on the port in the active comparisons.
"""
from itertools import product
from math import exp, log
from bleed import timing, exposure, OILS, CXS, RX, bisection

CS = 173.0352  # SENSOR_REG at full bulk, including C1409
RD = 22.50
TM = 0.300  # ms delay to fully effective Q1402, from X=4.125
VS = 5.10
RFB = 6364.   # nominal long-time feedback load
ERR = .100
LIMIT = 3.0
VON = (1.80, 2.50)


def gate_time(v, active, tail, cx=CXS[0]):
    """From X=4.125, initial load down to 1.8 V then a declining sink."""
    _, tp, tx = timing(cx, tail, active)
    if v <= 1.8:
        return tp + tx * log(1.8 / v)
    d = RX * active * .001
    return RX * cx * .001 * log((4.125 + d) / (v + d))


def remaining(v0, duration, r, bias):
    veq = bias * r
    return veq + (v0 - veq) * exp(-duration / (.001 * r * CS))


def sample_sensor(active, tail, hold, assume, bias):
    """Switched RC control. No credit for eFuse, UVLO or SHDN pin loads.

    After Q1402 becomes ineffective the 6364-ohm DC feedback path is used
    with full reservoir storage. Compare an imposed actual 11 ms dump.
    """
    first = gate_time(hold, active, tail) if hold else TM + 11.
    effective = max(0., first - TM)
    left = remaining(VS, effective, RD, bias)
    def fall_time(v):
        if left <= v:
            return TM + .001 * RD * CS * log((VS - RD*bias)/(v - RD*bias))
        if v <= RFB * bias:
            return None
        return TM + effective + .001 * RFB * CS * log((left - RFB*bias)/(v - RFB*bias))
    def gate(t):
        q = max(0., t - TM)
        return remaining(remaining(VS, min(effective, q), RD, bias),
                         max(0., q-effective), RFB, bias)

    need = LIMIT - ERR - assume
    wait = fall_time(need)
    sev = exposure(OILS[-1], 158.5, 0., CXS[0], tail, 5.30, .050, 1.,
                   wait if wait is not None else 1.e4, active)
    # No PMOS conduction up to a concrete failure instant whenever
    # Vsg is still below threshold. Evaluate an initially charged port
    # with the real 100k pull. This is an independent sign construct.
    open_case = exposure(OILS[2], 105000., 0., CXS[0], tail,
                         VS, 0., 0., 0., active)
    t = open_case['peak_ms']
    fully_off = gate(t)
    return dict(active_mA=active,tail_mA=tail,Q1402_cutoff_V=hold,
        Q1402_time_ms=effective,VSG_target_V=assume,gate_target_V=need,
        reverse_uA=bias*1e6,gate_at_cutoff_V=left,
        gate_near_X_zero_V=gate(gate_time(.10,active,tail)),
        effective_by_ms=wait if wait is not None else 'never',
        conservative_mV=sev['with_hold_mV'],passive_peak_ms=t,
        passive_margin_mV=open_case['margin_mV'],gate_at_peak_V=fully_off,
        VSG_max_to_peak_V=VS-fully_off,
        possible_passive_miss=open_case['margin_mV']<0. and VS-fully_off<.50)


def compare_x(active, tail, vsg, r, cutoff=.30, cx=CXS[0]):
    target = LIMIT - ERR - vsg
    hit = gate_time(target, active, tail, cx)
    # The upstream source must stop sustaining OIL before we count charge
    # extraction. Retain full OIL until both conditions hold.
    start = max(hit, cutoff)
    def sample(t):
        return exposure(OILS[-1],1.05*r+1.,0.,cx,tail,5.30,.050,1.,t,active)
    z = sample(start)
    if sample(0.)['with_hold_mV'] <= 0.:
        latest = 0.
    else:
        hi = gate_time(.001, active, tail, cx)
        latest = bisection(0.,hi,lambda t:sample(t)['with_hold_mV']<=0.)
    return dict(active_mA=active,tail_mA=tail,X_uF=cx,VSG_target_V=vsg,
        gate_target_V=target,resistor_ohm=r,earliest_ms=hit,
        X_to100mV_ms=gate_time(.10,active,tail,cx),enforced_cutoff_ms=cutoff,
        bounded_until_ms=start+z['to3_ms'],latest_effective_ms=latest,
        time_guard_ms=latest-start,voltage_guard_mV=z['with_hold_mV'])


def evaluate(emit, records):
    charge=[r for r in records('buck/sensor-oil-charge-HOLD.csv') if r['design']=='True']
    fresh=min(float(r['port_guard_mA']) for r in charge if r['life']=='fresh')
    life=min(float(r['port_guard_mA']) for r in charge if r['life']=='life')
    assert abs(fresh-.0225035)<.00001 and abs(life-.112901)<.00001
    bleed=records('buck/watch-bleed-HOLD.csv')
    assert max(float(r['C_uF']) for r in bleed)==CS
    sensor=[sample_sensor(a,t,level,v,i) for a,t,level,v,i in product(
        (55.,930.,1030.),(7.5,50.),(0.,2.5,1.8,1.0),VON,(0.,.0001))]
    emit('pmos-sensor',sensor)
    assert any(r['possible_passive_miss'] for r in sensor)
    # A slow sustained level can expose the source to the full load.
    # At 250uA a single device already exceeds both residual budgets.
    off=[]
    for x,o,g in product((5.1,4.87,4.84,4.65,4.5,4.125,0.),
                         (0.,4.90,5.10,5.25,5.30),(-.10,0.,.10)):
        v=o+g-x
        off.append(dict(gate_V=x,oil_V=o,offset_V=g,VSG_V=v,
            abs_spare_V=8.-abs(v),threshold_spare_mV=(.5-v)*1e3,
            at_250uA_VDS_V=o+g-.00025*157.5,
            fresh_at_threshold_uA=(fresh-.25)*1e3,
            life_at_threshold_uA=(life-.25)*1e3))
    emit('pmos-static',off)
    # 5.1 V on the gate while oil is discharged, and the converse.
    # Trap both a warm restart and a partly energized shutdown.
    assert min(r['abs_spare_V'] for r in off)>2.5
    assert any(r['VSG_V']>.90 and r['gate_V']>=4.125 for r in off)
    xy=[compare_x(a,t,v,r,c) for a,t,v,r,c in product(
        (55.,1030.),(7.5,50.,100.,150.),VON,(47.,82.,100.,150.,180.),(.30,1.,5.,11.))]
    emit('pmos-X',xy)
    assert min(r['voltage_guard_mV'] for r in xy if r['tail_mA']==50. and r['resistor_ohm']==150. and r['enforced_cutoff_ms']==.3)>0.
    assert any(r['voltage_guard_mV']<0. for r in xy if r['tail_mA']==100.)
    loads=[]
    for r,p in product((47.,82.,100.,150.,180.),(0.,75.)):
        rail=5.35
        amps=rail/(.95*r)
        peak=rail*amps*.25
        # Maximum transistor loss on the resistive load line occurs at
        # half the supply. This figure applies even to a slow gate ramp.
        loads.append(dict(resistor_ohm=r,sensor_mA=p,highest_mA=amps*1000,
             possible_port_mA=p+.850+amps*1000,
             resistor_W=rail*amps,resistor_derating_W_per_500mW_125C=.5*30./85.,
             max_PMOS_W=peak,max_DC_Rtheta_125C=25./peak,
             gate_on_at_1V8_mW=.2*amps*amps*1000.,
             overlap_extra_uC_per_ms=amps*1e3,
             max_FET_K_at_90K_W=90.*peak,peak_sensor_demand_mA=amps*1e3+p+2.840+.802))
    emit('pmos-stress',loads)
    gates=[]
    for slew,cap in product((.015,.300,1.,5.86,100.,1000.),
                            (.731, .808, 2., 5.)):
        # 1 nF × 1 V/ms = 1 microamp. For independent drive sum
        # the magnitudes of source and gate slew before this lookup.
        gates.append(dict(delta_V_ms=slew,effective_nF=cap,
           displacement_uA=cap*slew,terminal_charge_nC=5.40*cap,
           high_Z_lift_mV=cap*5.4/CXS[0],positive_uA=cap*slew+.1,
           fresh_uA=fresh*1e3-cap*slew-.1))
    emit('pmos-gate',gates)
    return xy
