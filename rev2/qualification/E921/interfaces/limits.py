"""Check service limits against E921 XML with two-node discharge and three-node pulse solutions."""
from pathlib import Path
import csv,json,math,sys,itertools as it
import numpy as np
from contacts import E,connections
F=E.with_name("E912")/"checks/inputs"
def table(n):
    with (F/(n+'.csv')).open() as f:return list(csv.DictReader(f))
def hardware():
    p=json.loads((E/'parts.json').read_bytes())
    bind=connections()
    def check(ref,mpn,nets):
        assert p[ref]['MPN']==mpn and not p[ref]['dnp']
        assert all(bind[ref,str(i)]==v for i,v in enumerate(nets.split(),1) if v!='-'),ref
    check("U1201","TLV3012BIDBVR","USB_VALID_OUT GND USB_VBUS_DIV USB_REF USB_REF +3V3")
    check("U1202","TLV3012BIDBVR","ETH_FREQ_OUT GND ETH_IN_PLUS ETH_IN_MINUS ETH_REF +3V3")
    check("R1205","RT0603BRD07267KL","USB_HOST_VBUS USB_VBUS_DIV")
    for ref,nets in [(1206,"USB_VBUS_DIV GND"),(1212,"ETH_CLAMP ETH_IN_PLUS"),(1215,"ETH_IN_MINUS GND")]:
        check(f"R{ref}","TNPW0603100KBEEA",nets)
    check("R1211","PHPA1206E1002BST1","RAW_ETHANOL_FREQUENCY_INPUT ETH_CLAMP")
    check("R1213","RT0603BRD0727K4L","ETH_IN_PLUS GND")
    check("R1214","RT0603BRD07169KL","ETH_REF ETH_IN_MINUS")
    check("D1202","BAS116,215","GND - ETH_CLAMP")
    assert p['R1217']['dnp'] and p['D1203']['dnp']
    check("C1211","CGA3E2C0G1H101JT0Y0N","ETH_IN_PLUS GND")
    for ref,v in [(1201,'USB_VBUS_DIV'),(1202,'USB_REF')]:
        check(f"C{ref}","GRM1885C1H102JA01D",v+" GND")
    check("U1102","THVD2410DR","DISPLAY_R DISPLAY_DE DISPLAY_DE DISPLAY_TX GND RS485_A RS485_B +3V3")
    assert p["R1111"]["Value"].startswith('120') and not p["R1111"]["dnp"]
    return p

