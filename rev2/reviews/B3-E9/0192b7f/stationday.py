"""Synthetic station adapter only. Run from E9 with PYTHONPATH=station:bench/first-article."""
import datetime as dt, tempfile, json, types
from zoneinfo import ZoneInfo
from pathlib import Path
import calibrate, phase
instant=dt.datetime(2026,12,17,1,30,tzinfo=dt.timezone.utc)
local=instant.astimezone(ZoneInfo("America/Phoenix"))
class LocalDay(dt.date):
    @classmethod
    def today(cls):return local.date()
calibrate.dt=types.SimpleNamespace(date=LocalDay,datetime=dt.datetime,timezone=dt.timezone)
class SimulatedAdapter(calibrate.Simulation):
    simulated=False # run station's physical timestamp logic on a synthetic fixture
a=SimulatedAdapter()
s={}
calibrate.run(a.device,a,s,True,serial='EXAMPLE')
s=json.loads(json.dumps(s))
print('Phoenix time', local.isoformat(),'UTC',instant.isoformat(),'saved date',s['date'])
with tempfile.TemporaryDirectory() as d:
    p=Path(d)/'station'
    p.write_text(json.dumps(s))
    for day in (local.date(),instant.date()):
        meta=dict(serial='EXAMPLE',unit=a.device,lot='A',run_id='test',utc_date=day.isoformat(),harness='1',media='SD',logger_sha=calibrate.IMAGE)
        for label,call in [('station',lambda:calibrate.audit(s,day)),('phase',lambda:phase.identity(p,s,meta,'installed'))]:
            try:call()
            except ValueError as e:print(label,day,'rejected',e)
            else:print(label,day,'accepted')
