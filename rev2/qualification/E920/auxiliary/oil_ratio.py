"""Independent U502 divider, closed-loop gain, drift and ADC headroom screens."""
import csv
import gzip
from hashlib import sha256
from itertools import product
import math
from report import OLD,require

RANGES=((12700.,1000.,10000.,1000.),(12700.,499.,10000.,499.),
        (22600.,1000.,18000.,1000.),(24900.,1000.,20000.,1000.))
ACTIVE=(20000.,499.,16000.,499.)
GEOMETRIES=RANGES+(ACTIVE,)
SOURCE=OLD.parent/"sensors"
BASEGAIN=.8047847652
AL=10**5.3
DIR=(-1.,1.)
TOL=(.0001,)*4

def gain(parts):
    a,b,c,d=parts
    return b/(a+b)*(1.+c/d)

def corners(parts,err):
    return [tuple(p*(1+s*e) for p,e,s in zip(parts,err,sign))
            for sign in product(DIR,repeat=4)]

def finite(parts,err,insulation):
    a,b,c,d=(p*(1+e) for p,e in zip(parts,err))
    ng=1+c/(parts[3]*(1.-err[3]))
    return (1.+ng/AL)*(1.+b/insulation),ng,a*b/(a+b)+c*d/(c+d)

def slopes(parts):
    loss,noise,impedance=finite(parts,TOL,400.e6)
    offset=noise*(10e-6+400e-12*impedance+5.e-6*.25+.5e-9*1001+.40/AL)
    offset+=102.*10e-9+4*150e-6+.00025+.00025
    rates=[gain(p)*(1.+x*.0005)/(1.+y*.0015)/z for p,x,y,z in
           product(corners(parts,TOL),DIR,DIR,(loss,1.))]
    return min(rates),max(rates),offset

def drift(parts,T,age,ppm):
    delta=tuple(T*e*1e-6+age*(.0005+.01/p) for p,e in zip(parts,ppm))
    envelope=tuple((1.+t)*(1.+d)-1. for t,d in zip(TOL,delta))
    loss,noise,z=finite(parts,envelope,40.e6)
    relative=[gain(end)/gain(start) for start in corners(parts,TOL)
              for end in corners(start,delta)]
    factor=max(relative)/min(relative)*loss**2
    common=5.1*parts[1]*(1+envelope[1])/(parts[0]*(1-envelope[0])+parts[1]*(1+envelope[1]))
    channel=noise*(T*.05e-6+5.e-6*.25+.6e-9*z+.5e-9*parts[1]*(1+envelope[1])+2*common/AL+1.e-6)
    denom=min(.800,min(map(gain,corners(parts,envelope)))/loss)
    offset=(channel+2*.000125+.6e-6*T+.000125+.00001)/denom
    bound=.00130+.94*(factor-1)+.94*2e-6*T+(1.+.94*factor)*offset/(4.9-offset)+.94*.001/(4.9-.001)
    return bound,noise,z,offset,common

INPUTS={"trim-gates.csv":"83903b176035932918e58969f6efae56eaa5d7f49a2ee62c8927a18d88bff665",
    "oil-wiring.csv.gz":"fc4e109dc87583fc16b5c3c8dc6be4bc049b403523e6fcc3e7cc2105d9333c0f",
    "thermal-ratio.csv":"a2d3f7813985b6ee8cc6332217093c35823d2c0c827fda1066a8336a4ec82965"}
GRADES=((5,2,2,2),(2,2,5,2),(5,2,3,2),(5,2,5,2),(10,2,2,2),(2,2,2,2))


def records(name):
    path=SOURCE/name
    require(sha256(path.read_bytes()).hexdigest()==INPUTS[name],name)
    with (gzip.open(path,"rt") if name.endswith(".gz") else path.open()) as stream:
        return list(csv.DictReader(stream,strict=True))


def description(ps):
    a,b,c,d=ps
    return dict(top_ohm=a,bottom_ohm=b,feedback_ohm=c,ground_ohm=d,nominal=gain(ps))


