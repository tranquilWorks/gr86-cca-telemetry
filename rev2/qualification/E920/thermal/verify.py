"""Validate the issued E920 thermal envelope. No manufacturing authority."""
import argparse,copy,csv,math,sys,tempfile
from pathlib import Path
from collections import Counter
from xml.etree import ElementTree as ET
from common import HERE,E,compare,require,read,sha,inputs
import binding,budget,loads,envelope,magnetics,surge
import snapshot,orientation,interface,socket_clock,charger
sys.path.insert(0,str(E/'buck'))
import input_native,physical,rebuild,recorder

SWITCH={k:input_native.WAVES[k]for k in input_native.PROGRAMS}
THERM={'supply':99,'width':1590,'surface':2,'spread':7420,'sinks':1344,'artwork':294,'geometry':1,
       'contacts':4,'chassis':10640,'displayplate':1400,'canopy':1,'bridge':7000,'lid':6272,'window':1,'orientation':56,'extra-contact':6,'extra-path':378,'transfer':300}
PREDICTIONS={
 'interface':(interface.contact,54),'travel':(interface.mechanics,15),'outside':(interface.areas,72),
 'clock':(socket_clock.cases,1024),'source':(loads.sources,420),'main':(envelope.inlet,108),'display':(envelope.display,24),
 'demand':(envelope.demand,288),'fuse':(envelope.fuse,36),'pulses':(envelope.pulses,162),
 'events':(envelope.events,174),'loaded':(envelope.equilibria,432),'additional':(envelope.additional,1296),'reverse':(envelope.reverse,144),
 'winding':(magnetics.winding,6240),'conversion':(magnetics.conversion,832),
 'fault':(magnetics.fault,200),'derating':(magnetics.derating,344),'discharge':(magnetics.discharge,504),
 'surge':(surge.pulses,720),'blocking':(surge.reverse,40),
 'startup':(surge.gate,648),'accessory':(surge.display,720),'controller':(surge.controller,160),
 'banked':(magnetics.banked,2520),'temperature':(budget.estimates,2660),'capacitor':(budget.capacitor,450),'diode':(budget.diode,48)}


def table(name):return read(HERE/(name+'-HOLD.csv'))


def close(a,b,tol=1.e-6):
    return math.isfinite(float(a))and abs(float(a)-float(b))<=tol


def paired(name,width):
    return read(E/'buck'/('pwm'+width+'-'+name+'-HOLD.csv'))


def bounded(name,rows):
    require(len(rows)==SWITCH[name],name+' coverage')
    input_native.activation(rows,name=='storage')
    input_native.service(name,rows)
    for r in rows:
        q=r if r['min_off_spare_ms']!='n/a'else dict(r,min_off_spare_ms='')
        require(str(physical.decision(q))==r['conditional_screen']and
                str(recorder.good(q))==r['electrical_screen'],name+' decision')
        # HS counts actual pulses, not the programmed frequency. The
        # recorder rounds the qualified write to whole switch periods.
        # Five 440 kHz mix trajectories close on period 441. Require
        # the full interval, including that period, in the thermal dose.
        freq=float(r['primary_kHz'])
        edge=name=='mix' and int(r['index'])in (8,69,75,105,111)
        require(freq in (440.,500.,560.)and (not edge or freq==440.)and
                float(r['CT_pF'])==9400 and float(r['wait_ms'])==110,name+' integration')
        count=freq+int(edge)
        duration=count*1000./freq
        require(float(r['HS'])==count and close(r['request_us'],duration)and
                close(r['qualified_us'],duration)and
                close(r['sampled_write_us'],duration*(2 if name=='recovery' else 1),.00001)and
                close(r['peak175_A'],r['C175_peak_A']),name+' thermal exposure')
        if name=='storage':
            require(all(0<float(r[ref+'_write_RMS_A'])<=float(r[ref+'_peak_A'])<5 and
                    float(r[ref+'_stepped_A2s'])>0 for ref in ('C131','C136','C162','C175')),
                    'branch current')


def summarize():
    primary=[]
    for width in ('','80'):
        for name in SWITCH:
            q=paired(name,width)
            bounded(name,q)
            for fitted in (True,False):
                selected=[r for r in q if input_native.installed_case(name,r)==fitted]
                if fitted:primary.extend(selected)
                if selected:
                    yield summary(name+' width '+(width or '90'),'fitted'if fitted else'adverse',selected)
    require(len(primary)>1200,'primary paired set')
    yield summary('paired','selected',primary)


