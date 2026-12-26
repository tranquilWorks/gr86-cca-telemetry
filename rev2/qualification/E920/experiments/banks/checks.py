"""Readback and adverse signatures without NumPy or a compiler."""
from verify import read,need,equal


def limited(r):
    return min(float(r[k]) for k in ('local_spare_uF','remote_spare_uF','socket_spare_uF'))


def limits():
    v=read('TV')
    need(len(v)==504,'replacement bounds')
    for r in v:
        a=float(r['aging'])
        old=.90*a*float(r['old_nominal_uF'])
        c=a*float(r['new_initial'])
        for k in (1,2,3,4):
            equal(c*k*float(r['local'+str(k)+'_uF'])+(4-k)*old+.1*.68*a*.6,53.)
        for k in (1,2):
            equal(c*k*float(r['remote'+str(k)+'_uF'])+(2-k)*old+6.4*.68*a*.6+
                  6.87760634*float(r['C801_factor']),38.)
        equal(c*float(r['card1_uF'])+.1*.68*a*.6,12.)
    w=read('window')
    need(len(w)==240,'window cardinality')
    for x in w:
        a,b=float(x['C153_low_nF']),float(x['C153_high_nF'])
        need(str(9.4<=a<=b<=10.6)==x['installed_band'],'station C153')
        equal(float(x['scaled_C153_min_nF'])/9.4*1.5,float(x['physical_rise_min_ms']))
    trial={x['layout']:x for x in w if x['C153_low_nF']=='9.4' and float(x['extra_uF'])==1.608
           and x['load_A']=='0.2543'}
    need(float(trial['two33']['fixed_1p5_spare_mA'])<0<float(trial['nine-six-two']['fixed_1p5_spare_mA']),
         'direct load crossing')
    late=read('late')
    need(len(late)==216,'hold count')
    index={(x['local_delta_uF'],x['remote_delta_uF'],x['after80us']):x for x in late
           if x['card_uF']=='34.788' and x['added_uF']=='0'}
    full=index['25','25','loaded_extra']
    need(float(full['source_spare_mV'])<0 and float(full['gate_spare_mV'])<0 and
         float(index['25','25','second100']['source_spare_mV'])>0,'extended hold limits')
    need(float(index['2','16','loaded_extra']['at4200_mV'])<100,'9+6 shutdown')
    r=read('reverse')
    need(len(r)==54 and min(float(x['gate_spare_mV'])for x in r)<0 and
         max(float(x['gate_spare_mV'])for x in r)>0,'extra Y demand')
    need(len(read('lower'))==288,'10 uF independent floor')


def tens():
    floor=read('ten-floors')
    need(len(floor)==1008,'model floors')
    for row in floor:
        unit=float(row['model_uF'])*float(row['age'])*.9
        equal(unit,float(row['element_uF']))
        equal(2.*unit+.1*.68*.6*float(row['age'])-12.,float(row['socket_spare_uF']))
        need((limited(row)>=0)==(float(row['required_age'])<=float(row['age'])),'age inversion')
    chosen=[r for r in floor if r['local']=='9' and r['remote']=='6' and r['age']=='0.85']
    need(len(chosen)==84 and min(map(limited,chosen))>0,'TY10 arithmetic')
    need(min(map(limited,(r for r in floor if r['local']=='9' and r['remote']=='5' and
          r['age']=='0.85')))<0 and min(map(limited,(r for r in floor if r['local']=='9' and
          r['remote']=='6' and r['age']=='0.7')))<0,'floor pressure')
    a=read('ten-returns')
    w=read('ten-steps')
    need(len(a)==137 and sum(int(r['cases']) for r in a)==5084,'TY10 AC')
    need(len(w)==48 and sum(int(r['steps']) for r in w)==2253,'TY10 wave')
    need(all(min(float(r[k]) for k in ('phase_reserve_deg','gain_reserve_dB',
             'sample_reserve','Ton_margin_us','Toff_margin_us'))>0 and
             r['misses']=='0' for r in a),'frequency controls')
    for r in a+w:
        need((limited(r)>=0)==(r['all_floors']=='True'),'capacity screen')
        need(sum(int(r[k]) for k in ('cold_misses','hot_misses'))==int(r['misses']),'thermal partition')
    for label in ('TY85','TY55','TY620','TYupper'):
        sample=[r for r in w if r['test']==label and r['kind']=='selected' and r['band']=='hf' and
            r['profile'] in ('mounted','low-R-high-L','high-RL')]
        need(len(sample)==3,'loss profiles')
        print(label,'TY10 99 signed step cases, lowest local reserve',
             round(min(min(float(x[k])for k in ('low_mV','high_mV')) for x in sample),5),'mV')
    x=read('ten-sockets')
    need([float(r['C803_bank_uF'])for r in x[:4]]==[8.,12.,34.788,54.632] and
         len(x)==12 and x[-1]['test']=='K620five' and all(int(r['steps'])==33 for r in x),'socket retention')
    rows=read('ten-start')
    need(len(rows)==272 and all(r['id']=='T'+str(i) for i,r in enumerate(rows,1)),'ten-start')
    upper=[r for r in rows if r['group']=='upper']
    need(len(upper)==128 and all(float(r['total_uF'])==263.08 for r in upper),'TY10 upper envelope')
    for r in rows:
        need(float(r['C153_nF']) in (9.4,10.6),'installed C153 unchanged')
        need(float(r['peak_A'])>=float(r['hs_pos_A'])>=float(r['hs_A'])>0,'HS envelope')
        checks=('upper_guard_mV','lower_after_mV','reset_acquire_mV','FB_max_spare_pct',
                'PG_hold_pct','peak_spare_A','old_reverse_A','fixed_reverse_A',
                'negative_guard_mV','mean_floor_mV')
        need((min(float(r[k]) for k in checks)>0 and not(float(r['late_clamps'])+
               float(r['limit_hits'])))==(r['screen']=='True'),'startup readback')
    print('TY10 263.08 uF switched startup',sum(r['screen']=='True' for r in upper),'/128')


