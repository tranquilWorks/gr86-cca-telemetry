"""Acceptance arithmetic and mandatory negative witnesses. HOLD in every state."""
from pathlib import Path
import csv
import hashlib
import math
import sys
from inlet import HERE,require,write
import physical
import recorder
import rebuild

ELECTRICAL={'bandwidth':1008,'inlet':720,'low':1152,'resolution':84,
            'controls':2640,'spice':36,'enable':528,'kernel':144,
            'transfer':328,'loss':256,'warning':2560,'charger':48,'clock':48,'iso':60,
            'drive':1440,'drive-low':1152,'drive-enable':512,'filter':800,'extra':2304,
            'gate':144,'delay':400,'interrupt':1800,'por':576,'preload':240}


def read(path):
    with path.open()as f:
        data=list(csv.DictReader(f))
    require(data and all(None not in r and None not in r.values()for r in data),'table '+str(path))
    return data


def get(name,folder=HERE,prefix='pwm-'):
    return read(folder/(prefix+name+'-HOLD.csv'))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def close(a,b,tol=1.e-5):
    return abs(float(a)-float(b))<=tol


def positive(q,fields):
    return all(math.isfinite(float(r[k])) and float(r[k])>0 for r in q for k in fields.split())


def demand(rows,addon=False,charge=34.632):
    for q in rows:
        if q['min_off_spare_ms']=='n/a':q=dict(q,min_off_spare_ms='')
        require(str(physical.decision(q))==q['conditional_screen'] and
                str(recorder.good(q))==q['electrical_screen'],'screen differs')
        require(close(q['shunt_spare_mA'],930-float(q['inclusive128_A'])*1.e3)and
                close(q['winding_spare_mA'],1250-float(q['IL_high_A'])*1.e3)and
                close(q['X_spare_mV'],(float(q['demand_minX'])-4.87)*1.e3)and
                close(q['Y_spare_mV'],(float(q['demand_minY'])-4.70)*1.e3),'margin arithmetic')
        extra=float(q['additional_3V3_mA'])*.001 if addon else 0.
        require(extra in (0.,.001,.010)and float(q['currentError'])==.010 and close(q['logicExtra'],.003+extra,1.e-10)and
                float(q['wait_ms'])==110 and float(q['CT_pF'])==9400 and
                float(q['card_uF'])==charge and float(q['defer_mA'])==0,'demand budget')


def edge(rows):
    for r in rows:
        x=lambda k:float(r[k])
        require(close(x('rise_margin'),.020-x('rise_V_us'))and
                close(x('fall_margin'),.25-x('fall_V_us'))and
                close(x('return_rec_mV'),100.-x('return_peak_mV'))and
                close(x('return_abs_mV'),300.-x('return_peak_mV'))and
                close(x('peak16_spare_mV'),(16.-x('pvin_max_V'))*1000,1.e-4)and
                close(x('first_bound'),x('first_continuous')*
                        math.sin(math.pi/x('n'))*x('n')/math.pi,1.e-8)and
                x('first_bound')<=min(x('rise_V_us'),x('fall_V_us')),'slope accounting')


def first(rows):
    for r in rows:
        v,label=min((float(r[k+'_us']),k)for k in ['PAST','XY','CORE','overcurrent','guardedXY']
                    if float(r[k+'_us'])>0)
        require(float(r['first_us'])==v and float(r[r['cause']+'_us'])==v and float(r['unresolved'])==0,
                'first actual failure')


def warning(rows,loss):
    for r in rows:
        q=loss[int(r['row'])]
        level=float(r['warning_V'])-.008-float(r['PWM_lag_mV'])*.001
        when=(float(r['VIN'])-level)/float(r['fall_V_us'])
        margin=float(r['first_us'])-when-float(r['delay_us'])-.025-1/.44
        require(float(r['tap_penalty_mV'])==8 and r['cause']==q['cause'] and
                float(r['first_us'])==float(q['first_us']) and
                close(r['trigger_us'],when)and close(r['spare_us'],margin),'warning arithmetic')
    operating=[r for r in rows if float(r['delay_us'])<=3 and float(r['warning_V'])>6.38]
    require(len(operating)*10==4*len(rows) and positive(operating,'spare_us')
            and any(float(r['to6_raw_us'])<0 for r in operating)
            and any(float(r['spare_us'])<0 and float(r['delay_us'])==10 for r in rows),
            'warning positive and negative cases')


