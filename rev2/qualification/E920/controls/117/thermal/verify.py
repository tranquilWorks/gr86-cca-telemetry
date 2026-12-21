"""Validate the issued E920 thermal envelope. No manufacturing authority."""
import argparse,copy,csv,math,sys,tempfile
from pathlib import Path
from collections import Counter
from xml.etree import ElementTree as ET
from common import HERE,E,compare,require,read,sha,inputs
import binding,budget,loads,envelope,magnetics,surge
import snapshot
import clock,paired,edges,ripple
import physical,rebuild,recorder

SWITCH={
    'frequency':(72,0),'paired-probe':(862,18),'paired-media':(488,0),
    'paired-split':(216,0),'paired-damping':(288,20),'paired-y':(96,12),
    'edges-ripple':(16,0),'edges-extreme':(16,0),'edges-estimated':(64,2),
    'edges-distributed':(24,0),'edges-cross':(480,0),
    'ripple':(192,12),'polymer-leak':(128,0)}
THERM={'supply':55,'surface':2,'spread':4340,'sinks':960,'artwork':144,'geometry':1}
PREDICTIONS={
 'source':(loads.sources,220),'main':(envelope.inlet,108),'display':(envelope.display,24),
 'demand':(envelope.demand,288),'fuse':(envelope.fuse,36),'pulses':(envelope.pulses,162),
 'events':(envelope.events,174),'loaded':(envelope.equilibria,432),'reverse':(envelope.reverse,144),
 'winding':(magnetics.winding,3840),'conversion':(magnetics.conversion,576),
 'fault':(magnetics.fault,200),'derating':(magnetics.derating,144),'discharge':(magnetics.discharge,216),
 'surge':(surge.pulses,720),'blocking':(surge.reverse,40),
 'startup':(surge.gate,648),'accessory':(surge.display,720),'controller':(surge.controller,160),
 'temperature':(budget.estimates,1260),'capacitor':(budget.capacitor,450),'diode':(budget.diode,48)}


def table(name):return read(HERE/(name+'-HOLD.csv'))


def close(a,b,tol=1.e-6):
    return math.isfinite(float(a))and abs(float(a)-float(b))<=tol


def bounded(name,rows):
    n,fail=SWITCH[name]
    require(len(rows)==n,name+' coverage')
    require(sum(r['conditional_screen']=='False' for r in rows)==fail,name+' miss controls')
    for r in rows:
        q=r if r['min_off_spare_ms']!='n/a'else dict(r,min_off_spare_ms='')
        decision=physical.decision(q)
        require(str(decision)==r['conditional_screen']and
                str(recorder.good(q))==r['electrical_screen'],name+' decision')
        require(close(r['shunt_spare_mA'],930-1e3*float(r['inclusive128_A']))and
                close(r['winding_spare_mA'],1250-1e3*float(r['IL_high_A']))and
                close(r['X_spare_mV'],1e3*(float(r['demand_minX'])-4.87))and
                close(r['Y_spare_mV'],1e3*(float(r['demand_minY'])-4.70)),name+' arithmetic')
        f=float(r['pwm'])
        if name=='edges-extreme':require(f in (468,791),'external oscillator 3.5%')
        elif name=='edges-ripple':require(f in (469,790),'external oscillator 3.3%')
        elif r['group']=='old clock':require(f==360,'former control')
        elif name=='paired-media'and f==0:pass
        else:require(490<=f<=775,name+' clock')
        require(float(r['HS'])in (440.,500.,560.)and float(r['CT_pF'])==9400
                and float(r['wait_ms'])==110,name+' integration')
        if name.startswith('paired-')and r['group']not in ('fixed','loss','efficiency','old clock'):
            require(decision,name+' integrated case')
        if name in ('ripple','polymer-leak'):
            require(float(r['sampled_write_us'])>=999. and
                    close(r['peak175_A'],r['C175_peak_A']),'Y branch tap')
            for ref in ripple.CAPS:
                require(0<float(r[ref+'_write_RMS_A'])<=float(r[ref+'_peak_A'])<5 and
                    float(r[ref+'_stepped_A2s'])>0,'branch current')
            require(decision or float(r['ye'])>.08,'polymer operating corner')


