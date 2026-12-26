"""U502 post-solder mismatch trials using the synthetic commissioning fixture.

The trial has two identical A/B and C/D sets. D represents three resistors
in parallel. An opposed shift on all three yields the same relative change
on D. The two channels use opposite component signs, fixed within each run.
Each row covers 340 excitation/polarity cases plus 250 meter perturbations.
Output is CSV on stdout. Compiler output and model edits stay in scratch.
"""
import argparse
from pathlib import Path
import csv
from itertools import product
from tempfile import TemporaryDirectory
import sys

if not __debug__:
    raise SystemExit('Assertions must be enabled')
sys.dont_write_bytecode = True
E = Path(__file__).resolve().parents[1]
sys.path[:0]=[str(E/'oil_study'),str(E/'auxiliary')]
from station_trials import meter, fit
import gain


def challenge():
    assert gain.choice==(20000.,499.,20000.,625.)
    assert meter.E==fit.E==E
    with TemporaryDirectory() as td:
        model, lib = meter.prepare(Path(td))
        cal=model.cal
        assert model.fitted_values==(20000,499,16000,499)
        assert model.installed_fit==.00130 and cal.GAIN==.8047847652
        for top,low in ((100,100),(400,400),(600,600),(800,800),(600,1100),(900,900)):
            model.fitted_values=gain.choice
            model.fitted_limits=(top*1.e-6,low*1.e-6)*2
            model.components.__defaults__=(model.fitted_limits,gain.choice)
            assert model.components((0,)*4)==gain.choice
            lower,upper,offset=meter.stages(model,gain.choice)
            spare=(lower*gain.width-.000251-.100002-.001*lower)*1.e6
            meter_mV=1.e3*(.0006+max(abs((v*m+s*(offset+.000125))/cal.GAIN-v)
                     for v,m,s in product((4.9,5.1),(lower,upper),(-1.,1.))))
            # The compile-time fixture imposes another 3mV shift at
            # the amplifier output for representative acquisitions.
            # Enumerate that independently from the scalar channel test.
            shifts=[]
            def run(mv,s):
                class Trial(model.Fixture):
                    def command(self, text):
                        if text.startswith('CAL REF '):
                            measured=float(text.split()[-1])
                            ref=self.exc*self.excg+self.p*.003
                            mon=round(4000*(ref*(1+.0005*self.p)/(1-.0015*self.p)+.0006*self.p))/4000
                            shifts.append((1.e3*abs(mon/cal.GAIN-measured),mv,s,measured,mon))
                        return super().command(text)
                f=Trial(lib,mv/1000,s)
                report={}
                try:
                    cal.run(f.device,f,report,True,nonces=iter(f'{i:016X}' for i in range(1,32)))
                except ValueError as ex:
                    assert f.is_off() and report['outputs_off'] and report['open_after_shutdown']
                    return str(ex)
                assert f.is_off() and report['outputs_off'] and report['open_after_shutdown']
                assert report['verdict']=='electrical sweep only'
                return 'sweep'
            results=[run(mv,s) for mv,s in product(range(4920,5090),(-1,1))]
            assert len(results)==340 and set(results)<={'sweep','invalid reference'}
            assert results.count('sweep')==(340 if low<=800 else 170)
            tests=[fit.measure(model,lib,cal,s) for s in fit.registry()]
            assert len(tests)==250 and all(t['outputs_off'] for t in tests)
            for t in tests:
                if t['outcome']=='sweep':
                    assert t['ratio']<=.00130 and t['verify']==2
                else:
                    assert t['verify']==0
            worst=max(shifts)
            assert (worst[0]>40.)==('invalid reference' in results)
            yield dict(top_ppm=top,low_ppm=low,analytic_meter_mV=meter_mV,
                 fixture_REF_mV=worst[0],worst_mv=worst[1],sign=worst[2],
                 measured_V=worst[3],raw_V=worst[4],spare_1mV_uV=spare,
                 spare_1mV_plus_2x250uV=spare-500.,admitted=results.count('sweep'),
                 refused=340-results.count('sweep'),ref_rejections=results.count('invalid reference'),
                 perturbed_pass=sum(t['outcome']=='sweep' for t in tests))


if __name__=='__main__':
    argparse.ArgumentParser(description=__doc__).parse_args()
    writer=None
    for row in challenge():
        if writer is None:
            writer=csv.DictWriter(sys.stdout,fieldnames=list(row),lineterminator='\n')
            writer.writeheader()
        writer.writerow({k:format(v,'.12g') if isinstance(v,float) else v
                         for k,v in row.items()})
        sys.stdout.flush()
