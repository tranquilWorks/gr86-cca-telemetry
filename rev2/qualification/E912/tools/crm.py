"""R165 board-specific copper, pulse limits and rejection controls. No steady 2 W credit."""
from itertools import product
import json
from math import log
from pathlib import Path
import sys

from gerbonara import GerberFile
import shapely as sh
from results import HOME, fitted, read, require, output, table
sys.path.insert(0,str(HOME.parents[1]/"reviews/ASC-R2D-B3-E6-engineering/tools"))
from cam_geometry import object_shape

w=Path(sys.argv[1])
parts,pins=fitted()
nets={"1":"3V3_SOURCE","2":"3V3_DISCHARGE_DRAIN"}
require(pins["R165"]==nets and parts["R165"]["MPN"]=="CRM2512-FX-4R70ELF","R165")
board=json.loads((w/"evidence/board.json").read_text())
require(not any(z["n"] in nets.values() for z in board["z"]),"additional pours")
out=HOME/"checks/power"
# Deliberately overcount thermal support. Include other parts' pads, remote
# branches, internal layers and barrels' annular disks before drill removal.
# A fail even here rules out assuming the datasheet pad + trace condition.
rows=[]
pad={}
for layer,ext in enumerate(("gtl","g1","g2","g3","g4","gbl")):
    film=GerberFile.open(next((w/"readback/films").glob("*."+ext)))
    for p,n in nets.items():
        objs=[o for o in film.objects if isinstance(o.attrs,dict) and o.attrs.get(".N")==(n,)]
        require(all(o.polarity_dark for o in objs),n)
        metal=sh.union_all([object_shape(o) for o in objs])
        if not layer:
            o,=[o for o in objs if list(o.attrs.get(".P",()))[:2]==["R165",p]]
            pad[p]=object_shape(o)
            require(metal.covers(pad[p].centroid),"pad")
        q=pad[p].centroid
        rows.append(dict(net=n,layer=layer+1,objects=len(objs),pad_mm2=pad[p].area if not layer else 0.,
                         within_5mm=metal.intersection(q.buffer(5,quad_segs=64)).area,
                         within_10mm=metal.intersection(q.buffer(10,quad_segs=64)).area,
                         gross_mm2=metal.area))
table(out/"CRM-copper.csv",rows)
gross=sum(r["gross_mm2"] for r in rows)
top=sum(r["gross_mm2"] for r in rows if r["layer"]==1)
require(105<gross<110 and 25<top<27 and gross<300,"area control")
require(abs(pad["1"].distance(pad["2"])-2.7)<.002,"land gap")
for t in pad.values():
    x,y,u,v=t.bounds
    require(abs(u-x-2.45)<.001 and abs(v-y-3.70)<.001,"pad dimensions")
g=[r for r in read(out/"gates.csv") if r["divider_ohm"]=="2200"]
require(len(g)==1664 and max(float(r["overlap_us"])for r in g)<.1,"gate challenge")
trials=read(out/"CRM.csv")
require(len(trials)==384 and all(r["sustained_drive_OK"]=="False" for r in trials),"control")
# 1% initial, up to 200 ppm/K over 100 K, 1% rated-load change plus
# two more points for interactions and service. This wider stress must
# cover the original +/-3.5% sensitivity. It is not a lifetime promise.
# Carry the largest L and peak separately. Charge the full magnetic energy
# and a worst-case 0.1 us of continued sourcing to R165. This is conditional
# on the current, timing and voltage contracts and no repeated drive.
mag=read(out/"L151.csv")
imax=max(float(r["peak_A"])for r in mag)
lmax=max(float(r["L_uH"])for r in mag)
previous=max(float(r["peak_A"]) for r in mag if float(r["Vin_V"])<=5.1)
require(2.770<previous<2.771 and 2.840<imax<2.841 and abs(lmax-8.16)<1.e-6,"L151 stress")
def excess(i):
    return .0005*lmax*i**2+3.46*i*.0001
