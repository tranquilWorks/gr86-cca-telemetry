"""Unfitted 10 kΩ sensitivity. No downloads, station writes or BOM changes."""
import csv
from decimal import Decimal
from hashlib import sha256
from itertools import combinations,product
from math import exp, prod
from pathlib import Path
import sys

sys.dont_write_bytecode = True
import options
from catalogue import tiers

HERE = Path(__file__).resolve().parent
E = HERE.parents[1]
SD = ("R813","R815","R817","R819","R820")
TEN = ("R123","R132","R185",*SD)
ORIGINAL = "RNCF0603TKW10K0"
ALT = "CRT0603-PV-1002ELF"
F = E/"factory"


def read(path):
    with path.open() as f:
        return list(csv.DictReader(f))


def signed(value, terms, ohms=0., method="add"):
    def trial(s):
        ratio = (1+s*sum(terms)*1e-6 if method=="add" else
                 prod(1+s*x*1e-6 for x in terms))
        return value*ratio+s*ohms
    return trial(-1),trial(1)


def check_parts():
    parts = options.pins()
    assert sha256((E/"checks/native.xml").read_bytes()).hexdigest()=="e157e8c3c099a1b55ac147596af99218538d85633315900344127d980c3acb29"
    for ref,mpn,code in (("R816","RN73H1JTTD4072A05","C4088877"),
                         ("R502","TNPW060310K0BEEA","C844890"),
                         ("R202","CRCW060310K0FKEA","C844918")):
        assert parts[ref]["MPN"]==mpn and parts[ref]["LCSC"]==code
    assert set(TEN)=={r for r,d in parts.items() if d.get("LCSC")=="C2482678"}
    assert all(parts[r]["MPN"]==ORIGINAL for r in TEN)
    pads = [r for r in read(E/"checks/contact-HOLD.csv") if r["ref"] in TEN]
    assert len(pads)==16 and all((r["MPN"],r["gap"],r["length"],r["width"])==
               (ORIGINAL,"0.85","0.8","0.95") and float(r["margin_100um"])>0 for r in pads)
    assert "R812_NV=6780109980" in (E/"operator/interlock.py").read_text()
    assert '<=800,"veto signal isolation"' in (E/"operator/veto.py").read_text()
    assert "leg=.00135" in (E/"buck/switched.cpp").read_text()
    assert "±0.24% R132" in (E/"buck/INPUT.md").read_text()
    for line in ("('R132',10000.,.0001,2.,.002,.0024)", "('R185',10000.,.0001,2.,.002,.00236)"):
        assert line in (E/"buck/input_life.py").read_text()
    assert "R132 10 kΩ W" in (E/"tools/forms.py").read_text()


def sd_leg(group,grade,scenario,method,coef,span=125,koa_tcr=5,rncf=2000,foot_trim=.0125,card_drift=None):
    """Reconstruct every signed divider ratio by separately opposing its arms."""
    p,q,joint = scenario
    rail = signed(100000.,(100,2*span,p,coef*65),joint,method)
    koa = signed(33200.,(500,koa_tcr*span,q),joint,method)
    card = signed(40700.,(500,koa_tcr*span,q if card_drift is None else card_drift),joint,method)
    foot = signed(14.3,(1e6*foot_trim,),.05,method)
    def arm(site):
        if site not in group:
            return signed(1e4,(100,2*span,rncf),.05,method)
        return {"PV":signed(1e4,(100,625,2000),.05,method),
                "TNPW":signed(1e4,(1000,3125,6000),.14,method),
                "TNPW125":signed(1e4,(12500,),0.,method),
                "CRCW":signed(1e4,(33000,),.05,method)}[grade]
    def gain(top,bottom):
        return tuple(1/(1+sum(t[1-i] for t in top)/sum(t[i] for t in bottom))
                     for i in (0,1))
    main = gain((rail,arm("R819")),(arm("R813"),foot))
    ref = gain((koa,arm("R820")),(arm("R815"),))
    mon = gain((card,),(arm("R817"),))
    low = (3.11605*ref[0]-.015)/main[1]
    high = (3.46*ref[1]+.005)/main[0]
    trip = (3.46*ref[0]-.005)/mon[1]
    veto = (3.*ref[1]+.005)/mon[0]
    x = 3.46-trip
    # Preserve the six installed guards and the extra 50 mV early disturbance.
    spare = min(low-6.76,7.94-high,8.-high-.05,.30-x,3.-veto-.05,5.5-65.*main[1])
    # The pin capacitance and resistor endpoints independently maximize
    # the CARD_MON lag, even when not coincident with the DC trip corner.
    delay = 25.12e-6/(1./card[1]+1./arm("R817")[1])
    ramp_limit = (.3-x)/.031-delay
    current = 50.+3.46e6*(1./(1050*.9875)+1./(card[0]+arm("R817")[0]))
    r = 1050*1.0125
    pickup = 13e-6*r
    off = pickup+(3.46-pickup)*exp(-.14/(r*34.788e-6))
    return dict(late_V=low,early_V=high,mismatch_V=x,veto3_V=3.-veto,abs_V=65.*main[1],
                minimum_mV=spare*1000.,bleed_uA=current,off_mV=off*1000,
                max_tau_ns=delay*1000.,to_open_ns=ramp_limit*1000.,
                spare_031_mV=(.30-x-.031*(delay+.800))*1000.,
                fraction=mon[0])


