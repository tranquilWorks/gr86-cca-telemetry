"""Receipt reconstruction and optional switched replay of reservoir tests."""
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse,hashlib,csv,lzma,os,sys

for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[key]='1'
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
BASE=HERE.parent/'rebound'
MAIN=['cases','startup','witness','slices','placement','resistors','ripple']
OTHER=['sense','active','derate','loop','coast','agehold','mixed','finehold']
OUTPUT=[name+'-HOLD.csv' for name in MAIN+OTHER]+['events-HOLD.csv.xz','unperturbed-HOLD.jsonl.xz']
SOURCE=['README.md','panel.py','score.py','tables.py','verify.py','paired.py',
        'coast.py','controls.py','ratings.py']
INPUT=['../rebound/inputs-outputs.sha256','../ten-HOLD.csv','../../thermal/temperature-HOLD.csv']

def digest(file):
    with file.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def require(ok,text):
    if not ok:raise ValueError(text)

def receipt(path,expected=None):
    names=set()
    for line in path.read_text().splitlines():
        sha,name=line.split('  ')
        require(len(sha)==64 and name not in names and
                digest(path.parent/name)==sha,'changed evidence '+name)
        names.add(name)
    if expected is not None:require(names==set(expected),'incomplete receipt')

def pins():
    receipt(HERE/'inputs-outputs.sha256',INPUT+SOURCE+OUTPUT)
    receipt(BASE/'inputs-outputs.sha256')
    require(digest(ROOT/'cad/GR86_Rev1.kicad_pcb')==
        '6336da91507fb06dad61b83387dd0f436b414441b2adaa2e6e4bb6bb765d7328','geometry')
    require(digest(HERE.parent/'ten-HOLD.csv')==
        'd74d5f87b8e5aee680aa8ddacc6707626cb50568c7a326e819b95031804d12bc','10 uF model')

def alter(cases):
    from tables import sim,assess,selections,controls
    _,s=next(selections())
    with lzma.open(HERE/'events-HOLD.csv.xz','rt') as f:row=next(csv.DictReader(f))
    trial=next(sim.trials(s))
    assess.check_row(row,trial,s)
    for key in ('SD_uC','age_us','gap_us','actual_hold_us','extra_A','error_A',
                'rms162_A','delivered_uC','old_A','span_us','t162_us'):
        bad=dict(row,**{key:'98765'})
        try:assess.check_row(bad,trial,s)
        except ValueError:continue
        raise ValueError('missed mutation '+key)
    try:list(controls.candidates([r for r in cases if r['name']!='ML_hot_6']))
    except ValueError:pass
    else:raise ValueError('missing factorial entry')

def quick():
    import tables
    with TemporaryDirectory() as tmp:
        dest=Path(tmp)
        corners,parents=tables.readback(dest)
        for key in MAIN:
            name=key+'-HOLD.csv'
            require(digest(HERE/name)==digest(dest/name),'reduction '+name)
        tables.controls.thresholds(parents,corners)
        alter(corners)
        for key in ('sense','active','derate'):
            name=key+'-HOLD.csv'
            tables.write(dest/name,list(tables.SUPPORT[key]()))
            require(digest(HERE/name)==digest(dest/name),'device '+name)
    delta=tables.controls.analytic()
    print(len(corners),'profiles',len(parents),'parent trajectories',
          sum(c['samples'] for c in corners),'events',sum(c['current_miss'] for c in corners),
          'current failures retained. Independent RC map max difference %.3g. HOLD.'%delta,flush=True)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--deep',action='store_true',help='rebuild all numerical results in private scratch')
    p.add_argument('--jobs',type=int,choices=(1,2),default=1)
    opt=p.parse_args()
    pins()
    quick()
    if opt.deep:
        import tables
        with TemporaryDirectory() as tmp:
            tables.replay(Path(tmp),opt.jobs)
            for name in OUTPUT:
                require(digest(HERE/name)==digest(Path(tmp)/name),'cold replay '+name)
        print('Matched switched, charge, thermal, loop, and coast comparisons. HOLD.')
    pins()

if __name__=='__main__':main()