def detector():
    error=.009+.008+.0024+1.34*10**(-54/20)+2*(.00024+.0002+.000005)+.001
    misses=0
    qualified=[]
    for r in table("service"):
        lo,hi,dt,board=map(float,(r[k] for k in ("reference_floor_V","reference_ceiling_V","temp_delta_K","board_nA")))
        a=267000*(.006+25e-6*dt)+.05
        b=100000*(.002+25e-6*dt)+.02
        v=[]
        for s in (-1,1):
            top=267000+s*a
            bot=100000-s*b
            node=(hi if s>0 else lo)+s*error
            v.append(node*(top+bot)/bot+top*s*(board+.01)*1e-9)
        margin=min(v[0]-4.35,4.75-v[1])*1000
        assert abs(margin-float(r['spare_mV']))<1e-8
        if margin<0:misses+=1
        if lo==1.225 and hi==1.254 and board<=10 and dt<=100:qualified.append(margin)
    assert len(qualified)==10 and min(qualified)>5 and misses==77
    # Check fit at 25 C without assuming sorted reference devices, then
    # replay all wider bias corners. Keep the through-life and initial
    # trip windows distinct, including the narrower serial test.
    wide=table('vbus')
    assert len(wide)==280 and sum(float(r['reserve_mV'])<0 for r in wide)==145
    for r in wide:
        u,R,B,j=map(float,(r[k] for k in ('in_V','top','bottom','leak_A')))
        assert abs(u/R+u/B+j-float(r['VBUS_V'])/R)<2e-18
    before=[float(r['VBUS_V']) for r in wide if r['R1206']=='fitted' and not int(r['dK']) and
            not int(r['drift']) and float(r['board_nA'])<=10]
    print('USB unsorted fresh low/high V',min(before),max(before),'screened lifetime mV',min(qualified),'stress misses',misses)
    assert min(before)<4.4 or max(before)>4.7
    # Keep R1205. Give R1206 an arbitrary real value (zero series quantization).
    def best(dk,tol):
        def sides(r):
            h=[]
            for s in (-1,1):
                a=267000*(1+s*(.001+25e-6*dk))
                b=r*(1-s*tol)
                ref=(1.260 if s>0 else 1.223)*(1+s*100e-6*dk)
                v=ref+s*((.006 if dk==0 else .009)+.008+.0024+1.34*10**(-54/20)+.000445)
                trip=v*(1+a/b)+a*s*10.01e-9
                h.append(trip-4.4 if s<0 else 4.7-trip)
            return h
        lower,upper=80000.,120000.
        for _ in range(56):
            b=(upper+lower)/2
            low,high=sides(b)
            if low>high:lower=b
            else:upper=b
        print('USB best R1206, temp displacement, tolerance, ohms and min slack mV',dk,tol,b,1000*min(sides(b)))
        return min(sides(b))
    assert 0<best(0,.001)<.005 and best(40,0)<0
    # Alternative external MAX6070A reference. Allocate the full 165 K
    # box and a 2.2 V line excursion, no credit for temperature tracking.
    hi_ref=1.25*1.0004*1.00099+2.2*175e-6
    j=267000*1.0035
    high=(hi_ref+error-.001)*(1+j/99650)+j*10.01e-9
    print("External-reference residual mV before other errors, high trip sensitivity V",1000*(1.254-hi_ref),high)
    bounded=[]
    misses=0
    # Evaluate time at the threshold of each historic run using the
    # two poles of the scalar second-order equation, no eigensolver.
    keys={(int(r['dK']),int(r['drift']),int(float(r['board_nA']))):r for r in wide if
          r['R1206']=='fitted' and r['edge']=='lower'}
    for r in table('unplug'):
        ex=keys[tuple(int(float(r[k])) for k in ('dK','drift','nA'))]
        a,b,i,u=map(float,(ex[k] for k in ('top','bottom','leak_A','in_V')))
        wire,cx,v,inject=map(float,(r[k] for k in ('cable_nF','C1201','initial_V','injection_uA')))
        c=(cx+.026)*1e-9
        d=wire*1e-9
        trace=1/(a*d)+(1/a+1/b)/c
        det=1/(a*b*c*d)
        fast=(trace+math.sqrt(trace*trace-4*det))/2
        slow=det/fast
        dc=b*(inject*1e-6-i)
        init=(v-a*i)*b/(a+b)
        # Initial slope on C1201 is zero at switch-off.
        def pin(t):return dc+(init-dc)*(fast*math.exp(-slow*t)-slow*math.exp(-fast*t))/(fast-slow)
        if r["trip_ms"]:assert abs(pin(float(r["trip_ms"])*.001)-u)<1e-9
        else:assert dc>=u
        good=pin(.002976)<=u
        assert good==(r['meets_3ms']=='True')
        if not good:misses+=1
        if wire<=10 and inject<=1:bounded.append(float(r['with_delay_ms']))
    assert max(bounded)<3 and misses==1070
    print('USB unplug bounded worst ms',max(bounded),'stress misses',misses)
    return min(qualified)