def summary(name,group,data):
    row=dict(study=name,group=group,count=len(data),
             misses=sum(r['conditional_screen']=='False'for r in data))
    for k in ('shunt_spare_mA','winding_spare_mA','X_spare_mV','Y_spare_mV',
              'minimum_guard_mV','R151_125C_spare_mW','R128_125C_spare_mW'):
        row[k]=min(float(r[k])for r in data)
    return row


def copper(rows,prior=False):
    expected={'F101.1':.8,'F1101.1':.9,'D101.2':.8,'D1111.2':.9,'Q101.2':.8,
              'Q1103.2':.9,'U1101.1':.9,'R109.1':.8,'R110.1':.8,'U121.21':.8,'J705.1':.9}
    names=['nominal','hot','process','shift','fine']
    if not prior:names+=['hot80','process80','shift80','fine80']
    require(len(rows)==11*len(names)and Counter(r['port']for r in rows)=={k:len(names)for k in expected},
            'input path completeness')
    for r in rows:
        n=lambda k:float(r[k])
        require(0<n('self_mOhm')and n('A')==expected[r['port']]and
             close(n('self_mOhm'),n('energy_mW'),1.e-5)and
             n('residual_A')<1.e-6,'spreading resistance')
        other=1.7-n('A')if r['net']=='RAW_12V'else 0.
        require(close(n('drop_mV'),n('self_mOhm')*n('A')+other*n('transfer_mOhm'),1.e-5),
             'common path drop')
    for name in names:
        if not prior:
            f=.80 if name.endswith('80')else(.90 if name!='nominal' else 1.)
            require(all(float(q['line_width'])==f for q in rows if q['case']==name),'line width')
        part=[r for r in rows if r['case']==name]
        require(len(part)==11 and {r['port']for r in part}==set(expected),name+' path sweep')


def thermal(rows,control=False):
    require(len(rows)==THERM['width'if control else 'spread'],'thermal coverage')
    sources=dict(loads.profiles())
    unique=set()
    for r in rows:
        key=tuple(r[k]for k in ('profile','ref','model','grid_mm','stack','h_W_m2K'))
        require(key not in unique,'duplicate heat probe')
        unique.add(key)
        expected=sources[r['profile']]
        n=lambda k:float(r[k])
        require(close(n('source_W'),sum(expected.values()))and
                close(n('power_W'),expected.get(r['ref'],0.)),'heat allocation')
        require(n('contacts')>0 and n('iterations')>0 and
            n('residual_W')<1.e-8 and abs(n('imbalance_W'))<1.e-6,'heat residual')
        require(0<=n('pad_mean_rise_K')<=n('pad_max_rise_K')<=n('global_rise_K') and
                close(n('pad_max_rise_K')+60.,n('peak_pad_at_60_C')),'thermal maximum')
    if control:
        require(all(float(r['line_width'])==.90 for r in rows)and
            {float(r['h_W_m2K'])for r in rows}=={20.,35.,60.},'90 percent foil control')
        return
    require(any(r['ref']=='F1' and r['model']=='point barrel' for r in rows),'PTH control')
    require(any(float(r['peak_pad_at_60_C'])>125. for r in rows if r['ref']=='U121'
            and r['h_W_m2K']=='5'),'enclosure negative')


def wall(rows):
    require(len(rows)==THERM['sinks'],'sink coverage')
    for r in rows:
        n=lambda k:float(r[k])
        require(n('reciprocity_error_K_W')<1.e-6 and n('mutual_K_W')>0 and
            close(100.-max(n('anode_max_C'),n('cathode_max_C')),n('lead_spare_K'))and
            close(n('lead_spare_K')+25.-10.*n('D1111_W'),n('junction_spare_typical_K')),
            'terminal coupling')
    adverse=[r for r in rows if float(r['D1111_V'])==1.15 and float(r['h_W_m2K'])==10. and
            float(r['additional_W_K_each'])==0.]
    require(len(adverse)==14 and min(float(r['lead_spare_K'])for r in adverse)<0,'lead control')


