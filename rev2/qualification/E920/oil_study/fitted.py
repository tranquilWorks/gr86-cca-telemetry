"""Issue 256. Expose conditioning, source current, aging and shutdown assumptions."""
import cmath
from itertools import product
from math import log10, pi
from gain import base, TINY, result, noise, shutdown, lin, bisect
from four_site import FOUR
from oil_ratio import finite, gain


def multiply(a,b):
    rows=[0.]*(len(a)+len(b)-1)
    for i,x in enumerate(a):
        for j,y in enumerate(b):
            rows[i+j]+=x*y
    return rows


def add(a,b,k=1.):
    rows=[0.]*max(len(a),len(b))
    for i,x in enumerate(a):rows[i]+=x
    for i,x in enumerate(b):rows[i]+=k*x
    return rows


def at(poly,s):
    y=0j
    for p in reversed(poly):y=y*s+p
    return y


def stability(aol,gbw,p2,rout,cmin,cmax,cfeed,s1,s2,c,d):
    # Use uS, us, pF and Mrad/s. RC is converted explicitly below.
    # Small-signal loop injection with the signal held at AC ground.
    # C- includes both input capacitances. The low-impedance C511 path
    # treats the 2 pF differential capacitance as a full grounded load.
    A=10.**(aol/20.)
    H=multiply((1.,A/(2.*pi*gbw)),(1.,1./(2.*pi*p2)))
    yc=(1.e6/(c*(1.+s1*.002)),cfeed)
    yd=(1.e6/(d*(1.-s1*.002)),cmin)
    y=add(yc,yd)
    cadc=4700.*(1.+s2*.05)
    r=100.*(1.-s2*.033)
    leg=(1.,r*cadc*1.e-6)
    divider=multiply(y,leg)
    # Return ratio = A(s) * Yc / (Yc+Yd) / (1+Ro*Y).
    # Y = Yc*Yd/(Yc+Yd) + s*Cout + s*Cadc/leg.
    output=add(multiply(multiply(yc,yd),leg),multiply((0.,cmax),divider))
    output=add(output,multiply((0.,cadc),y))
    den=multiply(H,add(divider,output,rout*1.e-6))
    num=[A*z for z in multiply(yc,leg)]
    # Establish the unique positive unity crossing. A single change
    # in the descending signs of |D(jw)|²−|N(jw)|² suffices (Descartes).
    def norm(p):
        z=multiply(p,[(-1)**i*x for i,x in enumerate(p)])
        return [(-1)**i*x for i,x in enumerate(z[::2])]
    q=add(norm(den),norm(num),-1.)
    signs=[x>0. for x in q if x!=0.]
    assert not signs[0] and signs[-1] and sum(x!=y for x,y in zip(signs,signs[1:]))==1
    a,b=1.e-8,1.e4
    for _ in range(63):
        m=(a+b)*.5
        if at(q,m*m).real>0.: b=m
        else:a=m
    s=(a+b)*.5j
    def L(z):
        return at(num,z)/at(den,z)
    # The independent admittance calculation guards the polynomial units.
    f=at(yc,s); g=at(yd,s)
    yl=f*g/(f+g)+s*cmax+s*cadc/at(leg,s)
    z=L(s)
    wire=A/at(H,s)*f/(f+g)/(1.+rout*1.e-6*yl)
    assert abs(z-wire)<1.e-8 and abs(abs(z)-1.)<1.e-8
    pm=180.+cmath.phase(z)*180./pi
    if pm>180.:pm-=360.
    # Routh test on D+N checks stability independently of phase reporting.
    poly=add(den,num)
    row0=poly[::-2]
    row1=poly[-2::-2]
    rows=[r+[0.]*(len(poly)-len(r)) for r in (row0,row1)]
    while len(rows)<len(poly):
        a,b=rows[-2:]
        assert b[0]!=0.
        rows.append([x-a[0]*y/b[0] for x,y in zip(a[1:],b[1:])])
    stable=all(r[0]>0. for r in rows)
    assert stable==(pm>0.)
    # Closed-loop response from non-inverting pin to ADC input.
    def response(hz):
        j=2.e-6j*pi*hz
        return A*at(y,j)/(at(den,j)+at(num,j))
    dc=response(0.).real
    peak=max(abs(response(10.**(n/20.)))/dc for n in range(0,141))
    return dict(feedback_ohm=c,lower_ohm=d,open_dB=aol,GBW_kHz=gbw*1.e3,
        second_pole_kHz=p2*1.e3,Ro_ohm=rout,Cminus_pF=cmin,out_pF=cmax,across_feedback_pF=cfeed,
        C_ADC_pF=cadc,R_ADC_ohm=r,ratio_sign=s1,DC_NG=dc,crossover_kHz=s.imag*1000./(2.*pi),
        PM_deg=pm,stable=stable,sampled_peak_dB=20.*log10(peak))


