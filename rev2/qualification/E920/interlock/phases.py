"""Drive and receive timing against independent CLK/CMD loads and skews."""
from itertools import product
from limits_io import charge_ns
from check import require

# A fixed controller and final clock can be produced at more than one
# CCLK_IN. Use hold-register phasing relative to the former, and retain
# card-relative and half-cycle receive screens. No measured pad skew.
DIVIDERS=(
    ('stock',320,2,125),('candidate',320,10,25),
    ('stock',10000,2,4),('candidate',10000,16,0),
    ('stock',400,10,20),('candidate',20000,8,0),
    ('prior90',20000,8,0),('alternate180',10000,16,0))

def times(v,drop,cap,drive,ro,line):
    # The card input thresholds 0.25/0.625 are referenced to SD_3V3.
    # Opposite independent bounds on pull and leakage current. For a
    # 6.8k or larger equivalent pull, charge current perturbation <=0.52 mA.
    # R807 upper tolerance for latest CLK, lower for earliest. 16 ohms for CLK, 4.5 ohms
    # mux assumption for slow paths. Its fast-path control is zero.
    ratio=(v-drop)/v
    fmin=min(.25*ratio,1-.625*ratio)
    fmax=max(.625*ratio,1-.25*ratio)
    def edge(late,fraction):
        extra=(47*(1.033 if late else .967)) if line=='clk' else 0.
        r=ro+extra+((16. if line=='clk' else 4.5) if late else 0.)
        # Constant adverse pull subtracts current AND reduces final
        # voltage of the Thevenin branch. Treat earliest with opposite sign.
        correction=.55 if late else -.55
        high=v-.001*correction*r
        return charge_ns(high,min(v*fraction/high,.99999),cap,r,drive-correction)
    return edge(False,fmin),edge(True,fmax),edge(True,.625*ratio)


def run(emit):
    rows=[]
    for (variant,khz,h,d),ppm,cc,dc,clk_i,data_i,skew in product(
            DIVIDERS,(-5000.,5000.),(16.,25.,32.,40.),(16.,25.,32.,40.),
            (15.,20.,25.,40.,400.),(15.,20.,25.,40.,400.),(2.,5.)):
        # Monotone bounds use high supply for latest and low for earliest.
        # Fast and slow corners independently perturb the two pin drivers.
        f=160000./h/(2*d or 1)*(1+ppm*1e-6)
        period=1e6/f
        phase=180 if ((variant=="candidate" and h==8) or variant=="alternate180") else 90
        host=1e6/(160000*(1+ppm*1e-6))*h
        lead=host*phase/360.
        def edges(line,cap,current):
            pairs=[times(v,drop,cap,current,ro,line) for v,ro,drop in
                   product((3.11605,3.46),(10.,50.),(0.,.05))]
            return min(p[0] for p in pairs),max(p[1] for p in pairs),max(p[2] for p in pairs)
        ce,cl,clr=edges("clk",cc,clk_i)
        de,dl,_=edges("data",dc,data_i)
        hold=lead+de-cl-5-skew
        setup=period-lead+ce-dl-5-skew
        rx=cl+(14 if khz>400 else 50)+dl+skew
        rows.append(dict(variant=variant,request_kHz=khz,H=h,D=d,ppm=ppm,
                    actual_kHz=f,DOUT_deg=phase,host_lead_ns=lead,CLK_pF=cc,CMD_or_DAT_pF=dc,
                    CLK_mA=clk_i,DAT_mA=data_i,skew_ns=skew,
                    CLK_early_ns=ce,CLK_late_ns=cl,DAT_early_ns=de,DAT_late_ns=dl,
                    setup_spare_ns=setup,hold_spare_ns=hold,
                    RX_next_available_ns=period-rx,RX_half_available_ns=period/2-rx,
                    allowed_adverse_skew_ns=hold+skew,
                    rising_CLK_hold_spare_ns=lead+de-clr-5-skew,
                    host180_hold_spare_ns=host/2.-lead+hold,
                    host180_setup_spare_ns=setup+lead-host/2.,
                    card_quarter_hold_spare_ns=period/4+de-cl-5-skew,
                    f_upper_spare_kHz=(400. if khz<=400 else 25000.)-f))
    # Retain every critical complete input vector and adverse row counts
    # without duplicating thousands of nearly identical rows.
    limits=[]
    for (variant,khz,h,d),family,skew in product(DIVIDERS,
                ("15to40","20to25","25","400"),(2.,5.)):
        def include(r):
            if (r['variant'],r['request_kHz'],r['skew_ns'])!=(variant,khz,skew):
                return False
            allowed={"15to40":(15.,20.,25.,40.),"20to25":(20.,25.),
                     "25":(25.,),"400":(400.,)}[family]
            return r['CLK_mA'] in allowed and r['DAT_mA'] in allowed
        group=list(filter(include,rows))
        for metric in ("setup_spare_ns","hold_spare_ns","RX_next_available_ns",
                  "RX_half_available_ns","rising_CLK_hold_spare_ns","host180_hold_spare_ns",
                  "host180_setup_spare_ns","card_quarter_hold_spare_ns","f_upper_spare_kHz"):
            w=min(group,key=lambda r:r[metric])
            misses=sum(r[metric]<=0 for r in group)
            limits.append(dict(family=family,criterion=metric,worst=w[metric],cases=len(group),
                               nonpositive=misses,**w))
            if metric=="hold_spare_ns" and family=="20to25" and skew==2:
                print("H,D",h,d,"hold spare ns",w[metric])
                require((w[metric]>0)==(h>=8 and variant!="prior90"),"expected phase sensitivity")
            if variant=="candidate" and family=="20to25" and skew==2 and metric not in ("RX_half_available_ns","card_quarter_hold_spare_ns"):
                require(misses==0,("phase clearance",metric,w))
    require(len(rows)==12800 and len(limits)==576 and any(r['worst']<0 and
            r['criterion']=='hold_spare_ns' and r['variant']=='candidate' for r in limits)
            and any(r['worst']<0 and r['criterion']=='RX_half_available_ns' for r in limits),
            "timing challenges missing")
    # Keep the adverse quarter relationship independently visible.
    require(any(r["variant"]=="prior90" and r["family"]=="20to25" and
                r["skew_ns"]==2 and r["criterion"]=="hold_spare_ns" and r["worst"]<0
                for r in limits),"missing 90 degree counterexample")
    emit("phase",limits)