def chassis(rows):
    require(len(rows)==THERM['chassis'],'chassis coverage')
    areas=table('contacts')
    require(len(areas)==4 and {r['near']for r in areas}=={'D1111','U121','U151','U201'},'layout')
    require(all(float(r['edge_mm'])>=2. and float(r['clearance_mm'])>=.75 and
             r['face']=='B.Cu'and close(r['area_mm2'],float(r['width_mm'])*float(r['height_mm']))
             for r in areas),'contact constraints')
    seen=set()
    for q in rows:
        key=tuple(q[k]for k in ('profile','film','contact_W_m2K','cathode_fraction','ref'))
        require(key not in seen,'contact duplicate')
        seen.add(key)
        n=lambda k:float(q[k])
        limit,theta,proxy=budget.LIMITS[q['ref']]
        require(q['boundary']==proxy and n('limit_C')==limit and n('ambient_C')==60 and
                0<n('plate_W')<n('total_W') and n('face_W_K')>0 and
                close(n('plate_C'),n('ambient_C')+n('net_plate_K_W')*n('plate_W'))and
                close(n('spare_K'),n('limit_C')-n('estimated_C'))and
                close(n('estimated_C'),n('local_pad_C')+n('proxy_K'))and
                abs(n('residual_W'))<1.e-8 and abs(n('imbalance_W'))<1.e-6 and
                n('reciprocity_abs')<1.e-6,'chassis arithmetic')
    require(any(float(r['spare_K'])<0 for r in rows if r['ref']=='D1111'),'chassis negative')



def frontier(rows):
    require(len(rows)==THERM['displayplate'],'frontier count')
    key=lambda r:tuple(r[k]for k in ('profile','film','contact_W_m2K','cathode_fraction'))
    base={}
    for t in table('chassis'):
        base.setdefault(key(t),{})[t['ref']]=t
    seen=set()
    p=dict(loads.profiles())
    for r in rows:
        n=lambda k:float(r[k])
        pair=(key(r),n('drop_V'))
        group=base[pair[0]]
        require(pair not in seen and n('drop_V')in (.60,.72,.80,.985,1.15)and
            n('display_A')==.75 and r['installation']=='unverified'and
            close(n('source_including_copper_W'),p[r['profile']]['D1111']+.75*(n('drop_V')-1.15))
            and close(n('ambient_limit_C'),60.+n('lowest_spare_K'))and
            str(min(n('lowest_spare_K'),n('U121_43p4_spare_K_W'))>=0.)==r['conditional'],
            'frontier expression')
        seen.add(pair)
        for ref,field in (('D1111','D1111_lead_C'),('C162','C162_before_ripple_C'),('U201','U201_pad_C')):
            require(n(field)<=float(group[ref]['estimated_C'])+1.e-5 and
                n('lowest_spare_K')<=budget.LIMITS[ref][0]-n(field)+1.e-5,
                'frontier limits')
            if n('drop_V')==1.15:require(close(n(field),group[ref]['estimated_C']),'installed recomposition')
        if n('drop_V')==1.15:
            require(close(n('lowest_spare_K'),min(float(z['spare_K'])for z in group.values()))and
                close(n('U121_43p4_spare_K_W'),group['U121']['U121_43p4_spare_K_W']),'frontier min')
    require({r['conditional']for r in rows}=={'True','False'},'conditional range')

def bridge(rows):
    require(len(rows)==THERM['bridge'],'top thermal coverage')
    layout,=table('canopy')
    require(layout['confirmed']=='no' and float(layout['area_mm2'])==24 and
        close(float(layout['nominal_antenna_x'])-float(layout['x2'])-15-float(layout['allowance_mm']),
              layout['spare_to_15mm'])and float(layout['spare_to_15mm'])>0 and
        float(layout['nearest_court_mm'])>float(layout['allowance_mm']),'antenna margin')
    key=lambda r:tuple(r[k]for k in ('profile','film','contact_W_m2K','cathode_fraction','drop_V'))
    base={key(q):q for q in table('displayplate')}
    seen=set()
    for r in rows:
        n=lambda k:float(r[k])
        source=base[key(r)]
        z=n('net_bridge_K_W')
        ident=(key(r),z)
        require(z in (10.,20.,35.,50.,100.)and ident not in seen and
            str(min(n('lowest_spare_K'),n('U121_43p4_spare_K_W'))>=0.)==r['conditional'] and
            0.<n('to_plate_W') and close(n('initial_gap_K'),n('to_plate_W')*(n('native_K_W')+z))and
            close(n('final_gap_K'),n('to_plate_W')*z)and close(n('ambient_limit_C'),60.+n('lowest_spare_K'))and
            close(source['U201_pad_C'],n('U201_before_C'))and n('U201_after_C')<n('U201_before_C')and
            n('lowest_spare_K')<=min(85.-n('U201_after_C'),100.-n('D1111_after_C'))+1.e-5,
            'bridge equilibrium')
        seen.add(ident)
    require({r['conditional']for r in rows}=={'True','False'},'bridge controls')


