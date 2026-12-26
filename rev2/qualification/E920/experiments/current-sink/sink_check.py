"""Read-only U801 control comparison and independent, conditional circuit arithmetic."""
import argparse
import csv
from hashlib import sha256
from itertools import product
import math
from pathlib import Path

HERE=Path(__file__).resolve().parent
PINS={
    'replay.py':'4c2eb289ce66af98c94711429a10a6cfe98e253c1b424500d9bd6d8f86c57372',
    'law.py':'481f3869b9e44a79e36c922ad5e31fc056bec4df9a35960456c6850ba9fed955',
    'device.inc':'1d17f2f905284023b27d29b5ab9714154accc1bd4b48e3d79934dde4d9e3e4fc',
    'pulse-HOLD.csv':'ee99a760e6961117e3dca6d8218859172dc6e5f88eceacd7b1cd46d0e9ad7919'}
# C at socket (uF), switch (mohm before the eight-branch allowance), host edge (us).
SERIES={'lowR':(34.788,90,.09),'highR':(34.788,200,.09),'s510':(8.16,200,.10),
        'installed':(12.62458478,200,.10),'fixture90':(8.16,200,.09),'fixture110':(8.16,200,.11)}
PAIR=('lowR','highR')
SIMPLE=('off','ideal','aligned')
DRIVERS=('365','lead','320','early','late')

def lines(path):
    with path.open(newline='') as stream:
        return list(csv.DictReader(stream))

def close(x,y):
    return math.isclose(float(x),float(y),rel_tol=1e-8,abs_tol=1e-6)

def check(root):
    for name,pin in PINS.items():
        assert sha256((HERE/name).read_bytes()).hexdigest()==pin, name
    previous={}
    for n in (8,17):
        data=lines(root/f'experiments/ballast/survey{n}-HOLD.csv')
        assert len(set(row['id'] for row in data))==len(data)
        previous.update((row['id'],row) for row in data)
    expected={(n,s,v,d) for n,s,v,d in product((8,17),SERIES,SIMPLE+DRIVERS,(10,5))
              if (s in PAIR or v not in ('320','early','late'))
              and (d==10 or s in PAIR and v in ('365','lead'))}
    rows={}
    preserved=0
    for line in lines(HERE/'pulse-HOLD.csv'):
        n,s,v,d=int(line['branches']),line['series'],line['variant'],int(line['dt_ns'])
        expected.remove((n,s,v,d))
        assert line['status']=='HOLD' and line['samples']=='27'
        assert line['sequence']=='host only' and line['hold_us']=='1250'
        if s in ('s510',*PAIR) and v in ('off','ideal'):
            prior=previous[line['id']]
            assert prior['command']==line['original_cmd']
            for k in prior.keys() & line.keys():
                assert prior[k]==line[k] or close(prior[k],line[k]),(line['id'],k)
            preserved+=1
        fields=list(line)
        q={k:float(line[k]) for k in fields[fields.index('quiet_drop_mV'):]
           if line[k] not in ('HOLD','True','False')}
        assert all(map(math.isfinite,q.values()))
        rows[n,s,v,d]=q
        cap,sw,edge=SERIES[s]
        assert close(line['socket_uF'],cap) and close(line['slew_us'],edge)
        assert close(line['U801_mOhm'],sw+6.5*(n==8))
        assert close(line['setpoint_mA'],183.67 if s in ('s510','installed') else 185.5067)
        assert close(line['step_fraction'],1. if s=='s510' else 1.01)
        assert close(q['spare_mA'],244-max(q['peak_feed_mA'],-q['trough_mA']))
        assert close(q['spare_mV'],50-q['max_abs_mV'])
        assert close(q['port_mV'],1e3*min(q['card_min_V']-3.005,q['host_min_V']-3.005,
                                         3.455-q['card_max_V'],3.455-q['host_max_V']))
        assert close(q['earliest_rail_mV'],1e3*(q['host_min_V']-3.11605))
        assert close(q['sink430_spare_mA'],430-1e3*q['sink_A'])
        for k,bad in [('missed_feed',q['spare_mA']<0),('missed_gap',q['spare_mV']<0),
                      ('pre10_bad',q['pre10_max_mA']>244 or q['pre10_max_mV']>50),
                      ('socket25_bad',q['feed25_mA']>244 or q['diff25_mV']>50)]:
            assert line[k]==str(bad)
        if v in DRIVERS:
            assert q['feed25_mA']>244 and q['first_fault_ns']<=25110
            assert close(q['bias_B_peak_mA'],q['drive_peak_mA']+.0035+(1.70 if v=='320' else 5.30))
            assert close(q['plus5V_spare_at871181_mA'],58.819-q['bias_B_peak_mA'])
            assert q['peak_R_W']>1.2 and q['peak_Q_W']>.30
            if s=='lowR':
                assert q['first_fault_ns']<q['onset_ns'] and q['pre10_max_mA']>244
        elif v!='off':
            assert min(q['spare_mA'],q['spare_mV'])>0
    assert not expected and preserved==12 and len(rows)==80
    assert sum(q['spare_mA']<0 for (_,_,v,_),q in rows.items() if v=='off')==6
    for n in (8,17):
        assert rows[n,'s510','off',10]['spare_mA']>0>rows[n,'s510','365',10]['spare_mA']
        assert rows[n,'s510','off',10]['spare_mV']>0>rows[n,'s510','365',10]['spare_mV']
        assert rows[n,'installed','365',10]['feed25_mA']>rows[n,'installed','off',10]['feed25_mA']>244
    pairs=[(q,rows[n,s,v,10]) for (n,s,v,d),q in rows.items() if d==5]
    assert len(pairs)==8
    for k,limit in [('peak_feed_mA',.045),('max_abs_mV',.009),('feed25_mA',.095),
                    ('diff25_mV',.007),('first_fault_ns',5.01),('onset_ns',5.01)]:
        assert max(abs(a[k]-b[k]) for a,b in pairs)<limit,k
    print('80 rows, 12 survey matches, 8 step refinements, 44/44 finite-drive 25 us current misses. HOLD')

