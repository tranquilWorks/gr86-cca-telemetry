"""Check E923 XML and C407 reserve. Usage: python3 c407.py native.xml [--write]"""
from pathlib import Path
from itertools import product
from xml.etree import ElementTree as ET
import csv,io,math,os,re,subprocess,sys,tempfile
if not __debug__:raise ValueError('enable assertions')
tree=ET.parse(sys.argv[1])
def check():
    nets={n.get('name'):{p.get('ref')+'.'+p.get('pin') for p in n} for n in tree.findall('nets/net')}
    mpn={c.get('ref'):c.findtext("fields/field[@name='MPN']") for c in tree.findall('components/comp')}
    for n,s in [('GPS_STORE','C407.1 R413.2 R412.1'),('VBACKUP','C406.1 R412.2 U401.4'),
                ('GPS_CHARGE_3V6','R413.1 R414.1 C409.1 U405.5'),('GPS_VIN','R401.2 C401.1 C408.1 U405.1 U403.6')]:
        assert nets[n]==set(s.split()),n
    assert 'U405.3' in nets['CORE_RAILS_GOOD'] and 'R401.1' in nets['PRE_BUS']
    assert set('C407.2 C406.2 C409.2 R414.2 U405.2 U401.3 U401.8 U401.12 U401.19'.split())<=nets['GND']
    for r,m in zip('U405 U401 C407 R413 R412 R414 C406 C409 R401'.split(),
                   'TPS70936QDBVRQ1 PA1616D PHV-5R4V474-R RC1206FR-07180RL CRCW0603330RFKEA TNPW08051M00BEEA GCM188R71H104KA57D CS2012X7R475K250NRE CRCW06034R70FKEAHP'.split()):
        assert mpn[r]==m,(r,mpn[r])
check()
lo=.47*.9*.7
hi=.47*1.3*1.3
def outage(c,rx=45,leak=150,par=10,on=298,start=0,v=3.42,r=189,e=.8,t=1800.025):
    # E921 analytic lower bound. All sinks derate the feed even during charge.
    i=(rx+leak+par)*1e-6
    end=start+(v-i*(r+e)-start)*(-math.expm1(-on/(c*(r+e))))
    rem=end-i*t/c
    return rem-i*e-rx*340.89e-6,rem,end

# Non-ideal discharger separate from analytic bound. The regulated-on model
# presupposes loaded VOUT, not valid during dropout or current limiting.
def spice(rows):
    deck=['E923 backup and rejoin • TPS70936QDBVRQ1 envelope',
          'Vlow rail 0 3.42','Vhi high 0 3.78',
          'Von sw 0 PWL(0 1 298 1 298.000001 0 2101 0)',
          'Vback re 0 PWL(0 0 2098.025 0 2098.025001 1 2101 1)',
          '.model contact sw(Ron=0.01 Roff=1e14 Vt=.5 Vh=.01)',
          '.options reltol=1e-7 abstol=1e-12 method=gear']
    for i,(c,rx,leak,drain) in enumerate(rows):
        # 990k + 6u below 10uA at 3.78V. 26u stresses partial bias.
        deck.extend([f'S{i} rail a{i} sw 0 contact',f'Sr{i} high a{i} re 0 contact',
            f'C409_{i} a{i} 0 7.332u ic=0',f'R414_{i} a{i} 0 990k',f'Ioff{i} a{i} 0 {drain}u',
            f'R413_{i} a{i} s{i} 189',f'R412_{i} s{i} p{i} 340.89',
            f'C406_{i} p{i} 0 .156u ic=0',f'Ir{i} p{i} 0 {rx}u',f'Resr{i} s{i} c{i} .8',
            f'C407_{i} c{i} 0 {c} ic=0',f'Ipack{i} c{i} 0 {leak}u',
            f'.meas tran v{i} find v(p{i}) at=2098.025',
            f'.meas tran m{i} min v(p{i}) from=298 to=2100',
            f'.meas tran a{i} max v(p{i}) from=298 to=2100',
            f'.meas tran b{i} find v(p{i}) at=2100'])
    deck+=['.tran .1 2100 0 .1 uic','.end','']
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp)/'ret.cir';p.write_text('\n'.join(deck))
        r=subprocess.run([os.getenv('NGSPICE','ngspice'),'-n','-b',p],cwd=tmp,capture_output=True,text=True,check=True)
        assert not re.search('aborted|failed|fatal',r.stdout+r.stderr,re.I),r.stderr[-350:]
        res={k:float(v) for k,v in re.findall(r'^([vmab]\d+)\s*=\s*([0-9.e+-]+)',r.stdout,re.M)}
        assert len(res)==4*len(rows)
        return res

# Concavity in 1/C gives the worst charge-discharge minimum at an endpoint.
rows=list(product((lo,hi),(18,45,55),(13,150,165),(6,)))+[(lo,45,150,26),(hi,45,150,26)]
r=spice(rows)
s=io.StringIO()
w=csv.writer(s,lineterminator='\n')
w.writerow('C_F receiver_uA pack_uA board_limit_uA in_budget lower_V spice_end_V spice_min_V spice_max_V spice_rejoin_V lower_margin_mV'.split())
for j,(cap,rx,pack,drain) in enumerate(rows):
    lower=outage(cap,rx,pack,drain+4)[0]
    end,bot,top,back=[r[k+str(j)] for k in 'vmab']
    yes=rx<=45 and pack<=150 and drain<=6
    assert lower<=bot<=end+2e-6 and top<=3.78 and back>end,(j,lower,bot,end,back)
    if yes:assert lower>=2.05
    w.writerow([round(cap,4),rx,pack,drain+4,int(yes)]+[f'{k:.7f}' for k in (lower,end,bot,top,back,(lower-2.05)*1e3)])
assert r['m5']<2.05 and r['m4']>2.05 and r['m18']<2.05
f=Path(__file__).with_name('backup.csv')
if sys.argv[2:]==['--write']:f.write_text(s.getvalue())
else:assert f.read_text()==s.getvalue()
# A short restart cannot promise another full hold interval.
for c in (lo,.423,.47,.611,hi):
    pin,v,end=outage(c)
    def need(start):
        a,b=0.,298.
        for _ in range(48):
            t=(a+b)/2
            if outage(c,on=t,start=start)[0]<2.05:a=t
            else:b=t
        return b
    print('C start off need second_60s need_again',*(round(z,6) for z in (c,end,pin,need(0),outage(c,start=v,on=58)[0],need(v))))
    assert outage(c,start=v,on=298)[0]>=2.05
assert 2.1025<outage(lo)[0]<2.1026 and outage(lo,on=218)[0]<2.05<outage(lo,on=219)[0]
assert outage(lo,leak=158.37)[0]>2.05>outage(lo,leak=158.39)[0]
assert outage(lo,rx=52)[0]>2.05>outage(lo,rx=53)[0]
print('20 ngspice bounds and restart checks complete')
