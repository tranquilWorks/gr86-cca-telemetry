"""Opposing drift and environmental histories of the trip divider parts."""
from itertools import product
from check import require

def legacy182(v):
    # R812 and both top sense legs include five environmental terms.
    # Use the general operation power table. Keep the power mode defeat.
    high=36500*(1+.009825)+.14
    low=36500*(1-.009825)-.14
    ai=1+(182000*(1-.009825)-.14)/(10000*(1+.00235)+.05)
    ax=1+(182000*(1+.009825)+.14)/(10000*(1-.00235)-.05)
    ri=1+low/(4700*(1+.00235)+.05)
    rx=1+high/(4700*(1-.00235)-.05)
    return (v/rx-.005)*ai,(v/rx-.015)*ai,(v/ri+.005)*ax


def legacy100(v):
    # R812 is 0805 to meet 100k with the 5ppm grade. Stack the
    # RNCF environmental stresses and oppose both ends of each leg.
    ai=1+(100000*.997275-.05)/(9090*1.002725+.05)
    ax=1+(100000*1.002725+.05)/(9090*.997275-.05)
    ri=1+(43200*.997275-.05)/(10000*1.00235+.05)
    rx=1+(43200*1.002725+.05)/(10000*.99765-.05)
    return (v/rx-.005)*ai,(v/rx-.015)*ai,(v/ri+.005)*ax


def study(emit):
    data=[]
    for span,style,exposure in product((25,35,65,100,125),("TNPW","RT","100ppm","RT180","precision"),
            ("initial","solder+life","solder+life+damp","whole","extended","power")):
        n=("initial","solder+life","solder+life+damp","whole","extended","power").index(exposure)
        # Distinct single-test maxima added as a stress. Combined and longer
        # exposure is not a manufacturer guarantee or a promised service life.
        rnc=[0,1000,1500,2000,2000,2000][n]
        tnp=[0,700,1700,3700,5700,8700][n]
        tnp_abs=[0,.02,.03,.06,.09,.09][n]
        rt=[0,10000,15000,20000,20000,20000][n]
        rt_abs=[0,.1,.15,.2,.2,.2][n]
        def leg(nominal,ppm,absolute=.0):
            d=ppm*1e-6*nominal+absolute+.05
            return nominal-d,nominal+d
        def r(nominal,tcr=2):
            return leg(nominal,100+(100 if style=="100ppm" else tcr)*span+rnc)
        def ratio(hi,lo):
            return 1+hi[0]/lo[1],1+hi[1]/lo[0]
        top=leg(36500,1000+25*span+(rt if style=="RT" else tnp),
                rt_abs if style=="RT" else tnp_abs)
        r812=180000 if style in ("RT","RT180") else 182000
        ra=leg(r812,1000+10*span+rt,rt_abs) if r812==180000 else leg(r812,1000+25*span+tnp,tnp_abs)
        ai,ax=ratio(ra,r(10000))
        ri,rx=ratio(top,r(4700))
        bi,bx=ratio(top,r(4990,5))
        refa,refb,r814,r815=top,r(4700),36500,4700
        if style=="precision":
            r812,r814,r815=100000,43200,10000
            ra,refa,refb=r(r812,5),r(r814,5),r(r815)
            ai,ax=ratio(ra,r(9090,5))
            ri,rx=ratio(refa,refb)
            bi,bx=ratio(top,r(9090,5))
        warn=(3.11605/rx-.015)*ai
        high=(3.46/ri+.005)*ax
        earliest=(3.46/rx-.005)*bi
        latest=(3.11605/ri+.005)*bx
        bleed=3.46e6*(1/r(1000)[0]+1/(top[0]+r(9090 if style=="precision" else 4990,5)[0]))
        data.append(dict(style=style,span_K=span,exposure=exposure,TNPW_life_ppm=tnp,
            RNCF_life_ppm=rnc,RT_life_ppm=rt,R814_total_ppm=(refa[1]/r814-1)*1e6,
            R812_total_ppm=(ra[1]/r812-1)*1e6,R815_total_ppm=(refb[1]/r815-1)*1e6,
            warn_low_OD_V=warn,warn_high_V=high,service_mV=(8-high)*1e3,clamp_mV=(earliest-3.16)*1e3,
            veto_previous_mV=(3.11605-.0432-latest)*1e3,
            veto47_spare_mV=(3.11605-.047-latest)*1e3,
            veto_spare_mV=(3.11605-.050-latest)*1e3,bleed_spare_uA=3600-bleed,
            R812_peak_mW=44**2/ra[0]*1000,R812_65V_total_mW=65**2/ra[0]*1000))
    extra=next(r for r in data if r["style"]=="precision" and r["span_K"]==125 and r["exposure"]=="extended")
    require(abs(legacy100(3.11605)[1]-extra["warn_low_OD_V"])<1e-12 and
            abs(legacy100(3.46)[2]-extra["warn_high_V"])<1e-12,"extended corner")
    emit("life",data)
    fitted=[d for d in data if d['style']=='TNPW' and d['exposure']!='power']
    require(all(min(r["clamp_mV"],r["veto_spare_mV"],r["bleed_spare_uA"],r["service_mV"])>0
                for r in fitted),"installed lifetime")
    require(any(d["clamp_mV"]<0 for d in data if d["style"]=="100ppm") and
            any(d["veto_spare_mV"]<0 for d in data if d["style"]=="RT"),"opposing stressed drift")
    revised=[r for r in data if r["style"]=="precision" and r["exposure"]!="power"]
    require(min(r["warn_low_OD_V"] for r in revised)>6.76 and
            max(r["warn_high_V"] for r in revised)<7.94 and
            min(min(r["bleed_spare_uA"],r["clamp_mV"],r["veto_spare_mV"]) for r in revised)>0 and
            max(r["R812_65V_total_mW"] for r in revised)<125.*30/85,
            "precision ratio and 65 V challenge")
    stacks(emit)
    parts(emit)
    fitted=revised
    print("Legacy100 loaded OD warning and low/high tracking margins",
          min(d["warn_low_OD_V"] for d in fitted),min(d["clamp_mV"] for d in fitted),
          min(d["veto_spare_mV"] for d in fitted))