def circuit():
    # Quasistatic voltages use V, us and ohms. Uncertainty trials are assumptions.
    def threshold(v,r1=1,r2=18,r3=1580):
        return v/(1+r3/r1+r3/r2)
    t=threshold(5.)
    nf=1+18+18/1580
    g=nf/.20
    epsilon=(.9875,1.0125)
    offsets=[threshold(v,x,18*y,1580*z) for v,x,y,z in product((4.65,5.10),epsilon,epsilon,epsilon)]
    adverse=(230+125+35)*1e-6
    print(f'NF {nf:.6f}, {t*1000:.6f} mV, {g:.6f} S, assumed threshold {(min(offsets)-adverse)*1000:.5f}..{(max(offsets)+adverse)*1000:.5f} mV')
    # Vbe, feedback, source current and clipping ignored except for a static 10 mA requirement.
    drive=.72+.026*math.log(.0101/.4001)+.20*.010*(1+1/300)+120*.010/300
    print('Constant +2 mV error, .020 V initial, static 10 mA command requires '
          f'{drive:.5f} V, simple 50/20 MHz integration times '
          +'/'.join(f'{(drive-.02)/(2*math.pi*f*.002):.5f}' for f in (50,20))+' us')
    # Transfer V(s)/Vin(s) = s*h / (1 + (h+l+r)*s + h*l*s^2).
    h,l,r=2.2*4.7,.120,.120*2.2
    m=h+l+r
    root=math.sqrt(m*m-4*h*l)
    a,b=(m+root)/2,(m-root)/2
    time=math.log(a/b)/(1/b-1/a)
    step=3.46*h*(math.exp(-time/a)-math.exp(-time/b))/(a-b)
    def ramp(us):
        return 3.46*h*(a*(1-math.exp(-us/a))-b*(1-math.exp(-us/b)))/((a-b)*us)
    print(f'3.46 V linear edges at 2477.27,11834.1,100 us yield '
          +', '.join(f'{ramp(u)*1e3:.4f}' for u in (2477.27,11834.1,100))+
          f' mV. Ideal edge magnitude {step:.5f} V at {time:.5f} us')
    assert ramp(2477.27)>t+.43/g and ramp(11834.1)>t and ramp(100)>.30 and step>3
    # White input + resistors at 125 C projected through an assumed equivalent bandwidth.
    density=math.sqrt((4.5e-9)**2+4*1.380649e-23*398.15*(3200+18000/nf))
    vrms=density*math.sqrt(math.pi/2*50e6/nf)
    print(f'Assumed white density {density*1e9:.4f} nV/rtHz, {vrms*1e6:.3f} uV RMS, 6x equivalent {6*vrms*g*1e3:.4f} mA')

def main():
    if not __debug__:raise SystemExit('assertions required')
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,default=HERE.parents[1])
    check(parser.parse_args().root)
    circuit()

if __name__=='__main__':main()
