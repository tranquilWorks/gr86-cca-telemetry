"""Unfitted dual-detector experiment. All replay scratch lives outside the source tree."""
import sys,os
sys.dont_write_bytecode=True
for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','SD_JOBS'):
    os.environ[key]='1'
import argparse
from concurrent.futures import ProcessPoolExecutor
from tempfile import TemporaryDirectory
from pathlib import Path
from importlib.util import spec_from_file_location,module_from_spec
import controller,window,isolated,island,softsense,css
import network,sensing,dualrc,pulses,gatepulse,tables
from controller import HERE,PRIOR,read,write,sha,require
loader=spec_from_file_location('prior_rejoin',PRIOR/'verify.py')
prior=module_from_spec(loader)
loader.loader.exec_module(prior)

ARMS=[('pilot',controller,40),('window',window,159),('series',isolated,76),('island',island,102),('soft',softsense,52)]
PANEL=[
    ('release',network.release),('raw-threshold',network.raw),('manual',network.manual),
    ('energy',network.energy),('unpowered',network.off_clamp),('lead',sensing.candidates),
    ('lead-fault',sensing.panel),('settle',dualrc.timings),('pulse',pulses.panel),('soft-ramp',css.ramps),('soft-drop',css.drops)]
SEAL='inputs-outputs.sha256'
FILES=['README.md','controller.py','softsense.py','css.py','soft.hpp','lead.hpp','window.py','isolated.py','island.py','island.hpp',
       'network.py','sensing.py','dualrc.py','pulses.py','gatepulse.py','tables.py','verify.py',
       '../rejoin/'+SEAL,'../../checks/native.xml']+[
        '../../buck/'+s+'.py' for s in ('input_threshold','input_pair','protection','inlet','enabled','input_derate')]
TABLES=[s+'-HOLD.csv' for s,_ in PANEL]+['gate-HOLD.csv','groups-HOLD.csv']+[
        key+'-'+s+'-HOLD.csv'for key,_,_ in ARMS for s in tables.INDEX]

def parents():
    prior.issued()
    prior.reverse.check(PRIOR/prior.SEAL,set(prior.FILES+prior.TABLES))

def check():
    parents()
    prior.reverse.check(HERE/SEAL,set(FILES+TABLES))
    actual={p.name for p in HERE.glob('*-HOLD.csv')}
    require(actual==set(TABLES),'table names')

def group(key,signed):
    # Envelope location, including the adverse rows. The table never averages
    # the output of different operating states or drops a negative result.
    def section(row):
        return (row['path'],row['label'],row['mode'],row.get('series',''),row.get('source',''))
    for path,tag,mode,series,source in sorted(set(map(section,signed))):
        rr=[r for r in signed if section(r)==(path,tag,mode,series,source)]
        def extremes(name,op=max):
            valid=[r for r in rr if r[name]!='']
            if not valid:return '', ''
            row=op(valid,key=lambda r:r[name])
            return row[name],row['index']
        bound=dict(test=key,path=path,pattern=tag,mode=mode,series=series,source=source,n=len(rr),
                   cases=' '.join(str(r['index']) for r in rr))
        for name,op in (('total_reverse_uC',max),('reverse_before_RUN_uC',max),
                        ('peak_reverse_A',max),('rev_R128_A',max),('shunt_spare_mA',min),
                        ('storage_low_V',min),('logic_mV',max),('prebias_V',max),
                        ('inclusive_spare_mA',min),('service_rails_mV',min),('load_GPS_mV',min),('step_spare_mV',min),
                        ('both_winding_spare_mA',min),('lowSpare_us',min),
                        ('U123_to_off_us',max),('U121_to_off_us',max),
                        ('cold_gap_us',max),('last_traffic_after_ms',max)):
            value,i=extremes(name,op)
            bound[name],bound[name+'_case']=value,i
        for k in ('primary_via_MR','negative_gt100','over_1u73','low_Y','wire_outside','prebias_positive','shunt_fail','period_miss','input_limit_hit','interrupted_Y_low','loss_write'):
            bound[k]=sum(r[k]for r in rr)
        bound['no_traffic_return']=sum(not r['reacquired'] for r in rr)
        yield bound

def panels(dest):
    for s,produce in PANEL:
        rows=list(produce())
        print(s,len(rows),flush=True)
        write(dest/(s+'-HOLD.csv'),rows)

def reduce(dest,roots=None,n=1):
    grouped=[]
    for key,arm,count in ARMS:
        a,b,pads=tables.stagecheck(dest,key,arm,roots[key] if roots else None,n)
        require(len(a)==len(b)==count,'case count '+key)
        print(key,len(a),'placements',len(pads),flush=True)
        grouped.extend(group(key,b))
    write(dest/'groups-HOLD.csv',grouped)
    return grouped

def gate(root):
    return len(gatepulse.solve(root,True))

def run(dest,n=1,full=False):
    roots=None
    if full:
        roots={key:dest/('solve-'+key)for key,_,_ in ARMS}
        with ProcessPoolExecutor(max_workers=n)as pool:
            decks=pool.submit(gate,dest)
            cases=[pool.submit(arm.worker,(roots[key],slot,n)) for key,arm,_ in sorted(ARMS,key=lambda a:-a[2])
                   for slot in range(n)]
            for case in cases:case.result()
            require(decks.result()==72,'gate tests')
    else:
        require(len(gatepulse.solve(dest,False))==72,'gate tests')
    panels(dest)
    reduce(dest,roots,n)
    for name in TABLES:
        require(sha(HERE/name)==sha(dest/name),'comparison '+name)

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--deep',action='store_true')
    ap.add_argument('--jobs',type=int,default=1,choices=range(1,9))
    a=ap.parse_args()
    check()
    with TemporaryDirectory(prefix='release-') as scratch:
        run(Path(scratch),a.jobs,a.deep)
    check()
    print('advance', 'deep'if a.deep else'quick','matched',len(TABLES),'tables, 429 switched cases and 72 Q121 decks. HOLD')
if __name__=='__main__':main()
