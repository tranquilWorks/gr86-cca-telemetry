"""Static trip, startup, thermal and discharge budgets. Values in V, A, F and ohms unless named."""
from itertools import product
import math
from collections import Counter
from results import HOME,BASE,table,require,fitted,output,read
from selection import PROTECTED
parts,pins=fitted()
out=HOME/"checks/power"
def connected(ref,mpn,values):
    require(parts[ref]["MPN"]==mpn and all(pins[ref][n]==v for n,v in values.items()),ref)

connected("U123","TPS3701DDCR",{"1":"5V_UV_RELEASE","3":"5V_UV_SENSE","5":"5V_VIN"})
connected("U121","LM5164DDAR",{"3":"5V_EN","6":"CORE_RAILS_GOOD","7":"5V_BST","8":"5V_SW"})
connected("U152","TPS22953DQCR",{"4":"3V3_ISO_ENABLE","5":"GND","6":"3V3_ISO_CT","7":"/Power_3V3/ISO_PG","8":"3V3_ISO_SNS","3":"3V3_ISO_IN"})
connected("U153","TPS22953DQCR",{"4":"3V3_BULK_ENABLE","5":"GND","6":"3V3_BULK_CT","7":"GND","8":"+3V3","3":"+3V3"})
for r,tag in {"R125":"10k","R126":"10k","R132":"10k","R133":"180k","R134":"11k","R135":"1.5M",
              "R160":"6.34k","R161":"931R","R162":"4.99k","R163":"1k","R169":"3.01k","R170":"1k",
              "R165":"4.7R","R166":"2.2k","R167":"4.7k","R164":"6.8k","R159":"1k","U154":"MAX811M","C159":"68n",
              "C166":"68n","C162":"470u","C206":"680u","C124":"2.2n"}.items():
    require(parts[r]["Value"].split()[0]==tag,(r,parts[r]["Value"]))
# Solve OUTA and EN KCL including divider loading and both leakage terms.
trip=[]
for name,pull,bot,error in (("offer",2200,10000,.0092),("intermediate",2200,10000,.0052),("E912",10000,11000,.0092)):
    extrema=[]
    for signs in product((-1,1),repeat=10):
        x,y,z,m,n,u,w,l,e,f=signs
        hi=180000*(1+.0073*x)
        lo=bot*(1+error*y)
        pos=1.5e6*(1+.033*z)
        up=pull*(1+.0092*m)
        t,b=10000*(1+.0092*n),10000*(1+.0092*u)
        ia=25e-9*w
        leak=300e-9*l
        ien=100e-9*e
        g=1/up+1/(t+b)+1/pos
        def release(v,s):
            return (v/up+s/pos-leak-ien*b/(t+b))/g
        def sense_limit(s,vol=None):
            main=s*(1+hi/lo+hi/pos)+hi*ia
            if vol is not None:return main-vol*hi/pos
            return (main-hi/pos*release(0,s))/(1+hi/pos/up/g)
        rise=sense_limit(.413 if f==1 else .400,0 if f==1 else .25)
        fall=sense_limit(.403 if f==1 else .397)
        # 36 V release worst with the sense input high. Derive exact linear KCL.
        def operating(v):
            a=1/hi+1/lo+1/pos
            s=(v/hi-ia+release(v,0)/pos)/(a-1/(pos*pos*g))
            q=release(v,s)
            en=(q-t*ien)*b/(t+b)
            return q,en,s
        q36,en,s36=operating(36)
        v8=operating(8)[1]
        off=.25*b/(t+b)-ien*t*b/(t+b)
        extrema.append(dict(rise_V=rise,fall_V=fall,hysteresis_V=rise-fall,EN_at_8_V=v8,
                            EN_disabled_V=off,release_at_36_V=q36,sense_at_36_V=s36,
                            OUTA_at_20V_mA=20/up*1e3,OUTA_at_36V_mA=36/up*1e3,
                            pulse_at_36V_mW=36**2/up*1e3,continuous_at_16V_mW=(16-operating(16)[0])**2/up*1e3))
    for k in extrema[0]:
        vals=[r[k] for r in extrema]
        trip.append(dict(population=name,metric=k,minimum=min(vals),maximum=max(vals),corners=len(vals)))
    if name=="E912":
        require(all(r["rise_V"]<8 and r["fall_V"]>6 and r["hysteresis_V"]>0 and r["EN_at_8_V"]>1.55
                 and r["EN_disabled_V"]<.45 and r["release_at_36_V"]<25 and r["OUTA_at_36V_mA"]<10 for r in extrema),
                 "U123 release")
    else:require(any(r["release_at_36_V"]>28 and r["OUTA_at_36V_mA"]>10 for r in extrema),name)
