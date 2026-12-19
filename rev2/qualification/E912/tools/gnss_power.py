"""TPS70933DBVR, a damping link and an isolation jumper, return displacement and split-domain GPS.

TI SBVS186H §§6.1, 6.4, 6.5, 7.3.4, 7.4, 8.1. Load regulation is specified
at 4.8 V. Use that headroom screen even for a 55 mA branch. Datasheet
conditions do not warrant simultaneous worst errors on this particular build.
"""
from itertools import product
from results import HOME,fitted,read,require,table,output

out=HOME/"checks/power"
p,n=fitted()
expected=dict(U403="TPS70933DBVR",U402="SN74LVC2G125DCUR",U404="SN74LVC2G125DCUR",U401="PA1616D",
    R128="WSL1206R0200FEA",R401="CRCW06030000Z0EA",R405="CRCW06031K00FKEA",C401="CL32B106KBJNNNE",
    C402="CS2012X7R475K250NRE",C403="GCM188R71H104KA57D",C405="GCM188R71H104KA57D")
for r,mpn in expected.items():require(p[r]["MPN"]==mpn,r)
for net,ports in (("5V_SOURCE","R128.1 L121.2 C1401.1"),("+5V","R128.2 R401.1"),
        ("GPS_5V_IN","R401.2 C401.1 U403.1"),("3V3_VIN","U403.3 R160.1"),("+3V3","U402.8 R410.1"),
        ("GPS_3V3","U403.5 U401.1 C402.1 C403.1 C405.1 TP404.1 U404.8"),
        ("GND","U403.2 R161.2 C401.2 C402.2 C403.2 C405.2 R411.2 U402.4 U404.4"),
        ("GPS_TX_MCU","R410.2 R411.1 U404.2"),("GPS_RX_BUFFER","U404.6 R404.1"),
        ("GPS_SEARCH_BUFFER","U404.3 R405.1"),("GPS_TX_RAW","U402.2 R407.1"),
        ("GPS_PPS_RAW","U402.5 R408.1"),("GPS_FIX_RAW","U404.5 R409.1")):
    for port in ports.split():
        r,i=port.split(".")
        require(n[r][i]==net,port)
for r in ("R407","R408","R409","R411"):require(p[r]["Value"].startswith("100k"),r)
require(p["R410"]["Value"].startswith("10k") and p["R161"]["Value"].startswith("931R"),"biases")
charge=max(float(r["peak_mA"]) for r in read(HOME/"checks/retention.csv"))
# Worst measured backup budget, including its conversion overhead, must
# remain under 7.1 mA. Keep the 350 uA ground-current screen explicit.
require(charge<=7.1 and 45+2+7.1+.350<55,charge)
routes={}
for row in read(out/"paths.csv"):
    routes.setdefault(row["stack"],{})[row["load"]]=float(row["mOhm"])*.001
require(len(routes)==4,"stack sensitivity")
cases=[]
# R401 <=20 mOhm initial, keep the 50 mOhm EOL screen. WSL1206
# document 30100, 20 Nov 2026. Bound initial 1%, 75 ppm/K over
# 125 K plus one load-life sensitivity of 1% + 0.5 mOhm. Include
# up to 1.9 mOhm total joints. Verify 18..23 mOhm on the assembly.
# This stress limit is not a claim of life in the actual installation.
spread=.020*(.01+.000075*125+.01)+.0005
require(.020-spread>=.018 and .020+spread+.0019<=.023,"R128 range")
# Linear 70..170 C screen. Also use 155 C zero-power sensitivity.
for zero in (155,170):
    require(.99**2*.023<.25*(zero-125)/(zero-70),"R128 dissipation")
for (stack,r),link,isolator,branch,total,ambient in product(routes.items(),(.0005,.005,.018,.019,.020,.021,.022,.023,.025,.050),
        (.020,.050),(.045,.055,.080,.150),(.8,.93,.99),(25,60,85)):
    accept=.018<=link<=.023 and branch<=.055 and total<=.93 and ambient<=60
    vin=4.90-.030-total*(r["R128.1"]+link+r["R401.1"])-branch*(isolator+r["U403.1"])
    vout=3.3*.99-.010-.050-.030-.005
    low=vout-branch*r["U401.1"]
    high=3.3*1.01+.010+.050+.030+.005
    watts=(5.10+.030-vout)*branch+(5.10+.030)*.000350
    tj=ambient+212.1*watts
    # 150 mA dropout spec at 98% nominal rather than interpolating from 50 mA.
    ref=.98*3.3+(.65 if branch<=.05 else 1.40)
    ok=vin>=4.8 and vin>=ref and low>=3.15 and high<=3.465 and tj<=125
    if accept:require(ok,(stack,vin,low,high,tj))
    cases.append(dict(stack=stack,link_mOhm=1000*link,R401_mOhm=1000*isolator,branch_A=branch,total_A=total,
                ambient_C=ambient,screen=accept,VIN_min_V=vin,load_test_mV=(vin-4.8)*1000,dropout_mV=(vin-ref)*1000,
                U401_min_V=low,U401_max_V=high,worst_W=watts,Tj_C=tj,link_mW=total**2*link*1e3,
                R401_mW=branch**2*isolator*1e3,meets_screen=ok))