def levels(s):
    def design(name):return [q for q in s[name]if q['design']=='True']
    a=design('gate');d=design('delay');p=design('por')
    require(len(a)==48 and len(d)==128 and len(p)==48,'gate scope')
    require(positive(a,'PG_MCU_spare_mV MR_spare_mV EN_rise_spare EN_low_room MR_low_spare '
               'EN_hold_spare')and all(float(q['PG_sink_mA'])<1. and
               float(q['EN_high'])>.83 and q['within']=='True'for q in a)
               and any(q['within']=='False'for q in s['gate']),'PG levels')
    require(positive(d,'spare_after_11ms_ms through_2p3ms_excitation')and
            all(12<=float(q['CT_open_ms'])<=28 and float(q['C_pF'])<=50
            and float(q['earliest_enable_ms'])>11 and float(q['passive_off_us'])<=9
            and q['timing_ok']=='True'for q in d)
            and any(q['timing_ok']=='False'for q in s['delay']),'sensor separation')
    require(all(float(q['R1406'])==180000 and float(q['upper_V'])<.67 and
            q['inhibited']=='True'for q in p)and positive(p,'off_spare_mV'),'supervisor inhibit')
    for q in s['por']:
        v=float(q['VDD'])
        cap=0 if v<1. else 15 if v<1.70 else 1000
        require(float(q['specified_uA'])==cap and
                (float(q['source_uA'])<=cap)==(q['clamped']=='True') and
                close(q['all_OD_absent_off_mV'],(.67-float(q['raw']))*1000,2.e-4),'supervisor POR')
    raw={float(q['R1406']):float(q['raw'])for q in s['por']if q['PG']=='open'
            and float(q['VDD'])==1.70 and float(q['positive_uA'])==.5}
    require(.67<raw[137000]<.77<raw[180000]<raw[267000] and
        any(float(q['upper_V'])>.77 and q['design']=='False'for q in s['por']),'all OD control')
    require(all(float(q['conservation_pA'])<1.e-3 for q in s['preload']) and
            any(float(q['below_vdd_plus300mV'])<0 for q in s['preload']),'prebias controls')
    events=s['interrupt']
    require(sum(q['reset']=='True'for q in events)==760 and
            sum(q['unextended_cut']=='True'for q in events)==56 and
            all(q['reset']==q['full_delay']and
                close(q['extension_us'],float(q['CT_ms'])*1.e3 if q['reset']=='True'else 0.)
                for q in events),'timer recognition')


def added(s):
    edge(s['drive']);edge(s['drive-low'])
    for tag,level in (('fitted',.869510775),('leakage + R413 stress',.871180775)):
        drive=[q for q in s['drive']if q['population']==tag]
        cut=[q for q in s['drive-low']if q['population']==tag]
        en=[q for q in s['drive-enable']if q['population']==tag]
        require((len(drive),len(cut),len(en))==(720,576,256) and
                all(float(q['load_A'])==level for q in drive+cut+en),'117 U156 comparison load')
        require(all(float(q['rise_margin'])<0 for q in drive+cut) and
                sum(float(q['fall_margin'])<0 for q in drive)==675 and
                sum(float(q['first_continuous'])>.020 for q in drive)==148 and
                sum(float(q['return_rec_mV'])<0 for q in drive)==90 and
                sum(float(q['peak16_spare_mV'])<0 for q in drive)==188 and
                positive(drive+cut,'return_abs_mV'),'117 U156 comparison stress')
        require(positive(en,'EN_operating_mV EN_absolute_mV AG_PG_abs_mV moving_1V25_spare_mV '
                 'Q121_VGS_abs_V U123_supply_min_V warning_min_mV'),'biased EN')
    require(positive(s['filter'],'VDD_abs_spare VDD_rec_spare VDD_min_spare VGS_spare OUTA_spare '
           'INA_spare EN_rec_mV EN_moving_mV monitor_floor_mV'),'supervisor range')
    for tag,miss in [('ideal',0),('short',0),('loaded',8),('pessimistic',40),('bypass',85)]:
        sel=[q for q in s['filter']if q['filter']==tag]
        require(len(sel)==160 and sum(float(q['VDD_V_us'])>1. for q in sel)==miss,'bias edge '+tag)
    for t,miss in [('ideal',0),('isolated',48),('shared',90)]:
        b=[q for q in s['extra']if q['model']==t and int(q['count'])==128]
        require(len(b)==96 and sum(q['rise_ok']=='False'for q in b)==miss,'capacitor hypothesis '+t)
    require(all(close(q['simultaneous_extra_charge_A'],.312*int(q['count'])) and
            (float(q['rise_V_us'])<=.020)==(q['rise_ok']=='True') and
            (float(q['fall_V_us'])<=.25)==(q['fall_ok']=='True')
            for q in s['extra']),'added charge price')
    levels(s)


