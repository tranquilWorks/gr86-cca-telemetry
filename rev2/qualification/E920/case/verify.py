"""Replay case, contact and additional source studies outside the design tree."""
import argparse
import concurrent.futures as futures
from contextlib import redirect_stdout
from datetime import datetime,timezone
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET

from stand import BOARD,KIT,HERE,E,T,inputs,require,digest,name,write,read
import guard
import periodic
import press
import score

B=E/'buck'
ROOT=E.parents[2]
STAGES={
    'source':'feed',
    'bond':'bond-check bond bond-paths bond-direct',
    'spread':'rooms plate-check spread plate-paths',
    'periodic':'repeat cycles repeat-summary',
    'coupled':'thermal-contacts coupling direct contact-replay',
    'exchange':'exchange exchange-error',
    'plate':'analytical boundary compliance bend tracking fixture shift',
    'film':'films bores board fields supports lids',
    'panel':'frame-field exclusions',
}
FAST='bodies capacitive common-feed crowded-separation crowded-sheet duty exceptions insulation losses motion mounting separation sheet sizing source-check source-step'
ART='layout-HOLD.svg'
OUTPUT=sorted(t for s in [*STAGES.values(),FAST]for t in s.split())
CAT=name('manifest')


def filenames(step):
    return [name(k).name for k in STAGES[step].split()]+([ART]if step=='panel'else [])


def sources():
    files={BOARD,KIT/'extract.py',KIT/'cam_geometry.py',E/'parts.json',
           E/'checks/native.xml',E/'factory/via-drills-HOLD.csv',E/'checks/via-requests-HOLD.csv',
           E/'design/foil.py',E/'design/foil.cpp',E.with_name('E912')/'checks/protection/12V-6.3n-60u-fast-1.0us.cir',
           E.with_name('E912')/'tools/d101.py',
           T/'heat.cpp',B/'gate/thresholds4-HOLD.csv',B/'load-HOLD.csv',B/'watch-tvslead-HOLD.csv'}
    for folder in (T,HERE,B):files.update(folder.glob('*.py'))
    for item in ('geometry','supply','contacts','extra-contact','window','canopy','transfer'):
        files.add(T/(item+'-HOLD.csv'))
    return files


def manifest(folder):
    files=sources()
    tables={name(k)for k in OUTPUT}
    tables.add(HERE/ART)
    require(len(tables)==50 and len(OUTPUT)==49,'output count')
    rows=(dict(kind='input'if p in files else 'witness',path=p.relative_to(ROOT).as_posix(),
             sha256=digest(p),status='HOLD')for p in sorted(files|tables))
    return write(folder,'manifest',rows)


def verify_drawing():
    path=HERE/ART
    drawing=ET.fromstring(path.read_bytes())
    require(drawing.tag=='{http://www.w3.org/2000/svg}svg','drawing')
    allowed={'svg','title','desc','path','rect','circle','text'}
    for item in drawing.iter():
        require(item.tag.split('}')[-1]in allowed and not any('href'in k.lower()or k.lower().startswith('on')
            or 'url('in v.lower() for k,v in item.attrib.items()),'drawing structure')
    legend=[r.text for r in drawing.iter()if r.tag.endswith('}text')]
    require('BOTH LOTS ON HOLD' in legend and all(legend.count(k)==2 for k in
            (*press.COLUMNS,'D1111','U201')),'contact labels')


def quick():
    inputs()
    verify_drawing()
    require({p for p in HERE.glob('*-HOLD.csv')}=={CAT,*[name(k)for k in OUTPUT]},'table coverage')
    tables={k:read(name(k))for k in OUTPUT}
    require(all(r['status']=='HOLD'for rows in tables.values()for r in rows),'unsigned table')
    controls=guard.guard(tables)
    with tempfile.TemporaryDirectory()as work,redirect_stdout(io.StringIO()):
        tmp=Path(work)
        require(manifest(tmp).read_bytes()==CAT.read_bytes(),'input or witness digest')
        press.generate(tmp,HERE)
        score.generate(tmp,HERE)
        periodic.evaluate(HERE,tmp)
        for tag in [*FAST.split(),'cycles','repeat-summary']:
            path=name(tag)
            require((tmp/path.name).read_bytes()==path.read_bytes(),'arithmetic '+tag)
    print('Case and source',len(tables),'tables',sum(map(len,tables.values())),'rows,',
          controls,'negative controls. Unverified interfaces. Both lots HOLD.',flush=True)


