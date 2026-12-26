"""Verify issue 256 charger re-arm comparisons without changing the board."""
import argparse,csv,hashlib,lzma,os,sys
from pathlib import Path
from tempfile import TemporaryDirectory
for key in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','OMP_NUM_THREADS'):os.environ[key]='1'
sys.dont_write_bytecode=True
import study
from study import HERE,OUTPUTS,require,bounds
SOURCE=['README.md','matrix.py','sites.py','focus.py','series.py','precision.py',
        'study.py','resistor.py','bounds.py','verify.py']
INPUT=['../reservoir/sense-HOLD.csv','../rebound/inputs-outputs.sha256',
       '../../operator/rails.py','../../auxiliary/U406-switch-HOLD.csv',
       '../../auxiliary/U406-truth-HOLD.csv','../../auxiliary/R415-route-HOLD.csv',
       '../../interlock/logic-demand-HOLD.csv']
MEMBERS=INPUT+SOURCE+OUTPUTS

def sha(file):
    with file.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def manifest(file,expected=None):
    names=set()
    for row in file.read_text().splitlines():
        key,path=row.split('  ')
        require(path not in names and len(key)==64 and sha(file.parent/path)==key,'stale '+path)
        names.add(path)
    if expected is not None:require(names==set(expected),'receipt omitted an input or output')
def identity():
    manifest(HERE/'inputs-outputs.sha256',MEMBERS)
    manifest(HERE.parent/'rebound/inputs-outputs.sha256')
    require(sha(bounds.ROOT/'cad/GR86_Rev1.kicad_pcb')==
            '6336da91507fb06dad61b83387dd0f436b414441b2adaa2e6e4bb6bb765d7328','issued PCB')
    require(sha(HERE.parent/'reservoir/sense-HOLD.csv')=='7bdac3116b9c08cd40867838e1d6613681e0aaafb44ec022f22df012d4b4b876','charge source')
    return study.architecture()

def read(path):
    with (HERE/(path+'-HOLD.csv')).open() as f:return list(csv.DictReader(f))