def watch():
    cases = ((2000,2000,.15),(2000,4500,.30),(3500,3500,.25),(4500,4500,.30))
    tests = tuple(product(cases,("add","product"),(0.,.1,1.)))
    table = read(E/"interlock/installed-history-HOLD.csv")
    observed = set()
    for r in table:
        scenario = (int(r["R812_ppm"]),int(r["R814_ppm"]),float(r["absolute_ohm"]))
        case = (scenario,r["method"],float(r["PLTU_ppm_V"]),int(r["span_K"]),
                int(r["KOA_ppm_K"]),int(r["RNCF_ppm"]),float(r["R821_fraction"]),int(r["R816_ppm"]))
        assert case not in observed
        observed.add(case)
        data = sd_leg((),"W",*case)
        for key in ("late_V","early_V","mismatch_V","veto3_V","abs_V","minimum_mV"):
            assert abs(data[key]-float(r[key]))<1e-7,(case,key,data[key],r[key])
    assert len(observed)==1944 and len(tests)==24
    count = 0
    baseline = {case:sd_leg((),"W",*case) for case in tests}
    for k,data in baseline.items():
        assert (*k,125,5,2000,.0125,k[0][1]) in observed
        assert (data["minimum_mV"]>0)==(k[0]!=cases[-1])
    result = []
    for grade in ("PV","TNPW","TNPW125","CRCW"):
        for size in range(6):
            if not size and grade!="PV":
                continue
            for group in combinations(SD,size):
                count+=1
                rows = {case:sd_leg(group,grade,*case) for case in tests}
                normal = [d for k,d in rows.items() if k[0]==cases[0]]
                extended = [d for k,d in rows.items() if k[0]!=cases[-1]]
                worst = min(r["minimum_mV"] for r in extended)
                old = min(d["minimum_mV"] for k,d in rows.items() if k[0]==cases[-1])
                assert old<0
                if size>1 and size<5 and worst<=0:
                    # Retain all single-site results, passing combinations
                    # and the full five-site case, with totals checked below.
                    continue
                nominal = rows[cases[0],"add",0.]
                result.append(dict(part=grade if group else "W",replaced=" ".join(group) or "issued",
                           late_V=nominal["late_V"],early_V=nominal["early_V"],
                           spare_main_mV=min(r["minimum_mV"] for r in normal),
                           spare_extended_mV=worst,adverse4500_mV=old,
                           held_origin_shift_ns=(baseline[cases[0],"add",0.]["late_V"]-nominal["late_V"])*5e4,
                           min_card_fraction=min(r["fraction"] for r in extended),
                           max_tau_ns=max(r["max_tau_ns"] for r in extended),
                           remaining_bleed_uA=3600-max(r["bleed_uA"] for r in extended),
                           off_140ms_mV=max(r["off_mV"] for r in extended),
                           primary_031_mV=min(r["spare_031_mV"] for r in normal),
                           extended_031_mV=min(r["spare_031_mV"] for r in extended),
                           primary_max_open_ns=min(r["to_open_ns"] for r in normal),status="HOLD"))
    assert count==1+4*(2**len(SD)-1)
    return result