def stack(v,ppm=2000.,abs_koa=None,precision=None,span=125.,top_age=None,
          bottom_age=None,trim=(14.3,.0125)):
    """Oppose R812, R814, each RNCF, the bottom trim and R816 independently."""
    if precision is None:
        precision=min(ppm,2000.)
    if abs_koa is None:
        abs_koa=.05+ppm*.05/1000.
    def leg(nom,initial,tcr,drift,ohm=.05):
        inc=nom*(initial+tcr*span+drift)*1.e-6+ohm
        return nom-inc,nom+inc
    def add(a,b):
        return tuple(x+y for x,y in zip(a,b,strict=True))
    def ratio(a,b):
        return 1+a[0]/b[1],1+a[1]/b[0]
    trim_ohm,tol=trim
    # Add absolute contact allowance to every participant separately.
    foot=leg(10000,100,2,precision)
    tap=leg(trim_ohm,0,0,tol*1.e6) if trim_ohm else (0.,0.)
    a=leg(100000,100,2,ppm if top_age is None else top_age,abs_koa)
    r=leg(33200,500,5,ppm if bottom_age is None else bottom_age,abs_koa)
    out=leg(40700,500,5,ppm if bottom_age is None else bottom_age,abs_koa)
    ai,ax=ratio(add(a,foot),add(foot,tap))
    ri,rx=ratio(add(r,foot),foot)
    bi,bx=ratio(out,foot)
    w=v/rx-.005
    h=v/ri+.005
    return w*ai,(w-.010)*ai,h*ax,w*bi,h*bx,5.5*ai


def extended(v):
    return stack(v)[:3]