def environment():
    env=dict(os.environ,TZ='UTC',LANG='C',LC_ALL='C',PYTHONDONTWRITEBYTECODE='1',PYTHONHASHSEED='0',
             OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',SD_JOBS='1')
    env.pop('PYTHONOPTIMIZE',None)
    for key,default in [('CAM',''),('K9',''),('PY',''),('CXX','g++'),('NGSPICE','ngspice')]:
        cmd=shutil.which(env.get(key)or default)
        require(cmd is not None,key)
        env[key]=os.path.abspath(cmd)
    require(digest(env['NGSPICE'])=='9a3a7c79eb4b839f2ca69aa5c1d2c7499b584dc671c69213eb15203aab979bc8',
            'ngspice executable')
    require(subprocess.check_output([env['K9'],'version'],env=env,text=True).strip()=='9.0.9','KiCad 9')
    return env


def geometry(tmp,env):
    (tmp/'cad').mkdir()
    (tmp/'evidence').mkdir()
    (tmp/'films').mkdir()
    local=tmp/'cad'/BOARD.name
    shutil.copyfile(BOARD,local)
    program=(KIT/'extract.py').read_text()
    require(program.count('k.In2_Cu,k.B_Cu')==1,'six-layer entry')
    (tmp/'extract.py').write_text(program.replace('k.In2_Cu,k.B_Cu','k.In2_Cu,k.In3_Cu,k.In4_Cu,k.B_Cu'))
    subprocess.run([env['PY'],'extract.py'],cwd=tmp,env=env,check=True)
    subprocess.run([env['K9'],'pcb','export','gerbers','--layers',
        'F.Cu,B.Cu,F.Mask,B.Mask,F.Silkscreen,B.Silkscreen,Edge.Cuts','--precision','6',
        '--subtract-soldermask','-o','films/',str(local)],cwd=tmp,env=env,check=True,stdout=subprocess.DEVNULL)
    require(digest(local)==digest(BOARD),'unchanged artwork')
    require(len(list((tmp/'films').glob('*.g*')))==8,'seven Gerbers plus job index')
    subprocess.run([env['CAM'],'-B','-c','from film import substrate,Path; import sys; substrate(Path(sys.argv[1]))',
        tmp/'evidence/board.json'],env=env,cwd=HERE,check=True)


def packed(data):
    return (json.dumps(data,sort_keys=True,indent=2)+'\n').encode()


def identity(env):
    return dict(format=1,catalog=digest(CAT),tools={k:digest(env[k])for k in ('K9','CAM','PY','NGSPICE','CXX')})


def compare(stage,dest,stamp):
    required=set(filenames(stage))|{'log','done.json'}
    require(required=={r.name for r in dest.iterdir()if r.is_file() and not r.is_symlink()},'stage set '+stage)
    obj=json.loads((dest/'done.json').read_bytes())
    require(obj['identity']==stamp and obj['stage']==stage,'stage identity')
    require(obj['log']==digest(dest/'log')and obj['elapsed']>0.,'log mismatch')
    for tag in filenames(stage):
        require(obj['generated'][tag]==digest(dest/tag)==digest(HERE/tag),'retained file '+stage+' '+tag)


def execute(stage,tmp,env,cache,stamp):
    path=cache/stage
    if path.exists():
        compare(stage,path,stamp)
        print('Rechecked',stage,flush=True)
        return
    print('Regenerating',stage,datetime.now(timezone.utc).strftime('%H:%M:%S UTC'),flush=True)
    with tempfile.TemporaryDirectory(prefix=stage+'-',dir=cache)as work:
        root=Path(work)
        args=[env['CAM'],'-Bu',HERE/(stage+'.py')]
        if stage not in ('source','periodic'):args.append(tmp/'evidence/board.json')
        if stage not in ('source','periodic','plate'):args.append(tmp/'films')
        args.append(root)
        started=time.monotonic()
        with (root/'log').open('wb')as f:
            result=subprocess.run(args,env=env,cwd=root,stdout=f,stderr=subprocess.STDOUT)
        if result.returncode:
            print((root/'log').read_text()[-3000:],file=sys.stderr)
            raise ValueError('numerical stage '+stage)
        sealed={tag:digest(root/tag)for tag in filenames(stage)}
        record=dict(stage=stage,identity=stamp,log=digest(root/'log'),generated=sealed,elapsed=time.monotonic()-started)
        (root/'done.json').write_bytes(packed(record))
        for tag in sealed:
            if sealed[tag]!=digest(HERE/tag):
                item=next(((i,a,b)for i,(a,b)in enumerate(zip((root/tag).read_text().splitlines(),
                    (HERE/tag).read_text().splitlines()))if a!=b),None)
                raise ValueError(('generated data differ',tag,str(item)[:900]))
        compare(stage,root,stamp)
        root.rename(path)
    print('Matched',stage,round(record['elapsed'],2),'s',flush=True)


def deep(journal,workers):
    env=environment()
    with tempfile.TemporaryDirectory()as work:
        tmp=Path(work)
        geometry(tmp,env)
        folder=journal.resolve()if journal else tmp/'phases'
        require(not folder.is_relative_to(E),'use scratch outside E920')
        stamp=identity(env)
        marker=folder/'identity.json'
        if folder.exists():
            require(marker.is_file()and marker.read_bytes()==packed(stamp),'sealed stage identity')
        else:
            folder.mkdir(parents=True)
            marker.write_bytes(packed(stamp))
        with futures.ThreadPoolExecutor(max_workers=workers)as pool:
            jobs=[pool.submit(execute,k,tmp,env,folder,stamp)for k in STAGES]
            for job in jobs:job.result()
        quick()
        require(stamp==identity(env),'candidate or tool changed')
        for stage in STAGES:compare(stage,folder/stage,stamp)
        print('Deep case replay matched. No production approval.',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--deep',action='store_true')
    parser.add_argument('--workers',type=int,choices=(1,2),default=1)
    parser.add_argument('--journal',type=Path)
    options=parser.parse_args()
    require(options.deep or (options.journal is None and options.workers==1),'journal requires --deep')
    quick()
    if options.deep:deep(options.journal,options.workers)