def falling():
    """Sustained ramp. Use co-attainable R816 low and R817 high on one corner."""
    rows = []
    # Repeat the *same* stress on 254, 255 and a doubled KOA TCR.
    # R817 changes alone. At the adverse cold bound use both KOA TCRs.
    grades = (("W",.002355),("PV",.002730),("TNPW",.010139),("TNPW125",.0125),("CRCW",.033005))
    history = ((2000,2000,.15),(3500,3500,.25),(2000,4500,.30))
    for device, (grade,delta) in product(("254","255","255_10ppm"),grades):
        lower = 10000*(1+delta)
        tcr = 10 if device=="255_10ppm" else 5
        for p,q,contact in history:
            drift=(500+tcr*125+q)/1e6
            top = (40200*(1-.010125)-.14 if device=="254" else
                   40700*(1-drift)-contact)
            tau = 25.e-6/(1/top+1/lower)
            gain = lower/(top+lower)
            ref = 10000*(1-.00235)-.05
            upper = 33200*(1+drift)+contact+10000*(1+.00235)+.05
            target = 3.46*ref/(ref+upper)-.005
            for slew in (.010,.011,.030,.031):
                # A 50 mV drop before the fall, with a settled SD_REF.
                # The first-order low pass is initially settled at 3.410 V.
                def card(t):
                    return 3.410-slew*t
                def differential(t):
                    return gain*(card(t)+slew*tau*(1-exp(-t/tau)))-target
                lo,hi = 0.,.7/slew
                assert differential(lo)>0>differential(hi)
                for _ in range(60):
                    mid = (lo+hi)/2
                    if differential(mid)>0:
                        lo = mid
                    else:
                        hi = mid
                assert abs(differential(hi))<1e-12
                latest = (card(hi)-3.16)/slew
                rows.append(dict(R816=device,R817=grade,R812_ppm=p,R814_ppm=q,fall_mV_us=slew*1000.,
                    pole_ns=1000*tau,OD5_us=hi,socket_at_OD5_V=card(hi),
                    to_300mV_ns=1000*latest,spare_at_800ns_mV=1000*(card(hi+.8)-3.16),
                    spare_at_650ns_mV=1000*(card(hi+.65)-3.16),status="HOLD"))
    def worst(device,g,q=2000):
        return min(r["spare_at_800ns_mV"] for r in rows if r["R817"]==g
                   and r["R816"]==device and r["R814_ppm"]==q)
    w,pv,t,t125,cr = (worst("254",g) for g,_ in grades)
    assert w>pv>0>t>t125>cr and worst("254","W",4500)<0
    assert min(r["spare_at_650ns_mV"] for r in rows if r["R817"] in ("W","PV"))>0
    assert worst("255","W")>worst("255","PV")>worst("255","TNPW")>worst("255","TNPW125")>0>worst("255","CRCW")
    assert worst("255","W",4500)>worst("255_10ppm","W",4500)>0
    old=[{k:v for k,v in row.items() if k!="R816"} for row in rows
         if row["R816"]=="254" and row["R817"]!="TNPW125"]
    assert len(old)==48 and sha256(as_bytes(old)).hexdigest()==(
        "ee36cd18be2709bcdaae23d7d10c5683a0f00b8a2a5747065e78866c1d756797")
    return rows