def drive(ps):
    # Verify the inherited 380 uA steady limit again. The 0.998
    # floor exceeds the imposed drift through the 60 K window here.
    return ps[0]*.998,(ps[0]+ps[1])*.998


def acquisition(emit):
    # Repeat the *historical* acquisition intervals using independent
    # branch corners. The actual fitted station shunt is a separate gate.
    rows=records("trim-gates.csv")
    require(len(rows)==170 and abs(gain(RANGES[0])-.802919708029197)<1.e-14,
            "E912 acquisition cases")
    floor=slopes(RANGES[0])[0]
    trials=[]
    for ps in GEOMETRIES:
        lo,hi,z=slopes(ps)
        series,rin=drive(ps)
        for nom in (BASEGAIN,gain(ps)):
            for r in rows:
                # Recover the lower bound on physical branch separation
                # before quantization. Use both endpoint slopes and both
                # signs of offset, quantization and 600 uV metrology.
                width=(float(r['span_min_V'])+.000251)/floor
                span=lo*width-.000251
                block=max(abs(round((float(r[q])*m+a*z)*4000.)/4000./nom-
                              (float(r[q])+c*.0006)) for q,m,a,c in
                    product(('low_V','high_V'),(lo,hi),DIR,DIR))
                if ps==RANGES[0] and nom==BASEGAIN:
                    require(abs(block-float(r["max_meter_error_V"]))<1.e-10,"historical ADC gate")
                trials.append(description(ps)|dict(trim_base_V=float(r["base_V"]),
                      start_gain=nom,centered=nom==gain(ps),physical_span_V=width,
                      min_adc_span_V=span,span_margin_mV=1e3*(span-.100002),
                      upper_meter_error_V=block,raw_spare_mV=1000.*(.040-block),
                      settled_uA=5.1e6/rin+1.,first_step_uA=5.1e6/series+1.,
                      load_spare_uA=379.-5.1e6/rin,load_floor_ohm=series-2000.,
                      slope_lo=lo,slope_hi=hi,adc_offset_V=z,adc_min_V=.06*4.9*lo-z,
                      adc_max_V=5.10*hi+z))
    emit("oil-trim",trials)
    require(min(t["span_margin_mV"] for t in trials)>0. and
        all((t["load_spare_uA"]<0.)==(t["bottom_ohm"]==499. and t["top_ohm"]==12700.) for t in trials)
        and min(t["raw_spare_mV"] for t in trials if t["centered"])>0. and
        min(t["raw_spare_mV"] for t in trials if t["top_ohm"]==24900.)<0.,
        "independent source current or meter centering")
    print("Historical trim minimum spans, recentered/legacy meter error mV")
    for ps in GEOMETRIES:
        group=[r for r in trials if r['nominal']==gain(ps)]
        print(ps[:3],min(r['min_adc_span_V'] for r in group),
              *(1000.*max(r['upper_meter_error_V'] for r in group if r["centered"]==n)
                 for n in (True,False)))


def wire(ps,harness,rs):
    # Exact DC two-port reversal at source and leakage extrema. Initial
    # and later source impedance are separately characterized. No credit
    # for the signal drop cancelling the oil sensor's return displacement.
    _,rin=drive(ps)
    union=-1.
    for r in harness:
        impedance=rs+1.1*float(r["leg_ohm"])
        pos,neg=float(r["plus_V"]),float(r["ground_V"])
        for v,k,s in product((4.90,5.10),(.06,.94),DIR):
            source=k*(v-pos-neg)+neg
            observed=(source-s*1.e-6*impedance)*rin/(rin+impedance)
            union=max(union,abs(observed/v-k))
    return union