table(out/"GNSS-dc.csv",cases)
accepted=[r for r in cases if r["screen"]]
old=[r for r in cases if r["link_mOhm"]==50 and r["total_A"]==.93 and r["branch_A"]==.055]
require(len(cases)==2880 and len(accepted)==384 and max(r["load_test_mV"] for r in old)<0,"two-link control")
minimum=min(r["load_test_mV"] for r in accepted)
# Local C402 must meet the stability minimum by itself. Neither remote
# decoupler can rescue a failed lot. Also impose the input recommendation.
caps=[]
for ci,co,esr in product((.2,.35,.6,1.,1.56),(.2,.30,.35,.6,1.,1.56),(0.,.1,.2,.25)):
    local=4.7*co
    total=local+.2*co
    stable=10*ci>=2.2 and 1.5<=local and total<=47 and 0<=esr<=.2
    require(stable==(ci>=.35 and co>=.35 and esr<=.2),"capacitance gate")
    caps.append(dict(input_fraction=ci,output_fraction=co,CIN_uF=10*ci,C402_uF=local,COUT_uF=total,
               ESR_ohm=esr,permitted=stable,Q_uC=total*3.465,stored_below_1V8_uJ=.5*total*1.8**2,
               delta_10us_55mA_mV=550/total+55*esr))
table(out/"GNSS-caps.csv",caps)
# VOUT above VIN on removal with a light or absent module. Compare
# independent linear falls until either crossing or full depletion.
# This is a stored charge bound, not a reverse-current waveform.
fall=[]
for u,c,i,loss,discharge in product((4.8,5.13),(.35,1.56),(.00001,.002,.055),(.005,.1,.6),(.35,1.56)):
    cin=(66*c+2*100*discharge+22*c+10*c)*1.e-6
    cout=4.9*c*1.e-6
    a=loss/cin
    b=i/cout
    t=u/a
    remaining=max(0,3.465-t*b)
    cross=(u-3.465)/(a-b) if a>b and remaining>0 else None
    vulnerable=min(remaining,1.8)
    # At low current the first crossing can be ABOVE 1.8 V. Protect the
    # entire residual below 1.8 V even if zero input occurs after crossing.
    before=max(0.,3.465-b*cross) if cross is not None else 0.
    limit=min(1.8,before)
    fall.append(dict(rail_V=u,ceramic=c,bulk=discharge,load_A=i,upstream_A=loss,
       time_to_zero_ms=t*1000,V_at_zero=remaining,first_cross_ms=None if cross is None else cross*1000,
       V_cross=before,ADP121_output_above_input=before>0,TPS709_interlock=before>1.8,
       upper_residual_uC=cout*limit*1.e6,upper_residual_uJ=.5*cout*limit**2*1.e6))
table(out/"GNSS-turnoff.csv",fall)
require(max(r["V_at_zero"] for r in fall)>3.3 and min(r["V_at_zero"] for r in fall)==0,"decay extremes")
# TI SCES204Q. Rail-to-rail enabled buffer, MCU high impedance during reset.
# Include an independent 10 uA pin allowance in addition to +/-5 uA input bias.
top=1e4*1.033
bot=1e5*.967
idle=(3./top-15e-6)/(1/top+1/bot)
undriven=1e5*1.033*5e-6
enable=300e-9*(6340+931)*1.01
require(idle>2 and undriven<.8 and enable<.4,"idle levels")
output(out/"GNSS-budget.json",dict(stacks=len(routes),runs=len(cases),in_profile=len(accepted),
    min_link_control_mV=min(r["load_test_mV"] for r in old),min_headroom_mV=minimum,
    low_V=min(r["U401_min_V"] for r in accepted),high_V=max(r["U401_max_V"] for r in accepted),
    max_Tj_C=max(r["Tj_C"] for r in accepted),local_cap_min_fraction=1.50/4.7,
    R410_R411_min_idle_V=idle,raw_pin_sensitivity_V=undriven,EN_source_sensitivity_V=enable,
    max_reverse_residual_uJ=max(r["upper_residual_uJ"] for r in fall),
    hold="Bound VIN, VOUT, effective C, ESR, branch transients, idle levels and reverse current with the production parts. J401 installed without external antenna."))
print("GNSS DC",len(accepted),"link headroom mV",round(minimum,4),"failed former link mV",round(min(r["load_test_mV"] for r in old),4))
