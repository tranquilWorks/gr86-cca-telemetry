"""VBUS and flex-fuel detectors. DC interval ends and independent multi-node time response."""
from itertools import product
import math
import numpy as np
from results import HOME,BASE,require,table,output,fitted
p,n=fitted()
folder=HOME/'checks/inputs'
signs=(-1,1)
for ref,value,nodes in [
 ('R1205','267k','USB_HOST_VBUS USB_VBUS_DIV'),('R1206','100k','USB_VBUS_DIV GND'),
 ('R1207','1k','USB_VALID_OUT USB_VBUS_VALID'),('C1201','1n','USB_VBUS_DIV GND'),('C1202','1n','USB_REF GND'),
 ('R1211','10k','RAW_ETHANOL_FREQUENCY_INPUT ETH_CLAMP'),('R1212','100k','ETH_CLAMP ETH_IN_PLUS'),
 ('R1213','27.4k','ETH_IN_PLUS GND'),('C1211','100p','ETH_IN_PLUS GND'),
 ('R1214','169k','ETH_REF ETH_IN_MINUS'),('R1215','100k','ETH_IN_MINUS GND'),
 ('R1216','1k','ETH_FREQ_OUT ETH_FREQ_MCU'),('R1218','100k','OIL_5V GND'),
 ('U1201','TLV3012B','USB_VALID_OUT GND USB_VBUS_DIV USB_REF USB_REF +3V3'),
 ('U1202','TLV3012B','ETH_FREQ_OUT GND ETH_IN_PLUS ETH_IN_MINUS ETH_REF +3V3')]:
    require(not p[ref]["dnp"] and p[ref]["Value"].startswith(value) and
            all(n[ref][str(i)]==node for i,node in enumerate(nodes.split(),1)),ref)
require(p['D1203']['dnp'] and p['R1217']['dnp'] and not p['D1202']['dnp'] and
        n['D1202']['1']=='GND' and n['D1202']['3']=='ETH_CLAMP','pull and clamp')
for ref,mpn in [('R1205','RT0603BRD07267KL'),('R1206','TNPW0603100KBEEA'),('R1213','RT0603BRD0727K4L'),
                ('R1211','PHPA1206E1002BST1'),('R1214','RT0603BRD07169KL'),('R1215','TNPW0603100KBEEA'),
                ('U1201','TLV3012BIDBVR'),('U1202','TLV3012BIDBVR'),('D1202','BAS116,215')]:
    require(p[ref]['MPN']==mpn,ref)
src=BASE/'firmware-source/firmware/rev1/cca_telemetry/src'
ports=(src/'protocol/ports.cpp').read_text()
require(all(q in ports for q in ('digitalRead(board::usbVbusValid)','tud_disconnect()','tud_connect()',
            'TUSB_DESC_CONFIG_ATT_SELF_POWERED')),'self-powered service')
require('onEdge,CHANGE' in (src/'flex_input.cpp').read_text(),'raw edges')

def parallel(x,y):return x*y/(x+y)
def sensor(s,k,high,at25=False):
    # SBOS300C tables 6.9/6.10. Full hysteresis allocated against each direction.
    # Reference V is at 25 C. Independently charge drift, 2.4 V line change, noise
    # and the larger of both comparator power excursions. Include CMRR from zero.
    ref=(1.260 if s>0 else 1.223)*(1+s*100e-6*k)
    ref+=s*(.000240+.000200+.000005)
    spread=(.006 if at25 else .009)+.008+.00240+high*10**(-54/20)
    return ref,s*spread

def yt(k,age,r):return .001+25e-6*k+age*(.005+.05/r)
def vn(k,age,r):return .001+25e-6*k+age*(.001+.02/r)

