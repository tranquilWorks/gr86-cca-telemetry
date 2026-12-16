"""Synthetic station, phase and sealed traveler under two host time zones."""
import contextlib
import csv
import datetime as dt
import io
import json
import os
from pathlib import Path
import runpy
import sys
import tempfile
import time
from unittest.mock import patch
from zoneinfo import ZoneInfo

from inspect_run import inspect
from calibrate import Simulation, run, audit, IMAGE
import phase
from phase_test import proof_for
from pressure_test import encode
from retest_test import receipt
import utc_time as utc

HERE=Path(__file__).parent
MIDNIGHT=utc.parse('2026-12-17T00:00:00Z')
TICK=dt.timedelta(microseconds=1)


class Clock(dt.datetime):
    at=MIDNIGHT

    @classmethod
    def now(cls,tz=None):
        return cls.at.astimezone(tz) if tz else cls.fromtimestamp(cls.at.timestamp())


class PhysicalPath(Simulation):
    """Exercise the physical clock branch with a software adapter only."""
    simulated=False
    due='2026-12-18'
    change=None
    starts=0

    def metadata(self):
        m=super().metadata()
        m['instruments']['DAC']['due']=self.due
        return m

    def power_on(self):
        self.starts+=1
        super().power_on()

    def observe(self):
        if self.change=='reading' and self.t>100000:
            Clock.at=MIDNIGHT
        return super().observe()

    def off(self):
        if self.powered and self.change=='shutdown':
            Clock.at=MIDNIGHT
        super().off()


def rejected(reason,fn,*args,**kwargs):
    try:fn(*args,**kwargs)
    except ValueError as exc:assert reason in str(exc),(reason,exc)
    else:raise AssertionError('admitted '+reason)


def sweep(at,*,due='2026-12-18',change=None,reason=None):
    Clock.at=at
    f=PhysicalPath()
    f.due=due
    f.change=change
    s={}
    try:
        run(f.device,f,s,True,serial='EXAMPLE',nonces=iter(f'{i:016X}' for i in range(1,24)))
    except ValueError as exc:
        assert reason and reason in str(exc) and s['verdict']=='abort',exc
        if reason=='instrument date':assert not f.starts
    else:
        assert not reason and s['verdict']=='electrical sweep only'
    assert f.is_off() and s['outputs_off'] and s['date']==at.date().isoformat()
    assert s['started_utc']==utc.stamp(at) and s['finished_utc']==utc.stamp(Clock.at)
    return json.loads(json.dumps(s))


def seal(station,failed=False):
    """Use the real CLI module without exposing a clock override to operators."""
    with tempfile.TemporaryDirectory() as tmp:
        folder=Path(tmp)/'stop'
        def traveler(*args):
            with patch.object(sys,'argv',['traveler.py',str(folder),*args]),contextlib.redirect_stdout(io.StringIO()):
                runpy.run_path(str(HERE/'traveler.py'),run_name='__main__')
        traveler('--start','LOT',station['serial'],folder.name)
        meta=json.loads((folder/'draft.json').read_bytes())
        meta.update(utc_date=station['date'],operator='example',unit=station['unit'],
                    instrument_record='instruments',media='SD',harness='loom')
        for k in ('assembly','instruments','station','power_cycle'):
            meta['artifacts'][k]['file']=k
            (folder/k).write_text(json.dumps(station) if k=='station' else 'test '+k)
        with (folder/'record.csv').open() as stream:
            rows=list(csv.DictReader(stream))
        r=next(v for v in rows if v['test_id']=='I05')
        r.update(receipt(meta,'I05'),result='FAIL' if failed else 'PASS',measured=station['verdict'],
                 scope='sweep',evidence='station power_cycle')
        r['captured_utc']=utc.stamp(utc.parse(station['finished_utc'])+TICK)
        meta['artifacts']['station']['acquisition_id']=r['acquisition_id']
        if not failed:
            next(v for v in rows if v['test_id']=='A01').update(result='BLOCKED',scope='fixture',evidence='assembly')
            ctx=phase.identity(folder/'station',station,meta,'installed')
            wrong=dict(meta,utc_date='2026-12-16')
            rejected('phase station identity',phase.identity,folder/'station',station,wrong,'installed')
            assert ctx['utc_date']=='2026-12-17'
        (folder/'record.csv').write_text(encode(rows))
        (folder/'draft.json').write_text(json.dumps(meta))
        stop=('FAIL','I05') if failed else ('BLOCKED','A01')
        Clock.at+=dt.timedelta(seconds=1)
        traveler('--partial',*stop,'--reason','synthetic stop')
        result=inspect(folder)
        assert result['status']==stop[0] and result['last_completed']=='I05' and not result['automatic_release']
        assert json.loads((folder/'station').read_bytes())==station


