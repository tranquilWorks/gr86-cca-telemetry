"""Independent RC companion, charge, transition and placement checks."""
from collections import defaultdict
from itertools import product
from math import exp
import numpy as np
from panel import require, HERE
import coast,score

def crosscheck():
    # Independently march 4096 linear trapezoids by repeated squaring.
    # Compare the entire operator including current-source columns and
    # signed feedthrough. Each interval is in us and capacitors are in uF.
    ports=[0,0,0,1,2,3,3,3,4,4,5]
    inc=np.zeros((6,11))
    for col,node in enumerate(ports):inc[node,col]=1.
    worst=0.
    for bulk,r162,c,enable,ct,h in product((210.56,1466.4),(.04,.20),(7.7,12.71),
                                           (False,True),(.44,3.432),(.25,1.)):
        cap=np.array([13.2,128.,28.,6.65,.035,bulk,c+.077,c,c,c,ct])
        r=np.array([.014,.049,.010,.11,.03,.014336+r162,.01,.065,.12,.18,1e-4])
        leg=(.04534,.168,.045,3.,4990.,1e3)
        v,z,free,loss=coast.matrix(cap,r,leg,enable,h)
        d=h/4096
        conduct=np.diag(1./(r+d/(2.*cap)))
        g=inc@conduct@inc.T
        for a,b,ohm in ((0,1,leg[0]),(1,2,leg[1]),(2,3,leg[2]),(3,4,leg[3]),(1,5,leg[4])):
            if not enable and (a,b)==(2,3):continue
            g[a,a]+=1./ohm; g[b,b]+=1./ohm
            g[a,b]-=1./ohm; g[b,a]-=1./ohm
        g[5,5]+=1./leg[5]
        V=np.linalg.solve(g,np.hstack((inc@conduct,-np.eye(6))))
        dv=np.diag(d/cap)@conduct@(inc.T@V-np.eye(11,17))
        op=np.eye(17)
        op[:11]+=dv
        for i in range(12):op=op@op
        expected=np.hstack((free,-loss))
        error=np.max(np.abs(expected-op[:11]))
        worst=max(worst,float(error))
        require(np.min(free)>-1.e-7 and np.min(loss)>-1.e-7,'passive RC sign')
    require(worst<3.e-6,'independent capacitor propagator')
    return worst

def net_checks(rows):
    # Absolute output charge = positive reverse before and after the
    # comparator crossing. Check retained exact disconnection drift too.
    require(len(rows)==14256,'shutdown coverage')
    values={}
    fields=('variant','network','SNS_V','EN_V','C168_uF','P_sink_window_us','GPS','X_mA','extra_mA')
    for row in rows:
        val=lambda key:float(row[key])
        key=tuple(row[k] for k in fields)+(row['dt_us'],)
        require(key not in values and row['hold']=='HOLD','coast identity')
        values[key]=row
        require(abs(val('dose_uC')-val('pre_deglitch_uC')-val('post_deglitch_uC'))<.00002 and
                val('KCL_pC')<.001,'separated RC mass')
        require(abs((val('Ymin_V')-2.738)*1000.-val('room_mV'))<.00002,'shutdown margin')
        require((val('possible_new_EN_V')>=.650)==(row['ambiguous']=='True'),'SNS restart')
    pairs=[(v,values[k[:-1]+('1',)]) for k,v in values.items() if k[-1]=='0.25']
    require(len(pairs)==1944,'refinement coverage')
    for field,tol in [('Ymin_V',.002),('gate_room_mV',1.60),('dose_uC',.2),('peak_reverse_A',.0025)]:
        worst=max(abs(float(a[field])-float(b[field])) for a,b in pairs)
        require(worst<tol,'time-step sensitivity '+field)
    require(any(v['ambiguous']=='True' for v in rows),'restart control absent')
    used=lambda row:row['P_sink_window_us']=='4280' and row['network']=='fast' and row['extra_mA']=='10'
    m=lambda label,mode:min(float(r['Ymin_V']) for r in rows if r['variant']==label and r['GPS']==mode and used(r))
    require(m('hot','filled')<m('hot','held')<2.738<m('hot','abort') and
            m('10u','filled')>2.738 and m('dual','filled')>m('10u','filled'),'retention controls')