def summarize():
    primary=[]
    for name in SWITCH:
        q=table(name)
        bounded(name,q)
        for group in sorted({r['group']for r in q}):
            selected=[r for r in q if r['group']==group]
            if name.startswith('paired-')and group not in ('fixed','loss','efficiency','old clock'):
                primary.extend(selected)
            yield summary(name,group,selected)
    require(len(primary)==1720,'primary paired set')
    yield summary('paired','selected',primary)


def summary(name,group,data):
    row=dict(study=name,group=group,count=len(data),
             misses=sum(r['conditional_screen']=='False'for r in data))
    for k in ('shunt_spare_mA','winding_spare_mA','X_spare_mV','Y_spare_mV',
              'minimum_guard_mV','R151_125C_spare_mW','R128_125C_spare_mW'):
        row[k]=min(float(r[k])for r in data)
    return row


def copper(rows):
    expected={'F101.1':.8,'F1101.1':.9,'D101.2':.8,'D1111.2':.9,'Q101.2':.8,
              'Q1103.2':.9,'U1101.1':.9,'R109.1':.8,'R110.1':.8,'U121.21':.8,'J705.1':.9}
    require(len(rows)==55 and Counter(r['port']for r in rows)=={k:5 for k in expected},
            'input path completeness')
    for r in rows:
        n=lambda k:float(r[k])
        require(0<n('self_mOhm')and n('A')==expected[r['port']]and
             close(n('self_mOhm'),n('energy_mW'),1.e-5)and
             n('residual_A')<1.e-6,'spreading resistance')
        other=1.7-n('A')if r['net']=='RAW_12V'else 0.
        require(close(n('drop_mV'),n('self_mOhm')*n('A')+other*n('transfer_mOhm'),1.e-5),
             'common path drop')
    for name in ('nominal','hot','process','shift','fine'):
        part=[r for r in rows if r['case']==name]
        require(len(part)==11 and {r['port']for r in part}==set(expected),name+' path sweep')


def thermal(rows):
    require(len(rows)==THERM['spread'],'thermal coverage')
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
    require(len(adverse)==10 and min(float(r['lead_spare_K'])for r in adverse)<0,'lead control')


def geometry(q):
    require(len(q)==1 and q[0]['solver']=='K9.0.9'and
        q[0]['pcb_sha256']==sha(E/'cad/GR86_Rev1.kicad_pcb'),'native CAD changed, replay thermal')
    require(all(int(r['via_count'])==int(q[0]['vias'])for r in table('surface')),'via count')
    require(len(table('artwork'))==144 and len(table('surface'))==2,'land and face coverage')


def limits(d):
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
    require(all(q['margin_mW']>0 for q in d['derating']if q['ambient_C']<=125.)and
            any(q['margin_mW']<0 for q in d['derating']),'resistor hot checks')
    require(min(q['ten_pct_typ_spare_A']for q in d['winding']if q['addressed'])>0 and
            min(q['current_1250mA_spare_A']for q in d['winding']if q['ref']=='L121'and q['addressed'])>0 and
            any(q['margin_to_30pct_A']<0 for q in d['fault']),'magnetic controls')
    require(any(q['gate_C']==105. and q['spare_K']<0 for q in d['capacitor']if q['ref']=='C162')
        and all(q['gate_C']==105. for q in d['capacitor']if q['ref']=='C162'),'C162 overheat control')
    require(any(q['energy_only_spare_us']<0 for q in d['discharge'])and
            any(q['freewheel_spare_us']<0 for q in d['discharge']),'freewheel controls')


