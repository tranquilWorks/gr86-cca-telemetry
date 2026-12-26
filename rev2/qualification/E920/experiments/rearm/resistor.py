"""Resistance life, RC charge, startup and thermal context for the feed."""
from itertools import product
from math import exp,sqrt
from bounds import load,require,S
HP={'initial':(.01,0.),'temperature':(.0125,0.),'reflow':(.005,.05),
    '1000h':(.02,.10),'8000h':(.04,.10),'damp':(.01,.05),'thermal':(.01,.05)}
CPF={'initial':(.001,0.),'temperature':(.003125,0.),'reflow':(.001,0.),
    '1000h':(.002,0.),'shock':(.002,0.),'damp':(.003,0.),'bend':(.001,0.),
    'cold':(.002,0.),'overload':(.002,0.),'humidity':(.001,0.),
    'sulfur':(.020,0.),'stability':(.005,0.)}

def resistance():
    rows=load('auxiliary/R415-route-HOLD.csv')
    sums={sum(float(row[k]) for k in ('Y_mOhm','local_mOhm','return_mOhm')) for row in rows}
    route,=sums
    require(abs(route-28.08214136)<1.e-5,'return path')
    for family,options,terms,groups in [
       ('CPF',(3.48,3.57),CPF,('','reflow','1000h','reflow 1000h','reflow stability',
         'reflow 1000h damp','reflow 1000h damp shock cold bend humidity overload',
         'reflow 1000h damp shock cold bend humidity overload sulfur')),
       ('HP',(3.30,3.40,3.48,3.57),HP,('','reflow','1000h','8000h','reflow 1000h',
            'reflow 8000h','reflow 8000h damp','reflow 8000h damp thermal'))]:
        for r,history,track,contacts in product(options,groups,(0.,route),(0.,35.,80.,160.)):
            code=('initial temperature '+history).strip()
            lo=hi=r
            linear=0.
            for test in code.split():
                rel,offset=terms[test]
                linear+=r*rel+offset
                lo=lo*(1.-rel)-offset
                hi=hi*(1.+rel)+offset
            low=min(lo,r-linear)+.001*(track+contacts)
            upper=max(hi,r+linear)+.001*(track+contacts)
            yield dict(family=family,R_ohm=r,history=code,track_mOhm=track,contacts_mOhm=contacts,
                       low_ohm=low,upper_ohm=upper,
                       joint_lower_ohm=min(lo,r-linear),
                       max_contacts_mOhm=1000.*(3.70-max(hi,r+linear))-track,
                       to3_mOhm=1000.*(low-3.),to3p7_mOhm=1000.*(3.70-upper),
                       steady_receiver_V=4.70-upper*S,
                       admitted_resistance=low>=3. and upper<=3.7)
def pulse():
    # C408 and C411 are downstream of R415. Charging a constant C at a
    # known slew rate yields a separate birth transient distinct from
    # U405's warm restart. Use the full rectangular U405 input pulse
    # again without capacitor credit for the local power comparison.
    for r,nom,t,q,imax,f in product((3.,3.30,3.48,3.50,3.57,3.70),
                         (.10,.50),(70.,105.,125.),(4.1745*3.78,5.148*3.78,27.72),
                         (.500,.525),(1.,1./.180,100.,1000.)):
        ton=q/(imax-S)
        energy=r*(imax**2-S**2)*ton
        average=r*S*S+energy*1.e-6*f
        static=nom*(155.-t)/85.
        peak=r*imax**2
        yield dict(R_ohm=r,P70_W=nom,temperature_C=t,Q_uC=q,I_A=imax,Hz=f,
                reference_mW=static*1000.,standing_mW=r*S*S*1000.,
                hypothetical_rect_peak_W=peak,above_reference_W=peak-static,
                excess_thermal_uJ=energy,width_us=ton,average_mW=1000.*average,
                max_by_average_Hz=(static-r*S*S)*1.e6/energy,
                peak_V=r*imax,RCWV_V=sqrt(nom*r),ratio_to_RCWV=r*imax/sqrt(nom*r),
                terminal105_room_W=1.5-peak if nom==.50 else '',proof='HOLD')
def rise():
    for r,c,t,nom,temp in product((3.,3.3,3.48,3.57,3.7),(15.4,24.02254,65.52,68.64),
                               (0.,1000.,1700.,3400.,86104.575),(.10,.50),(70.,125.)):
        high=5.10
        current=high/r if t==0 else c*high/t*(1.-exp(-t/(r*c)))
        allow=nom*(155.-temp)/85.
        yield dict(R_ohm=r,C_GPS_uF=c,rise_us=t,V_end_V=high,P70_W=nom,temp_C=temp,
            peak_mA=current*1000.,peak_W=r*current**2,derated_W=allow,
            instantaneous_room_W=allow-r*current**2,
            ramp_sufficient_us=c*high*sqrt(r/allow),
            ideal_step_uJ=.5*c*high**2)
