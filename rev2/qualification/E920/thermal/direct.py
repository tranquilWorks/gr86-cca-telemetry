"""Run the remaining read-only comparisons after the coupled solver stages."""
from concurrent.futures import ThreadPoolExecutor,as_completed
import os,subprocess,sys,tempfile
from pathlib import Path
import staged


def mapping(board):
    cam=os.environ['CAM']
    raw={}
    for name in ('port_cold','port_path','sensor_options','sensor_line'):
        raw[name]=[board]
    raw.update({'rectifier80':['80'],'rectifier90':['90'],
                'enable_margin':['--geometry',board,'--matrix'],
                'sensor_edge':[], 'burden':[], 'gps_loop':[], 'gps_late':[],
                'sensor_trim':[], 'run_filter':['--deep']})
    commands={}
    for name,arguments in raw.items():
        exe='python3' if name=='run_filter' else cam
        script='sensor_rectifier' if name.startswith('rectifier') else name
        commands['direct-'+name]=[exe,'-B',staged.B/(script+'.py'),*arguments]
    staged.need(set(commands)==set(staged.stages())-set(staged.commands()),'direct coverage')
    return commands


def compare(key,args):
    with tempfile.TemporaryDirectory(prefix=key+'-') as scratch:
        return subprocess.run(['python3','-B',staged.T/'staged.py','--step',key,'-',*args],
           cwd=scratch,env=dict(os.environ,TMPDIR=scratch,TMP=scratch,TEMP=scratch)).returncode


def run(board):
    tests=mapping(board)
    root=Path(os.environ['E920_DEEP_STAGE'])
    failed=[]
    with ThreadPoolExecutor(max_workers=int(os.environ['SD_JOBS']))as pool:
        jobs={pool.submit(compare,k,v):k for k,v in tests.items()}
        for result in as_completed(jobs):
            key=jobs[result]
            try:code=result.result()
            except Exception as err:
                failed.append((key,str(err)))
                print(key,'execution error',err,file=sys.stderr,flush=True)
                continue
            print(key,'exit',code,'log',root/key/'stdout.log',flush=True)
            if code:failed.append((key,code))
    staged.need(not failed,'direct failed '+str(failed))


if __name__=='__main__':run(Path(sys.argv[1]).resolve())