def settling(emit):
    # Independent nominal and parasitic pressure. Ro and the second pole
    # are experimental hypotheses. No production limits are inferred.
    rows=[]
    for network in (base,FOUR):
        for aol,bw,p2,rout,cap,s1,s2 in product((106.,130.),(.175,.350,.525),
                (.008,.080,.35,1.2),(10.,100.,500.,1000.,2000.,2500.,5000.),
                ((6.,5.,.03),(15.,15.,.08),(30.,35.,.25),(60.,100.,1.)),(-1.,1.),(-1.,1.)):
            q=stability(aol,bw,p2,rout,*cap,s1,s2,*network[2:])
            q['selected']=network==FOUR and rout<=1000. and p2>=.080 and cap[0]<=30.
            q['stated_Ro_trial']=network==FOUR and rout==2000. and p2>=.080 and cap[0]<=30.
            rows.append(q)
    ok=[q for q in rows if q['selected']]
    assert len(rows)==5376 and len(ok)==864
    check=[q for q in rows if q['stated_Ro_trial']]
    assert len(check)==216
    emit('four-loop',rows)
    assert all(r['stable'] for r in ok) and any(not r['stable'] for r in rows)
    print('Fixed 2 kohm at all frequencies PM, peak dB',min(r['PM_deg'] for r in check),
          max(r['sampled_peak_dB'] for r in check))
    print("Four-arm feedback pressure, least phase margin (degrees)",
          min(r['PM_deg'] for r in ok),min(r['PM_deg'] for r in rows))


def tolerance(emit,allocations):
    standard=[q for q in allocations if q['primary'] and q['start']=='floating'
              and q['TCR']=='2222' and q['n_sigma']==3.]
    assert len(standard)==4
    white=noise(FOUR,TINY,1000.)['white_output_RMS_uV']
    rows=[]
    def remaining(row,terms):
        q=result(FOUR,TINY,row['delta_K'],fnoise=3.*white*1.e-6,quick=True,terms=terms)
        return q['spare_ppm']-row['ground_ppm']
    for row in standard:
        for item in ('A','B','C','D','ABCD','A+RNCF'):
            def loading(x):
                if item=='A+RNCF':
                    return (x,)+tuple(.0005+.01/r for r in FOUR[1:])
                return tuple(x if n in item else 0. for n in 'ABCD')
            base_margin=remaining(row,loading(0.))
            threshold=bisect(lambda x:remaining(row,loading(x)),0.,.01) if base_margin>0. else 0.
            for test in (0.,5.,10.,15.,20.,50.,100.,500.,5000.):
                terms=loading(test*1.e-6)
                rows.append(dict(delta_K=row['delta_K'],case=item,extra_ppm=test,
                    A_ppm=1.e6*terms[0],B_ppm=1.e6*terms[1],C_ppm=1.e6*terms[2],
                    D_ppm=1.e6*terms[3],start_ppm=base_margin,
                    limit_ppm=threshold*1.e6,spare_ppm=remaining(row,terms)))
    emit('four-aging',rows)
    assert len(rows)==216 and max(r['spare_ppm'] for r in rows if r['extra_ppm']>=500.)<0.
    # A measured residual in just one lower leg is not the simultaneous
    # allowance for all eight parts. Test both signs on both channels.
    assert all(r['spare_ppm']>0. for r in rows if r['case']!='A+RNCF'
        and r['delta_K']==60. and r['extra_ppm']<=10.)
    # Check powers at sign vertices, including startup with uncharged filters.
    limits=[]
    for v,drive,inner in product((4.75,5.1,5.3,5.55),('normal','charge','reverse'),
            product((-1.,1.),repeat=4)):
        a,b,c,d=[r*(1.+.01*q) for r,q in zip(FOUR,inner)]
        charge=drive=='charge'
        # The source-to-ground and output-to-ground currents are separate.
        # 5.55 V on a feedback path is a retained-source stress, not service.
        out=v if drive=='reverse' else v*gain((a,b,c,d))
        i=v/(a if charge else a+b)
        j=out/(c+d)
        watts=[i*i*a,0. if charge else i*i*b,j*j*c,j*j*d]
        limits.append(dict(input_V=v,mode=drive,A=a,B=b,C=c,D=d,source_uA=i*1.e6,
                        output_uA=j*1.e6,output_V=out,A_mW=watts[0]*1.e3,B_mW=watts[1]*1.e3,
                        C_mW=watts[2]*1.e3,D_mW=watts[3]*1.e3,
                        A_2ppm_self_heat_at_500K_W=1000.*watts[0]))
    emit('four-power',limits)
    assert len(limits)==192 and max(max(r[k] for k in ('A_mW','B_mW','C_mW','D_mW'))
                                   for r in limits)<2.