def check():
    limits()
    tens()
    mixed()


def mixed():
    q=read('mixed-floors')
    need(len(q)==336,'mixed floors')
    for r in q:
        a,b,l=map(float,(r['C10_uF'],r['C22_uF'],r['life']))
        near=7.*a+b+.1*.68*.6*l
        far=6.*a+6.4*.68*.6*l
        card=2.*a+.1*.68*.6*l
        extra=6.87760634*float(r['k801'])
        equal(near-53.,float(r['local_spare_uF']))
        equal(far+extra-38.,float(r['remote_spare_uF']))
        equal(card-12.,float(r['socket_spare_uF']))
        equal(max(53./near,(38.-extra)/far,12./card)*l,float(r['required_age']))
        equal((a-float(r['C10_min_uF']))*7.,near-53.)
        equal(b-float(r['C22_min_uF']),near-53.)
    need(min(limited(r) for r in q if r['life']=='0.85')>0 and
         min(limited(r) for r in q if r['life']=='0.7')<0,'mixed floor crossing')
    a=read('mixed-returns')
    w=read('mixed-steps')
    need(len(a)==106 and sum(int(r['cases'])for r in a)==4204,'mixed AC')
    need(len(w)==32 and sum(int(r['steps'])for r in w)==29*33+3*256,'mixed dynamics')
    for r in a+w:
        local=list(map(int,r['local_sites'].split()))
        c=float(r['unit_uF'])
        bypass=.156 if c==15.6 else .0408*float(r['age'])
        need(sum(local)==8 and local[2]==1 and r['C157']=='MCAST32MSB7226KPNA01','C157')
        equal(float(r['local_uF']),7.*c+float(r['C157_uF'])+bypass)
        need((limited(r)>=0)==(r['all_floors']=='True'),'mixed bank')
        need(int(r['cold_misses'])+int(r['hot_misses'])==int(r['misses']),'mixed split')
    need(all(r['misses']=='0' and min(float(r[k])for k in ('phase_reserve_deg','gain_reserve_dB',
             'Ton_margin_us','Toff_margin_us'))>0 for r in a),'mixed loop')
    start=read('mixed-start')
    need(len(start)==80 and len({r['stimulus']for r in start})==80,'mixed launches')
    for r in start:
        need(float(r['C153_nF']) in (9.4,10.6),'same C153')
        if r['group']=='mixedUpper':
            equal(float(r['total_uF']),266.20)
        need(float(r['peak_A'])>=float(r['hs_pos_A'])>=float(r['hs_A'])>0,'mixed HS')
        fields=('upper_guard_mV','lower_after_mV','reset_acquire_mV','FB_max_spare_pct',
                'PG_hold_pct','peak_spare_A','old_reverse_A','fixed_reverse_A',
                'negative_guard_mV','mean_floor_mV')
        need((min(float(r[k]) for k in fields)>0 and not(float(r['late_clamps'])+
               float(r['limit_hits'])))==(r['screen']=='True'),'mixed startup')
    for name in ('mixed','outer','long','mixedUpper'):
        rows=[r for r in w if r['test']==name]
        print('Mixed 7+1/6/2',name,'step minimum',
              round(min(min(float(r[k])for k in ('low_mV','high_mV'))for r in rows),5),'mV')



