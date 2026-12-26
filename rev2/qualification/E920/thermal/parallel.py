"""Independent full verification with up to eight concurrent single-core solves.

Used only from a sealed staged replay. Every solver writes to a fresh
directory. Read siblings only after the producer's checkpoint has matched
the issued CSV byte for byte. Keep the original sequential runner intact.
"""
import os
import sys
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor,wait,FIRST_COMPLETED
from dataclasses import dataclass
import shutil
import subprocess
import tempfile

import staged
import direct as independent
from staged import B,T,E,need

sys.path.insert(0,str(B))
import input_bundle

@dataclass(frozen=True)
class Phase:
    parents:tuple
    args:tuple
    cpus:int


def verification(board,scratch):
    cam=os.environ['CAM']
    py=sys.executable
    table=staged.stages()
    quota=int(os.environ['SD_JOBS'])
    studies={}
    def stage(key,dep,cmd,n=1):
        need(key not in studies,key)
        studies[key]=Phase(tuple(dep),tuple(cmd),min(n,quota))
    def dest(key):return scratch/key/'new'
    for key in staged.HEAT:
        deps=[] if key=='supply'else['heat-supply']
        if key not in ('supply','sinks','grid'):
            deps.append('heat-grid')
        stage('heat-'+key,deps,[cam,'-B',T/(key+'.py'),board])
    for w in ('80','90'):
        for study in staged.PWM:
            k=w+'-'+study
            d=dest(k)
            dep=[]
            cmd=[cam,'-B',B/('input_'+study+'.py')]
            if study in ('board','terms'):
                cmd.extend([board,d,'.'+w])
            elif study=='network':
                dep=[w+'-board',w+'-terms']
                cmd.append(d)
            else:
                dep=[w+'-board',w+'-terms',w+'-network']
                if study.startswith('wide-'):
                    cmd=[cam,'-B',B/'input_wide.py',d,d/'work',study[5:]]
                else:
                    cmd.extend([d,d/'work'])
                    if study=='revised'and w=='80':cmd.append('detail')
            parallel=study.removeprefix('wide-')in ('tps','mix','socket','recovery')
            stage(k,dep,cmd,2 if parallel else 1)
    stage('derate',[],[py,'-B',B/'input_derate.py',dest('derate'),dest('derate')/'work',
                       19100,5100,2200,43200,20000000,1500,150,2870],2)
    bundle={a[-1]:a for a in input_bundle.STUDIES}
    overlay=['80-board','80-terms','80-network','80-revised']
    direct=['watch','threshold']
    for k in staged.WATCH:
        d=dest(k)
        deps={
            'ingress':['life','zener'],
            'watch':overlay+['ingress'], 'threshold':['watch'],
            'kink':direct, 'edgecheck':direct,'monitor':direct,
            'pickup':direct+['monitor'],'risefloor':['edgecheck'],'trim':['threshold'],
            'surge':overlay+direct+['edgecheck'],
            'vin':overlay+direct+['ingress'], 'trip':overlay+direct+['vin'],
            'slow':overlay+direct+['vin','trip'],
            'pilot':['pickup','watch'],'damping':['pickup','watch'],
        }.get(k,['pickup']if k in bundle else [])
        exe=py if k in ('life','zener','ingress','risefloor','trim')else cam
        script,*options=bundle.get(k,(k,))
        if k in ('pilot','damping'):script='clamp';options=[k]
        cmd=[exe,'-B',B/('input_'+script+'.py'),d]
        if k not in ('risefloor','trim'):cmd.append(d/'work')
        if k=='sensorac':cmd.append(board)
        stage(k,deps,cmd+options,2 if k in ('vin','trip','slow')else 1)
    # Direct comparisons consume sealed references, never regenerated
    # siblings. A change to *any* source/table invalidates the root seal.
    for key,cmd in independent.mapping(board).items():
        stage(key,[],cmd)
    need(set(studies)==set(table),'incomplete schedule')
    return studies,dest


def run(board,extracted):
    n=int(os.environ['SD_JOBS'])
    need(1<=n<=8 and 'E920_DEEP_STAGE'in os.environ,'use the staged replay')
    base=Path(os.environ['E920_DEEP_STAGE'])
    need(staged.sha(board)==os.environ['E920_BOARD_DIGEST'],'input changed')
    table=staged.stages()
    with tempfile.TemporaryDirectory()as tmp:
        scratch=Path(tmp).resolve()
        studies,dest=verification(board,scratch)
        def job(key):
            phase=studies[key]
            if key.startswith('direct-'):
                result=independent.compare(key,phase.args)
                print(key,'exit',result,'receipts under',base,flush=True)
                need(result==0,'direct check failed '+key)
                return
            d=dest(key)
            d.mkdir(parents=True,exist_ok=False)
            if key in staged.WATCH:shutil.copyfile(extracted,d/extracted.name)
            for parent in phase.parents:
                for file in table[parent]:
                    need(not(d/file).exists(),'overlapping input')
                    shutil.copyfile(base/parent/file,d/file)
            target=d if table[key]else '-'
            subprocess.run([sys.executable,'-B',T/'staged.py','--step',key,target,
                 *map(str,phase.args)],cwd=B if table[key]else board.parents[1],check=True,
                 env=dict(os.environ,SD_JOBS=str(phase.cpus),EN_JOBS=str(phase.cpus),
                          TMPDIR=str(d.parent),TMP=str(d.parent),TEMP=str(d.parent)))
        priority=('sensorac direct-port_cold 80-terms 90-terms heat-supply heat-grid '
                  '80-board 90-board derate life direct-port_path direct-sensor_options '
                  'zener ingress 80-network 80-revised 90-network watch threshold monitor pickup '
                  'vin trip slow 80-recovery 90-recovery 80-wide-recovery 90-wide-recovery '
                  '80-tps 90-tps 80-socket 90-socket heat-transfer').split()
        need(len(priority)==len(set(priority)) and set(priority)<=set(studies),'priority list')
        pending=priority+[key for key in studies if key not in priority]
        done=set()
        failures={}
        active={}
        free=n
        with ThreadPoolExecutor(max_workers=n)as pool:
            while pending or active:
                for key in tuple(pending):
                    phase=studies[key]
                    if not done.issuperset(phase.parents)or free<phase.cpus:continue
                    active[pool.submit(job,key)]=key
                    pending.remove(key)
                    free-=phase.cpus
                if not active and failures:
                    break
                need(active,'unsatisfied dependency')
                ready,_=wait(active,return_when=FIRST_COMPLETED)
                for future in ready:
                    k=active.pop(future)
                    free+=studies[k].cpus
                    try:
                        future.result()
                    except Exception as error:
                        failures[k]=str(error)
                        print('FAILED',k,str(error),file=sys.stderr,flush=True)
                    else:
                        done.add(k)
        need(not failures,('independent failures',failures,'blocked',pending))
        need(done==set(table),'missed phase')


if __name__=='__main__':run(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve())
