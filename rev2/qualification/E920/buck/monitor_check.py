"""Independent signed-divider and carrier guard checks. No firmware timing credit."""
from itertools import product
from inlet import require,write
from input_check import close


def assembled():
    for top,ref in product((1000,2000,3500,4500),repeat=2):
        t=min(top,ref,2000)
        # Opposing signs. Keep 2000 ppm on all RNCFs unless a less
        # severe common excursion is specified. Extra 50 mOhm is the joint
        # pair, including the standalone 2000 ppm PLTU screen.
        for series,pltu,koa in (('independent',*({1000:.10,2000:.15,3500:.25,4500:.30}[n]
                       for n in (top,ref))),('stacked',.30,.30),('single',.05,.15)):
            if series=='single'and (top!=2000 or ref!=2000):continue
            A=100000.*(.00035+top*1.e-6)+pltu
            B=10000.*(.00035+t*1.e-6)+.05
            C=33200.*(.001125+ref*1.e-6)+koa
            D=.0125*14.3+.05
            alpha=(10014.3+B+D)/(120014.3-A+D)
            upper=(10014.3-B-D)/(120014.3+A-D)
            beta=(10000.-B)/(53200.+C)
            high=(10000.+B)/(53200.-C)
            late=(3.11605*beta-.015)/alpha
            early=(3.46*high+.005)/upper
            low=(3.*beta-.015)/alpha
            yield dict(series=series,PLTU_ppm=top,KOA_ppm=ref,RNCF_ppm=t,
                  PLTU_add_ohm=pltu,KOA_add_ohm=koa,OD_V=late,high_V=early,low_V=low,
                  after_floor_V=late-.048,after_high_V=early+.050,
                  min_to6V_2us2_us=4.*(late-.048-6.)-2.2,
                  min_to6V_3us_us=4.*(late-.048-6.)-3.,
                  high_spare_mV=(8.-early)*1000.-50.,
                  R812_16V_mW=16.**2/(100000.-A)*1.e3,
                  R812_65V_mW=65.**2/(100000.-A)*1.e3)


def check(m,p,l):
    keys=set(product(('short','middle','long','resonant'),(0.,.3,.7,1.,1.5,3.,5.),
                   (2.,5.,10.,15.,15.5,16.,16.5,17.,18.,19.,20.,21.,22.,24.,25.,26.,27.,30.)))
    for r in m:
        x=lambda k:float(r[k])
        q=(r['profile'],x('mid_pF'),x('sense_pF'))
        require(q in keys,'monitor profile')
        keys.remove(q)
        require(close(x('OD_min_V'),6.78010997951)and close(x('pickup_V'),7.92211146032)
          and close(x('spare_8V_mV'),1000.*(8.-7.92211146032)-8.-x('lead_mV'),2.e-5)
          and close(x('late_after_V'),6.78010997951-.001*(8.+x('lag_mV')))
          and close(x('delay_3_to6_ns'),4.e3*(6.78010997951-.001*(8.+x('lag_mV'))-6.)-3000.,.0001),
          'monitor screen')
        if .3<=x('mid_pF')<=1.5 and 16.<=x('sense_pF')<=25.:
            require(x('lead_mV')<=42. and x('lag_mV')<=40.,'terminal envelope')
    require(not keys and any(float(r['spare_8V_mV'])<0 and float(r['sense_pF'])==2. for r in m),
            'fast monitor adverse')
    keys=set(product((.3,1.5),(16.,25.),(0.,1.5),('late','early'),*([(-1,1)]*4)))
    for r in p:
        x=lambda k:float(r[k])
        signs=tuple({'-':-1,'+':1}.get(a)for a in r['sign'])
        k=(x('mid_pF'),x('sense_pF'),x('return_pF'),r['direction'],*signs)
        require(k in keys,'pickup polarity')
        keys.remove(k)
        for i,v,d,h in zip(('R812','R819','R813','R821'),(1.e5,1.e4,1.e4,14.3),
                         (485.3,23.55,23.55,.22875),signs,strict=True):
            require(close(x(i),v+d*h),'pickup value')
        require(close(x('bound_mV'),x('peak_mV')+x('interp_mV'))and x('group_count')==1008 and
          close(x('effective_ratio'),1.+(x('R812')+x('R819'))/(x('R813')+x('R821')))and
          x('bound_mV')<=dict(late=40.,early=42.)[r['direction']],'signed ripple allowance')
    require(not keys,'missing signed waveforms')
    for r in assembled():
        if r['series']!='independent' or r['PLTU_ppm']!=r['KOA_ppm']:continue
        for level in (3.,3.11605,3.46):
            z=[q for q in l if q['network']=='candidate'and float(q['logic_V'])==level
               and float(q['age_ppm'])==r['KOA_ppm'] and float(q['offset_mV'])==5.]
            name={3.:'low_V',3.11605:'OD_V',3.46:'high_V'}[level]
            require(len(z)==1 and close(z[0]['high_V'if level==3.46 else'OD_low_V'],r[name]),
                   'divider arithmetic')
        require(r['min_to6V_2us2_us']>0 and r['R812_65V_mW']<75.,'timing and PLTU power')
        if r['PLTU_ppm']<=3500:require(r['high_spare_mV']>0,'3500ppm DC allowance')
    require(any(r['high_spare_mV']<0. for r in assembled()),'long life allowance')