def lid(rows):
    window,=table('window')
    require(len(rows)==THERM['lid']and window['verified']=='no' and float(window['area_mm2'])==8.
          and float(window['nominal_lead_clearance_mm'])>=1.,'diode projection')
    seen=set()
    for q in rows:
        key=tuple(q[k]for k in ('profile','film','interface_W_m2K','cathode_fraction','voltage_V','U_K_W','D_K_W'))
        require(key not in seen and q['decision']=='HOLD','lid grid')
        seen.add(key)
        n=lambda k:float(q[k])
        r=n('mutual_K_W')
        u=n('U_to_plate_W')
        d=n('D_to_plate_W')
        okay=u<=n('U_source_W')and d<=n('voltage_V')*n('display_A')
        condition=okay and min(n('U121_spare_K_W'),n('D_junction_spare_K'),n('spare_K'))>=0
        require(u>0 and d>0 and n('native_D_K_W')*n('native_U_K_W')>r**2 and
            n('reciprocity')<1.e-6 and
            close(n('U_gap_K'),u*(n('native_U_K_W')+n('U_K_W'))+d*r)and
            close(n('D_gap_K'),d*(n('native_D_K_W')+n('D_K_W'))+u*r)and
            close(n('D_junction_spare_K'),125.-n('D_lead_C')-10.*n('D_source_W'))and
            n('spare_K')<=min(100.-n('D_lead_C'),85.-n('U_pad_C'),105.-n('fuse_pad_C'))+1.e-5 and
            close(n('ambient_limit_C'),60.+n('spare_K'))and
            q['conservative_path']==str(okay)and q['conditional']==str(condition),
            'lid transfer')
    require({r['conditional']for r in rows}=={'True','False'},'lid extremes')


def geometry(q):
    require(len(q)==1 and q[0]['solver']=='K9.0.9'and
        q[0]['pcb_sha256']==sha(E/'cad/GR86_Rev1.kicad_pcb'),'native CAD changed, replay thermal')
    require(all(int(r['via_count'])==int(q[0]['vias'])for r in table('surface')),'via count')
    require(len(table('artwork'))==294 and len(table('surface'))==2,'land and face coverage')


def additional(rows):
    require(len(rows)==1296 and Counter(r['method']for r in rows)==
                {'monitor':432,'gate':432,'full burden':432},'supplemental currents')
    for r in rows:
        c=r['fixture_A']+r['monitor_A']+(r['gate_A']if r['method']!='monitor'else 0.)
        target=r['peak_loaded_VIN_V']
        v=c+(r['load_A']*5.1/r['eta']+r['extra_power_W'])/target
        a2=v*v+r['ripple_RMS_A']**2
        dd=r['peak_duty']
        after=math.sqrt(a2*(1.-dd)+.8**2*dd)
        require(close(c,r['total_aux_A'])and close(v,r['DC_at_floor_A'])and
               close(r['monitor_A'],.001084+16./(120014.3-485.3-2*23.55-.22875)+.2e-6) and
               close(r['reserve_on_floor_mA'],(.6-after)*1000.)and
               close(r['allowed_per_2s_ms'],2000.*r['max_duty'])and
               (close(a2*(1.-r['max_duty'])+.8**2*r['max_duty'],.36)
                if r['max_duty'] else a2>=.36),'additional margin')
    chosen=[r for r in rows if r['F1_V']==12. and r['eta']==.8 and r['ripple_RMS_A']==.05
              and r['stress']==1.65 and r['peak_duty']==.075 and r['drop_V']==.72]
    require(len(chosen)==9 and all(r['reserve_on_floor_mA']>0 for r in chosen if r['load_A']<.9)
           and all(r['reserve_on_floor_mA']<0 for r in chosen if r['load_A']==.93
                                                    and r['method']!='monitor'),'stacked load')