def pulse():
    lev=[r for r in table('flex-DC') if r['E6_bound']=='False' and int(r['R1214'])==169000]
    for r in lev:
        assert (r["passes_edges"]=="True")==all(float(r[k])>0 for k in ("rise_mV","fall_mV"))
    subset=[r for r in lev if float(r['high'])>=3 and float(r['nA'])<=100]
    print("Flex margins mV",*(min(float(r[k]) for r in subset) for k in ("rise_mV","fall_mV")))
    assert len(subset)==120 and all(r['passes_edges']=='True' for r in subset)
    assert any(r['passes_edges']=='False' for r in lev)
    # Extreme 125 K endpoint pairs. Check each measured Thevenin drive
    # using KCL, then symmetric nodal modes. Resolve both edges at their
    # individual thresholds, including opposed rising/falling excursions.
    width=[];hysteresis=[]
    active=[r for r in table('flex-edges') if r['E6']=='False']
    assert len(active)==1728
    for r in active:
        s=int(r['corner'])
        rs,vhi,vlo,pf=map(float,(r[k] for k in ('R','Vhi','Vlo','pF')))
        ohm=100 if r['open_drain']=='True' else rs
        a=10000*(1+s*.014)
        b=100000*(1+s*.005125)+s*.02
        c=27400*(1-s*.009125)-s*.05
        u=169000*(1-s*.009125)-s*.05
        bias=s*100.01e-9
        clamp=80e-9 if s==1 else 0.
        reference=(1.26 if s==1 else 1.223)*(1+s*.0125)+s*.000445
        pin=b*(reference+u*bias)/(u+b)+s*(.009+.008+.0024+.6*10**(-54/20))
        assert abs(pin-float(r["threshold"]))<1e-10
        scale=np.sqrt(1e-12*np.array([pf,6.,100*(1+.054*s)+26]))
        def solve(w,v):
            g=np.diag([1/w,0.,1/c])+np.diff(np.eye(3),axis=0).T@np.diag([1/a,1/b])@np.diff(np.eye(3),axis=0)
            D=np.linalg.solve(g,[v/w,-clamp,-bias])
            l,Q=np.linalg.eigh(g/np.outer(scale,scale))
            assert min(l)>0.
            def response(start,t):
                return D+Q@(np.exp(-l*t)*(Q.T@((start-D)*scale)))/scale
            return D,response
        H,rise=solve(rs,vhi)
        L,fall=solve(ohm,vlo)
        duty,hz=map(float,(r['duty'],r['Hz']))
        # Worst difference from DC after one complete opposite pulse
        # is small, but included from the actual cyclic sequence.
        high=rise(L,duty/hz)
        low=fall(high,(1-duty)/hz)
        high=rise(low,duty/hz)
        assert low[-1]<pin<high[-1]
        for key,fn,start in [('rise_us',rise,low),('fall_us',fall,high)]:
            assert abs(fn(start,float(r[key])*1e-6)[-1]-pin)<2e-9
        width.append(abs(float(r['fall_us'])-float(r['rise_us']))+8)
        # The old model holds one threshold for both transitions.
        # Charge the hysteresis window once inside each allocated extreme.
        for band in (.002,.008):
            left,right=0.,(duty if s<0 else 1-duty)/hz
            level=pin-s*band
            response,start=(rise,low) if s<0 else (fall,high)
            assert low[-1]<level<high[-1]
            for _ in range(38):
                t=(left+right)/2
                if (response(start,t)[-1]-level)*s>0:left=t
                else:right=t
            peer=float(r['fall_us' if s<0 else 'rise_us'])
            hysteresis.append(abs(peer-1e6*right)+8)
    assert 55<max(width)<56
    print('Flex',len(active),'pulses, worst width error with 4 us per edge',max(width))
    print("Flex separate threshold pairs",len(hysteresis),"worst us",max(hysteresis))
    return max(width+hysteresis)

def wiring():
    route=(E/"dash-link/dash_link/route_io.cpp").read_text()
    assert 'delayMicroseconds(240);' in route and 'response.length*40+400' in route
    terms=[]
    for turn,off,oneway,skew,edge in it.product((240,232,200,175),(.095,4,40,240),(.009,.014),(0,.01,.02,.03,.04),(240,600)):
        guard=turn-off-2*oneway-200
        eye=2-.25-9.5*4*skew-.35-.08-oneway-edge/2000
        terms.append((turn>=232 and off<=4 and skew<=.01,guard,eye))
    good=[x for x in terms if x[0]]
    assert len(terms)==320 and min(min(t[1:]) for t in good)>0
    assert all(any(t[j]<0 for t in terms) for j in (1,2))
    print("BOX timing spares us",min(t[1] for t in good),min(t[2] for t in good))
    for hot in (20,85,125):
        ohm=.01724*(1+.00393*(hot-20))/.518
        loom=2*2.05*ohm
        oil=2*4.572*ohm
        assert .20-loom>0 and (4.90-.01*oil)>4.75
        print('Copper at',hot,'C, BOX mOhm left, J701 conductor mV',1000*(.20-loom),10*oil)
    assert .2-(loom+.02)<0 and .2-2*2.05*ohm*.518/.326<0
    assert 12-7-.2*.90>=4.82 and .2*.75**2<=.1125+1e-10

if __name__=="__main__":
    assert __debug__
    hardware()
    detector()
    pulse()
    wiring()
