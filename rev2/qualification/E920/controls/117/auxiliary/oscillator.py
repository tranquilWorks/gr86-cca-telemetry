"""Supply, jitter, transfer and fault checks for the proposed U151 synchronizer."""
from argparse import ArgumentParser
from itertools import product
from math import exp,log,pi,sqrt
from report import table,require
from storage import integration
from synchronize import NOM
from limits import PROTECTION_A

# Values here are hostile electrical models. A test condition in the
# component sheet is not silently converted to a guaranteed waveform.
ERR=.10
EDGE_NS=30.
YH=5.5
PULL=25000.
SYNC_PF=25.
OUT_PF=5.
MAX_KHZ=700.


def tuning(write):
    # AT0603 V6 table 4. Sum all tolerances, even those specified for
    # distinct test populations. Keep the sulfur exposure independent.
    trials=(.05,.10,.30,.10,.10,.10,.30,.05,.10,.10)
    history=.001+.003125+sum(.01*p+.05/80600 for p in trials)+.10/80600
    out=[]
    for wear,jitter,age,psrr in product((.001,.004125,history,history+.04+.05/80600,.060,.100),
                             (0.,.0038,.010,.020,.05),(.0,.0025),(.0,.0055)):
        # Conservative extra supply perturbation even though the full
        # oscillator tolerance already spans specified temperature and supply.
        def f(s,variation):
            return NOM*(1+.022*s)*(1.+age*s)*(1.+psrr*s)/(1.-wear*s)*(1.+variation*s)
        low,high=f(-1,jitter),f(1,jitter)
        steady_lo,steady_hi=f(-1,0.),f(1,0.)
        active=.6586+PROTECTION_A
        up=5.-3.3547-(.093+.023)*active
        dn=3.3547+(.061+.023)*active
        ripple=1e6*up*dn/(up+dn)/(6.8*NOM)
        out.append(dict(R_fraction=wear,additional_supply=psrr,aging=age,modulation=jitter,
               nominal_kHz=NOM,nominal_ripple_mA=ripple,nominal_spare_mA=ripple-250.,
               master_25yr_ppm=90.*sqrt(25.*8.77),center_low=steady_lo,center_high=steady_hi,
               center_spare_kHz=min(steady_lo-560.,690.-steady_hi),
               low_kHz=low,high_kHz=high,U121_gap_kHz=low-560.,
               ramp_to_legacy_band_kHz=min(low-490.,775.-high),
               delay_extreme_us=100.*500000./steady_lo))
    table('sync-drift',out,write)
    fit=[d for d in out if d["R_fraction"]<=.06 and d["modulation"]<=.010]
    require(all(min(d[k] for k in ("center_spare_kHz","nominal_spare_mA","ramp_to_legacy_band_kHz",
                    "U121_gap_kHz"))>0 for d in fit) and any(d["center_spare_kHz"]<0 for d in out),
            "SET and oscillator interval")
    print("Frequency envelope including lifetime and ±1% variation",
          min(d["low_kHz"] for d in fit),max(d["high_kHz"] for d in fit),history)


