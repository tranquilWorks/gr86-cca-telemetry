"""Thermal sensitivity and reverse inventory. Never infer actual case temperature."""
from itertools import product

from common import read,HERE,require,E

# Boundary point, delta per watt, proxy only. A pad is not an ambient
# rating point, case or junction. Test all three independently.
LIMITS={
 'F101':(105.,0.,'local ambient proxy'),'F1101':(105.,0.,'local ambient proxy'),
 'D1111':(100.,0.,'lead proxy'),'D101':(125.,9.,'junction proxy'),
 'Q101':(125.,1.38,'junction proxy'),'Q1103':(125.,1.38,'junction proxy'),
 'U121':(125.,1.,'junction proxy'),'U151':(125.,3.8,'junction proxy'),
 'U152':(105.,0.,'local ambient proxy'),'R125':(125.,220.,'film P70 proxy'),
 'R134':(125.,550.,'film P70 proxy'),'R126':(155.,680.,'film P70 proxy'),
 'U1402':(125.,0.,'local ambient proxy'),
 # TI TPS709 DBV psiJB is 38.7, thetaJB is 39.5 K/W.
 # All terms are sensitivity estimates, never package guarantees.
 'U405':(125.,39.5,'junction proxy'),
 'U406':(125.,0.,'local ambient proxy'),'U1404':(125.,0.,'local ambient proxy'),
 'C408':(125.,0.,'case before ripple'),'C409':(125.,0.,'case before ripple'),
 'C411':(125.,0.,'case before ripple'),
 'R413':(155.,340.,'film P70 proxy'),'R415':(155.,170.,'film P70 proxy'),
 'R1409':(155.,170.,'film P70 proxy'),
 'U201':(85.,0.,'local ambient proxy'),'C407':(85.,0.,'case at <=4V'),
 'C162':(105.,0.,'case before ripple'),
 'C131':(125.,0.,'case before ripple'),'C136':(125.,0.,'case before ripple'),
 'L121':(155.,0.,'part proxy'),'L151':(165.,0.,'part proxy')}


for ref in ('R133','R185','R812','R819','R813','R821','R814','R820','R815'):
    ceiling=125. if ref=='R812' else 155.
    P70={'R812':.250,'R821':.063}.get(ref,.100)
    LIMITS[ref]=(ceiling,(ceiling-70.)/P70,'film P70 proxy')


def estimates():
    rows=read(HERE/'spread-HOLD.csv')
    for row in rows:
        ref=row['ref']
        if ref not in LIMITS:continue
        limit,rc,bound=LIMITS[ref]
        pad=float(row['pad_max_rise_K'])
        watts=float(row['power_W'])
        tj=pad+rc*watts
        theta=tj/watts if watts>0. else None
        alt={'U121':9.1,'U151':15.5,'D1111':10.}.get(ref)
        above=125-pad-alt*watts if alt else None
        yield dict(profile=row['profile'],grid=row['grid_mm'],model=row['model'],
             stack=row['stack'],h_W_m2K=row['h_W_m2K'],ref=ref,boundary=bound,limit_C=limit,
             source_W=watts,reference_to_observer_K_W=rc,at_60_C=60.+tj,spare_K=limit-60.-tj,
             max_ambient_C=limit-tj,alternate_K_W=alt if alt else '',
             alternate_spare_to_125_K=above-60 if above is not None else '',
             effective_K_W=theta if theta is not None else '',
             U121_43p4_spare_K_W=43.4-theta if ref=='U121'else'',
             U151_case_proxy_spare_K=105.-60.-pad if ref=='U151'else'')


def capacitor():
    records=[r for n in ('pwm-storage','pwm80-storage','pwm-wide-storage','pwm80-wide-storage') for r in read(E/('buck/'+n+'-HOLD.csv'))]
    temps=read(HERE/'spread-HOLD.csv')
    for ref in ('C162','C131','C136'):
        bulk=ref=='C162'
        temp_limit=105. if bulk else 125.
        leak=.00047 if bulk else .00030
        for esr in ((.001,.040,.072,.080,.100,.120)if bulk else (.024,.048)):
            matching=[r for r in records if float(r['ye'])==esr] if bulk else records
            rms=max(float(r[ref+'_write_RMS_A'])for r in matching)
            peak=max(float(r[ref+'_peak_A'])for r in matching)
            for h,theta,stress in product((5.,10.,20.,35.,60.),(30.,100.,200.),('write','held peak','1 A')):
                row,=[r for r in temps if r['ref']==ref and r['profile']=='fitted' and
                      r['model']=='strip' and r['stack']=='7628B' and
                      float(r['h_W_m2K'])==h and float(r['grid_mm'])==.5]
                pad=float(row['peak_pad_at_60_C'])
                v=5.10
                current={'write':rms,'held peak':peak,'1 A':1.}[stress]
                loss=current**2*esr+v*leak
                part=pad+theta*loss
                yield dict(ref=ref,film=h,thermal_path_K_W=theta,study=stress,load_A=current,
                    worst_write_A=rms,event_peak_A=peak,esr_mOhm=esr*1000,leak_uA=leak*1.e6,
                    combined_mW=loss*1.e3,pad_C=pad,estimated_part_C=part,gate_C=temp_limit,
                    spare_K=temp_limit-part,room_to_105C_K=105.-part,
                    max_path_before_rating_K_W=(temp_limit-pad)/loss,
                    datasheet_100kHz_RMS_A='unconfirmed'if bulk else(2.49 if part<=105 else .78 if part<=125 else 'exceeded'),
                    signal_and_life='measure assembly')


def diode():
    # Compare actual grade and information on other SMC types in the same
    # vendor family. Neither peak recovery nor qualified sourcing transfers.
    specs=[
        ('S5JHE3_A/H',600.,1.15,5.,100.,10.,250.,2.5,'installed'),
        ('S8CJHM3/I',600.,.985,8.,260.,10.,350.,4.,'leakage and recovery'),
        ('S5QHM3/I',1200.,1.10,5.,120.,5.,250.,3.,'recovery and no measured gain'),
        ('S3JSHM3/I',600.,1.10,3.,110.,5.,250.,2.5,'lower current, no measured gain')]
    sinks=read(HERE/'sinks-HOLD.csv')
    for mpn,vrrm,vf,amp,ifsm,cold,hot,recovery,tag in specs:
        for r in sinks:
            if (float(r['D1111_V'])!=vf or r['profile']!='fitted' or
                float(r['additional_W_K_each']) or float(r['cathode_fraction']) not in (.25,.5,.75)):continue
            yield dict(mpn=mpn,disposition=tag,rating_V=vrrm,reverse_377V_room_V=vrrm-377.,
                Vf_25C_V=vf,at_A=amp,IFSM_8p3ms_A=ifsm,rated_IR25_uA=cold,rated_IR125_uA=hot,
                typical_trr_us=recovery,blocked_heat_32V_mW=32.*hot*.001,
                film=r['h_W_m2K'],cathode_fraction=r['cathode_fraction'],assumed_W=.75*vf,
                reserve_to_100C_lead_K=float(r['lead_spare_K']),measured='no')