def mutations(data):
    count=0
    def refused(call):
        nonlocal count
        try:call()
        except (ValueError,KeyError):count+=1;return
        raise ValueError('undetected mutation '+str(count))
    for r in ('D101','D103','D1101','D1111','F101','F1101','R175','R177','U156','R181','C176','R182','U1402','C1410','R1405','R1406','C162','C407','Q101','R165'):
        source=ET.parse(binding.ISSUED)
        source.find(f'components/comp[@ref="{r}"]/fields/field[@name="MPN"]').text='substitution'
        refused(lambda:binding.validate(source,inputs()))
    for n in ('PROTECTED_12V','FUSED_12V','DISPLAY_RECTIFIED','3V3_VIN','3V3_RT','3V3_SYNC','CLOCK_VIN','SENSOR_ENABLE','CORE_RAILS_GOOD'):
        source=ET.parse(binding.ISSUED)
        source.find(f'nets/net[@name="{n}"]').set('name','shorted')
        refused(lambda:binding.validate(source,inputs()))
    for name,func,field,value in [('supply',copper,'self_mOhm','120'),
                 ('spread',thermal,'power_W','9'),('spread',thermal,'imbalance_W','0.1'),
                 ('sinks',wall,'lead_spare_K','1'),('geometry',geometry,'pcb_sha256','retired')]:
        a=table(name);next(r for r in a if r.get('conditional_screen','True')=='True')[field]=value
        refused(lambda:func(a))
    for name,field,value in (('paired-media','pwm','360'),('paired-probe','conditional_screen','False'),
          ('paired-y','inclusive128_A','0.931'),('ripple','C162_write_RMS_A','9'),
          ('paired-damping','minimum_guard_mV','-1'),('paired-split','CT_pF','4700')):
        a=table(name);next(r for r in a if r.get('conditional_screen','True')=='True')[field]=value
        refused(lambda:bounded(name,a))
    refused(lambda:bounded('edges-extreme',table('edges-extreme')[:-1]))
    bad=copy.deepcopy(data)
    bad['pulses'][0]['pulse_life']='authorized'
    refused(lambda:limits(bad))
    bad=copy.deepcopy(data)
    next(q for q in bad['capacitor']if q['ref']=='C162')['gate_C']=125.
    refused(lambda:limits(bad))
    print(count,'mutation refusals')


def main():
    args=argparse.ArgumentParser()
    args.add_argument('--native',type=Path)
    args.add_argument('--write',action='store_true')
    args.add_argument('--switched',action='store_true')
    opt=args.parse_args()
    require(__debug__,'enable assertions')
    if opt.switched:
        rebuild.pins()
        with tempfile.TemporaryDirectory(prefix='thermal-check-')as temp:
            for module in (clock,paired,edges,ripple):
                module.run(Path(temp)/module.__name__,False)
    require(sha(HERE/'previous-supply-HOLD.csv')=='b42dfc6a98554758add89b9df8f897640a50bc58b035ea37f5651d457289ffbf','prior supply')
    copper(table('previous-supply'))
    geometry(table('geometry'))
    copper(table('supply'))
    thermal(table('spread'))
    wall(table('sinks'))
    sets={k:list(fn())for k,(fn,_)in PREDICTIONS.items()}
    require(all(len(d)==PREDICTIONS[k][1]for k,d in sets.items()),'arithmetic coverage')
    limits(sets)
    bindings=binding.check(opt.native)
    require(len(bindings)==110,'binding inventory')
    compare('bindings-HOLD.csv',bindings,opt.write)
    compare('summary-HOLD.csv',summarize(),opt.write)
    for k,d in sets.items():compare(k+'-HOLD.csv',d,opt.write)
    mutations(sets)
    snapshot.check(sets,opt.write)
    paths=[HERE/(s+'-HOLD.csv')for s in sorted(set(SWITCH)|set(THERM))]
    compare('captures-HOLD.csv', [dict(file=p.name,rows=len(read(p)),sha256=sha(p))for p in paths],opt.write)
    print('Numerical witnesses only. Procurement, fabrication and both lots HOLD.')


if __name__=='__main__':main()