def usb(s,k,age,leak,option='fitted'):
    a=267000*(1+s*yt(k,age,267000))
    err=vn(k,age,100000) if option=='fitted' else .0001+5e-6*k+.0005*age
    b=100000*(1-s*err)
    res=parallel(a,b)
    ref,spread=sensor(s,k,1.34,k==0)
    # Common polarity is the monotone extremum for thresholds referred to the cable.
    pin=ref+spread
    bias=s*(leak+.010)*1e-9
    trip=pin*(1+a/b)+bias*a
    return dict(VBUS_V=trip,top=a,bottom=b,ref_V=ref,error_V=spread,leak_A=bias,in_V=pin,Req=res,
                reserve_mV=1e3*(4.75-trip if s>0 else trip-4.35),
                pin_5V5=5.5*b/(a+b)-res*bias)

def crossing(fn,span,target,rise):
    a,b=0.,span
    if (fn(0)>target)==rise:return 0.
    if (fn(span)>target)!=rise:return None
    for _ in range(52):
        m=(a+b)*.5
        if (fn(m)>target)==rise:b=m
        else:a=m
    return .5*(a+b)

def bus():
    rows=[]
    for k,age,leak,s,part in product((0,20,25,40,60,100,125),(0,1),(.0,1,10,50,100),signs,('fitted','precision_100k')):
        r=usb(s,k,age,leak,part)
        rows.append(dict(R1206=part,dK=k,drift=age,board_nA=leak,edge='upper' if s==1 else 'lower',**r))
    table(folder/'vbus.csv',rows)
    initial=[r for r in rows if r['R1206']=='fitted' and not r['drift'] and r['dK']<=40 and r['board_nA']<=10]
    require(min(r['reserve_mV'] for r in initial)>0 and max(r['pin_5V5'] for r in rows)<1.60,'VBUS at entry')
    require(all(any(r['R1206']==option and r['reserve_mV']<0 for r in rows)
                for option in ('fitted','precision_100k')),'VBUS stress')
    decay=[]
    # Two capacitors after opening the connector. Cable-side leftover charge on Cx
    # is separate from C1201. No discharge through a host is credited.
    for k,age,leak,ns,frac,fall,back in product((0,60,100),(0,1),(1,10,50),
            (.01,.1,.5,1,5,10,22,47,100,1000),(.946,1.054),(4.75,5.5),(0.,1.,15.)):
        low=usb(-1,k,age,leak)
        hi=usb(1,k,age,leak)
        a,b,ib=low["top"],low['bottom'],low['leak_A']
        c=frac*1e-9+6e-12+20e-12
        cx=ns*1e-9
        M=np.array([[-1/a/cx,1/a/cx],[1/a/c,-(1/b+1/a)/c]])
        q=-np.linalg.solve(M,np.array([back*1e-6/cx,-ib/c]))
        z,V=np.linalg.eig(M)
        start=[fall,fall*b/(a+b)-ib*parallel(a,b)]
        gain=V[1]*np.linalg.solve(V,start-q)
        t=crossing(lambda t:q[1]+gain@np.exp(z*t),2.,low['in_V'],False)
        charge=hi['Req']*c
        delay=charge*math.log(4.75/(4.75-hi['VBUS_V'])) if hi["VBUS_V"]<4.75 else None
        # 4 us switching limit is at 100 mV overdrive. 20 us extra is a laboratory
        # target for slow slew, comparator and GPIO. Verify on the actual hardware.
        total=t*1e3+.024 if t is not None else None
        decay.append(dict(dK=k,drift=age,nA=leak,cable_nF=ns,C1201=frac,initial_V=fall,
                injection_uA=back,residual_pin_V=q[1],trip_ms=t*1e3 if t is not None else None,
                with_delay_ms=total,meets_3ms=total is not None and total<=3.,
                ideal_4V75_rise_ms=delay*1e3 if delay is not None else None))
    table(folder/'unplug.csv',decay)
    bounded=[r for r in decay if r['injection_uA']<=1 and r['cable_nF']<=10]
    require(all(r['meets_3ms'] for r in bounded) and any(not r['meets_3ms'] for r in decay),'removal regression')
    return dict(initial_min_V=min(r['VBUS_V'] for r in initial),initial_max_V=max(r['VBUS_V'] for r in initial),
               all_min_V=min(r['VBUS_V'] for r in rows),all_max_V=max(r['VBUS_V'] for r in rows),
               bounded_removal_ms=max(r['with_delay_ms'] for r in bounded),stress_invalid=sum(r['reserve_mV']<0 for r in rows),
               removal_stress_misses=sum(not r['meets_3ms']for r in decay),n=len(rows),removals=len(decay))

