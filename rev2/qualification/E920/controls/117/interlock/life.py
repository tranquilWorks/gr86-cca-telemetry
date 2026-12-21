"""Opposing drift and environmental histories of the trip divider parts."""
from itertools import product
from check import require

def extended(v):
    # R812 and both top sense legs include five environmental terms.
    # Use the general operation power table. Keep the power mode defeat.
    high=36500*(1+.009825)+.14
    low=36500*(1-.009825)-.14
    ai=1+(182000*(1-.009825)-.14)/(10000*(1+.00235)+.05)
    ax=1+(182000*(1+.009825)+.14)/(10000*(1-.00235)-.05)
    ri=1+low/(4700*(1+.00235)+.05)
    rx=1+high/(4700*(1-.00235)-.05)
    return (v/rx-.005)*ai,(v/rx-.015)*ai,(v/ri+.005)*ax


def study(emit):
    data=[]
    for span,style,exposure in product((25,35,65,100,125),("TNPW","RT","100ppm","RT180"),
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
        warn=(3.11605/rx-.015)*ai
        high=(3.46/ri+.005)*ax
        earliest=(3.46/rx-.005)*bi
        latest=(3.11605/ri+.005)*bx
        bleed=3.46e6*(1/r(1000)[0]+1/(top[0]+r(4990,5)[0]))
        data.append(dict(style=style,span_K=span,exposure=exposure,TNPW_life_ppm=tnp,
            RNCF_life_ppm=rnc,RT_life_ppm=rt,R814_total_ppm=(top[1]/36500-1)*1e6,
            R812_total_ppm=(ra[1]/r812-1)*1e6,R815_total_ppm=(r(4700)[1]/4700-1)*1e6,
            warn_low_OD_V=warn,warn_high_V=high,service_mV=(8-high)*1e3,clamp_mV=(earliest-3.16)*1e3,
            veto_previous_mV=(3.11605-.0432-latest)*1e3,
            veto47_spare_mV=(3.11605-.047-latest)*1e3,
            veto_spare_mV=(3.11605-.050-latest)*1e3,bleed_spare_uA=3600-bleed,
            R812_peak_mW=44**2/ra[0]*1000))
    extra=next(r for r in data if r["style"]=="TNPW" and r["span_K"]==125 and r["exposure"]=="extended")
    require(abs(extended(3.11605)[1]-extra["warn_low_OD_V"])<1e-12 and
            abs(extended(3.46)[2]-extra["warn_high_V"])<1e-12,"extended corner")
    emit("life",data)
    fitted=[d for d in data if d['style']=='TNPW' and d['exposure']!='power']
    require(all(min(r["clamp_mV"],r["veto_spare_mV"],r["bleed_spare_uA"],r["service_mV"])>0
                for r in fitted),"installed lifetime")
    require(any(d["clamp_mV"]<0 for d in data if d["style"]=="100ppm") and
            any(d["veto_spare_mV"]<0 for d in data if d["style"]=="RT"),"opposing stressed drift")
    print("Life loaded OD warning and low/high tracking margins",
          min(d["warn_low_OD_V"] for d in fitted),min(d["clamp_mV"] for d in fitted),
          min(d["veto_spare_mV"] for d in fitted))