def exercise(extra):
    day=MIDNIGHT.date()
    due=day.isoformat()
    if not extra:
        at=MIDNIGHT+dt.timedelta(minutes=90)
        assert at.astimezone(ZoneInfo('America/Phoenix')).isoformat()=='2026-12-16T18:30:00-07:00'
        report=sweep(at)
        audit(report,day)
        rejected('UTC date',audit,report,day-dt.timedelta(days=1))
        seal(report)
        before=sweep(MIDNIGHT-TICK,due=due)
        audit(before,day-dt.timedelta(days=1))
        for when in (MIDNIGHT,MIDNIGHT+TICK):
            sweep(when,due=due,reason='instrument date')
            audit(sweep(when),day)
        rollover=sweep(MIDNIGHT-TICK,change='reading',due=due,reason='UTC rollover')
        assert rollover['readings'] and rollover['clock_fault_utc']==utc.stamp(MIDNIGHT)
        seal(rollover,True)
        Clock.at=at-TICK
        rejected('future UTC',audit,report,day)
        return report
    # The last poll can precede midnight even though shutdown does not.
    aborted=sweep(MIDNIGHT-TICK,change='shutdown',reason='UTC rollover')
    assert aborted['readings'] and aborted['finished_utc']==utc.stamp(MIDNIGHT)
    seal(aborted,True)
    Clock.at=MIDNIGHT+dt.timedelta(hours=9)
    f=PhysicalPath()
    rejected('physical clock override',run,f.device,f,{},True,'EXAMPLE',audit_date=day)
    assert f.is_off() and f.starts==0
    sim=Simulation()
    example={}
    run(sim.device,sim,example,True)
    assert example['date']=='2026-12-14'
    historical={}
    run(sim.device,Simulation(),historical,True,audit_date=day-dt.timedelta(days=6))
    assert historical['date']=='2026-12-11'
    s=sweep(MIDNIGHT)
    Clock.at=MIDNIGHT+dt.timedelta(hours=10)
    audit(s,day)
    with tempfile.TemporaryDirectory() as tmp:
        folder=Path(tmp)
        (folder/'station').write_text(json.dumps(s))
        meta=dict(lot='LOT',run_id=folder.name,serial='EXAMPLE',unit=s['unit'],utc_date=due,
                  harness='H',media='SD',logger_sha=IMAGE)
        proof=json.loads(proof_for(folder,meta,'installed',3))
        ctx=proof['context']
        assert phase.validate(proof,ctx,s)=='0000000000000003'
        proof['finish']['finished_utc']='2026-12-18T00:00:00.000000Z'
        rejected('future UTC',phase.validate,proof,ctx,s)
        Clock.at+=dt.timedelta(days=1)
        rejected('phase UTC order or rollover',phase.validate,proof,ctx,s)
        s['readings'][0]['captured_utc']=utc.stamp(MIDNIGHT+TICK)
        rejected('station UTC reading order',audit,s,day)
    return aborted


def checks(extra=False):
    observations=[]
    try:
        for zone in ('UTC','America/Phoenix'):
            with patch.dict(os.environ,TZ=zone),patch.object(dt,'datetime',Clock):
                time.tzset()
                Clock.at=MIDNIGHT+dt.timedelta(minutes=90)
                assert dt.datetime.now().hour==(1 if zone=='UTC' else 18)
                observations.append(exercise(extra))
    finally:
        time.tzset()
    assert observations[0]==observations[1]
    if extra:
        print('E910 | UTC last guard before midnight, shutdown at midnight | ABORT | retained full sweep')
        print('E910 | UTC physical override, future phase, rollover phase and out-of-range reading | REJECT')
        print('E910 | UTC deterministic simulation and explicit historical date | PASS')
    else:
        print('E910 | UTC Phoenix 2026-12-16 18:30 = 2026-12-17 01:30Z | PASS | same station, phase and traveler date')
        print('E910 | UTC certificate due 17th, midnight -1 / 0 / +1 us | PASS / REJECT / REJECT')
        print('E910 | UTC future report rejected and rollover shutdown retained | FAIL | sealed I05 stop')


if __name__=='__main__':
    checks('--challenge' in sys.argv)
