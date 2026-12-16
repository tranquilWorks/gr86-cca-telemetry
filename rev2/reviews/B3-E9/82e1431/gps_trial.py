"""Exploratory desktop-only behavior, not a production patch.
Run python3 gps_trial.py path/to/rev2/qualification/E9 on a trusted unmodified E9.5 tree.
The two adjacent probes must be in the same directory as this script.
"""
import tempfile,shutil,os,subprocess,sys,hashlib
from pathlib import Path
if not __debug__: raise SystemExit("Python assertions required")
baseline=Path(sys.argv[1]).resolve()
assert hashlib.sha256((baseline/'SHA256SUMS').read_bytes()).hexdigest()=='85a7618087a943cf4a134afa94dc78dac3973279d33655e16a569293759f8daa'
here=Path(__file__).resolve().parent
with tempfile.TemporaryDirectory() as tmp:
    trial=Path(tmp)
    for name in ('desktop','firmware-source'):
        shutil.copytree(baseline/name,trial/name)
    p=trial/Path('desktop/trip.py')
    s=p.read_text().replace('prior,left=previous','prior,left,prior_key,prior_hi=previous').replace('previous=name,end','previous=name,end,key,hi').replace('                if difference>uncertainty:', """                if key!=prior_key:
                    # Lower bound from observations only, no extrapolated UTC.
                    spans=max(0,prior_hi-left['boot_us']) + max(0,start['boot_us']-lo)
                    if (difference+uncertainty)*4001 < spans*4000:
                        raise ValueError('incompatible observed elapsed ranges across boots')
                if difference>uncertainty:""")
    p.write_text(s)
    p=trial/Path('desktop/reconstruct.py')
    s=p.read_text().replace('    last_pair=None\n    for number,c in clocks.items():',"""    # Carry negative evidence within this family only. Do not promote a positive
    # decision or a UTC interpolation across any discontinuity.
    denied=set()
    negative_ggas=defaultdict(set)
    for c in clocks.values():
        for epoch,decisions in c.decisions.items():
            for d in decisions:
                if not d['confirmed']:
                    denied.add((epoch,c.utc(d),d['mono_us']))
        for tod,arrivals in c.retractions.items():
            negative_ggas[tod].update(arrivals)
    bad=defaultdict(list)
    for epoch,utc,stamp in denied:
        bad[(epoch,utc)].append(stamp)
    for c in clocks.values():
        for f in c.fixes:
            epoch=f['epoch_id']
            for stamp in bad.get((epoch,c.utc(f)),()):
                if any(d['confirmed'] and c.utc(d)==c.utc(f) and 0<=stamp-d['mono_us']<=500000 for d in c.decisions.get(epoch,[])):
                    c.disputed[epoch]='withdrawn by GNSS'
            tod=f['utc_ms_of_day']
            if any(abs(t-f['mono_us'])<=500000 for t in negative_ggas.get(tod,())):
                c.disputed[epoch]='GGA reports no fix'
    last_pair=None
    for number,c in clocks.items():""")
    p.write_text(s)
    def check(script,*args):
        print('Running',script.name,flush=True)
        subprocess.run([sys.executable,script,*args],check=True,cwd=trial,env=dict(os.environ,PYTHONPATH=str(trial/'desktop'),PYTHONDONTWRITEBYTECODE='1'))
    for probe in ('withdrawal_gap.py','boot_overlap.py'):
        check(here/probe,'--fixed')
    for probe in ('review','replay','queue','stops','late','withdraw','rate'):
        check(trial/'desktop'/('test_'+probe+'.py'),trial)
