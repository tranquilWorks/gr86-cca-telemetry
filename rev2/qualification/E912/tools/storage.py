"""C407 charge stress against S6012_FM, 19 March 2026, FMR table on p7.

Use the published surge *test*, not an allowable pulse curve. The component
page's 150 uA continuous rating remains in effect. Never apply the family
test voltage to U401 or a populated board. Two-network check against a
current-limited charge bound, measured from the GNSS rail rising edge.
"""
from math import exp,log,sqrt
from results import HOME,read,require,table,output,fitted
p,n=fitted()
require(p["C407"]["MPN"]=="FMR0H104ZF" and p["C407"]["Assembly"]=="FACTORY_THT"
        and p["U401"]["MPN"]=="PA1616D" and p["R412"]["MPN"]=="CRCW0603100RFKEA" and
        n["U401"]["4"]==n["C406"]["1"]==n["R412"]["2"] and
        n["C407"]["1"]==n["R412"]["1"],"FMR charge path")
folder=HOME/"checks/power"
cases=[r for r in read(folder/"backup-source.csv") if r["bounded"]=="True"]
require(len(cases)==2560,"bounded corners")
def integral(peak,dc,tau,dt):
    k=peak-dc
    rem=exp(-dt/tau)
    q=dc*dt+k*tau*(1-rem)
    i2=dc**2*dt+2*k*dc*tau*(1-rem)+.5*k*k*tau*(1-rem**2)
    return q,i2
def corner(zipper):
    src=float(zipper["rail_V"])-float(zipper["diode_V"])
    cap,esr,ri,res,rtc,leak=[float(zipper[k]) for k in ("C_F","ESR_ohm","source_ohm","R412_ohm","rtc_uA","leak_uA")]
    a=rtc*1.e-6
    b=leak*1.e-6
    # One-pole reduction valid after the fast C406 mode. Compare gross step
    # against backup-source separately. Assume both reservoirs start empty.
    rs=ri+esr+res
    tau=rs*cap
    init=(src-ri*a)/rs
    pin_inf=src-ri*(a+b)
    pin0=src-ri*(a+init)
    v_inf=pin_inf-b*(esr+res)
    require(0<pin0<2<v_inf<=pin_inf<4.3 and init>b,"empty case")
    t_pin=tau*log((pin_inf-pin0)/(pin_inf-2))
    after=pin_inf-ri*(init-b)*exp(-t_pin/tau)
    require(abs(after-2)<1.e-10 and
            abs(float(zipper["bulk_peak_mA"])-1e3*init)<1.e-9,"charge law")
    # Matched assumed ESR and C. Surge charge only. Do not use the discharge
    # half, continuous leakage test or 1 kHz ESR as a substitute rating.
    surge=6.3/(150+esr)
    q_ref,i2_ref=integral(surge,0.,cap*(150+esr),30.)
    q_30,i2_30=integral(init,b,tau,30.)
    q,i2=integral(init,b,tau,300.)
    v=v_inf*(1-exp(-300./tau))
    require(abs((q-b*300)-cap*v)<1.e-9,"charge balance")
    v30=pin_inf-ri*(init-b)*exp(-30/tau)
    v300=pin_inf-ri*(init-b)*exp(-300/tau)
    off=v-a*(esr+res)
    # Cold-start through a strictly 150 uA source, ignoring leakage and
    # the extra resistor drop. This is an optimistic lower bound on time.
    restricted=cap*2/.000150
    return dict(rail_V=zipper["rail_V"],drop_V=zipper["diode_V"],C_F=cap,ESR_ohm=esr,
                R412_ohm=res,source_ohm=ri,rtc_uA=rtc,leak_uA=leak,
                pin_after_fast_mode_V=pin0,pin_30s_V=v30,pin_300s_V=v300,pin_loss_V=off,
                modeled_s_to_pin2V=t_pin,s_150uA_floor=restricted,
                initial_mA=1.e3*init,surge_test_initial_mA=1.e3*surge,
                peak_fraction=init/surge,I2t30_fraction=i2_30/i2_ref,
                I2t300_fraction=i2/i2_ref,charge30_fraction=q_30/q_ref,charge300_fraction=q/q_ref,
                rms300_mA=1000*sqrt(i2/300.),average300_uA=1.e6*q/300.,
                repeated_above_continuous=q/300.>.000150)
rows=[corner(r) for r in cases]
keys=["peak_fraction","I2t30_fraction","I2t300_fraction","charge30_fraction","charge300_fraction",
      "modeled_s_to_pin2V","pin_loss_V","s_150uA_floor","average300_uA","rms300_mA"]
stats={k:dict(low=min(r[k] for r in rows),high=max(r[k] for r in rows)) for k in keys}
require(stats["peak_fraction"]["high"]<1 and stats["I2t300_fraction"]["high"]<1 and
        stats["s_150uA_floor"]["low"]>300 and min(r["pin_loss_V"] for r in rows)>2,
        "stress bounds")
q=sum(r["repeated_above_continuous"]for r in rows)
require(q==2560 and stats["charge300_fraction"]["high"]>1.28,"cold-start duty control")
# If U401 is an input only, a charged reservoir cannot be assumed. With
# leakage or RTC drain the empty-cap voltage remains at the lower clamp.
require(all(max(0.,-300.*r["rtc_uA"]*1.e-6/r["C_F"])==0. for r in rows),"open source")
table(folder/"FMR-surge.csv",rows)
output(folder/"FMR-surge.json",dict(cases=len(rows),limits=stats,over_150uA_if_repeated_empty_300s=q,
    no_source_control_V=0,authority="S6012_FM p7 matched RC comparison. Supplier duty and actual PA1616D waveform pending.",
    operational="No guaranteed retention from empty. Verify cold boot even while VBACKUP is below 2 V. Test the actual duty."))
print("Matched FMR surge comparison",len(rows),q,stats)
