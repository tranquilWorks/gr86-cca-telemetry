"""Independently reduce instantaneous transfers, DC sweeps and signed supports."""
import csv,lzma,math
from itertools import product
from panel import yield_panel,run,HERE,write,read,sha,require,tap
from simulate_reverse import CHECKS
ARCHIVE='window-HOLD.csv.xz'
RAW='traces-HOLD.csv'
BASE=HERE.parent/'paired-rearm'
def check_raw(rows):
    prior=-1.
    for r in rows:
        f=lambda key:float(r[key])
        require(f('us')>prior and f('us')<4203.,'trace time')
        prior=f('us')
        require(abs(f('reverse')-f('on_charge')-f('off_charge'))<1.e-8,'current direction')
        require(abs(f('from_X')+f('inductor')+f('reverse')-f('forward')-f('load_X'))<5.e-8,'X transfer')
        require(abs(f('from_Y')+f('forward')-f('reverse')-f('load_Y'))<5.e-8,'Y transfer')
        require(max(f('KCL_X'),f('KCL_Y'))<5.e-8,'point KCL')
    require(abs(prior-4202.27272727)<1.e-6,'full sampled interval')

def paper(i,rows,row):
    # No inferred controller or simulated cap state enters the two-node
    # ideal cap post-transient projection. Apply the window's load integrals
    # and the measured RMS-free terminal voltage at the instant of the split.
    result=[]
    if float(row['open_in_us'])<150.+350. or int(row['mode'])==2:return result
    # Use the first 150 µs landmark if sampled. Last actual sample usually
    # 147.727 due to integer-cycle alignment. No external drain thereafter.
    late=[r for r in rows if 149.99<float(r['us'])<float(row['open_in_us'])-3.]
    if len(late)<5:return []
    a,b=late[0],late[-1]
    z=lambda k:float(b[k])-float(a[k])
    span=z('us')
    if span<300. or abs(z('off_charge'))>1.e-7:return []
    cx=float(row['X_uF']);cy=float(row['Y_uF'])
    ax=(z('load_X')-z('inductor'))/span
    ay=z('load_Y')/span
    net=z('reverse')-z('forward')
    for r in [.141,float(row['path_ohm']),.26,.40]:
        i0=(float(a['Y'])-float(a['X']))/r
        inf=(ax*cy-ay*cx)/(cx+cy)
        tau=r*cx*cy/(cx+cy)
        charge=span*inf+(i0-inf)*tau*(-math.expm1(-span/tau))
        result.append(dict(index=i,begin_us=a['us'],end_us=b['us'],elapsed_us=span,path_ohm=r,
            loadX_mA=ax*1000.,loadY_mA=ay*1000.,ieq_mA=inf*1000.,i0_mA=i0*1000.,
            tau_us=tau,net_reverse_uC=net,ideal_uC=charge,delta_uC=charge-net))
    return result