def limits(d):
    socket_clock.check(d['clock'])
    for q in d['interface']:
        z=(q['Henkel_K_in2_W']*645.16+q['added_K_mm2_W'])/q['area_ratio']
        require(close(q['D_to_50_other_K_W'],50.-z/8) and close(q['U_to_35_other_K_W'],35.-z/24)
            and close(q['contact_W_m2K']*z,1.e6) and q['status']=='HOLD','interface accounting')
    require(any(q['D_to_50_other_K_W']<0 for q in d['interface'])
        and any(q['plate_margin_to_5k']>0 for q in d['interface']),'contact acceptance controls')
    require(all(q['min_independent_stroke_mm']>=.56935 and not q['fit_by_height_only']
            for q in d['travel']if q['location']=='D1111') and
            all(not q['approved']for q in d['travel']),'package stroke')
    require(all(close(q['exposed_cm2']*q['required_plate_K_W']*q['outside_film']*q['efficiency'],1.e4)
        for q in d['outside']),'exterior area')
    additional(d['additional'])
    passed=[r for r in d['main']if r['operating']]
    require(len(passed)==12 and all(r['within']and r['at_F1_floor_V']>=10
            and r['diode_V']<=.720 for r in passed)and any(not r['within']for r in d['main']),
            'inlet checks')
    require(all(min(q['remote_V']-7.,q['rising_gap_V'],q['falling_gap_V'],q['overvoltage_gap_V'],
            12.-q['turn_on_V'],q['room_16V'])>0 for q in d['display']if q['operating']),'display cutoff')
    require(all(r['pulse_life']=='unqualified'for r in d['pulses'])and
        any(not r['hot_duty_ok']for r in d['pulses']),'pulse qualification')
    require(any(q['series']=='D101' and q['raw_spare_V']<0 for q in d['blocking'])and
            min(q['raw_spare_V']for q in d['blocking']if q['original']=='True')==34.,
            'reverse controls')
    require(any(q['fuse_ratio']>1. for q in d['surge'])and
            any(q['protected_Ipp_room_A']<0 for q in d['surge']),'pulse negatives')
    service=[q for q in d['events']if q['condition']in ('installation screen','key cycle')]
    require(len(service)==167 and min(min(q[k]for k in
              ('spare_to_guarded_drop_mV','F101_peak_spare_A','F1_margin_A','loaded_RMS_spare_mA'))
              for q in service)>0 and any(q['installation_spare_V']<0 for q in service),
              'inlet current and source negatives')
    misses={(q['ref'],q['ambient_C'])for q in d['derating']if q['ambient_C']<=125 and q['margin_mW']<=0}
    # A 125 °C TNPU or PLTU ambient leaves exactly zero power. Preserve the
    # failed comparison. An actual positive film-temperature margin
    # needs a cooler local board and measured dissipation.
    require(misses=={('R125',125.),('R134',125.),('R812',125.),('R1409',125.),('R413',125.)} and
            all(q['zero_at_C']==125. for q in d['derating']if q['ref']in ('R125','R134','R812'))and
            all(q['assumed_P70_mW']==63. for q in d['derating']if q['ref']=='R821'),
            '125 C power derating')
    require(all(r['timed_spare_us']>0 and r['max_power_W']>0 and
            (r['stuck_room_W']==''or r['stuck_room_W']<0)
            for r in d['banked']if r['required']=='True') and
            any(r['energy_spare_us']<0 for r in d['banked']if r['required']=='True')and
            any(r['remaining_K']<0 for r in d['banked']if r['required']=='True'),'paired discharge')
    require(min(q['ten_pct_typ_spare_A']for q in d['winding']if q['addressed'])>0 and
            min(q['current_1250mA_spare_A']for q in d['winding']if q['ref']=='L121'and q['addressed'])>0 and
            any(q['margin_to_30pct_A']<0 for q in d['fault']),'magnetic controls')
    require(any(q['gate_C']==105. and q['spare_K']<0 for q in d['capacitor']if q['ref']=='C162')
        and all(q['gate_C']==105. for q in d['capacitor']if q['ref']=='C162'),'C162 overheat control')
    require(any(q['energy_only_spare_us']<0 for q in d['discharge'])and
            any(q['freewheel_spare_us']<0 for q in d['discharge']),'freewheel controls')