def thresholds(starts,summary):
    require(len(starts)==58 and len(summary)==150,'sweep count')
    margins={q['name']:float(q['margin_mA']) for q in summary}
    require(margins['bank_two']>margins['bank_two_age']>0.>margins['timing_age_retry']>
            margins['bank_two_double'],'unfitted bulk challenges')
    for r in starts:
        require(r['min_off_ms']>=180. and r['model5s_ms']>0 and r['sd_mA']<=18.081594 and
                r['Y_RUN']>=4.67 and r['Y_service']>=4.70,'parent gates')
    require(any(not a['guarded'] for a in starts) and any(a['guarded'] for a in starts),'contradictory controls')
    require(margins['ML_cold_0']<margins['ML_cold_4']<0<margins['ML_cold_5']<
            margins['ML_cold_7']<margins['ML_cold_15'],'placement controls')

def candidates(rows):
    masks=defaultdict(dict)
    for row in rows:
        if row['panel']!='position':continue
        _,corner,idx=row['name'].split('_')
        masks[int(idx)][corner]=row
    main=('cold','bias','hot','plus','life')
    other=('low','cross','loss')
    require(len(masks)==16,'position factorial')
    for bits,data in masks.items():
        keep=bits in (0,5,7,15)
        require(set(data)==set(main+(other if keep else ())), 'placement coverage')
        sites=[n for k,n in enumerate(('C408','C411','C151','C175')) if bits&(1<<k)]
        answer=dict(bits=bits,extra_count=len(sites),changed=' '.join(sites))
        for tag in main+other:
            room=float(data[tag]['margin_mA']) if tag in data else ''
            answer[tag+'_room_mA']=room
            answer[tag+'_delta_mA']=room-float(masks[0][tag]['margin_mA']) if tag in data else ''
        yield dict(**answer,worst_shared_mA=min(float(data[tag]['margin_mA']) for tag in main),
                   worst_any_mA=min(float(r['margin_mA']) for r in data.values()),
                   rail_min_mV=min(float(r['rail_gap'])*1000. for r in data.values()),
                   violations=sum(int(r['current_miss']) for r in data.values()))

def analytic():
    read=lambda key:score.read(HERE/(key+'-HOLD.csv'))
    tests=read('loop')+read('mixed')
    require(len(tests)==456 and len(read('mixed'))==96 and all(row['within']=='True' and float(row['PM_deg'])>=45 and
           float(row['fc_over_fsw'])<=.1 and row['closed_RHP']==row['RHP_at_plus6dB']=='0'
           for row in tests),'loop checks')
    th=read('active')
    require(len(th)==210 and any(float(r['ambient_room'])<0 for r in th),'thermal controls')
    for row in th:
        f=lambda k:float(row[k])
        charge=(f('upper_mA')-f('leak_mA')-1.5)*f('ramp_ms')
        require(abs(f('total_uF')*5.10-charge)<.0003,'linear total charge')
        require(abs(f('peak_mW')*.0005*f('ramp_ms')-f('energy_mJ'))<.00001,'switch loss')
    require(len(read('derate'))==42 and len(read('sense'))==14,'part controls')
    net_checks(read('coast'))
    young=read('agehold')
    from paired import endpoints
    expected={(mode+'_'+str(mask),r):(new,new if mask==15 else old)
              for mode,old,new in endpoints() if mode in ('life','loss')
              for mask in (7,15) for r in ('40','80')}
    counts=defaultdict(set)
    for row in young:
        f=lambda key:float(row[key])
        key=row['variant'],row['esr_mOhm']
        a,b=expected[key]
        require(max(abs(a-f('local_uF')),abs(b-f('C175_uF')))<1e-7,'aged OEM cap assignment')
        require(abs(f('floor_incl4200_V')-min(f('Ymin_V'),f('Y4200_exact_V')))<1e-7 and
                abs(f('floor_incl4280_V')-min(f('Ymin_V'),f('Ytail4280_V'),f('Y4280_left_V')))<1e-7,
                'retention endpoint')
        require(f('KCL_pC')<.001 and abs(f('dose_uC')-f('pre_deglitch_uC')-
                f('post_deglitch_uC'))<.00002,'aged charge')
        counts[key].add(tuple(row[k] for k in ('SNS_V','EN_V','C168_uF','P_sink_window_us','GPS','X_mA','extra_mA')))
    require(len(young)==5184 and set(counts)==set(expected) and
            all(len(z)==648 for z in counts.values()),'aged collapse coverage')
    def by_sequence(rows):
        cols='variant SNS_V EN_V C168_uF P_sink_window_us GPS X_mA extra_mA'.split()
        return {tuple(r[k] for k in cols):r for r in rows
                if r['esr_mOhm']=='40' and r['variant'].startswith('life_')}
    fine=read('finehold')
    a=by_sequence(fine)
    b=by_sequence(young)
    require(len(a)==1296==len(fine) and set(a)==set(b) and
            all(r['dt_us']=='0.25' for r in fine),'reverse refinement complete')
    for col,threshold in (('floor_incl4200_V',.0006),('floor_incl4280_V',.0006),
                          ('dose_uC',.15),('gate_room_mV',1.4),('peak_reverse_A',.003)):
        require(max(abs(float(a[k][col])-float(b[k][col])) for k in a)<threshold,
                'reverse refinement '+col)
    require(sum(r['ambiguous']=='True' for r in fine)==96 and
            all(float(r['KCL_pC'])<.001 for r in fine),'refined retention status')
    for variant in ('life_7','life_15'):
        minimum=lambda mode,sink:min(float(r['floor_incl4200_V']) for r in fine
                                   if r['variant']==variant and r['GPS']==mode and
                                      r['P_sink_window_us']==sink)
        require(minimum('filled','4280')<2.738<minimum('held','4280')<
                minimum('filled','17.273')<minimum('abort','4280'),'simultaneous losses')
    return crosscheck()