def electrical():
    s={k:get(k)for k in ELECTRICAL}
    require({k:len(v)for k,v in s.items()}==ELECTRICAL,'PWM coverage')
    for name in ('inlet','controls','low','resolution'):edge(s[name])
    a=s['inlet']
    require(len({tuple(r[k]for k in 'profile bank kHz edge_ns VIN'.split())for r in a})==720
            and all(float(r['load_A'])==.868025775 for r in a),'base inlet grid')
    require(all(float(r['rise_margin'])<0 for r in a) and
            sum(float(r['fall_margin'])<0 for r in a)==675 and
            sum(float(r['return_rec_mV'])<0 for r in a)==90 and
            sum(float(r['first_continuous'])>.020 for r in a)==148 and
            positive(a,'return_abs_mV min_powered_V monitor_early_mV'),'unfiltered controls')
    require({float(r['MHz'])for r in s['bandwidth']}=={.1,.5,1,5,20,100,350},'probe set')
    require(all(max(float(r[k]) for k in ('pvin_ohm','tap_ohm','sense_ohm','Q121_ohm'))
                  <4.e-6 for r in s['spice']),'AC crosscheck')
    require(positive(s['enable'],'EN_operating_mV EN_absolute_mV AG_PG_abs_mV '
                'U123_supply_min_V moving_1V25_spare_mV warning_min_mV')and
                any(float(r['AG_PG_rec_mV'])<0 for r in s['enable']),'EN and return stress')
    require(all(0<=float(r['current_error_uA'])<.05 for r in s['kernel']),'pulse integral')
    for name,misses in [('transfer',0),('charger',0),('clock',48),('iso',12)]:
        demand(s[name])
        require(sum(r['conditional_screen']=='False'for r in s[name])==misses,name+' controls')
    require(all(float(r['unresolved'])==0 for r in s['transfer'])and
            all(r['conditional_screen']=='True'for r in s['iso']if int(r['tracker'])>0),
            'PWM and slew controller')
    first(s['loss'])
    warning(s['warning'],s['loss'])
    added(s)
    return s


def mutate(s):
    for name,key,value,checker in [
            ('inlet','rise_margin','1',edge),('inlet','return_abs_mV','301',edge),
            ('transfer','inclusive128_A','.931',demand),('transfer','conditional_screen','False',demand),
            ('charger','card_uF','34.476',demand),('loss','first_us','0',first),
            ('warning','tap_penalty_mV','0',lambda a:warning(a,s['loss']))]:
        q=[dict(s[name][0],**{key:value}),*s[name][1:]]
        try:checker(q)
        except ValueError:continue
        raise ValueError('accepted mutation '+key)
    for name,key,value in [('drive','load_A','.868025775'),('filter','VDD_min_spare','-1'),
               ('extra','simultaneous_extra_charge_A','-1'),('delay','design','True'),
               ('gate','EN_high','.82'),('por','specified_uA','15'),('interrupt','extension_us','-1'),
               ('preload','conservation_pA','120')]:
        i=next(j for j,x in enumerate(s[name]) if name!='gate' or x['design']=='True')
        rows=s[name].copy()
        rows[i]=dict(rows[i],**{key:value})
        try:added(dict(s,**{name:rows}))
        except ValueError:continue
        raise ValueError('accepted mutation '+key)


def main():
    require(__debug__,'enable checks')
    rebuild.pins()
    recorder.timing()
    s=electrical()
    mutate(s)
    print('Independent PWM arithmetic',sum(map(len,s.values())),'rows, 15 mutation refusals. HOLD.')


if __name__=='__main__':main()
