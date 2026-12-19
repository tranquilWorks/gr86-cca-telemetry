"""Qualified-part identity, empirical chart readings and deliberately separate tolerance stresses."""
from itertools import product
from math import log10, sqrt, pi
from results import HOME, fitted, output, read, require, table

MPN="CGA6M1X7S1A336M200AC"
pair=("C127","C128")
out=HOME/"checks/power"
parts,pins=fitted()
lands={r["ref"]:r for r in read(HOME/"checks/lands.csv")}
for ref in pair:
    a=parts[ref]
    require(a["MPN"]==a["SupplierMPN"]==MPN and a["LCSC"]=="C3833292" and
            a["Value"].split()[0]=="33u" and a["Footprint"]=="RevB:E912_TDK_CGA6_336",ref)
    require(pins[ref]=={"1":"5V_SOURCE","2":"GND"},ref)
    r=lands[ref]
    require(r["MPN"]==MPN and (r["gap_mm"],r["length_mm"],r["width_mm"])==("2.08","1.08","2.3"),r)
    require(float(r["via_drill_mm"])>=.18 and float(r["unlike_copper_mm"])>=.19 and
            float(r["min_axial_overlap_mm"])>=.19 and float(r["min_toe_mm"])>.13,ref)
# Approximate chart readings. These are not limits or impedance-vs-frequency data.
dc=[(0,0),(1.2,2),(2,0),(2.5,-2),(3.2,-5),(4,-9),(5,-15),(6.3,-23),(8,-33),(10,-44)]
coupled=[(-55,-20),(-25,-18),(-10,-17),(10,-16.5),(20,-17),(25,-17),(40,-19),
         (60,-22),(85,-27),(105,-32),(125,-37)]
def interp(curve,value):
    for (a,x),(b,y) in zip(curve,curve[1:]):
        if a<=value<=b:return x+(y-x)*(value-a)/(b-a)
    raise ValueError("outside chart")
chart=[]
for kind,grid in (("DC_only",dc),("half_rated_total",coupled)):
    for x,y in grid:
        chart.append(dict(chart=kind,degC=x if kind!="DC_only" else "",volts=x if kind=="DC_only" else 5,
                          approx_delta_pct=y,nominal_pair_uF=round(66*(1+y/100),6)))
table(out/"TDK-chart.csv",chart)
# For the half-rated trace both temperature and bias are already present.
# Subtract another five percentage points in the hot test, without applying
# an independent X7S change on top of the same trace.
rows=[]
for vt,tol,age in product(coupled,(.8,1,1.2),(1,.8)):
    t,y=vt
    rows.append(dict(model="combined chart minus 5 points",V=5,degC=t,tol=tol,age=age,
                     retention=(1+(y-5)/100),uF=66*tol*age*(1+(y-5)/100)))
for voltage,tol,temp,age in product((0,1.2,4.9,5,5.1,6.3),(.8,1,1.2),(-.22,0,.22),(.8,1)):
    bias=interp(dc,voltage)/100
    for mode,joint in [("factorized",(1+bias)*(1+temp)),
                       ("additive",1+bias+temp),
                       ("guarded additive",1+bias+temp+(-.10 if temp<0 else .05))]:
        rows.append(dict(model=mode,V=voltage,degC="",tol=tol,age=age,temp_box=temp,bias=bias,
                         retention=joint,uF=66*tol*age*joint))
table(out/"TDK-corners.csv",rows)
low=min(r["uF"] for r in rows)
high=max(r["uF"] for r in rows)
require(low>16.5 and 97.02<high<=102.96,"full corner guard")
stress=[13.2,16.5,39.6,97.02,102.96]
# Include both ends and an aged diagnostic. Do not promote a log-law
# sensitivity into an assurance of ten years of operation.
ages=[]
for hours,rate in product((1,24,1000,10000,87660),(.01,.02,.03,.04,.05,.075)):
    age=1-rate*log10(hours)
    ages.append(dict(after_deaging_hours=hours,loss_per_decade=rate,retention=age,
                     pair_at_45pct_and_low_initial_uF=66*.8*age*.45,
                     age_guard=age>=.80,initial_33u_each_min_retention_for_16u5=.25/(.8*age),
                     initial_33u_each_min_retention_for_13u2=.2/(.8*age)))
require(not all(r["age_guard"] for r in ages),"aging control")
table(out/"TDK-aging.csv",ages)
ron=1000*float(parts["R121"]["Value"].split("k")[0])
ind=float(parts["L121"]["Value"].split("u")[0])
ac=[]
for v,lc,c,d,freq in product((8,12,16),(.8,1,1.2),stress,(.85,1,1.15),(100,500,1000)):
    ton=ron*1.0092*d/(2.5e9*v)
    pp=(v-4.9)*ton/(ind*lc*1.e-6)
    # Put the full nominal triangular switching ripple through one MLCC.
    # Freq is a heating-curve lookup only. Pulse clipping, ESR, ESL, loop
    # resonance and fault heating need separate data.
    thermal={100:5.8,500:5.3,1000:4.8}[freq]
    rms=pp/sqrt(12)
    ac.append(dict(V=v,L_factor=lc,ton_factor=d,ceramic_uF=c,ton_ns=1e9*ton,ideal_pp_A=pp,
                   single_cap_rms_A=rms,curve_kHz=freq,approx_20K_rms_A=thermal,
                   ratio_to_curve=rms/thermal,capacitive_X_mOhm=1e6/(2*pi*freq*c),
                   ideal_840mA_step_1us_mV=840/c,stress_990mA_step_1us_mV=990/c))
table(out/"TDK-ripple.csv",ac)
require(max(r["ratio_to_curve"] for r in ac)<.25,"thermal proxy")
output(out/"TDK.json",dict(mpn=MPN,code="C3833292",sites=pair,nominal_pair_uF=66,
    chart_5V_percent=interp(dc,5),chart_5V1_percent=interp(dc,5.1),
    guarded_low_uF=round(low,5),guarded_high_uF=round(high,5),original_uF=stress[1:4],extended_uF=stress,
    min_joint_retention_at_20pct_age_for_16u5=.25/(.8*.8),
    max_joint_gain_at_high_initial_for_97u02=1.47/1.2,
    max_joint_gain_at_high_initial_for_102u96=1.56/1.2,
    max_single_ripple_proxy_A=max(r["single_cap_rms_A"] for r in ac),
    status="HOLD. Confirm lots, reflow recovery, time, AC level, ESR, bias, operating temperature and charge."))
print("TDK two sites,",len(rows),"corners",round(low,4),round(high,4),"uF")