def ripple(rows,starts):
    # Single-footprint thermal transfer is a comparison only. Unfitted
    # additional sites need their own extraction and impedance/current data.
    cap=score.read(score.ROOT/'thermal/capacitor-HOLD.csv')
    pads={float(r['film']):float(r['pad_C']) for r in cap if r['ref']=='C162' and r['study']=='write'}
    ref=max(float(r['worst_write_A']) for r in cap if r['ref']=='C162' and r['study']=='write')
    peak=max(float(r['event_peak_A']) for r in cap if r['ref']=='C162' and r['study']=='write')
    parents={r['name']:r for r in starts}
    for q in rows:
        # Relative to the event energy, allow a recurrent disturbance
        # every 180 ms AND retain the larger existing write allowance.
        prior=parents.get(q['name'],{})
        rms=max(ref,float(prior.get('writeC162_A',0.)))
        instantaneous=max(peak,float(q['peak162_A']),float(prior.get('peakC162_A',0.)))
        e=float(q['i2t162_A2us'])
        n=2 if q['bulkY'] in (421.12,752.,1128.,1466.4,1613.04) else 1
        for share in ([1.,.5] if n==2 else [1.]):
            esr=q['esrY']*n
            i=(rms**2+e/180000.)**.5*share
            # Do not divide leakage according to AC sharing.
            heat=1.e3*(5.10*q['leakage']/n+i*i*esr)
            stress=1.e3*(5.10*q['leakage']/n+(instantaneous*share)**2*esr)
            yield dict(name=q['name'],parts=n,AC_share=share,per_part_mOhm=1e3*esr,
                       per_part_mA=1e3*q['leakage']/n,base_write_A=rms,
                       measured_input=False,example_period_ms=180.,equivalent_A=i,
                       peak_challenge_A=instantaneous*share,
                       event_peak_162_A=q['peak162_A'],event_rms_162_A=q['rms162_A'],
                       T598_125_margin_A=1.1175-i,
                       at180_mW=heat,indefinite_peak_mW=stress,pad_20_C=pads[20.],
                       if100_K_W_case_C=pads[20.]+.1*heat,if200_K_W_case_C=pads[20.]+.2*heat,
                       held200_K_W_case_C=pads[20.]+.2*stress,held200_K_W_125margin=125.-pads[20.]-.2*stress,
                       status='HOLD')