def extra_contact(rows):
    locations=[('B.Cu','U121',46.,28.5,2,10),('B.Cu','F101',3.,29.5,6,6),
               ('F.Cu','C407',35.5,-1.5,3,2),('F.Cu','U121',46.5,30.5,5,6),
               ('B.Cu','U201',65.,31.,2,2),('F.Cu','U151',27.,0.,4,4)]
    require(len(rows)==len(locations),'extra location count')
    for i,(q,(face,tag,x,y,w,h))in enumerate(zip(rows,locations),1):
        require(int(q['position'])==i and q['face']==face and q['near']==tag and
            float(q['x_mm'])==x and float(q['y_mm'])==y and float(q['width_mm'])==w and
            float(q['height_mm'])==h and float(q['area_mm2'])==w*h and q['status']=='HOLD'
            and float(q['edge_mm'])>=2 and float(q['clearance_mm'])>=.75,
            'extra location bounds')


def extra_path(rows):
    from itertools import product
    targets={(n,g,2 if g==3000 else 1)for n,g in product((2,3,4,6),(3000,5000))}|{(6,1500,3)}
    required={(*t,h,u,d)for t,h,u,d in product(targets,(5,10,20),(35,100),(35,50,75,100,150,250,500))}
    for q in rows:
        n,g,r,h,u,d=[float(q[k])for k in
            ('extra','contact_W_m2K','plate_K_W','film','can_K_W','rectifier_K_W')]
        require((n,g,r,h,u,d)in required,'optional set repeated')
        required.remove((n,g,r,h,u,d))
        require(float(q['spots'])==n+4 and float(q['mm2'])=={2:132,3:138,4:168,6:188}[n]
            and float(q['all_rows'])==56 and float(q['hot_rows'])==14 and
            q['decision']=='HOLD'and 0<=float(q['reciprocity'])<=1.e-6 and
            0<float(q['max_sink_W'])<float(q['screen_W']) and
            close(q['max_sink_C'],60+r*float(q['max_sink_W'])) and
            close(q['area_at_same_film_cm2'],10000./(h*r)),'optional thermal response')
        a=int(q['passing_hot']);b=int(q['passing'])
        require(0<=a<=14 and a<=b<=42+a,'optional path count')
        if a==14:
            require(min(float(q['spare_K']),float(q['U121_K_W']),float(q['D1111_junction_K']),
               85.-float(q['U201_C']),100.-float(q['D1111_lead_C']),105.-float(q['F1101_C']))>=0,
               'optimistic edge cooling')
    require(not required and any(int(q['passing_hot'])<14 for q in rows) and
            any(int(q['passing_hot'])==14 for q in rows),'optional path controls')


def transfer(rows):
    from itertools import product
    direct=table('extra-path')
    cases={(n,g,r,u,d)for (n,g),r,(u,d)in product(
          tuple(product((2,3,4,6),(2500.,3000.)))+((2,1500.),(6,1500.)),
          (.5,1.,1.5,2.,2.5,3.),((35.,35.),(35.,50.),(35.,75.),(35.,100.),(100.,500.)))}
    matches=0
    tracks={}
    for q in rows:
        x=lambda k:float(q[k])
        key=tuple(map(x,('extra','interface','plate_K_W','U_can_K_W','D_case_K_W')))
        require(key in cases,'finite plate duplicate')
        cases.remove(key)
        n,g,r,u,d=key
        require(x('film')==10 and x('tested')==14 and x('pads')==4+n and
            0<=x('conditional')<=14 and x('direct_error_K')<1.e-6 and
            q['status']=='HOLD'and 0<x('case_share')<1 and
            close(60.+r*x('case_W'),x('case_C')),'finite plate response')
        tracks.setdefault((n,g,u,d),[]).append((r,x('case_C'),x('U_pad_C'),x('case_W')))
        if g==3000 and r==2.:
            ref,=[p for p in direct if tuple(float(p[k])for k in
              ('extra','contact_W_m2K','plate_K_W','can_K_W','rectifier_K_W'))==key and float(p['film'])==10.]
            require(int(ref['passing_hot'])==x('conditional') and
                close(x('least_spare_K'),ref['spare_K'])and close(x('U121_spare_K_W'),ref['U121_K_W']),
                'independent FEM boundary')
            matches+=1
        if x('conditional')==14:
            require(min(x('least_spare_K'),x('U121_spare_K_W'),85.-x('U_pad_C'),
                100.-x('lead_C'),105.-x('fuse_C'))>=0,'finite plate pass')
    require(not cases and matches==20,'finite plate coverage')
    for sweep in tracks.values():
        sweep.sort()
        require(all(a[1]<b[1]and a[2]<b[2]and a[3]>b[3]
                    for a,b in zip(sweep,sweep[1:])),'finite plate monotonicity')