def joint(path):
    """Use the raw spectral reactance again, without the full simulation."""
    from csv import DictReader
    from math import pi,exp,log
    from verify import E
    v={}
    with (E/'auxiliary'/'bank-life-HOLD.csv').open() as f:
        u={float(r['C801_uF'])for r in DictReader(f) if
          r['years']=='10' and r['reference_h']=='1' and r['bias801']=='1'}
    need(u=={6.87760634},'C801 charge reference')
    for src,qty in (('ten',819),('bias',1729)):
        with (path/(src+'-HOLD.csv')).open() as f:
            rows=list(DictReader(f))
        need(len(rows)==qty,'joint inputs')
        for r in rows:
            k=r['MPN'],int(r['degC']),float(r['V']),int(r['Hz'])
            need(k not in v and r['status']=='HOLD','spectral point')
            x=float(r['X_mOhm'])
            v[k]=None
            if k[-1]<=100000:
                need(x<0.,'capacitive point')
                v[k]=-1e9/(2.*pi*x*k[-1])
                equal(v[k],float(r['series_uF']),1e-6)
    for r in read('mixed-floors'):
        c=(int(r['temp_C']),float(r['V']),int(r['Hz']))
        for p,key in (('MCAST32MSB7106KPNA01','C10_uF'),('MCAST32MSB7226KPNA01','C22_uF')):
            equal(v[(p,*c)]*.9*float(r['life']),float(r[key]))
    for r in read('ten-floors'):
        equal(v['MCAST32MSB7106KPNA01',int(r['temp_C']),float(r['rail_V']),int(r['hz'])],
              float(r['model_uF']))
    for r in read('window'):
        extra=float(r['extra_uF'])
        c=233.392+1.56*(float(r['logic_marked_uF'])-132.)+extra
        equal(float(r['logic_uF']),c)
        current=.1005+(float(r['load_A'])+c*.00346/1.5)*3.46/3.64
        equal((.930-current)*1000.,float(r['fixed_1p5_spare_mA']))
        equal(34.788-float(r['card_uF']),float(r['card_spare_uF']))
    for r in read('late'):
        v0=3.46*float(r['w1'])
        q=float(r['tau_ms'])
        v1=float(r['steady_mV'])*.001
        equal((v0*exp(-3.905/q)+v1)*1000,float(r['at4200_mV']))
        for n in (100,300):
            equal(.295+q*log(v0/(n*.001-v1)),float(r['ms_'+str(n)]))
    rows=[r for r in read('late')if r['local_delta_uF']=='4' and r['remote_delta_uF']=='16'
          and r['added_uF']=='1.608' and r['after80us']=='loaded_extra']
    need(len(rows)==3,'mixed release envelopes')
    for r in rows:
        need(float(r['ms_300'])<4.2 and
             (float(r['ms_100'])<4.2)==(float(r['card_uF'])<=34.788),'mixed release')
    print('HOLD. Raw terminal charge, 266.2 uF active load and split release limits checked.')



def thermal(path):
    import bank_heat
    a=read('bank-heat')
    need(len(a)==1800,'thermal scope')
    for v,q in zip(a,bank_heat.records(path),strict=True):
        for key,value in q.items():
            need((format(value,'.10g')if isinstance(value,float)else str(value))==v[key],
                 'thermal arithmetic')
    w=[r for r in a if r['bank']=='mixed' and r['socket_uF']=='34.788' and
       r['extra_uA']=='1490.5' and r['coil_A']=='5.3' and r['overlap_us']=='150']
    g=[r for r in w if r['film_W_m2K']=='20']
    need(len(g)==3 and all(float(r['max_Zth_K_W'])>0 and
        float(r['excess_over_issued_mJ'])>0 for r in g),'pulse')
    need(len(w)==15 and min(float(r['max_Zth_K_W'])for r in w)<0,'weak cooling')