def flex_corner(s,k=125,age=True,t=169000.,leak=50.,rb=27400.,diode=80.,old=False):
    # R1211 +/-1.4% is a deliberate stress. TNPW and RT allocations include aging.
    def err(r):
        if old:return .004125 if t==169000 else .001
        if r==1e4:return .014
        if r==1e5:return vn(k,age,r)
        return yt(k,age,r)
    a=10000*(1+s*err(1e4))
    b=100000*(1+s*err(1e5))
    c=rb*(1-s*err(rb))
    u=t*(1-s*err(t))
    d=100000*(1+s*err(1e5))
    ref,delta=sensor(s,k,.6,k==0)
    if old:
        ref,delta=(1.26 if s>0 else 1.223),.017*s
        diode=0
    ib=(leak+(.01 if not old else 0))*1e-9*s
    # Leakage from reverse-biased D1202 only sinks at ETH_CLAMP.
    idr=(diode*1e-9) if s>0 else 0.
    vm=ref*d/(u+d)+ib*parallel(u,d)+delta
    return a,b,c,vm,ib,idr

def flex_dc():
    levels=[]
    for top,bot,source,h,l,leak,old in product((100000,169000),(27400,33200),(0,100,1000,4700,10000),
                        (2.5,3,3.3,5),(.4,.8),(0,10,50,100,500),(False,True)):
        if bot==33200 and top==169000:continue
        def budget(s,v):
            a,b,c,vm,ib,idr=flex_corner(s,t=top,rb=bot,leak=leak,old=old)
            path=source+a+b
            shift=(a+source)*idr
            threshold=vm*(1+path/c)+ib*path+shift
            margin=s*((v-shift)*c/(path+c)-ib*parallel(path,c)-vm)
            return threshold,margin*1000
        upper,rise=budget(1,h)
        lower,fall=budget(-1,l)
        levels.append(dict(R1214=top,R1213=bot,ohm=source,high=h,low=l,nA=leak,E6_bound=old,
                       max_trip_V=upper,min_trip_V=lower,rise_mV=rise,fall_mV=fall,passes_edges=min(rise,fall)>0))
    table(folder/'flex-DC.csv',levels)
    accepted=[r for r in levels if not r['E6_bound'] and r['R1214']==169000 and r['high']>=3 and r['nA']<=100]
    require(all(r['passes_edges'] for r in accepted) and any(not r['passes_edges'] for r in levels),'flex levels')
    faults=[]
    for s,vi in product(signs,(-36,-19,-16,-5,0,3.3,5,12,16,18,24,28,36)):
        a,b,c,_,ib,idr=flex_corner(s)
        if vi<0:
            # Upper bound on negative clamp magnitude, not a current rating.
            q=-min(1.25,-vi*(b+c)/(a+b+c))
        else:q=(vi/a-idr-ib*c/(b+c))/(1/a+1/(b+c))
        x=(q/b-ib)*parallel(b,c)
        power=(vi-q)**2/a
        faults.append(dict(raw_V=vi,corner=s,clamp_V=q,plus_V=x,input_A=(vi-q)/a,
              R1211_W=power,R1212_W=(x-q)**2/b,R1213_W=x*x/c,
              failsafe_when_off=0<=x<=5.5,in_CM_at_3V0=-.2<=x<=3.2,inside_absolute=-.5<x<7))
    table(folder/'flex-faults.csv',faults)
    require(all(r['failsafe_when_off'] for r in faults if 0<r['raw_V']<=24)
            and any(not r['inside_absolute'] for r in faults),'clamp control')
    return dict(threshold_min=min(r['min_trip_V'] for r in accepted),threshold_max=max(r['max_trip_V'] for r in accepted),
        rise_mV=min(r['rise_mV'] for r in accepted),fall_mV=min(r['fall_mV'] for r in accepted),levels=len(levels))