table(out/"U123.csv",trip)
# The 11k divider moves the positive threshold down. Check the two signals at 8 V
# with an additional 50 nA contamination allowance, and hold end-of-life acceptance to measurement.
switch=[]
for ref,rt,rb,et,eb,lowrise,hirise,lowfall,hifall,available in (
    ("U152.EN",4990,1000,.0025,.0025,.650,.750,.560,.640,4.65),
    ("prior.SNS",6340,1000,.0045,.0025,.465,.565,.410,.500,4.55),
    ("U152.SNS",6340,931,.0045,.0092,.465,.565,.410,.500,4.55),
    ("U153.EN",3010,1000,.0092,.0025,.650,.750,.560,.640,3.10)):
    for s,t,l in product((-1,1),repeat=3):
        top=rt*(1+s*et)
        bot=rb*(1+t*eb)
        def at(x):
            return x*(1+top/bot)+l*1e-7*top
        require(at(hirise)<available,ref)
        switch.append(dict(pin=ref,top_ohm=top,bot_ohm=bot,leak_nA=l*100,
            min_rise_V=at(lowrise),max_rise_V=at(hirise),min_fall_V=at(lowfall),max_fall_V=at(hifall),
            available_V=available,rise_margin_V=available-at(hirise)))
table(out/"switch.csv",switch)
max_sns=max(r["max_rise_V"] for r in switch if r["pin"]=="U152.SNS")
min_sns=min(r["min_rise_V"] for r in switch if r["pin"]=="U152.SNS")
prior_sns=min(r["min_rise_V"] for r in switch if r["pin"]=="prior.SNS")
require(prior_sns<3.5<min_sns and max_sns<4.55,"early restart")
connected("R161","RT0603BRD07931RL",{"1":"3V3_ISO_SNS","2":"GND"})
ramps=[]
for chip,ct,caplist,target in (("U152 control",33000,[376,470,564,994],5.10),
                               ("U152",68000,[210.56,376,470,564,677,994],5.10),
                               ("U153",68000,[304.64,544,680,816,1432.08],3.46)):
    for mult,rate,cap in product((.945,.95,1.,1.05,1.055),(.75,1.,1.25),caplist):
        slope=(.35*ct*mult+20)*rate
        effective=cap+(22.22*1.56 if chip.startswith("U152") else 0.)
        charge=1000*effective/slope
        peak=charge+(3.46/.99+.50 if chip=="U153" else 1.5)
        ramps.append(dict(chip=chip,CT_pF=ct*mult,slope_multiplier=rate,bulk_uF=cap,total_uF=effective,
                          us_per_V=slope,rise_ms=target*slope/1e3,ideal_mA=charge,peak_mA=peak,
                          energy_mJ=effective*target**2/2000,leakage_11uA_mV_in_10ms=110/effective))
table(out/"charge.csv",ramps)
# Rejected controls only. The final point uses the U154 hold timer, see restart.py.
# DMN2056U-7 is 100 nA at 25 C and |VGS|=8 V. Reserve 1.0 uA for it and the open drain
# together at service temperature, separately from a 5 Mohm damp-heat load for C165.
# More leakage than the tested bound is a failed first article.
connected("Q153","DMN2056U-7",{"1":"3V3_ENABLE","2":"GND","3":"3V3_DISCHARGE_GATE"})
connected("Q152","DMG2302UKQ-7",{"1":"3V3_DISCHARGE_GATE","2":"GND","3":"3V3_DISCHARGE_DRAIN"})
connected("U154","MAX811MEUS+T",{"1":"GND","2":"/Power_3V3/RUN","3":"/Power_3V3/ISO_PG","4":"3V3_ISO_IN"})
connected("C159","C3216C0G2A683JT000E",{"1":"3V3_ISO_CT","2":"GND"})
connected("R159","CRCW06031K00FKEA",{"1":"/Power_3V3/RUN","2":"3V3_ENABLE"})
connected("R162","RNCF0603TKY4K99",{"1":"+5V","2":"3V3_ISO_ENABLE"})
en=[]
for name,pull,cap,aki,film,slope_key in (
        ("offer",47000,220,1,0,"U152 control"),("early",100000,220,1,0,"U152 control"),
        ("Q153 control",130000,2200,11,5,"U152"),("slow pull",130000,2200,1,5,"U152"),("RC",100000,2200,1,5,"U152"),
        ("RC dry",100000,2200,1,0,"U152"),("leak stress",100000,2200,2.5,5,"U152")):
    first_sns=prior_sns if name in ("offer","early","Q153 control","slow pull") else min_sns
    sl=max(r["us_per_V"] for r in ramps if r["chip"]==slope_key)
    for signs in product((-1,1),repeat=6):
        p,q,b,g,ig,ie=signs
        rt,rb,pu=330000*(1+.033*p),330000*(1+.033*q),pull*(1+.033*b)
        drive=4.65 if g<0 else 5.10
        pg=aki*1e-6*ig
        leak=300e-9 if ie>0 else -100e-9
        total=1/pu+1/(rt+rb)+(1.e-6/film if film else 0.)
        end=(drive/pu-pg-leak*rb/(rt+rb))/total
        v_enable=(end-rt*leak)*rb/(rt+rb)
        for fc,threshold,start in product((.20,.60,1.,1.56),(1.425,1.575),(0,.25)):
            threshold_pg=threshold*(1+rt/rb)+leak*rt
            tau=cap*1e-9*fc/total
            enabled=(end>threshold_pg>start and v_enable>1.575 and end<=5.7)
            t=tau*math.log((end-start)/(end-threshold_pg)) if enabled else 0.
            supply=min(4.55,first_sns+t*1e6/sl) if enabled else 0.
            en.append(dict(study=name,option=pull,nominal_nF=cap,R166=rt,R167=rb,R159=pu,bias_V=drive,
                extra_pg_nA=pg*1.e9,IR_Mohm=film or "open",ien_nA=leak*1e9,C165_factor=fc,start_V=start,
                threshold_V=threshold,pg_trip_V=threshold_pg,final_PG_V=end,final_EN_V=v_enable,
                SNS_V=first_sns,rise_us_per_V=sl,delay_ms=t*1000,VIN_lower_V=supply,valid=enabled and supply>=3.5,
                reached_full_input=enabled and supply>=4.55))