def insulation(emit,allocation):
    """Pad-to-pad conductance for each of the four fitted resistance values.

    No credit for equal film, equal initial condition, or equal temperatures.
    Bound changes of either sign following calibration. Cross-net leakage
    into a high-impedance pin is a separate current, not this conductance.
    """
    rows=[]
    tests=[q for q in allocation if q['primary'] and q['start']=='floating'
           and q['TCR']=='2222' and q['delta_K'] in (60.,65.) and q['n_sigma'] in (3.,6.)]
    assert len(tests)==4
    for q in tests:
        k=q['delta_K']
        t=2.e-6*k
        for mOhm,age,bias,split in product((0.,10.,25.,50.),(0.,5.),(0.,1.,5.),(0.,2.)):
            disturbance=33.2*(980.*bias*1.e-9+split*1.e-6)
            added=q['n_sigma']*q['white_uV']*1.e-6+disturbance
            def screen(nS):
                # R||G = R/(1+R*G). Removing a prior shunt increases R
                # by the full R*G fraction, larger than adding that shunt.
                # The 1.01 factor is an absolute bound on conductor + resistor.
                # Use 0.99 for the resistance in the series-Cu denominator.
                terms=[]
                for r in FOUR:
                    assert (r*1.0001*(1+t)*(1+age*1.e-6)
                            +mOhm*1.e-3*(1+.00393*k))<1.01*r
                    film=1.01*r*nS*1.e-9
                    copper=.00393*k*mOhm*1.e-3/(.99*r)
                    change=(1.+film)*(1.+copper)*(1.+age*1.e-6)-1.
                    terms.append((1.+t)*change)
                result_row=result(FOUR,TINY,k,fnoise=added,terms=terms,quick=True)
                return result_row['spare_ppm']-q['ground_ppm'],terms
            clean=screen(0.)[0]
            limit=bisect(lambda g:screen(g)[0],0.,100.) if clean>0 else 0.
            assert limit<99. and (limit==0. or abs(screen(limit)[0])<1.e-5)
            for g in (0.,.1,.5,1.,2.,10.):
                spare,x=screen(g)
                rows.append(dict(delta_K=k,sigma=q['n_sigma'],series_mOhm=mOhm,
                    drift_per_leg_ppm=age,extra_bias_nA=bias,extra_GND_uV=split,
                    shunt_nS=g,each_Mohm=1000./g if g else 'open',
                    A_extra_ppm=x[0]*1.e6,B_extra_ppm=x[1]*1.e6,
                    C_extra_ppm=x[2]*1.e6,D_extra_ppm=x[3]*1.e6,
                    spare_ppm=spare,without_shunt_ppm=clean,
                    max_nS=limit,min_Mohm=1000./limit if limit else 'no_budget'))
                if not any((g,mOhm,age,bias,split)):
                    assert abs(q['spare_ppm']-spare)<1.e-6
    emit('four-insulation',rows)
    assert len(rows)==1152
    nominal=[r for r in rows if r['sigma']==3. and r['delta_K']==60. and
             not any(r[k] for k in ('series_mOhm','drift_per_leg_ppm','extra_bias_nA','extra_GND_uV'))]
    assert len(nominal)==6 and nominal[3]['spare_ppm']>0>nominal[-1]['spare_ppm']
    print('60 K nominal 1 Gohm by arm, ppm',nominal[3]['spare_ppm'],
          'limiting Mohm',nominal[3]['min_Mohm'])
