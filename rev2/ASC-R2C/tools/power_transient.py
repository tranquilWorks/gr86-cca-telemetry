"""Reduced-order ASC-R2B COT buck during startup, load transitions and source interruption."""
import csv
from pathlib import Path
import sys


def simulate(source, load, softstart, c_scale, dt, initial=.15, fault=False, bulk_path=None,
             reference_v=1.2, divider_scale=1.0, excitation_input_f=0.):
    # Piecewise linear power switches. Timestamps are integer ticks to limit drift.
    coil = 47e-6 * .8
    cin, cout = 6.7e-6*c_scale, 44e-6*c_scale
    rin, dcr, rdson, vf = .47, .09, .25, .65
    ra, ca, cb, rt, rb = 22e3, 3.3e-9, 30e-12, 309e3, 100e3
    rt *= divider_scale
    vin = out = il = vca = vcb = gps_cap = 0.0
    on_until = off_until = 0.
    enabled_at = pg_since = None
    excitation_voltage = 0.0
    bulk_voltage = 0.0
    unload_high = 0.0
    pg, last_pg = False, False
    pg_start = pg_return = None
    peak = source_peak = dip_peak = post_low = steady_hi = 0.
    steady_lo = pre_dip_lo = float("inf")
    pulses = settled_steps = 0
    diode_j = coil_j = fet_j = source_j = load_j = 0.
    for tick in range(round(.019/dt)):
        t = tick*dt
        # Fixture upstream of R110. Ramp, loaded operation, dropout, then restart.
        if t < .001:
            drive = source*t/.001
        elif .009 <= t < .011:
            drive = 0.
        elif .011 <= t < .012:
            drive = source*(t-.011)/.001
        else:
            drive = source
        if enabled_at is None and vin >= 1.5*(1+100/26.1):
            enabled_at = t
        if vin < 1.4*(1+100/26.1):
            enabled_at = None
            on_until = t
        reference = 0. if enabled_at is None else reference_v*min(1.,(t-enabled_at)/softstart)
        fb = out + vca - vcb
        if enabled_at is not None and fb < reference and t >= max(on_until, off_until):
            ton = 14.7e3/(2.5e9*vin)
            on_until = t+ton
            off_until = on_until+(.25e-6 if ton<.3e-6 else .05e-6)
            if .007 <= t < .008:
                pulses += 1
        on = t < on_until
        # Output resistance is defined by the stated current at 5 V. The load rises at 6 ms.
        resistance = 5 / (initial if t < .006 or .008 <= t < .009 else load)
        if fault and t >= .0075:
            resistance = .10
        iout = out / resistance
        sw = vin-rdson*il if on else (-vf if il>0 else out)
        current = (drive-vin)/rin
        # An upstream fixture can sink current during the 0-V stimulus.
        vin += dt*(current-(il if on else 0.)-vin/126100)/cin
        # C401 sits beyond R128 and R401, both fitted jumpers. Lump their loop at 0.10 ohm.
        gps_charge = (out-gps_cap)/.10
        gps_cap += dt*gps_charge/(22e-6*c_scale)
        # During the selected settled-state step, U152 may already be fully enhanced.
        # Its bulk is precharged for this sensitivity, and isolated in the startup/fault cases.
        bulk_charge = 0.
        if bulk_path is not None and .0058 <= t < .009:
            bulk_charge = (out-bulk_voltage)/bulk_path
            bulk_voltage += dt*bulk_charge/(470e-6*.8+22e-6*c_scale)
        else:
            bulk_voltage = out
        # New +5V ceramic bank behind the R128 jumper. Use a separate lumped path
        # to retain the GNSS branch and its separate fitted jumper independently.
        excitation_charge = 0.
        if excitation_input_f:
            excitation_charge = (out-excitation_voltage)/.10
            excitation_voltage += dt*excitation_charge/(excitation_input_f*c_scale)
        out += dt*(il-iout-gps_charge-bulk_charge-excitation_charge)/cout
        il = max(0.,il+dt*(sw-out-dcr*il)/coil)
        if fault and on and il >= 3.7:
            # Stop at the minimum published limit; the proprietary foldback timer is unmodeled.
            return (t-.0075)*1e6
        iq = (fb-out)/rt+fb/rb
        vca += dt*((sw-(out+vca))/ra-iq)/ca
        vcb += dt*iq/cb
        if fb < 1.08 or enabled_at is None:
            pg, pg_since = False, None
        elif fb >= 1.14:
            if pg_since is None:
                pg_since = t
            if t-pg_since >= 5e-6:
                pg = True
        elif not pg:
            pg_since = None
        if pg and not last_pg:
            if pg_start is None:
                pg_start = t
            if t >= .011 and pg_return is None:
                pg_return = t
        last_pg = pg
        peak = max(peak,il)
        source_peak = max(source_peak,current)
        if .006 <= t < .007:
            pre_dip_lo=min(pre_dip_lo,out)
        if .007 <= t < .008:
            steady_lo=min(steady_lo,out)
            steady_hi=max(steady_hi,out)
            diode_j+=dt*(0 if on else il*vf)
            fet_j+=dt*(il*il*rdson if on else 0.)
            coil_j+=dt*il*il*dcr
            source_j+=dt*current*drive
            load_j+=dt*iout*out
            settled_steps+=1
        if .008 <= t < .009:
            unload_high=max(unload_high,out)
        if .0105 <= t < .011:
            dip_peak=max(dip_peak,out)
        if t >= .0189:
            post_low=out if post_low==0 else min(post_low,out)
    if fault:
        raise ValueError("Specified overload did not reach the current-limit boundary")
    if pg_start is None or pg_return is None or settled_steps==0 or peak>=3.7:
        raise ValueError("Outside model scope or failed restart. Inspect current limit and PGOOD.")
    return [pg_start*1000,pg_return*1000,pre_dip_lo,steady_lo,steady_hi,post_low,dip_peak,
            peak,source_peak,pulses,diode_j*1000,fet_j*1000,coil_j*1000,load_j/source_j,unload_high]