def transfer(write):
    out=[]
    # Evaluate independently at every component vertex and with a
    # separate high impedance input pole. 90 ohm drive and 100 mV static
    # error exceed 1 mA data and bracket the higher current endpoints.
    for y,sr,sd,rp,pf,loss in product((2.25,3.5,4.55,5.1,5.5),
                    (-1,1),(-1,1),(PULL,100000.,1000000.),(5.,SYNC_PF,100.,250.),(.0,.1)):
        rt=2200.*(1+sr*ERR)
        rb=1./(1./(10000.*(1+sd*ERR))+1./rp)
        raw=y-.001*363.-.020
        rout=900.*loss
        tau=(rt+rout)*rb/(rt+rout+rb)*pf/1000.
        # Oppose the logic detector by 50 mV plus 10 uA external leakage.
        hi=(raw-loss-.05-.00001*(rt+rout))*rb/(rt+rout+rb)
        lo=(loss+.05+.00001*(rt+rout))*rb/(rt+rout+rb)
        top=(y+.05+.00001*rt)*rb/(rt+rb)
        undershoot=(-.05-.00001*rt)*rb/(rt+rb)
        # Independent thresholds, settling from most hostile initial state.
        tr=EDGE_NS+tau*log((hi-undershoot)/max(.00001,hi-1.8))
        tf=EDGE_NS+tau*log((top-lo)/(.8-lo))
        width=.47*1e6/MAX_KHZ
        cap=(pf+OUT_PF)*1.e-12*y*MAX_KHZ*1e3
        base=.000283+1.03/(80600.*.94)+.000000020
        high_dc=(y+.05)/(rt+rb)+10.e-6
        average=base+cap+.53*high_dc
        stuck=base+high_dc
        peak=(y+.05)/rt
        thermal=y*max(stuck,average)
        rows=dict(Y_V=y,R179=rt,R180=10000.*(1+sd*ERR),pull_ohm=rp,
                load_pF=pf,Rout=rout,low_ceiling=lo,high_floor=hi,high_ceiling=top,
                Vplus_floor=raw,supply_mV=1000*(raw-2.25),high_mV=1000*(hi-1.8),
                low_mV=1000*(.8-lo),max_operating_mV=1000*(5.-top),
                negative_offset_V=undershoot,negative_absolute_mV=1000*(.30+undershoot),
                high_stable_ns=width-tr,low_stable_ns=width-tf,
                min_pulse_extra_ns=width-max(tr,tf)-100.,
                avg_uA=average*1e6,stuck_high_uA=stuck*1e6,
                budget_uA=(.001-max(stuck,average))*1e6,
                buffer_peak_mA=peak*1e3,at_60C_junction_C=60.+192.*thermal,
                max_ambient_C=125.-192.*thermal)
        out.append(rows)
    table('sync-input',out,write)
    fit=[r for r in out if r["load_pF"]<=SYNC_PF and r["Y_V"]>=3.5]
    for k in ("supply_mV","high_mV","low_mV","max_operating_mV","negative_absolute_mV",
              "min_pulse_extra_ns","budget_uA"):
        q=min(d[k] for d in fit)
        print("Clock margin",k,q)
        require(q>0,k)
    require(max(d["buffer_peak_mA"] for d in fit)<20 and min(d["budget_uA"] for d in out)<0 and
          min(d["min_pulse_extra_ns"] for d in out)<0 and min(r["high_mV"] for r in out)<0,
          "load and dropout controls")


def feed(write):
    rows=[]
    for r,c,f,delay,v in product((297.,363.),(.035,.156),(440.,490.,560.,620.,690.,775.),
                       (1.,10.,100.,200.),(3.5,4.55,5.10,5.5)):
        tau=r*c
        transfer=1./sqrt(1.+(2.*pi*f*.001*tau)**2)
        # Each master edge may claim all outgoing capacitive charge and
        # the high-state divider current for .53 of a 550 kHz period.
        q=(OUT_PF+SYNC_PF)*v*1e-6+.000680*.53*1000./550.
        readiness=8*tau+delay*500.*1000./560.
        rows.append(dict(R181_ohm=r,C176_uF=c,f_kHz=f,Y_V=v,tau_us=tau,
              ripple_frac=transfer,oscillation_mV_from_100mV=100.*transfer,
              CLK_dc_fraction_from_100mV=.0055*.1*transfer,one_edge_mV=1000.*q/c,
              startup_ratio=delay,ready_ms=.001*readiness,lead_ms=140.-.001*readiness,
              R181_steady_mW=1.e-3*r,R181_step_mW=1000.*v*v/r,
              R181_step_uJ=.5*c*v*v,recommended_headroom_mV=1000*(5.50-v)))
    table("sync-filter",rows,write)
    require(all(r["lead_ms"]>0 for r in rows if r["startup_ratio"]<=100.) and
            min(r["lead_ms"] for r in rows)<0 and max(r["ripple_frac"] for r in rows)<.035,
            "filter and startup controls")
    retained=[]
    for c,en,post in product((210.56,376.,470.),(30.,40.,60.),(.040,.041,.042,.060,.100)):
        turn=4.25-.125-.1-.93*(.12+(50.+en)/c)
        end=turn-post*4200./c
        gate=end-.05-11e-6*7024.4
        retained.append(dict(C162_uF=c,enable_loss_us=en,post_mA=post*1000.,
            off_mV=1000*(turn-3.5),held_V=end,gate_mV=1000*(gate-2.50),
            post_cutoff_limit_mA=1000*(turn-.05-11e-6*7024.4-2.5)*c/4200.))
    fit=[r for r in retained if r["enable_loss_us"]==30. and r["post_mA"]<=42.]
    table("sync-retained",retained,write)
    require(all(min(d["off_mV"],d["gate_mV"])>0 for d in fit) and
            min(d["gate_mV"] for d in retained)<0,"retention under oscillator and charger current")
    print("Retention mV incl 2mA post-cutoff overrun",min(d["gate_mV"] for d in fit))


