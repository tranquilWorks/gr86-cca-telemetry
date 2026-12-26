"""Sensed excitation step sensitivity on the *issued* board.

Reuse the complete four-port closed-loop control from buck/port_path.py.
Stamp actual positive pickup transfers into both feedback legs and force
the divider foot above local analogue ground. Also test a local X pulse.
"""
from functools import lru_cache
from itertools import product
import inspect
import sense
import terminals
import input_sensor_control as plant
import port_cold
from inlet import require
import port_path


@lru_cache(None)
def coefficients(tag,ref,xgain,xdc,added):
    record=sense.read()
    a={(r['drive'],r['read']):float(r['transfer_mOhm'])*.001 for r in record if r['case']==tag}
    ft,rt,cap,pg,ps,hf='R1404.2','R1401.1','C1409.1','U1401.10','U1401.1','C1408.2'
    j=ref+'.2'
    # A recorder X current is imposed as an independent source returning at
    # C1408.2. A simultaneous +3V3 source contribution at AGND is not assumed.
    # The two FF and top resistor paths are separate. Iaux and Vfeed share
    # the sensor connector return as an approximation for header load.
    m={p+'.1':f'V{i}' for p,i in (
       ('C1404',4),('C1405',5),('C1406',6),('C1407',7),('U501',8),
       ('R1401',9),('C1409',10))}
    resistance={p:{k:a[p,node]for node,k in m.items()}for p in (rt,cap)}
    common={k:a[ft,p.replace('.1','.2')]-a[ft,pg] for p,k in m.items()if k in ('V4','V5','V6','V7')}
    common.update(V8=a[ft,j]-a[ft,pg],V9=a[ft,ft]-a[ft,pg],V10=a[ft,ft]-a[ft,pg])
    # For each output shunt subtract the PS reference pair already in
    # the plant voltage. Use the actual Vsi branch currents for remote
    # capacitors and the active connector, referenced to AGND.
    taps={f'Vs{i}':node+'.2' for i,node in enumerate(port_path.ENDS)
          if node not in port_path.PLUGS or node==ref}
    taps.update(V11='C502.2',V12='C504.2')
    for key,node in taps.items():
        common[key]=a[ft,node]-a[ft,j]
    # Iaux2 remains at the conservatively distant connector return.
    # The published surrogate includes Vport drop from the strapped PS
    # point. Correct the voltage to a PGND return, using reciprocal pickup.
    terminal={'V8':a[pg,j]-a[ft,j],'V9':a[pg,j]-a[ft,j],
              'V10':a[pg,j]-a[ft,j]}
    for key,node in taps.items():
        if key.startswith('Vs'):
            terminal[key]=a[ft,j]-a[ps,j]-a[ps,node]+a[ps,ps]
        else:
            terminal[key]=a[ft,j]-a[node,j]
    for i in (4,5,6,7):
        terminal[f'V{i}']=a[pg,j]-a[f'C140{i}.2',j]
    x_foot=a[ft,pg]-a[ft,hf]
    x_port=a[hf,j]-a[pg,j]
    return resistance[rt],resistance[cap],common,terminal,x_foot,x_port


