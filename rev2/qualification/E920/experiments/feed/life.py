"""Unfitted R415 options. Bounds use both linear and compound drifts."""
from pathlib import Path
import csv, itertools, json, math
from borders import HERE, require, read

def rows(key):
    return read(HERE/(key+'-HOLD.csv'))

# Each step lists fractional resistance change and independent absolute ohms.
HP = dict(heat=(.005,.05),one=(.02,.10),eight=(.04,.10),damp=(.01,.05),
          humid=(.02,.10),shock=(.01,.05),cold=(.005,.05),bend=(.0025,.05),
          vibration=(.005,.05),hot=(.02,.10),overload=(.02,.05),
          periodic=(.01,.05),esd=(.01,.05),pulse=(.04,.10))
THIN = dict(heat=(.0002,.01),one=(.001,.01),eight=(.002,.02),damp=(.001,.01),
            humid=(.001,.01),shock=(.001,.01),cold=(.0005,.01),bend=(.0005,.01),
            vibration=(.0005,.01),hot=(.001,.02),overload=(.001,.01),
            periodic=(.01,.05),esd=(.005,.05),pulse=(.005,.05),
            generalOne=(.0005,.01),generalEight=(.001,.02),advancedOne=(.002,.05))
TESTS=['','heat','one','eight','heat one','heat eight','heat pulse',
       'heat one pulse','heat eight pulse','heat eight pulse damp',
       'heat eight pulse damp shock','heat eight pulse damp humid shock cold bend vibration',
       'heat eight pulse damp humid shock cold bend vibration hot overload',
       'heat eight periodic','heat eight periodic esd','heat eight pulse periodic esd']
CONFIG={'HP0805':(3.30,), 'thin0805':(3.30,),
        'thin0603pair':(4.99,10.), 'thin0805pair':(4.99,10.)}
S=.024106

def parallel(parts):
    return 1./sum(1./r for r in parts)

def interval(r,kind,kelvin,history):
    hp=kind=='HP0805'
    init=.01 if hp else .001 if r==10. else .005
    terms=[(init,0.), ((100 if hp else 25)*kelvin*1.e-6,0.)]
    terms.extend((HP if hp else THIN)[word] for word in history.split())
    # Explicitly include a second order in the enclosure. Positive
    # absolute shifts compound most if placed before all proportions.
    normal=sum(r*a+b for a,b in terms)
    lo,hi=r-normal,r+normal
    for order in (terms,terms[::-1]):
        l=h=r
        for a,b in order:
            l=l*(1.-a)-b
            h=h*(1.+a)+b
        lo=min(lo,l)
        hi=max(hi,h)
    offsets=sum(b for _,b in terms)
    up=(r+offsets)*math.prod(1.+a for a,_ in terms)
    down=r*math.prod(1.-a for a,_ in terms)-offsets
    return min(lo,down),max(hi,up)

def limits():
    path,={sum(float(r[k]) for k in ('Y_mOhm','local_mOhm','return_mOhm'))
           for r in rows('../../auxiliary/R415-route')}
    require(abs(path-28.08214136)<1.e-6,'issued conductors')
    for kind,legs in CONFIG.items():
        tests=TESTS if kind=='HP0805' else TESTS+[
          'heat generalOne pulse','heat generalEight pulse','heat advancedOne pulse']
        for k,h in itertools.product((105.,125.,135.,155.),tests):
            branches=[interval(v,kind,k,h) for v in legs]
            low,high=map(parallel, zip(*branches))
            # Split current by conductance. The extrema of fractional power
            # are reached by opposing the low branch to its high sibling.
            shares=[max(parallel(parts)/parts[i] for parts in itertools.product(*branches))
                    for i in range(len(legs))]
            for copper,solder in itertools.product((0.,path,36.,50.),(0.,35.,80.,160.)):
                total=high+(copper+solder)*.001
                yield dict(kind=kind,K=k,history=h or 'initial plus TCR',
                   R_nominal=parallel(legs),R_min_without_contact=low,R_max_without_contact=high,
                   part1_fraction_max=shares[0],part2_fraction_max=shares[-1] if len(legs)>1 else '',
                   track_max_mOhm=copper,joints_max_mOhm=solder,path_min=low,path_max=total,
                   lower_room_mOhm=1000*(low-3.),upper_room_mOhm=1000*(3.7-total),
                   joint_budget_mOhm=1000*(3.7-high)-copper,minimum_pin_V=4.70-S*total,
                   min_Y_for_4p60_V=4.6+S*total,in_installed_range=(low>=3. and total<=3.7))