def stacks(emit):
    # KOA standard-mode tests. The combined rows add maxima from
    # independent tests, which are not a specified joint lifetime curve.
    histories=(("initial",0,.05,0),("single-test",1000,.10,1000),
               ("selected",2000,.15,2000),("two-plus-reflow",2500,.20,2000),
               ("four-test",3500,.25,2000),("plus-hot",4500,.30,2000))
    rows=[]
    for (name,ppm,absolute,pr),span,trim in product(histories,(65,100,125),
            ((0.,0.),(1.,.033),(10.,.033),(14.3,.0125),(14.3,.033),(22.,.033))):
        cases=[("both",ppm,ppm)]
        if ppm>2000:
            cases.extend((("R812",ppm,2000),("R814",2000,ppm),("PLTU-typical",1300,ppm)))
        for choice,ka,kb in cases:
            demand=lambda v:stack(v,ppm,absolute,pr,span,ka,kb,trim)
            low=demand(3.11605)
            peak=demand(3.46)
            control=demand(3.)
            rows.append(dict(history=name,load=choice,span_K=span,R812_drift_ppm=ka,
                 R814_drift_ppm=kb,R816_drift_ppm=kb,each_top_absolute_ohm=absolute,RNCF_drift_ppm=pr,
                 foot_trim_ohm=trim[0],trim_fraction=trim[1],input_3V_control=control[1],
                 late_V=low[1],early_V=peak[2],late6p76_spare_mV=1000*(low[1]-6.76),
                 early7p94_spare_mV=1000*(7.94-peak[2]),early8_spare_mV=1000*(8.-peak[2]),
                 prior8_spare_mV=1000*(8.-peak[2]-.033985-.008),
                 worst8_spare_mV=1000*(8.-peak[2]-.042-.008),abs_V=peak[5],
                 clamp_spare_mV=1000*(peak[3]-3.16),veto_spare_mV=1000*(2.95-control[4])))
    emit("warning-drift",rows)
    selected=[r for r in rows if r["foot_trim_ohm"]==14.3 and r["trim_fraction"]==.0125]
    limits=("late6p76_spare_mV","early7p94_spare_mV","worst8_spare_mV",
           "clamp_spare_mV","veto_spare_mV")
    # Cover both parts at 3500 ppm simultaneously. Also require the
    # highest R814 stress with R812 at 2000 ppm or its typical history.
    admit=[r for r in selected if max(r["R812_drift_ppm"],r["R814_drift_ppm"])<=2000 or
           r["history"]=="four-test" or (r["history"]=="plus-hot" and
           r["load"] in ("R814","PLTU-typical"))]
    require(min(min(r[k] for k in limits) for r in admit)>0 and
            min(r["abs_V"] for r in admit)>65 and
            any(r["early7p94_spare_mV"]<0 for r in selected if r["history"]=="plus-hot"),
            "opposed life and controls")
    print("Installed drift and additional individual stress minima",
          {k:min(r[k] for r in admit) for k in limits})


def parts(emit):
    # Vishay PLTU doc 60131 separates rated limits from the p.2
    # typical environmental movements. Do not turn their sum into a
    # combined life guarantee. Model that sum alongside larger histories.
    terms={"thermal_shock":200,"overload":100,"cold":100,"solder":100,
           "moisture":200,"high_temp":200,"load_10kh":400}
    typical=sum(terms.values())
    require(typical==1300,"typical drift stack")
    rows=[]
    for hist,absolute in ((typical,.10),(2000,.15),(3500,.25),(4500,.30)):
        for ambient,input_v,duty in product((-55.,25.,70.,85.,105.,125.,130.),(8.,16.,44.,60.,65.,100.,120.),(.01,1.)):
            # Keep a 125 K challenge even though the operating window
            # relative to the reference is -80 through +100 K.
            minimum=100000*(1-(100.+2.*125.+hist)*1.e-6)-absolute
            maximum=100000*(1+(100.+2.*125.+hist)*1.e-6)+absolute
            # A short at the intermediate node applies the whole tap.
            # Use the smaller resistance in both dissipation challenges.
            voltage=input_v*maximum/(maximum+2*(10000*.99765-.05)+14.3*.9875-.05)
            all_mW=1.e3*input_v**2/minimum
            working=1.e3*voltage**2/minimum
            rated=250.*max(0.,min(1.,(155.-ambient)/85.))
            # Charge only 30% of rated power at the hottest admissible
            # point instead of relying on a graph's exact interpolation.
            budget=75. if ambient>=125. else rated
            rows.append(dict(thermal_excursion_K=125,reference_C=25,ambient_C=ambient,
                drift_ppm=hist,absolute_ohm=absolute,PLTU_typical_ppm=typical,
                input_V=input_v,duty=duty,terminal_V=voltage,minimum_ohm=minimum,
                maximum_ohm=maximum,working_mW=working,full_input_mW=all_mW,
                mean_mW=duty*all_mW,budget_mW=budget,spare_mW=budget-all_mW,
                margin_V=100.-input_v,ambient_margin_C=125.-ambient,
                voltage_coefficient_typical_ppm=.1*input_v))
    fit=[r for r in rows if r["ambient_C"]<=125. and r["input_V"]<=65.]
    require(min(r["spare_mW"] for r in fit)>30 and min(r["margin_V"] for r in fit)>=35
            and any(r["ambient_margin_C"]<0 for r in rows)
            and any(r["spare_mW"]<0 for r in rows),"R812 nominal and failure exposures")
    emit("R812-power",rows)
    print("R812 limit under continuous 65 V direct exposure mW",min(r["spare_mW"] for r in fit))