def joint():
    """Read the swept contact fault, reconstruct each signed divider and debit metrology."""
    rows=read(E/"interlock/socket-boundary-HOLD.csv")
    profiles=[(name,125,life) for name in ("254","A05") for life in (2000,3500,4500)]
    profiles.extend((("A10",80,4500),("A10",125,4500),("PV",125,4500),("TNPW",125,4500)))
    keys=set(product(profiles,("high","low","stepped"),(.088,.18367,.244,.248)))
    summary={k:[] for k in profiles}
    for r in rows:
        family=r["family"]
        span,life=int(r["dT_K"]),int(r["life_ppm"])
        current=float(r["card_A"])
        key=family,span,life
        keys.remove((key,r["group"],current))
        assert int(r["cases"])==(6000 if r["group"]=="stepped" else 240)
        joint={2000:.15,3500:.25,4500:.30}[life]
        tcr=10 if family=="A10" else 5
        assert int(r["ppmK"])==(25 if family=="254" else tcr)
        grade=family if family in ("PV","TNPW") else "W"
        monitor=(40200*(1-.010125)-.14 if family=="254" else
                 signed(40700.,(500,tcr*span,life),joint)[0])
        foot=(signed(1e4,(100,2*span,2000),.05)[1] if grade=="W" else
              signed(1e4,((2730 if grade=="PV" else 10139),))[1])
        sense=signed(33200.,(500,tcr*span,life),joint)[1]
        lo,hi=signed(1e4,(100,2*span,2000),.05)
        for field,value in (("R816min_ohm",monitor),("gain",foot/(foot+monitor)),
                            ("beta",lo/(lo+hi+sense)),("pole_us",25e-6*foot*monitor/(foot+monitor)),
                            ("slew_mV_us",1000*current/float(r["cap_uF"])),
                            ("gap_trip_V",float(r["V3trip"])-float(r["Jtrip"]))):
            assert abs(float(r[field])-value)<1e-10*max(1,value),(field,value,r[field])
        summary[key].append(r)
    assert not keys and sum(int(r["cases"]) for r in rows)==259200
    result=[]
    for key,group in summary.items():
        worst=min(group,key=lambda r:float(r["spare300_mV"]))
        spare=float(worst["spare300_mV"])
        first=min(float(r["earliest298_ns"]) for r in group)
        change=max(float(r["max_dt_change_mV"]) for r in group)
        assert change>=0
        guarded=spare-2-change
        if key[0] in ("254","TNPW"):
            assert guarded<spare<0 and first<800
        else:
            assert guarded>0 and first>800 and change<.010
        result.append(dict(family=key[0],span_K=key[1],age_ppm=key[2],cases=sum(int(r["cases"]) for r in group),
            limiting_group=worst["group"],offset_us=worst["offset_us"],card_A=worst["card_A"],
            spare300_mV=spare,step_delta_mV=change,less_2mV_and_step_mV=guarded,
            earliest298_ns=first,status="HOLD"))
    return result


def release(grade,changed,absolute):
    """Sweep the exact affine nodes including biased comparator and Q121."""
    if str(E/"buck") not in sys.path:
        sys.path.insert(0,str(E/"buck"))
    import protection
    default = .0024
    pull = default if changed!="R132" else absolute/1e6
    pair = 33200.*.003125+.15+(10000*absolute*1e-6 if changed=="R185" else 23.55)
    rates = (pair/43200.,.00425,.04,pull,.007,.04,.04)
    drops,hyst,gate,pickup,current = [],[],[],[],[]
    for signs in product((-1,1),repeat=10):
        r = [v*(1+e*s) for v,e,s in zip((43200.,2870.,20.e6,10000.,19100.,2000.,4700.),rates,signs)]
        a,b,c,d,e,f,g = r
        offsets = 50e-9*signs[7],200e-9*signs[8],375e-9*signs[9],12e-6 if signs[9]>0 else 0.
        _,v6,u6,_ = protection.dc(6.,30.,r,offsets)
        _,v8,u8,_ = protection.dc(8.,30.,r,offsets)
        gate.append(6.+(2.4+1.25+.03-v6)*2./(v8-v6))
        for trip in (.397,.403):
            v = 6.+2.*(trip-u6)/(u8-u6)
            drops.append(v)
            out = v6+(v-6.)*(v8-v6)/2
            hyst.append(.002*(1+a/b+a/c)+a/c*(out-.25))
        for trip,vol in product((.400,.413),(0.,.25)):
            v = trip+a*(trip/b+(trip-vol)/c+offsets[0])
            pickup.append(v)
            bias = (v/g+vol/d-offsets[-1])/(1/g+1/d)
            current.append((bias-vol)*1000./d)
    cut = max(max(gate),max(drops))
    return dict(change=changed,part=grade,drop_lo_V=min(drops),drop_hi_V=max(drops),
                pickup_lo_V=min(pickup),pickup_hi_V=max(pickup),pickup_R132_mA=max(current),
                min_hyst_mV=1000*min(hyst),Q121_1mA_V=max(gate),early_V=cut,
                warning_spare_mV=1000*(6.78010997951-.048-cut),
                control_3V_spare_mV=1000*(6.520934657162-.048-cut),status="HOLD")