def coupled(tag,ref,xgain,xdc,added,pulse,electrode=None,legs=None):
    top,ff,foot,port,fx,px=coefficients(tag,ref,xgain,xdc,added)
    dc_start={}
    def initial(v,rt,rb,lead,start):
        old=v/(rt+rb)
        # KVL at steady state with the controller referenced to U1401.4.
        # The feedback pin draws no displacement after the prior dwell.
        vs=(foot['V8']*lead+(xgain*start+xdc)*fx+added+foot['V9']*old)/(
                   1.+(foot['V9']+xgain*fx)/rb)
        f=v*rb/(rt+rb)
        i=(f-vs)/rb
        z=top['V8']*lead+top['V9']*i
        h=ff['V8']*lead+ff['V9']*i
        reg=f+i*rt+z
        dc_start.update(foot=vs,reg=reg)
        return reg,reg-h-f,start-old+i

    def meters(deck):
        # Explicit zero-volt monitors preserve source and converter currents.
        for idx,old,new in [(i,f'R{i} reg c{i} ',f'R{i} mon{i} c{i} ') for i in (4,5,6,7)]+[
             (8,'Rin reg xi ','Rin mon8 xi '),(9,'Rtop reg fb ','Rtop mon9 fb '),
             (10,'C1409 reg fb ','C1409 mon10 fb '),
             (11,'R502 device cn ','R502 mon11 cn '),(12,'R504 ef oe ','R504 mon12 oe ')]:
            require(deck.count(old)==1,old)
            deck=deck.replace(old,new)
            node='reg' if idx<9 else {9:'top',10:'pick',11:'device',12:'ef'}[idx]
            deck=deck.replace('.end',f'V{idx} {node} mon{idx} 0\n.end')
        def stamp(tag,inp,out,terms,x=0.,dc=0.):
            # Each current term is referenced to the V monitor named above.
            d=[f'{gain:.14g}*i({k})'for k,gain in terms.items()]
            d+=[f'{x:.14g}*v(xtest)',f'{dc:.14g}']
            return f'B{tag} {inp} {out} V='+('+'.join('('+q+')'for q in d))+'\n'
        network=stamp('high','reg','top',top)+stamp('cap','reg','pick',ff)
        network+=stamp('foot','foot','0',foot,fx,added)
        network+=stamp('actual','outlet','port',port,px)
        level,center,width=pulse
        a=center-width/2.
        b=center+width/2.
        if width:
            require(a>4.01e-6 and b<.99999e-3,'pulse width')
            network+=f'Vp wave 0 PWL(0 0 {a-1.e-8} 0 {a} 1 {b} 1 {b+1.e-8} 0)\n'
        else:network+='Vp wave 0 0\n'
        network+=f'Bxin xtest 0 V=({xgain}*v(sense)+{xdc})*(1-v(wave))+({level})*v(wave)\n'
        network+='.meas tran gfoot FIND v(foot) at=3.9u\n.meas tran vregref FIND v(reg) at=3.9u\n'
        network+='.meas tran gmin MIN v(foot) from=4u to=1m\n.meas tran gmax MAX v(foot) from=4u to=1m\n'
        return deck.replace('Rbottom fb 0','Rbottom fb foot').replace('V(port)','V(outlet)').replace(
                    '.end',network+'.end')

    src=inspect.getsource(plant.stage)
    for old,new in (('    feedback="Emeas','    setpoint=v\n    feedback="Emeas'),
             ('        feedback=f"""Rtop','        v,ffinit,start=initial(setpoint,top,bottom,before+min(supply,.00085),start)\n        feedback=f"""Rtop'),
             ('IC={v*(1-beta)}','IC={ffinit}'),('Vset set 0 {v}','Vset set 0 {setpoint}'),
             ('        file.write_text(deck)','        file.write_text(meters(deck))')):
        require(src.count(old)==1,old)
        src=src.replace(old,new)
    # Use the matched transient's actual peak time to align the pressure
    # kick. Preserve both voltage extrema and the entire 1 ms trajectory.
    for old,new in (('    guard=min',r'''    hits=re.findall(r'^high\s*=.*?at=\s*([-0-9.eE+]+)',result.stdout,re.M)
    local={k:float(v)for k,v in re.findall(r'^(gfoot|vregref|gmin|gmax)\s*=\s*([-0-9.eE+]+)',result.stdout,re.M)}
    require(len(hits)==1 and len(local)==4,'missing peak')
    error=1.e6*max(abs(local['gfoot']-dc_start['foot']),abs(local['vregref']-dc_start['reg']))
    guard=min'''),('return dict(TCJ','return dict(peak_time=float(hits[0]),error_uV=error,**local,TCJ')):
        require(src.count(old)==1,old)
        src=src.replace(old,new)
    if legs is not None:
        # Keep the regular incremental-gain assumption in the original
        # witness. This directed test uses the actual signed endpoints
        # of the selected resistor histories in the feedback dynamics.
        for old,new in (('        rt=5350*sr','        rt=legs[0]'),
                        ('        bottom=(1000.+trim)*sh','        bottom=legs[1]')):
            require(src.count(old)==1,old)
            src=src.replace(old,new)
    if electrode is not None:
        # The physical branch is evaluated at the active connector. These
        # updates solve the affine DC initial condition including divider
        # and reciprocal load transfer before displacing the PWL sink.
        old='    supply=.002 if internal>.00055 else 0.'
        require(src.count(old)==1,'initial supply')
        src=src.replace(old,'    supply=electrode[5]')
        old='        v,ffinit,start=initial('
        require(src.count(old)==1,'initial condition')
        src=src.replace(old,'''        rtap,rtail,rmain,cf,bias,_=electrode
        if rtap:
            pin=wiring[0].split('.')[0]
            branch=ends.index(pin)
            rout=wiring[2]['resistance'][branch,branch]*.001
            ix=min(supply,.00085)
            for _ in range(6):
                start=before+supply+v/(top+bottom)
                reg=initial(setpoint,top,bottom,before+ix,start)[0]
                vpre=reg-before*(rf+rs+rout)-ix*b['U501.1']
                internal=bias+vpre*(1./(rtap+rtail)+1./rmain)
                before,after=(internal,.075+internal) if sign<0 else (.075+internal,internal)
            start=before+supply+v/(top+bottom)
'''+old)
    scope=dict(vars(plant),legs=legs,electrode=electrode,ends=port_path.ENDS,initial=initial,meters=meters,dc_start=dc_start)
    exec(compile(src,'<local-sense>', 'exec'),scope)
    return scope['stage']


