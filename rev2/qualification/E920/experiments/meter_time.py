"""Offline fixture scheduling and absolute uncertainty headroom.

Exercise staged CAL with the selected 256 analog source. Change only the
simulated elapsed time and metadata. No port, meter or DUT is connected.
"""
import argparse
import csv
from decimal import Decimal as D
from fractions import Fraction as F
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from types import SimpleNamespace

from fit_headroom import meter, render

HERE=Path(__file__).resolve().parent
TARGET=50


def budgets():
    # Reading + range terms on 10 V. 3458A incl. factory traceability,
    # first reading settling and separately reserved output resolution.
    for model,interval,ppm,fixed in [
            ('34470A','24h','8','2'), ('3458A','24h','0.5','0.05'),
            ('3458A','90d','4.1','0.05'),('3458A','1y','8','0.05'),
            ('3458A-002','90d','2.6','0.05'),('3458A-002','1y','4','0.05')]:
        for voltage in ['4.7','5.1','5.25']:
            v=D(voltage)
            core=D(ppm)*v+10*D(fixed)
            # The 34470A case is a lower bound. Base meter alone excludes it.
            if model=='34470A':
                extras={}
                assert core>TARGET
            else:
                extras=dict(factory_uV=2*v,step_uV=D('5.25'),
                            digit_uV=D('0.05'),format_uV=D('0.50'),
                            loading_uV=D('0.545'))
            spare=TARGET-core-sum(extras.values())
            yield dict(instrument=model,interval=interval,V=v,
                       meter_uV=core,**{k:extras.get(k,'') for k in
                            ('factory_uV','step_uV','digit_uV','format_uV','loading_uV')},
                       unallocated_uV=spare,status='HOLD')


def cycle(a,lib,hz,plc,serial,extra):
    # Nominal rate model, 60 Hz, AZERO on per 3458A table.
    # The 50 Hz table factor is rounded down. No guaranteed latency.
    rate={100:F(18,60),10:F(3),1:F(294,10)}[plc]
    if hz==50:
        rate*=F(833,1000)
    pair=(1+serial)/rate
    # A per-pair interface, per-setting contact, command, baseline and
    # reboot hypothesis. A separate supervisor must handle the watchdog.
    class Timed(a.Fixture):
        elapsed=F()
        pairs=0
        changes=0
        def metadata(self):
            return dict(super().metadata(),range_V=10,uncertainty_V=TARGET/1.e6)
        def baseline(self):
            self.elapsed+=1/rate
            return super().baseline()
        def set(self,sig,mode):
            self.elapsed+=F(100,1000)
            self.changes+=1
            super().set(sig,mode)
        def command(self,s):
            self.elapsed+=F(40,1000)
            return super().command(s)
        def observe(self):
            self.elapsed+=pair+F(extra,1000)
            self.pairs+=1
            return super().observe()
        def reboot(self):
            self.elapsed+=5
            return super().reboot()
    f=Timed(lib,5.,1)
    record={}
    result='sweep'
    with patch.object(a.cal,'time',SimpleNamespace(monotonic=lambda:float(f.elapsed))):
        try:
            a.cal.run(f.device,f,record,True,
                      nonces=iter(f'{i:016X}' for i in range(1,32)))
        except ValueError as e:
            assert 'timeout' in str(e),str(e)
            result='timeout'
    assert f.is_off() and record['outputs_off'] and record['open_after_shutdown']
    assert (record['verdict']=='electrical sweep only')==(result=='sweep')
    writes=sum(cmd.startswith('CAL VERIFY ') for cmd,_ in record['commands'])
    assert (f.elapsed<180)==(result=='sweep')
    if result=='sweep':
        assert writes==2 and f.repeated and f.changes==72 and f.pairs==216
    return dict(Hz=hz,NPLC=plc,conversion='serial' if serial else 'concurrent',
                overhead_ms=extra,settings=f.changes,pairs=f.pairs,
                pair_read_ms=f'{1000*float(pair):.4f}',commands=len(record['commands']),
                verifies=writes,restarted=int(f.repeated),seconds=f'{float(f.elapsed):.6f}',
                time_left_s=f'{180-float(f.elapsed):.6f}',outcome=result,off=1,status='HOLD')


def trials():
    with TemporaryDirectory() as td:
        a,lib=meter.prepare(Path(td))
        for c in product((50,60),(1,10,100),(0,1),(25,300,375)):
            yield cycle(a,lib,*c)


def check():
    with (HERE/'meter-time-HOLD.csv').open() as fd:
        data=list(csv.DictReader(fd))
    assert len(data)==36
    for row in data:
        assert row['off']=='1' and row['status']=='HOLD'
        if row['NPLC']=='100':
            assert row['outcome']=='timeout' and row['verifies']=='0'
        if row['NPLC']=='10' and row['conversion']=='concurrent' and row['overhead_ms']=='25':
            assert row['outcome']=='sweep' and row['pairs']=='216'
        if row['NPLC']=='10' and row['conversion']=='serial':
            expected='sweep' if row['Hz']=='60' and row['overhead_ms']=='25' else 'timeout'
            assert row['outcome']==expected
    assert any(r['verifies']=='2' and r['outcome']=='timeout' for r in data)
    assert any(r['NPLC']=='10' and r['outcome']=='timeout' and
               r['conversion']=='concurrent' for r in data)
    print('Meter timing and accuracy',len(data),'runs',
          sum(r['outcome']=='timeout' for r in data),'deadline controls. HOLD')


if __name__=='__main__':
    assert __debug__
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--simulate',action='store_true')
    args=ap.parse_args()
    assert render(budgets()).encode()==(HERE/'meter-budget-HOLD.csv').read_bytes()
    if args.simulate:
        assert render(trials()).encode()==(HERE/'meter-time-HOLD.csv').read_bytes()
    check()
