"""Replay the private U502 networks in the issued synthetic station."""
from pathlib import Path
from tempfile import TemporaryDirectory
import sys

HERE = Path(__file__).resolve().parent
E = HERE.parent
sys.path.insert(0, str(E / 'design'))
import metrology as meter
import fit_budget as fit


def station(emit):
    assert meter.E == fit.E == E
    choices = (('253', (12700,1000,10000,1000)), ('50-250', (50000,1000,10000,250)),
               ('22k6-18k', (22600,1000,18000,1000)), ('15k-499', (15000,499,12000,499)),
               ('20k-625', (20000,499,20000,625)),
               ('20k-312', (20000,499,10000,1./(1./499.+1./1000.+1./4990.))),
               ('20k-15990', (20000,499,15990,499)),
               ('20k-16k', (20000,499,16000,499)))
    rows = []
    with TemporaryDirectory() as td:
        root = Path(td)
        model, lib = meter.prepare(root)
        assert model.fitted_values == choices[0][1] and model.installed_fit == .00130
        assert model.cal.GAIN == .8047847652
        for name, parts in choices:
            # The simulation module came from a transient sandbox. Modify
            # its default fixture only, preserving the original coefficients.
            model.fitted_values = parts
            model.components.__defaults__ = (model.fitted_limits, parts)
            assert model.components((0,0,0,0)) == parts
            model.target = root / name
            model.target.mkdir()
            coarse = model.station_runs(lib)
            controls = meter.read(model.target / 'station-controls.csv')
            cells, (span,), critical = meter.partition(model, lib)
            assert (len(coarse), len(controls), len(cells), len(critical)) == (340, 6, 20, 248) and span["cells"] == 8717
            assert all(r['ratio'] <= .00130 and r['pair'] <= .006 and r['off'] for r in critical)
            assert span['with_1mV_droop_uV'] > 0.
            # Vary declared meter uncertainty, polarity and shunt state.
            test = [(spec, fit.measure(model, lib, model.cal, spec)) for spec in fit.registry()]
            admitted = [(s, r) for s,r in test if r['outcome'] == 'sweep']
            denied = [(s, r) for s,r in test if r['outcome'] != 'sweep']
            assert all(r['outputs_off'] for s,r in test)
            assert all(r['ratio'] <= .00130 and r['verify'] == 2 for s,r in admitted)
            assert all(r['verify'] == 0 and r['outcome'] == 'installed fit ratio exceeds 0.00130'
                       for s,r in denied)
            assert len(test) == 250 and len(admitted) and len(denied)
            for mode in ('identity', 'opposed', 'switch'):
                levels = sorted({s[2] for s,_ in test if s[0] == mode})
                for level in levels:
                    def subset(group):
                        return [float(r['ratio']) for s,r in group if (s[0],s[2]) == (mode,level)]
                    yes, no = subset(admitted), subset(denied)
                    rows.append(dict(name=name, **dict(zip('ABCD', parts)),
                        meter_mode=mode, uncertainty_uV=level,
                        accepted=len(yes), refused=len(no),max_ratio=max(yes+no),
                        minimum_refused=min(no) if no else '',
                        maximum_accepted=max(yes) if yes else '',
                        coarse_ratio=max(r['ratio'] for r in coarse),
                        coarse_pair=max(r['max_pair'] for r in coarse),
                        critical_ratio=max(r['ratio'] for r in critical),
                        critical_pair=max(r['pair'] for r in critical),
                        **span))
    emit('station', rows)