def rows():
    matrices=terminals.matrix()
    for pin,(label,factor,signal),sgn in product(port_path.PLUGS,
              (('grid',1.,'cold'),('nominal',.4,'cold'),('fine',1.,'fine')),(-1,1)):
        film,res,L=matrices[label]
        optics={True:{k:v*factor for k,v in res.items()}}
        config=dict(sensor=98,common=22,c503=21,c507=45,harness=128,resistance=factor*film,
                   coupling=L,pad_esr=.003,ESL=.1,pad_uF=.35,network=port_path.portnet)
        values=port_cold.dc(2,14.3,2,125.,True)
        args=(.2,.2,.64,0.,.25 if sgn<0 else .001,2500,.5,.012,.1/6.,sgn,True,.1,206.8,
              .512,.020,optics,values)
        g=5.1/(4.65*.70)
        center=0.
        choices=[('control',0.,0.,0.,0.,0.),('local',0.,0.,0.,0.,0.),
          ('conversion',g,.005,0.,0.,0.),('x480',0.,.48,0.,0.,0.),
          ('foot',g,.005,.0001,0.,0.),('offset_negative',g,.005,-.0001,0.,0.),
          ('x140',0.,.140,0.,0.,0.),('host_low',g,.005,-.000010,0.,0.),
          ('host_high',g,.005,.000075,0.,0.)]
        if sgn>0:
            for width,level in product((.2,1.),(-.48,.48)):
                choices.append(('pulse',g,.005,0.,width,level))
        for case,gain,dc,offset,width,level in choices:
            pulse=(level,center,width*1.e-6)
            solve=plant.stage if case=='control'else coupled(signal,pin,gain,dc,offset,pulse)
            q=solve(args,14.3,.00085 if sgn<0 else .00055,(pin+'.1',.2,config,.10,.003))
            if case=='conversion':center=q['peak_time']
            bound=.005+q['peak_drive_A']*q['max_source_V']/(4.65*.70)
            under=.005+q['min_drive_A']*q['max_source_V']/(4.65*.70)
            top=gain*q['peak_drive_A']+dc
            bottom=gain*q['min_drive_A']+dc
            if width:
                top=max(top,level)
                bottom=min(bottom,level)
            yield dict(case=case,profile=label,port=pin,scale=factor,sense=signal,sign=sgn,x_gain=gain,
                       x_step_A=dc,pulse_width_us=width,pulse_A=level,center_us=center*1.e6 if width else 0.,
                       start_foot_mV=1.e3*q.get('gfoot',0.),kcl_uV=q.get('error_uV',0.),
                       min_foot_mV=1.e3*q.get('gmin',0.),max_foot_mV=1.e3*q.get('gmax',0.),
                       high_us=q.get('peak_time',0.)*1.e6,extra_foot_mV=offset*1000,start_reg_V=q['DC_V'],low=q['low_V'],
                       implied_peak_A=bound,implied_floor_A=under,applied_max_A=top,applied_min_A=bottom,
                       high=q['high_V'],margin_mV=q['raw_guard_mV']-5.,max_U501_A=q['u501_peak'],
                       passed=q['with_5mV_reserve'] and q['u501_peak']<=.080 and bound<=.480 and top<=.480)