def footprints():
    # mm, min/nominal/max dimensions, reference terminal overlap with no
    # rotation or pin distortion. Pad shrink is total length or width loss.
    parts=json.loads((HERE/'../../parts.json').read_text())
    p=parts['R415']
    require((p['MPN'],p['Footprint'],p['LCSC'])==
            ('CRCW08053R30FKEAHP','RevB:E920_CRCW0805HP','C313912'),'frozen HP population')
    for key,l,lplus,w,wplus,h,t1,t2,tplus,g,y,x in (
        ('HP0805',2.,.15,1.25,.15,.50,.40,.35,.20,1.,.95,1.45),
        ('thin0805',2.,.10,1.25,.15,.45,.40,.40,.20,1.,.90,1.45),
        ('thin0805_on_HP',2.,.10,1.25,.15,.45,.40,.40,.20,1.,.95,1.45),
        ('thin0805_IEC',2.,.10,1.25,.15,.45,.40,.40,.20,1.10,.65,1.30),
        ('thin0603',1.55,.05,.85,.10,.45,.30,.30,.20,.70,.90,1.00)):
        for loss,offset in itertools.product((0.,.012,.050,.100), (0.,.025,.050,.100)):
            toe=(g+2*y-loss-l-lplus)*.5-offset
            side=(x-loss-w-wplus)*.5-offset
            overlap=min(min((g+2*y-loss)*.5,center)-max((g+loss)*.5,center-(t1-tplus))
                       for center in ((l-lplus)*.5-offset,(l+lplus)*.5+offset))
            yield dict(pattern=key,L_nom=l,L_min=l-lplus,L_max=l+lplus,W_nom=w,
              W_min=w-wplus,W_max=w+wplus,H_nom=h,H_min=h-.10,H_max=h+.10,
              Tbottom_min=t1-tplus,Tbottom_max=t1+tplus,Ttop_min=t2-tplus,Ttop_max=t2+tplus,
              gap=g,length=y,width=x,outer=g+2*y,center=(g+y)*.5,
              pad_area_change_vs_HP_pct=100*(y*x/(.95*1.45)-1),
              dimension_loss=loss,placement_per_axis=offset,min_toe=toe,
              min_lateral=side,min_underside_overlap=overlap)

def pair():
    for key in ('thin0603pair','thin0805pair'):
        legs=CONFIG[key]
        for k,h in itertools.product((105.,125.,155.),
               ('heat one','heat eight pulse','heat eight pulse damp humid shock cold bend vibration')):
            extrema=[interval(v,key,k,h) for v in legs]
            # Independent joint and trace pressure per arm, plus common 36m.
            for (a,b),ra,rb in itertools.product(itertools.product(*extrema),(0.,.08,.116),(0.,.08,.116)):
                one=a+ra
                two=b+rb
                nominal=parallel((one,two))
                for current in (.024106,.5,.525):
                    ia=current*nominal/one
                    ib=current*nominal/two
                    require(abs(ia+ib-current)<1.e-13,'parallel current')
                    total=nominal+.036
                    Pa=ia*ia*a
                    Pb=ib*ib*b
                    require(abs(Pa+Pb+ia*ia*ra+ib*ib*rb+current*current*.036-current*current*total)<1.e-12,
                            'parallel power')
                    yield dict(kind=key,K=k,history=h,R1=a,R2=b,path1=ra,path2=rb,
                     total_R=total,active_A=current,I1=ia,I2=ib,P1=Pa,P2=Pb,
                     worst_if_open_ohm=max(one,two)+.036,
                     path_if_one_short_max_ohm=max(ra,rb)+.036)

def anchored():
    for candidate,code in [('CRCW08053R30FKEAHP',313912),('TNPW08053R30DEEA',3956729),
         ('TNPW06034R99DEEA',1857702),('TNPW060310R0BEEA',844675),
         ('TNPW08054R99DEEA',1857695),('TNPW080510R0BEEA',844677)]:
        yield code,candidate