def witness(dest,jobs,root=None,limit=None):
    plan=list(yield_panel())[:limit]
    if root is None:
        raw=read(HERE/RAW)
        with lzma.open(HERE/ARCHIVE,'rt')as f:
            grouped=[[]for _ in plan]
            for r in csv.DictReader(f):grouped[int(r.pop('index'))].append(r)
        require(len(raw)==len(plan),'case count')
    else:
        raw=[];grouped=[]
    files=[]; summaries=[]; paperrows=[]
    for i,trial in enumerate(plan):
        d,pins=run(dest/'direct',i,trial,False)
        config=read(d/'test.csv')[0]
        cx=sum(float(config[k])for k in ('TDK_uF','poly_uF','xu','forced_P_uF','gpsC','anaC'))
        cy=sum(map(float,(d/'paths').read_text().splitlines()[-4].split()))
        c=CHECKS[trial.ref]
        if root is None:r=raw[i]
        else:
            q=root/str(i%jobs)/str(i)/'0'
            for key in ('test.csv','paths','study','plan','pre','tps','after','taps','kernel.bin','feed','charge'):
                require((d/key).read_bytes()==(q/key).read_bytes(),'generator changed '+str(i)+' '+key)
            source,=list((q.parent.parent/('firmware'if c.firmware else'legacy')).glob('*/test.cpp'))
            require(pins['cpp_sha256']==sha(source),'source drift')
            m,=read(q/'runs-HOLD.csv')
            n,=read(q/'limits.csv')
            grouped.append(read(q/'terms.csv'))
            transitions=read(q/'transitions-HOLD.csv')
            # Events use absolute controller time, not RUN-relative time.
            def ts(name,value):
                return format(min([float(t['us'])for t in transitions if t['event']==name and int(t['state'])==value
                           and float(t['us'])>=float(n['warning_us'])-1.e-4],default=-1.),'.17g')
            r=dict(index=i,test_arm=c.arm,test_tag=c.tag,**n,**{k:m[k]for k in tap.COLS+[
                        'max_shutdown3V3_V','Three_at_RUN_return_V','all128_A','corrected_A',
                        'termination','offY','offCharge','GPS_valid_min','gps15_V','maxKCL']},
                   core_us=ts('CORE',0),cpu_us=ts('CPU',0),traffic_us=ts('TRAFFIC',0),sd_us=ts('SD_POWER',0))
            import inlet_tail
            r.update(inlet_tail.capture(transitions,n['warning_us']))
            raw.append(r)
        files.append(dict(index=i,**pins))
        f=lambda k:float(r[k])
        require(int(r['index'])==i and c.arm==r['test_arm'] and c.tag==r['test_tag'],'index')
        require(r['termination']=='completed' and f('end_resume')>f('run_us')>f('pwm_us')>f('warning_us'),'startup and recovery')
        for a,b in [('joined_uC','s_onCharge'),('blocked_uC','s_offCharge'),('reverse_uC','offCharge')]:
            require(abs(f(a)-f(b))<1.e-6,'independent ledger')
        require(abs(f('qX')+f('qY')+f('qL')-f('draw_X')-f('draw_Y'))<2.e-8 and
                max(f('errX'),f('errY'))<2.e-8,'KCL in both domains')
        if trial.name=='published':
            prior=read(BASE/'restores-HOLD.csv')[trial.ref]
            for k in tap.COLS+['offCharge','max_shutdown3V3_V','Three_at_RUN_return_V']:
                require(abs(f(k)-float(prior[k]))<1.e-6,'direct comparator '+k)
        r0=f('run_us')
        require(f('first_off')>0,'supply release required')
        entry=dict(index=i,**trial.__dict__,arm=c.arm,stress=c.tag,bulk_uF=c.bulk,late=c.late,
            X_uF=cx,Y_uF=cy,path_ohm=config['rxy'],warning_to_pwm_us=f('pwm_us')-f('warning_us'),
            warning_to_run_us=r0-f('warning_us'),core_to_run_us=r0-f('core_us'),
            traffic_to_run_us=r0-f('traffic_us'),sd_off_minus_run_us=f('sd_us')-r0,
            EN_in_us=f('first_EN')-r0,SNS_in_us=f('first_SNS')-r0,
            open_in_us=f('first_off')-r0,resume_in_us=f('first_rejoin')-r0,
            run_restart_us=f('end_resume')-r0,charge_on=f('joined_uC'),
            charge_off=f('blocked_uC'),peak_on_mA=f('s_onPeak')*1000.,peak_off_mA=f('s_offPeak')*1000.,
            output_margin_mV=(f('min_Y')-2.738)*1000.,reg3_margin_mV=(.100-f('max_shutdown3V3_V'))*1000.,
            before_on_mV=f('Three_at_RUN_return_V')*1000.,
            headroom_mA=930.-1.e3*max(f('all128_A'),f('corrected_A')),
            charge_stored_X=f('qX'),charge_stored_Y=f('qY'),demand_X=f('draw_X'),demand_Y=f('draw_Y'),
            net_from_Y=f('reverse_uC')-f('forward_uC'),upper_control=(f('max_rev_A')>.100),
            joined_prebias=(f('rejoin_initial_delta_V')>0.),bias_low=f('min_join_B')<2.5)
        summaries.append(entry)
        check_raw(grouped[i])
        first=next(t for t in grouped[i] if float(t['us'])>=599.99999)
        r.update(startMin=first['reserve_R164'],until_us=first['us'])
        paperrows.extend(paper(i,grouped[i],entry))
    if root is not None:
        with lzma.open(dest/ARCHIVE,'wt',newline='',preset=1)as arch:
            writer=csv.DictWriter(arch,fieldnames=['index',*grouped[0][0]],lineterminator='\n')
            writer.writeheader()
            for i,items in enumerate(grouped):writer.writerows(dict(index=i,**r)for r in items)
    write(dest/RAW,raw);write(dest/'signed-HOLD.csv',summaries)
    write(dest/'witness-HOLD.csv',files);write(dest/'ideal-HOLD.csv',paperrows)
    projections=tap.projected(raw,dest)
    return raw,summaries,paperrows,projections