def run_case(case):
    src, initial, amp, ss, fraction, ns, path = case
    values = simulate(src, amp, ss/1000, fraction, ns*1e-9, initial, bulk_path=path)
    # Fault-to-limit is a separate isolated source test. Leave it blank in enabled-bank runs.
    limit = "" if path is not None else f"{simulate(src,amp,ss/1000,fraction,ns*1e-9,initial,fault=True):.7g}"
    return [src, path, initial, amp, ss, fraction, ns, *[f"{p:.7g}" for p in values], limit]


if __name__ == "__main__":
    # Fail if the design BOM is changed without revisiting the model.
    root=Path(__file__).resolve().parents[1]
    with (root/"manufacturing/by-designator.csv").open() as stream:
        fitted={r["Designator"]:r["MPN"] for r in csv.DictReader(stream)}
    expected={"U121":"LM5013QDDARQ1","D121":"RB088LAM150TFTR","L121":"SRP1265A-470M",
              "R121":"RT0603BRD0714K7L","R124":"CRCW060322K0FKEA","R110":"HoRS2512-2W-470mR-1%",
              "R122":"RT0805BRD07309KL","R123":"TNPW0603100KBEEA","C125":"C0603C332J1GAC7867",
              "C126":"AC0603JRNPO9BN300","C127":"MCAST32MSB7226KPNA01","C128":"MCAST32MSB7226KPNA01",
              "C162":"PXTE010M477E040STU","C151":"MCAST32MSB7226KPNA01","U152":"TPS22953QDQCRQ1",
              "C401":"MCAST32MSB7226KPNA01","R128":"CRCW12060000Z0EA","R401":"CRCW06030000Z0EA"}
    if any(fitted.get(k)!=v for k,v in expected.items()):
        raise ValueError("Power-stage BOM differs from model")
    writer=csv.writer(sys.stdout,lineterminator="\n")
    writer.writerow(("source_V","enabled_bulk_path_ohm","prior_load_at_5V_A","load_at_5V_A","soft_start_ms","C_fraction","timestep_ns","first_U121_PG_ms",
                     "restart_U121_PG_ms","load_step_min_V","steady_min_V","steady_max_V",
                     "restarted_min_V","dropout_end_max_V","peak_IL_A","peak_source_A","steady_kHz",
                     "diode_conduction_W","FET_conduction_W","coil_DCR_W","modeled_efficiency_fraction","unload_max_V","isolated_fault_to_min_limit_us"))
    from concurrent.futures import ProcessPoolExecutor
    cases = [(8,.60,.85,4.75,.5,5,None),(8,.60,.85,4.75,.5,2.5,None),
             (9,.15,.75,4.75,.5,5,None),(9,.15,.99,1.75,.5,5,None),
             (12,.15,.75,3.5,1,5,None),(16,.15,.75,1.75,.5,5,None),
             (8,.60,.85,4.75,.5,5,.05),(8,.60,.85,4.75,.5,5,.15),
             (9,.15,.99,1.75,.5,5,.15),(16,.15,.75,1.75,.5,5,.15)]
    with ProcessPoolExecutor(max_workers=4) as pool:
        for row in pool.map(run_case,cases):
            writer.writerow(row)