def rc_edges():
    rows=[]
    # Source has identical rising/falling resistance, or an external open-drain
    # pull-up with a 100 ohm driven-low Thevenin impedance. No on-board pull-up.
    for legacy,t,rb in [(True,100000,27400),(True,100000,33200),(True,169000,27400),(False,169000,27400)]:
        for hi,rs,pf,hz,duty,s,low in product((3.3,5) if legacy else (3,3.3,5),
                 (100,1000,4700,10000),(100,500,2000),(50,150),(.1,.5,.9),signs,(0,) if legacy else (.4,.8)):
            a,b,c,vm,ib,idr=flex_corner(s,t=t,rb=rb,leak=0 if legacy else 100,old=legacy)
            tH=duty/hz
            tL=(1-duty)/hz
            for od in ((False,) if legacy else (True,False)):
                def step(v,r,span):
                    if legacy:
                        # Reproduce E6 two-node electrical problem. Old loads and both obsolete references.
                        coupler=a+b
                        M=np.array([[-1/r-1/coupler,1/coupler],[1/coupler,-1/coupler-1/c]])
                        D=1/np.array([pf*1e-12,100e-12])
                        currents=np.array([v/r,0])
                    else:
                        # Retain distinct ETH_CLAMP and C1211 nodes. Include 20 pF at
                        # the comparator beyond its 6 pF typical input capacitance.
                        M=np.array([[-1/r-1/a,1/a,0],[1/a,-1/a-1/b,1/b],[0,1/b,-1/b-1/c]])
                        D=1/np.array([pf,6.,100*(1+.054*s)+26])*1e12
                        currents=np.array([v/r,-idr,-ib])
                    dc=-np.linalg.solve(M,currents)
                    poles,U=np.linalg.eig(M*D[:,None])
                    require(np.all(poles<0),'RC poles')
                    V=np.linalg.inv(U)
                    T=(U*np.exp(poles*span))@V
                    return T,dc,lambda initial,time:dc[-1]+(U[-1]*np.exp(poles*time))@(V@(initial-dc))
                A,H,fh=step(hi,rs,tH)
                B,L,fl=step(low,100 if od else rs,tL)
                I=np.eye(len(L))
                v0=np.linalg.solve(I-B@A,B@(I-A)@H+(I-B)@L)
                v1=H+A@(v0-H)
                tr,tf=None,None
                if v0[-1]<vm<v1[-1]:
                    tr=crossing(lambda t:fh(v0,t),tH,vm,True)
                    tf=crossing(lambda t:fl(v1,t),tL,vm,False)
                ok=tr is not None and tf is not None
                error=(tf-tr)*1e6 if ok else None
                rows.append(dict(E6=legacy,R1214=t,R1213=rb,Vhi=hi,Vlo=low,open_drain=od,R=rs,pF=pf,Hz=hz,
                    duty=duty,corner=s,pin_low=v0[-1],pin_high=v1[-1],threshold=vm,passes=ok,
                    rise_us=tr*1e6 if ok else None,fall_us=tf*1e6 if ok else None,
                    width_error_us=error,plus_4us_per_edge=abs(error)+8 if ok else None))
    table(folder/'flex-edges.csv',rows)
    new=[r for r in rows if not r['E6']]
    require(all(r['passes'] for r in new) and any(not r['passes'] for r in rows),'edge regression')
    fast=[r for r in new if r['R']<=4700 and r['pF']<=500 and r['Vhi']>=3.3]
    return dict(retained=sum(r['E6']for r in rows),active=len(new),missed_controls=sum(not r['passes']for r in rows),
                 worst_width_us=max(r['plus_4us_per_edge']for r in new),short_width_us=max(r['plus_4us_per_edge']for r in fast))
if __name__=='__main__':
    result=dict(VBUS=bus(),flex=flex_dc(),edges=rc_edges())
    output('checks/inputs/summary.json',result)
    print(result)