def mutations(data):
    count=0
    def refused(call):
        nonlocal count
        try:call()
        except (ValueError,KeyError):count+=1;return
        raise ValueError('undetected mutation '+str(count))
    for r in ('U1404','C1414','C1415','R829','R830','R831','U405','U406','R415','C408','C410','C411','R416','R508','R826','C816','U1401','U202','U805','U809','U1403','Q1401','Q1402','C1409','R201','R203','R204','R1407','R1408','R1409','C1411','C1412','R827','R807','R809','U806','R822','C812','D122','U201','D101','D103','D1101','D1111','F101','F1101','R175','R177','U151','R184','C179','R164','R125','R133','R185','R810','R811','R812','R813','R814','R815','R819','R820','R821','C802','C805','C811','U1101','R1104','R1105','C1101','R134','R135','C135','U1402','C1410','R1405','R1406','C162','C407','Q101','R165'):
        source=ET.parse(binding.ISSUED)
        source.find(f'components/comp[@ref="{r}"]/fields/field[@name="MPN"]').text='substitution'
        refused(lambda:binding.validate(source,inputs()))
    for n in ('PROTECTED_12V','FUSED_12V','DISPLAY_RECTIFIED','3V3_VIN','3V3_RT','3V3_ENABLE','3V3_DISCHARGE_DRAIN','3V3_BUCK_ENABLE','SENSOR_ENABLE','RUN','RUN_OK','RUN_DIV','RUN_SENSE','SUP_RESET_RAW','SUP_RESET_DELAY','ESP_EN','SENSOR_GOOD','DUMP_RELEASE','CORE_RAILS_GOOD','SD_SWITCH_ON','SD_BUS_ON','SD_CLK_LINK','SD_CLK_SINK','SD_3V3'):
        source=ET.parse(binding.ISSUED)
        source.find(f'nets/net[@name="{n}"]').set('name','shorted')
        refused(lambda:binding.validate(source,inputs()))
    for name,func,field,value in [('supply',copper,'self_mOhm','120'),
                 ('spread',thermal,'power_W','9'),('spread',thermal,'imbalance_W','0.1'),
                 ('chassis',chassis,'plate_W','0'),('displayplate',frontier,'display_A','0.8'),('bridge',bridge,'to_plate_W','0'),('lid',lid,'D_to_plate_W','0'),('sinks',wall,'lead_spare_K','1'),('geometry',geometry,'pcb_sha256','retired'),
                 ('extra-path',extra_path,'mm2','205'),('extra-contact',extra_contact,'edge_mm','1.0'),
                 ('extra-path',extra_path,'max_sink_W','0'),('transfer',transfer,'case_W','0'),
                 ('transfer',transfer,'direct_error_K','0.001')]:
        a=table(name);next(r for r in a if r.get('conditional_screen','True')=='True')[field]=value
        refused(lambda:func(a))
    for name,field,value in (('mix','pwm','360'),('mix','conditional_screen','False'),
          ('storage','inclusive128_A','0.931'),('storage','C162_write_RMS_A','9'),
          ('recovery','minimum_guard_mV','-1'),('tps','CT_pF','4700')):
        a=paired(name,'80')
        next(r for r in a if input_native.installed_case(name,r))[field]=value
        refused(lambda:bounded(name,a))
    for field,value in (('HS','440'),('primary_kHz','441'),('request_us','1000'),
                        ('qualified_us','1000'),('sampled_write_us','1000')):
        a=paired('mix','80')
        next(r for r in a if int(r['index'])==8)[field]=value
        refused(lambda:bounded('mix',a))
    refused(lambda:bounded('launch',paired('launch','')[:-1]))
    bad=copy.deepcopy(data)
    bad['pulses'][0]['pulse_life']='authorized'
    refused(lambda:limits(bad))
    bad=copy.deepcopy(data)
    next(q for q in bad['capacitor']if q['ref']=='C162')['gate_C']=125.
    refused(lambda:limits(bad))
    bad=copy.deepcopy(data['additional'])
    bad[0]['fixture_A']=0.
    refused(lambda:additional(bad))
    for field in ('U806_mW','R822_mW','R807_mW','R807_spare_mW','abs_current_spare_mA'):
        bad=copy.deepcopy(data['clock'])
        next(r for r in bad if r['selected'])[field]=-1. if 'spare'in field else 999.
        refused(lambda:socket_clock.check(bad))
    print(count,'mutation refusals')