def stress(cases,rows):
    require(len(cases)==158 and sum(c['samples'] for c in cases)==63632,'trajectory membership')
    groups={g:sum(c['panel']==g for c in cases) for g in study.SETS}
    require(groups=={'matrix':36,'sites':72,'focus':24,'series':8,'precision':18},'profiles')
    def margin(name,c,mode='normal'):
        r,=(r for r in rows if r['name']==name and r['C409_uF']==c and r['path']==mode)
        return r['margin_mA']
    require(margin('life_0_300',5.148)<0.<margin('life_4_300',5.148)
            <margin('life_5_300',5.148)<margin('life_7_300',5.148),'placement trend')
    require(margin('hot_5_300',5.148)<0.<margin('hot_5_300',3.432),'leakage pressure')
    require(margin('corner_0_300',7.332,'delay_empty')<0.<margin('corner_0_300',7.332,'delayed'),
            'delay and precharge challenge')
    require(margin('LX_life_0_300_2200',5.148)<0.<margin('LX_life_0_300_4700',5.148),
           'inductor control')
    require(margin('dose_critical_5',4.1745,'focus')<0.<margin('dose_critical_5',3.795,'focus'),
            'crossed capacitance pressure')
    require(margin('feed_critical_370',5.148,'installed')<0.
           <margin('feed_critical_330',4.1745,'installed')
           <margin('feed_critical_370',4.1745,'installed'),'resistance sweep')
    require(any(c['current_miss']>0 and c['rail_miss']>0 for c in cases),'negative controls')
    # Pointwise zero-reactance check uses the same initial controller and
    # all warm timing slots, including charge at both endpoints.
    for mask in (0,7):
        for c in (7.332,5.148):
            ref=margin(f'life_{mask}_300',c)
            zero=margin(f'LX_life_{mask}_300_0',c)
            require(abs(zero-ref)<1.e-4,'series zero')
    reject=[r for r in read('delay') if r['form']=='both' and float(r['EN_room_ns'])>=0.]
    require(not reject,'timer 100 ns priority')
    patterns=read('chatter')
    require(any(r['no_release']=='True' and r['EN_withdrawn']=='True' for r in patterns)
            and any(r['uncovered_fast_restart']=='True' and float(r['lock_us'])>0.
                    for r in patterns),'arbitrary chatter pressures')
    trial=[r for r in read('supervisor') if float(r['Rup_ohm'])<4.e4 and float(r['V3'])>=3.]
    require(min(float(r['passive_rise_2V_us']) for r in trial)>1.
            and min(float(r['static_spare_uA']) for r in trial)<0.,'supervisor controls')
    rc=[r for r in read('recovery') if float(r['R415_ohm'])<=3.70 and float(r['excess_uC'])==27.72]
    require(min(float(x['minimum_V']) for x in rc)>2.7
            and min(float(x['V1500_end_at_500']) for x in rc)>4.60
            and min(float(x['V1500_start_at_550']) for x in rc)<4.60,'recovery interval')
    require(len(rc)==512 and max(float(x['impedance_error_V']) for x in rc)<1.e-9,
            'RC coverage')
    checked=[r for r in read('recovery') if 3.<=float(r['R415_ohm'])<=3.70
        and float(r['peak_A'])==.5 and abs(float(r['excess_uC'])-4.1745*3.78)<1.e-6]
    require(len(checked)==192 and .217<max(float(x['peak_feed_W']) for x in checked)<.219,
            'separate cold resistor exposure')
    hp=[r for r in read('resistance') if float(r['track_mOhm'])>0. and float(r['contacts_mOhm'])==80.
        and r['history']=='initial temperature reflow 1000h']
    def upper(f,r):
        z,=(x for x in hp if x['family']==f and float(x['R_ohm'])==r)
        return float(z['upper_ohm'])
    require(upper('CPF',3.48)<3.70<upper('CPF',3.57)<upper('HP',3.30),
            'mounted resistance stress')
    require(all(c['preselect_proxy']==c['samples'] for c in cases),'lost preselection')
    require(sum(c['long_suffix'] for c in cases)==48,'suffix count')
    print(len(cases),'profiles',sum(c['samples'] for c in cases),'events',
          sum(c['current_miss'] for c in cases),'current misses',
          sum(c['rail_miss'] for c in cases),'rail misses',
          sum(c['controller_miss'] for c in cases),'controller flags. HOLD.')

def mutations():
    with lzma.open(HERE/study.ARCHIVE,'rt') as f:
        row=next(csv.DictReader(f))
    _,_,s=next(study.runs())
    item=next(study.sim.trials(s))
    study.assess.check_row(row,item,s)
    for key in ['SD_uC','gap_us','hold_us','C409_uF','pre_ldo_V','delivered_uC',
                'actual_hold_us','error_A','old_A','lag_us','shunt_A','path','t162_us']:
        try:study.assess.check_row(dict(row,**{key:'487631'}),item,s)
        except ValueError:continue
        raise ValueError('missed corruption '+key)

def check(dest,deep):
    for name in OUTPUTS:
        if not deep and name==study.ARCHIVE:continue
        require(sha(dest/name)==sha(HERE/name),'replay mismatch '+name)
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--deep',action='store_true')
    p.add_argument('--jobs',type=int,choices=(1,2),default=1)
    args=p.parse_args()
    rise,fall=identity()
    with TemporaryDirectory() as temp:
        path=Path(temp)
        cases,rows=study.readback(path)
        check(path,False)
        stress(cases,rows)
        mutations()
        print('Installed auxiliary timing reference ns',rise,fall,flush=True)
    if args.deep:
        with TemporaryDirectory() as temp:
            dest=Path(temp)
            study.replay(dest,args.jobs)
            check(dest,True)
        print('Cold switched trajectories and all reductions matched. HOLD.',flush=True)
    identity()

if __name__=='__main__':main()