extra_mJ=excess(imax)
# Keep the entire artificial crossing (2.5 A load, minimum-L ripple,
# maximum stored L, plus sustained high input) in the thermal budget.
# Independently bound when its remaining energy can reach the resistor.
# With no further sourcing and SW <= 0 after the 0.1 us overlap, while
# Vout >= 0.30 V, di/dt <= -0.30/Lmax until forward current reaches zero.
# During this interval allow no progress at all in discharging. Then start
# the entire RC decay afresh at 3.46 V. Conditional on the node never
# rising above that limit, sufficient drain conduction, no later pulse
# and the measured time integral of the freewheel voltage. Check both
# crossings and rebound on an actual assembly including reverse feed.
free_ms=lmax*imax/.30*.001
require(0<free_ms<.078,"freewheel bound")
timing=[]
pulses=[]
for r,cap,extra,series in product((4.7*.94,4.7*.965,4.7*1.035,4.7*1.06),
                                    (40.,103.2,150.),(0.,1432.08),(0.,.75)):
    p=3.46**2/r
    length=(cap+extra)*(r+series)*log(3.46/.30)*.001+.0001
    legacy=(cap+extra)*3.46**2*.0005+p*.0001
    energy=(cap+extra)*3.46**2*.0005+extra_mJ
    # Extra work can hold up a passive decay. If source V > .30, at least
    # V^2/(R+series) is dissipated in the equivalent discharge path.
    # Use the worst effective series loss at the lowest counted voltage.
    guarded=length+extra_mJ*(r+series)/.30**2
    for bound in (5.10,5.25,5.35,5.50):
        peak=max(float(t["peak_A"]) for t in mag if float(t["Vin_V"])<=bound)
        hold=length+excess(peak)*(r+series)/.30**2
        timed=length+lmax*peak/.30*.001
        limit=25. if extra else 4.2
        timing.append(dict(Vin_upper_V=bound,peak_A=peak,R165_ohm=r,local_uF=cap,backfeed_uF=extra,
              series_ohm=series,energy_only_ms=hold,threshold_ms=limit,energy_only_ok=hold<limit,
              freewheel_ms=timed,freewheel_ok=timed<limit,required_SW_max_V=0.))
    pulses.append(dict(R165_ohm=r,local_uF=cap,backfeed_uF=extra,series_ohm=series,peak_W=p,
                       peak_A=3.46/r,cap_screen_mJ=legacy,extra_mJ=extra_mJ,energy_mJ=energy,
                       cap_above_300mV_ms=length,above_300mV_ms=guarded,freewheel_ms=length+free_ms,tail_W=.30**2/r))
table(out/"CRM-pulses.csv",pulses)
require(len(timing)==192 and all(t["freewheel_ok"] for t in timing) and
        {t["Vin_upper_V"]for t in timing if not t["energy_only_ok"]}=={5.35,5.50},
        "independent discharge envelopes")
table(out/"CRM-release.csv",timing)
limits={}
for extra,name in ((0.,"isolated"),(1432.08,"failed isolation")):
    m={k:max(t[k]for t in pulses if t["backfeed_uF"]==extra)
       for k in ("peak_W","peak_A","cap_screen_mJ","energy_mJ","cap_above_300mV_ms","above_300mV_ms","freewheel_ms","tail_W")}
    require(m["cap_above_300mV_ms"]<(2.2 if not extra else 23.) and
            m["cap_screen_mJ"]<(.90 if not extra else 9.48) and m["peak_W"]<2.72,"pulse control")
    # Preserve the original 5.10 V energy-only gate even when the
    # freewheel estimate is shorter. Do not use it to reduce pulse width.
    historical=max(t["energy_only_ms"] for t in timing if t["backfeed_uF"]==extra and t["Vin_upper_V"]==5.10)
    require(max(historical,m["freewheel_ms"])<(4.2 if not extra else 25.) and
            m["energy_mJ"]<(.94 if not extra else 9.52),"residual energy screen")
    limits[name]=m
# Inverse thermal budget for a passive linear RC thermal network.
# Bound power by a DC tail plus finite, nonnegative pulses. For any
# decreasing impulse response h, each previous pulse contributes at most
# E*h(k*period-width). Integrating h on preceding disjoint intervals of
# length period-width bounds the sum by E*Rtheta/(period-width).
# Add the current pulse as a rectangle Ppk*Ztheta(width).
# This is an acceptance locus, not a prediction of the installed thermal path.
budget=[]
for (name,m),temp,spacing,theta in product(limits.items(),(60,70,85,105),(.05,.14,.56,1.),(25,50,75,100,150,250,500)):
    wsec=m["above_300mV_ms"]*.001
    prior=theta*(m["tail_W"]+m["energy_mJ"]*.001/(spacing-wsec))
    max_z=(125-5-temp-prior)/m["peak_W"]
    budget.append(dict(group=name,ambient_C=temp,min_period_s=spacing,Rth_K_W=theta,
        pulse_width_ms=m["above_300mV_ms"],past_and_tail_rise_K=prior,max_pulse_Zth_K_W=max_z,
        feasible_positive_transient=max_z>0,interval_contract=spacing>=.14,
        permitted_operating_mode=name=="isolated" and spacing>=.14))
require(any(t["max_pulse_Zth_K_W"]<0 for t in budget) and
        any(t["max_pulse_Zth_K_W"]>5 for t in budget),"thermal rejection controls")
table(out/"CRM-budget.csv",budget)
output(out/"CRM-screen.json",dict(conditions_mm2=300,gross_all_layers_mm2=gross,
       gross_component_face_mm2=top,steady_rating_credited=False,watts_with_drive_min=3.46**2/(4.7*1.06),
       previous_5V1_peak_A=previous,peak_A_screen=imax,max_L_uH=lmax,residual_mJ=extra_mJ,upper_bounds=limits,ceiling_C=125,measurement_reserve_K=5,
       status="HOLD. Qualify board pulse and repetition with manufacturer, thermal transient and endurance tests. No sustained drive. At 5.35 and 5.50 V stress the isolated energy-only screen misses 4.2 ms. Require the actual freewheel waveform and 0.30 V crossing including rebound."))
print("R165 all layers",gross,"top",top,limits["isolated"])