def power():
    assert sha256((E/"buck/protection.py").read_bytes()).hexdigest()=="165d0967a1172e7928b6f5a9bcf462762cbca210c00785371afb484707782aca"
    assert [limit-(100+2*125+2000+5) for limit in (2400,2360)]==[45,5]
    table = [release("W","issued",0)]
    reference = table[0]
    assert abs(reference["early_V"]-6.64013761)<1e-7
    assert abs(reference["min_hyst_mV"]-38.6264155)<1e-6
    for grade,width in (("PV",2730),("TNPW",10139),("CRCW",33005)):
        for site in ("R132","R185"):
            r = release(grade,site,width)
            bound = 2400 if site=="R132" else 2360
            r.update(total_ppm=width,budget_ppm=bound,budget_spare_ppm=bound-width)
            assert r["budget_spare_ppm"]<0
            table.append(r)
    assert all(r["control_3V_spare_mV"]<0 for r in table)
    for r in table:
        if r is reference:
            r.update(total_ppm="",budget_ppm="",budget_spare_ppm="")
    return table


def feedback():
    data = []
    # The loaded endpoints include the opposed 2.49 kΩ and 15.8 Ω trim.
    for grade,ppm in (("W",1350),("PV",1725),("TNPW",10139),("CRCW",33005)):
        values = []
        for a,b,c,d in product((-1,1),repeat=4):
            top = 10000*(1+a*ppm/1e6)
            lower = 2490*(1+b*.00135)+15.8*(1+c*.007125)
            values.append((.987 if d<0 else 1.017)*(1+top/lower)+d*60.e-9*top)
        data.append(dict(part=grade,total_ppm=ppm,model_spare_ppm=1350-ppm,
                         set_min_V=min(values),set_max_V=max(values),
                         static_low_mV=(min(values)-4.9005)*1000,
                         static_high_mV=(5.0995-max(values))*1000,status="HOLD"))
    assert abs(data[0]["set_min_V"]-4.91449922)<1e-8
    assert data[1]["static_low_mV"]>0>data[1]["model_spare_ppm"] and data[2]["static_high_mV"]<0
    return data


