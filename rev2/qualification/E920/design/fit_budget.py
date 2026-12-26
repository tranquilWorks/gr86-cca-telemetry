"""Verify the commissioning ratio debit on the built E920 analog commands.

Both station versions run on exactly the same deterministic fixture inputs.
All ADC samples are synthetic. Never sends commands to an instrument.
"""
import csv
from functools import lru_cache
from importlib.util import module_from_spec,spec_from_file_location
from itertools import product
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from prereg import E,save,digest
import metrology as meter

TABLE='oil-fit-HOLD.csv'
OLD='../E9/station/calibrate.py'
BASE=(4.92,4.956476775,4.957840228,5.,5.089)
STATES=tuple(meter.components())
SIGNS=(-1,1)


def registry():
    # First preserve identical voltages and change only the declared uncertainty.
    for v,u,s in product(BASE,(600,800,900,1000,3000),SIGNS):
        yield ('identity',v,u,s,0,0,0)
    # Oppose instrument polarity and actual contact shift independently. The
    # ±1 mV shift applies at the high shunt only. Each point still settles.
    for v,s,c,m,d in product(BASE,SIGNS,SIGNS,SIGNS,(-1000,0,1000)):
        yield ('opposed',v,600,s,c,m,d)
    # Differential zero error with shunt changes. Keep the meter errors
    # within the stated allowance including after a calibration reboot.
    for v,s,m,u in product(BASE,SIGNS,SIGNS,(100,250,400,600)):
        yield ('switch',v,u,s,0,m,0)


@lru_cache(maxsize=None)
def pressure(leg,sign):
    # Find the most adverse enumerated set for this amplitude.
    # Apply the same component signs at every shunt, including after restart.
    options=((meter.shift(leg,p,g,c),p,g,c) for p in STATES for g,c in product(SIGNS,(0.,2.)))
    return (max if sign>0 else min)(options)[1:]


def measure(a,lib,script,spec):
    mode,v,u,adc,corner,offset,step=spec
    volts=u/1.e6

    class Stimulus(a.Fixture):
        def metadata(self):
            return dict(super().metadata(),uncertainty_V=volts)
        def set(self,sig,key):
            super().set(sig,key)
            if mode=='opposed':
                self.exc=v-offset*volts
                if key!='open':
                    p,g,r=pressure(self.plan['high'],corner)
                    self.exc+=meter.shift(self.plan[key],p,g,r)
                    if key=='high':
                        self.exc+=step/1.e6
        def observe(self):
            signal,exc,amps,on=super().observe()
            if mode=='opposed':
                return signal-offset*volts,exc+offset*volts,amps,on
            if mode=='switch' and self.mode!='open':
                adjust=volts*offset*(1 if self.mode in ('low','high') else -1)
                return signal,exc+adjust,amps,on
            return signal,exc,amps,on

    fixture=Stimulus(lib,v,adc)
    report={}
    error=''
    try:
        script.run(fixture.device,fixture,report,True,nonces=iter(f'{i:016X}' for i in range(1,32)))
    except ValueError as exc:
        error=str(exc)
    off=fixture.is_off() and report['outputs_off'] and report['open_after_shutdown']
    assert off
    issued=sum(cmd.startswith('CAL VERIFY ') for cmd,_ in report['commands'])
    assert (not error)==(report['verdict']=='electrical sweep only')
    return dict(ratio=report.get('ratio',''),outcome=error or 'sweep',verify=issued,
                revision=report.get('revision',''),crc=report.get('crc',''),outputs_off=off)


def trials(tmp):
    a,lib=meter.prepare(tmp)
    assert a.installed_fit==.0013
    control=a.station/'unpatched.py'
    control.write_bytes((E/OLD).read_bytes())
    loader=spec_from_file_location('baseline',control)
    initial=module_from_spec(loader)
    loader.loader.exec_module(initial)
    assert initial.IMAGE==a.cal.IMAGE==digest('images/cca_telemetry.ino.bin')
    initial.choose=lru_cache(maxsize=None)(initial.choose)
    for x in registry():
        result=dict(zip(('stimulus','base_V','uncertainty_uV','ADC','component','meter','droop_uV'),x,strict=True))
        for label,script in (('before',initial),('candidate',a.cal)):
            row=measure(a,lib,script,x)
            result.update({label+'_'+k:v for k,v in row.items()})
        result.update(status='HOLD')
        yield result


def audit(rows):
    assert len(rows)==250
    bad=[]
    valid=[]
    closest={}
    for x,data in zip(registry(),rows,strict=True):
        mode,base,u,s,c,m,d=x
        assert mode==data['stimulus'] and float(data['base_V'])==base
        assert tuple(map(int,(data['uncertainty_uV'],data['ADC'],data['component'],data['meter'],
                              data['droop_uV'])))==(u,s,c,m,d)
        assert data['before_outcome']=='sweep' and int(data['before_verify'])==2
        assert int(data['before_revision'])==6 and data['status']=='HOLD'
        assert data['before_outputs_off']==data['candidate_outputs_off']=='True'
        prior=float(data['before_ratio'])
        assert 0.<prior<=.006
        adverse=(mode=='identity' and u>=900) or (mode=='switch' and u==600)
        assert (prior>.00130)==adverse
        if adverse:
            assert int(data['candidate_verify'])==0
            assert not data['candidate_revision'] and not data['candidate_crc']
            assert data['candidate_outcome']=='installed fit ratio exceeds 0.00130',data
            assert data['candidate_ratio']==data['before_ratio']
            bad.append(prior)
        else:
            for k in ('ratio','outcome','verify','revision','crc'):
                assert data['before_'+k]==data['candidate_'+k]
            valid.append(prior)
        key=mode+' '+str(u)+' uV'
        closest[key]=min(closest.get(key,1.),.00130-prior)
    assert len(bad)==50 and len(valid)==200
    return dict(original_worst=max(bad),minimum_rejected=min(bad),accepted_worst=max(valid),
                spare={k:round(v,10) for k,v in closest.items()},refused=len(bad),matched=len(valid),
                ratio_limit=.00130,paired_limit=.006,states=len(rows),status='HOLD')


def main():
    assert __debug__ and sys.argv[1:] in ([],['--simulate'],['--simulate','--write'])
    write='--write' in sys.argv
    assert digest(OLD)=='82bba373a7f88092de70bcec5862fb1a3df1c6169fc903ed643a8c31adc8ab23'
    if '--simulate' in sys.argv:
        with TemporaryDirectory() as tmp:
            data=list(trials(Path(tmp)))
        save(TABLE,data,write)
    with (E/'checks'/TABLE).open(newline='') as f:
        result=audit(list(csv.DictReader(f)))
    files=(OLD,'design/metrology.py','design/fit_budget.py','checks/'+TABLE,'operator/fit_limits.py',
           'tools/bench.py','tools/native_stage.py','operator/product.py','inspection/binding-HOLD.json','images/cca_telemetry.ino.bin','checks/native.xml','parts.json',
           '../E9/station/trim.py','../E9/station/host/commands.cpp','../E912/tools/analog.py',
           'firmware-source/firmware/rev1/SOURCE_MANIFEST.json')
    result['sha256']={f:digest(f) for f in files}
    save('oil-fit-HOLD.json',result,write)
    print('Installed ratio. 50 former escapes blocked before CAL VERIFY, 200 matched. HOLD.')


if __name__=='__main__':
    main()
