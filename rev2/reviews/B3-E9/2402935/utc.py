from calibrate import Simulation, run, audit
import datetime, os, time, json
from unittest.mock import patch
import utc_time as utc
class Adapter(Simulation):
    simulated=False
    def __init__(self, key, start, due, advance=False):
        super().__init__()
        self.times=[]
        self.key=key
        self.start=start
        self.due=due
        self.advance=advance
    def metadata(self):
        global now
        if self.advance: now += datetime.timedelta(seconds=1)
        m=super().metadata()
        m['instruments'][self.key].update(cal=self.start,due=self.due)
        return m
    def power_on(self):
        self.times.append(now)
        super().power_on()
def verify(t,start,due,advance):
    global now
    now=t
    adapter=Adapter(key,start,due,advance)
    report={}
    with patch.object(utc,'now',lambda:now):
        try:
            run(adapter.device,adapter,report,True,serial='EXAMPLE')
        except ValueError as err:
            assert str(err)==('UTC rollover, clock reversal or timeout' if advance else 'instrument date'),err
            assert not adapter.times and report['outputs_off']
            return False
        assert report['outputs_off'] and report['date']==t.date().isoformat()
        audit(json.loads(json.dumps(report)),t.date())
        return True
for zone in ('America/Phoenix','UTC','Asia/Tokyo'):
    os.environ['TZ']=zone; time.tzset()
    for key in ('DMM','DAC','relay','supply'):
        t=utc.parse('2026-12-17T01:30:00Z')
        assert verify(t,'2026-12-17','2026-12-18',False)
        assert not verify(t,'2026-12-18','2026-12-20',False)
        assert not verify(t,'2026-12-16','2026-12-17',False)
        assert not verify(utc.parse('2026-12-16T23:59:59Z'),'2026-12-16','2026-12-17',True)
    print(zone,'16 passed')