def prices():
    """Check actual net tiers and account for cut tape above installed need."""
    public = options.index(F/"public-20261226-HOLD.csv","code")
    assert sha256((HERE/"ten-sources-HOLD.csv").read_bytes()).hexdigest()=="1f4726488fcf1fd993f7ae7b71be7bb39facf4b930194426280556335918f411"
    public.update(options.index(HERE/"ten-sources-HOLD.csv","code"))
    parts = {"C2482678":ORIGINAL,"C2601959":"RNCF0603TKW1K00",
             "C4069890":ALT,"C4201504":"RN73A1J10KLTG"}
    for code,mpn in parts.items():
        r = public[code]
        assert r["listed_mpn"]==mpn and r["package"]=="0603" and r["process"]=="smtWeld"
        assert r["canPresaleNumber"]=="0" and r["source"]=="https://jlcpcb.com/partdetail/"+code
    # USD cut tape observations from the two exact DigiKey records in TEN.md.
    def indexed(n):
        assert 100<=n<500
        return n*Decimal("1.90630")
    result = []
    for starts in (1,2):
        qty = 25*starts
        for code,count in (("C2482678",8),("C2601959",3)):
            n = qty*count
            quote = n*tiers(public[code])(n)
            # No evidence of the DigiKey 75-piece price. Pay for 100,
            # retaining the 25 excess with zero assigned salvage value.
            buy = max(n,100)
            gross = indexed(buy)
            if code=="C2601959":
                assert options.index(F/"lots-HOLD.csv","mpn")[parts[code]]["refs"].split()==["R1403","R1407","R203"]
                assert tiers(public[code])(175)*175-indexed(175)==Decimal("100.7300")
                assert (n,buy)==((75,100) if starts==1 else (150,150))
            result.append(dict(starts=starts,source="DigiKey index",replaced_code=code,
                       alternative=parts[code],alternative_qty=buy,original_JLC_USD=quote,
                       trial_USD=gross,gross_delta_USD=quote-gross,status="HOLD"))
        for candidate,k in product(("C4069890","C4201504"),(1,8)):
            n = 8*qty
            trial = qty*k
            quote = n*tiers(public["C2482678"])(n)
            total = trial*tiers(public[candidate])(trial)
            if trial<n:
                total += (n-trial)*tiers(public["C2482678"])(n-trial)
            result.append(dict(starts=starts,source="JLC trial only",replaced_code="C2482678",
                   alternative=parts[candidate],alternative_qty=trial,original_JLC_USD=quote,
                   trial_USD=total,gross_delta_USD=quote-total,status="HOLD"))
        # R817 alone, with the already populated TNPW positions
        # moving from 75 to 100 pieces per lot. Include the full tier
        # change for both MPNs, with no other substitutions.
        part=public["C844890"]
        assert part["listed_mpn"]=="TNPW060310K0BEEA" and part["package"]=="0603"
        assert part["source"]=="https://jlcpcb.com/partdetail/C844890"
        population=options.index(F/"lots-HOLD.csv","mpn")
        assert set(population[part["listed_mpn"]]["refs"].split())=={"R1103","R502","R504"}
        def pair(t):
            return t*qty*tiers(part)(t*qty)+(11-t)*qty*tiers(public["C2482678"])((11-t)*qty)
        result.append(dict(starts=starts,source="JLC combined trial only",replaced_code="C2482678+C844890",
                   alternative=part["listed_mpn"],alternative_qty=4*qty,original_JLC_USD=pair(3),
                   trial_USD=pair(4),gross_delta_USD=pair(3)-pair(4),status="HOLD"))
    assert sum(r["gross_delta_USD"] for r in result[:2])==Decimal("250.4025")
    assert sum(r["gross_delta_USD"] for r in result if r["starts"]==2 and r["source"]=="DigiKey index")==Decimal("552.50")
    return result


def check_resistors():
    # Numerical controls include independent resistor signs in the passive
    # networks. A 5 ppm part is outside the engineering grade on every site.
    rows = watch()
    assert len(rows)==25
    for grade in ("PV","TNPW","TNPW125","CRCW"):
        eligible = [r["replaced"] for r in rows if r["part"]==grade
                    and min(r["spare_extended_mV"],r["primary_031_mV"],
                            r["remaining_bleed_uA"],100-r["off_140ms_mV"])>0]
        assert eligible==(["R817"] if grade in ("PV","TNPW","TNPW125") else [])
    return rows


def as_bytes(rows):
    from io import StringIO
    stream = StringIO()
    w = csv.DictWriter(stream,rows[0].keys(),lineterminator="\n")
    w.writeheader()
    for r in rows:
        assert r["status"]=="HOLD"
        w.writerow({k:format(v,".10g") if isinstance(v,float) else v for k,v in r.items()})
    return stream.getvalue().encode()


def tables():
    check_parts()
    return {"prices":prices(),"supply":feedback(),"gate":power(),
            "warning":check_resistors(),"card":falling(),"joint":joint()}


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Run with assertions enabled")
    for name,report in tables().items():
        assert as_bytes(report)==(HERE/f"ten-{name}-HOLD.csv").read_bytes(),name
    print("Eight issued 10 kOhm sites and two unchanged Global routes checked. Both lots HOLD.")