def main():
    args=argparse.ArgumentParser()
    args.add_argument('--native',type=Path)
    args.add_argument('--write',action='store_true')
    args.add_argument('--switched',action='store_true')
    opt=args.parse_args()
    require(__debug__,'enable assertions')
    if opt.switched:
        import subprocess
        rebuild.pins()
        subprocess.run(['bash',HERE/'replay.sh','--deep'],check=True)
    require(sha(HERE/'previous-supply-HOLD.csv')=='b42dfc6a98554758add89b9df8f897640a50bc58b035ea37f5651d457289ffbf','prior supply')
    copper(table('previous-supply'),True)
    geometry(table('geometry'))
    copper(table('supply'))
    thermal(table('spread'))
    thermal(table('width'),True)
    wall(table('sinks'))
    chassis(table('chassis'))
    frontier(table('displayplate'))
    bridge(table('bridge'))
    lid(table('lid'))
    extra_contact(table('extra-contact'))
    extra_path(table('extra-path'))
    transfer(table('transfer'))
    require(sha(HERE/'orientation-HOLD.csv')=='7a873028b180ae0420ca76f0d49de27faf9596d3a11b6e38bb681946531d980d','unissued trial capture')
    orientation.check(table('orientation'))
    sets={k:list(fn())for k,(fn,_)in PREDICTIONS.items()}
    require(all(len(d)==PREDICTIONS[k][1]for k,d in sets.items()),'arithmetic coverage')
    limits(sets)
    branch=list(charger.envelopes())
    capture=list(charger.captured())
    charger.screen(branch,capture)
    for victim,key in ((branch,'peak_W'),(capture,'peak_terminal_spare_W')):
        original=victim[0][key]
        victim[0][key]=-1.
        try:
            charger.screen(branch,capture)
        except ValueError:pass
        else:raise ValueError('mutated thermal current accepted')
        victim[0][key]=original
    amps=list(charger.ramps())
    charger.verify_ramp(amps)
    for key in ('peak_A','heat_uJ'):
        bad=[dict(amps[0],**{key:-1.}),*amps[1:]]
        try:charger.verify_ramp(bad)
        except ValueError:pass
        else:raise ValueError('mutated ramp accepted')
    compare('branch-ramp-HOLD.csv',amps,opt.write)
    compare('branch-HOLD.csv',branch,opt.write)
    compare('branch-pulses-HOLD.csv',capture,opt.write)
    bindings=binding.check(opt.native)
    require(len(bindings)==207,'binding inventory')
    compare('bindings-HOLD.csv',bindings,opt.write)
    compare('summary-HOLD.csv',summarize(),opt.write)
    for k,d in sets.items():compare(k+'-HOLD.csv',d,opt.write)
    mutations(sets)
    snapshot.check(sets,opt.write)
    paths=[HERE/(s+'-HOLD.csv')for s in sorted(THERM)]
    paths.extend(E/'buck'/('pwm'+w+'-'+k+'-HOLD.csv')for w in ('','80')for k in SWITCH)
    paths.extend(E/'buck'/('pwm'+w+'-wide-storage-HOLD.csv')for w in ('','80'))
    paths.extend(E/'buck'/('pwm'+w+'-'+name+'-HOLD.csv')for w in ('','80')
                 for name in ('refill','resistance','rebound'))
    paths.extend([E/'auxiliary/paired-HOLD.csv',E/'auxiliary/pulse-HOLD.csv'])
    compare('captures-HOLD.csv', [dict(file=p.relative_to(E),rows=len(read(p)),sha256=sha(p))for p in paths],opt.write)
    print('Numerical witnesses only. Procurement, fabrication and both lots HOLD.')


if __name__=='__main__':main()