def trim_steps():
    """Fixed-network counterfactuals. Keep opposite ESR and trim stresses.

    Values describe a net branch change at the original pad pair. No
    allowance is made for a substitute land, unknown part drift or re-route.
    """
    materials=terminals.matrix()
    options=((2,14.,False),(2,14.1,False),(2,14.2,False),
             (2,14.3,False),(5,14.3,False),(2,14.3,True))
    conditions=(('grid',1.,'cold',1,.012,.020),
                ('nominal',.4,'cold',1,.012,.020),
                ('fine',1.,'fine',-1,.096,.020),
                ('fine',1.,'fine',-1,.096,.210))
    for pin,(label,factor,signal,sign,rb,te),ff,setting in product(
                      port_path.PLUGS,conditions,(206.8,233.2),options):
        ppm,trim,fitted=setting
        film,res,L=materials[label]
        optics={True:{k:v*factor for k,v in res.items()}}
        config=dict(sensor=98,common=22,c503=21,c507=45,harness=128,
                   resistance=factor*film,coupling=L,pad_esr=.003,ESL=.1,
                   pad_uF=.35,network=port_path.portnet)
        values=port_cold.dc(ppm,trim,2,125.,fitted)
        args=(.2,.2,.64,0.,.25 if sign<0 else .001,2500,.5,rb,.1/6.,sign,True,.1,ff,
              .512,te,optics,values)
        g=5.1/(4.65*.70)
        # For each direction take the unfavorable delivered ground offsets
        # and the steady 480 mA pressure in both isolation and combination.
        expected=-.000010 if sign>0 else .000075
        negative=-.000100*sign
        for mode,gain,dc,offset in (
                  ('host',g,.005,expected),('offset',g,.005,negative),
                  ('continuous',0.,.480,0.),('joint',0.,.480,negative)):
            solve=coupled(signal,pin,gain,dc,offset,(0.,0.,0.))
            q=solve(args,trim,.00085 if sign<0 else .00055,(pin+'.1',.2,config,.10,.003))
            bound=.005+q['peak_drive_A']*q['max_source_V']/(4.65*.70)
            high=gain*q['peak_drive_A']+dc
            margin=q['raw_guard_mV']-5.
            yield dict(mode=mode,profile=label,port=pin,scale=factor,sense=signal,
                 fitted=fitted,upper_ppm=ppm,R1404=trim,sign=sign,Cff_nF=ff,esr507=rb,esr1404=te,
                 extra_foot_mV=offset*1000.,x_gain=gain,dc_A=dc,
                 start_reg_V=q['DC_V'],pre_step_foot_mV=1.e3*q['gfoot'],kcl_uV=q['error_uV'],
                 implied_peak_A=bound,applied_max_A=high,low=q['low_V'],high=q['high_V'],
                 margin_mV=margin,max_U501_A=q['u501_peak'],
                 passed=margin>=0. and q['u501_peak']<=.080 and bound<=.480 and high<=.480)