def ngspice(write,spice):
    lines=['E920 divided clock supply and input slew verification',
           '.options method=gear reltol=0.0002']
    groups=[]
    keys=[]
    # Forced opposing corners with extra 100 mV peak Y ripple. Track
    # actual series drop as the output charges the distributed node.
    for i,(state,duty,q,extreme) in enumerate(product((-1,1),(.47,.53),(0,1),(0,1))):
        y=3.60 if state<0 else 5.40
        rfeed=363. if state<0 else 297.
        cfeed=.035 if q else .156
        rr=2420. if state<0 else 1980.
        rb=9000. if state<0 else 11000.
        rp=25000. if state<0 else 1e6
        pin=250. if extreme else 25.
        gap=.02*state
        leakage=10.*state
        period=1.e6/MAX_KHZ
        offset=2000.
        lines.extend([
           f'Vy{i} y{i} 0 SIN({y} .1 {440 if q else 560}k)',
           f'Rf{i} y{i} clk{i} {rfeed}',
           f'Cf{i} clk{i} 0 {cfeed}u',
           f'Id{i} clk{i} 0 297u',
           f'Vp{i} p{i} 0 PULSE(0 1 {offset}n 30n 30n {period*duty-30.}n {period}n)',
           f'Braw{i} drv{i} 0 V=.100+{gap}+v(p{i})*(v(clk{i})-.20)',
           f'Rd{i} drv{i} out{i} 90',
           f'Bsupply{i} clk{i} 0 I=max(0,v(p{i})*v(drv{i},out{i})/90)',
           f'Cout{i} out{i} 0 5p',
           f'Rupper{i} out{i} sync{i} {rr}',
           f'Vreturn{i} g{i} 0 {gap}',
           f'Rlower{i} sync{i} g{i} {rb}',
           f'Rbias{i} clk{i} sync{i} {96500 if state>0 else 103500}',
           f'Rpull{i} sync{i} 0 {rp}',
           f'Cpin{i} sync{i} 0 {pin}p',
           f'Iloss{i} 0 sync{i} {leakage}u',
           f'.meas tran vplus{i} MIN v(clk{i}) FROM=2u TO=30u',
           f'.meas tran vv{i} MAX v(clk{i}) FROM=2u TO=30u',
           f'.meas tran hipeak{i} MAX v(sync{i}) FROM=2u TO=30u',
           f'.meas tran lopeak{i} MIN v(sync{i}) FROM=2u TO=30u',
           f'.meas tran high{i} FIND v(sync{i}) AT={offset+12.*period+period*duty-130}n',
           f'.meas tran low{i} FIND v(sync{i}) AT={offset+13.*period-130}n',
           f'.meas tran avg{i} AVG i(Vy{i}) FROM=15u TO=30u'])
        keys.extend(k+str(i) for k in ("vplus","vv","hipeak","lopeak","high","low","avg"))
        groups.append(dict(source=y,pin_pF=pin,duty=duty,bypass_uF=cfeed,R181=rfeed,R179=rr,R180=rb,
                           pull=rp,osc_offset=gap))
    lines+=['.tran 1n 30u 0 1n','.end','']
    result=integration("sync-edge","\n".join(lines),keys,spice,write)
    if not result:
        return
    for i,r in enumerate(groups):
        def get(name):
            return result[name+str(i)]
        r.update(Vplus_floor=get("vplus"),Vplus_ceiling=get("vv"),
                 high_peak=get("hipeak"),low_peak=get("lopeak"),
                 high_130ns_mV=1000*(get("high")-1.8),low_130ns_mV=1000*(.8-get("low")),
                 short_window_avg_mA=-1000*get("avg"))
    table("sync-edge",groups,write)
    fit=[d for d in groups if d["pin_pF"]<=25.]
    require(all(d["Vplus_floor"]>=2.25 and d["Vplus_ceiling"]<=5.5 and
               0<=d["low_peak"]<d["high_peak"]<=5 and
               min(d["high_130ns_mV"],d["low_130ns_mV"])>0 for d in fit) and
            any(min(d["high_130ns_mV"],d["low_130ns_mV"])<0 for d in groups),"input waveform")
    print("Output levels before transitions, mV margin",min(d["high_130ns_mV"] for d in fit),
             min(d["low_130ns_mV"] for d in fit))

if __name__=="__main__":
    cli=ArgumentParser(description=__doc__)
    cli.add_argument("--write",action="store_true")
    cli.add_argument("--spice",action="store_true")
    args=cli.parse_args()
    tuning(args.write)
    transfer(args.write)
    feed(args.write)
    ngspice(args.write,args.spice)