def thermal(emit):
    earlier=records('thermal-ratio.csv')
    base={(int(q['delta_K']),q['endurance_stress']=='True'):float(q['allocated_ratio'])
          for q in earlier if q['network']=='E912' and q['case']=='drift'}
    harness=[q for q in records('oil-wiring.csv.gz') if int(q['delta_K'])==60 and
             float(q['oil_A'])==.010 and float(q['area_mm2'])==.518]
    require(len(harness)==144,"loaded 15 ft loom")
    loom=max(float(q["loom_only_ratio"]) for q in harness)
    rates=(0.,5.,10.,15.,22.,47.,100.)
    estimates={(p,rs):wire(p,harness,rs) for p,rs in product(GEOMETRIES,rates)}
    items=[]
    for ps,tcr,k,old in product(GEOMETRIES,GRADES,(0,20,35,45,50,55,60,65,85,100,125),(False,True)):
        budget,noise,impedance,offset,cm=drift(ps,k,old,tcr)
        if ps==RANGES[0] and tcr==GRADES[0]:
            require(abs(budget-base[k,old])<1.e-13,"E912 drift regression")
        _,rin=drive(ps)
        peak=5.10/rin+1.e-6
        available=.0057-loom-budget
        # Wire values are the 60 K tests. Other temperatures are
        # electronics pressures on exactly those same wires.
        for rs in rates:
            full=budget+loom+rs*.000380/4.9
            limited=budget+loom+rs*peak/4.9
            explicit=budget+estimates[ps,rs]
            if peak<=.000380 and k<=60 and not old:
                require(explicit<=limited+1.e-12,"lost independent voltage allowance")
            items.append(description(ps)|dict(top_ppm=tcr[0],feedback_ppm=tcr[2],
                driver_ohm=rs,delta_K=k,endurance_pressure=old,noise_gain=noise,
                bias_ohm=impedance,input_common_V=cm,offset_equiv_V=offset,
                drift_ratio=budget,wire_ratio=loom,wire_cases=len(harness),
                allocated_at_380uA=full,steady_limit=limited,solved=explicit,
                guard_ppm=1.e6*(.0057-full),steady_spare_ppm=1.e6*(.0057-limited),
                source_allowance_ohm=available*4.9/.000380,
                pressure_psi=full*150./.76,steady_uA=peak*1.e6,
                steady_load_ok=peak<=.000380))
    emit("oil-drift",items)
    both5=[q for q in items if q["top_ohm"]>=22600. and q["top_ppm"]==5 and
           q["feedback_ppm"]==5 and q["delta_K"]==60 and
           not q["endurance_pressure"] and q["driver_ohm"]==10.]
    require(len(both5)==2 and max(q["guard_ppm"] for q in both5)<0. and
            min(q["steady_spare_ppm"] for q in both5)>0.,
            "both 5 ppm/K grades require an independent driver bound")
    fitted=[q for q in items if q['top_ppm']==(2 if q["top_ohm"]==20000. else 5)
            and q['feedback_ppm']==2 and
            not q['endurance_pressure'] and q['delta_K']<=60 and q['driver_ohm']<=10.]
    require(min(r['guard_ppm'] for r in fitted)>0. and
            any(r['guard_ppm']<0. and r['driver_ohm']==10. and
                r['feedback_ppm']==2 and r['top_ppm']==5 and
                r['delta_K']==60 and r['endurance_pressure'] for r in items),
            'warm driver and independent endurance control')
    print('60 K and 10 ohm oil ratio minimum independent margins ppm',
         *(min(r['guard_ppm'] for r in fitted if r['nominal']==gain(ps)) for ps in GEOMETRIES))