table(out/"enable-RC.csv",en)
require(sum(not r["valid"] for r in en if r["study"]=="offer")==15,"start control")
require(all(r["valid"] for r in en if r["study"]=="early") and
        any(not r["reached_full_input"] for r in en if r["study"]=="early"),"early trigger")
require(any(not r["valid"] for r in en if r["study"]=="Q153 control"),"Q153 leakage stress")
stage=[r for r in en if r["study"] in ("RC","RC dry")]
require(len(stage)==2048 and all(r["reached_full_input"] and 2.5<r["pg_trip_V"] and
        r["final_EN_V"]>1.65 and 0<r["delay_ms"]<650 for r in stage),"enable guard")
print("RC only PG",min(r["pg_trip_V"] for r in stage), "VIN",min(r["VIN_lower_V"] for r in stage),
      "EN",min(r["final_EN_V"] for r in stage),"delay",min(r["delay_ms"] for r in stage),max(r["delay_ms"] for r in stage))
# A fast open after PG goes low can leave the reservoir connected until EN falls.
# Compare isolated output and a deliberately failed/late blocking switch.
discharge=[]
for rail,cap,mult,period,failed in product((3.28,3.46),(40,103.2,150),(1.,.99,.965),(.05,1,10),(0,1432.08)):
    resistance=4.7*mult
    c=(cap+failed)*1e-6
    tau=c*resistance
    energy=.5*c*rail**2
    discharge.append(dict(rail_V=rail,source_uF=cap,backfeed_uF=failed,R165_ohm=resistance,
        initial_W=rail**2/resistance,initial_A=rail/resistance,energy_mJ=energy*1e3,
        time_to_0V3_ms=tau*math.log(rail/.30)*1000,cycle_s=period,average_W=energy/period,
        ms_above_2W=max(0,.5*tau*math.log(rail**2/(2*resistance))*1000)))
table(out/"discharge.csv",discharge)
# A 2 W average rating cannot validate these instantaneous pulses.
require(max(r["initial_W"] for r in discharge)>2.57,"CRM stress")
# LM63625 strapped at 400 kHz. Vary tolerance, bias and hot DCR. Peaks above
# the normal envelope are separate short-circuit risks.
mag=[]
for vi,vo,hz,hfraction,rb,load in product((4.55,5.10,5.25,5.35,5.50),(3.28,3.46),(360e3,440e3),(.8,1.2),
                                          (1.,.9,.8),(.02,.655,.75,.99,2.5)):
    L=6.8e-6*hfraction*rb
    dcr=.0295*(1+.00393*100)
    # .25/.15 ohm hot high/low sensitivity, not datasheet maxima.
    duty=(vo+load*(dcr+.15))/(vi-load*(.25-.15))
    pp=(vi-vo-load*(.25+dcr))*duty/(hz*L)
    rms=math.hypot(load,pp/math.sqrt(12))
    peak=load+pp/2
    good=(1-duty)/hz>=100e-9 and duty/hz>=75e-9 and duty/hz<5.4e-6 and peak<min(3.2,3.18) and rms<6.
    if load<=.99:require(good,(vi,vo,load,duty,peak))
    mag.append(dict(Vin_V=vi,Vout_V=vo,load_A=load,frequency_Hz=hz,tolerance=hfraction,bias=rb,L_uH=L*1e6,
        duty=duty,ton_ns=duty*1e9/hz,toff_ns=(1-duty)*1.e9/hz,ripple_A=pp,
        peak_A=peak,rms_A=rms,hot_DCR_mOhm=dcr*1000,copper_loss_W=dcr*rms**2,screen=good))
table(out/"L151.csv",mag)
require(parts["R165"]["MPN"]==PROTECTED["R165"] and pins["Q152"]["3"]==pins["R165"]["2"] and
        pins["Q153"]["3"]==pins["Q152"]["1"]==pins["R164"]["2"],"discharge topology")
print("U123, EN, charge and discharge",len(trip),len(en),len(ramps),len(discharge),"L151",len(mag))