def linear(emit):
    # Simultaneous pressure and reference move together for normal
    # service. Keep independent rail separation as an interruption stress.
    data=[]
    for ps,v,rail,gap,ratio,k in product(GEOMETRIES,(4.75,4.9,5.1,5.25),
              (4.55,4.75,5.25),(.001,.05,.25),(.06,.94,1.),(60,125)):
        rmax=tuple((1.+a)*(1.+b*1.e-6*k)-1. for a,b in zip(TOL,GRADES[-1] if ps==ACTIVE else GRADES[0]))
        vmin=min(corners(ps,rmax),key=gain)
        vmax=max(corners(ps,rmax),key=gain)
        finite_gain,noise,impedance=finite(ps,rmax,40.e6)
        low=gain(vmin)/finite_gain
        high=gain(vmax)
        # Impose 0.65 nA bias movement, .5 nA board leakage and
        # ±100 nA ADC draw. Include finite open-loop and common mode.
        off=noise*(10.e-6+k*.05e-6+1.05e-9*impedance+5.e-6*.5+.5e-9*1010+
                   .4/AL)+103.3*100.e-9
        a=ratio*v
        ref_lo=(v-gap)*low-off
        ref_hi=(v+gap)*high+off
        sig_lo=a*low-off
        sig_hi=a*high+off
        floor=min(v-gap,a)*vmin[1]/sum(vmin[:2])
        roof=max(v+gap,a)*vmax[1]/sum(vmax[:2])
        output_min=min(ref_lo,sig_lo)
        output_max=max(ref_hi,sig_hi)
        data.append(description(ps)|dict(incident_V=v,rail_V=rail,asynchrony_V=gap,ratio=ratio,
              delta_K=k,OPA_error_V=off,Vcm_low=floor,Vcm_high=roof,
              AIN_low_V=sig_lo,AIN_high_V=sig_hi,REF_low_V=ref_lo,REF_high_V=ref_hi,
              spare_CM_V=min(floor+.10,rail+.1-roof),
              spare_swing_V=min(output_min-.10,rail-.10-output_max),
              spare_REF_V=min(ref_lo-.75,rail-ref_hi),
              spare_AIN_V=min(sig_lo+.1,rail+.10-sig_hi),
              spare_to_FS_V=ref_lo-sig_hi,
              service=ratio<=.94 and gap<=.001 and k==60))
    emit('oil-ADC',data)
    active=[min(q[c] for c in ('spare_CM_V','spare_swing_V','spare_REF_V',
                               'spare_AIN_V','spare_to_FS_V'))
            for q in data if q['service']]
    require(min(active)>0. and any(q['spare_to_FS_V']<0. for q in data
            if q['ratio']==1.),'independent ADC aperture')
    print('Minimum OPA/ADC rail and full scale reserve V',min(active))


def frequency(emit):
    data=[]
    for ps,cap,drive,rc,sign,rate in product(GEOMETRIES,(.20,.35,1.,1.47,1.56),
                 (.5,1.,1.5),(.95,1.05),DIR,(1.,10.,20.,50.,100.,150.,200.)):
        a,b,c,d=ps
        t1=1.e-6*cap*a*b/(a+b)*(1.+.002*sign)
        t2=(1.+c/d)/(2.*math.pi*350000.*drive)
        t3=100.*4.7e-9*rc*(1.+.033*sign)
        w=2.*math.pi*rate
        phase=sum(math.atan(w*x) for x in (t1,t2,t3))
        amp=math.prod(1./math.hypot(1.,w*x) for x in (t1,t2,t3))
        elapsed=(t1+t2+t3)*math.log(3.*5.1/.00025)+5.1/(.16e6*drive)
        data.append(description(ps)|dict(C_input_uF=cap,speed_factor=drive,filter_ratio=rc,
                  polarity=sign,hertz=rate,input_ms=1000.*t1,op_us=t2*1.e6,
                  output_ns=t3*1.e9,bandwidth_hz=1./(2.*math.pi*t2),gain=amp,
                  phase_deg=-math.degrees(phase),delay_ms=1000.*phase/w,
                  settle_250uV_ms=elapsed*1000.))
    emit('oil-band',data)
    require(max(d['settle_250uV_ms'] for d in data)<20. and
           min(d['gain'] for d in data if d['hertz']==200.)<.50,
           "analog filter delays and attenuation")
    print('Largest modeled settling time ms',max(d['settle_250uV_ms'] for d in data))


def verify(emit):
    for screen in (acquisition,thermal,linear,frequency):
        screen(emit)
