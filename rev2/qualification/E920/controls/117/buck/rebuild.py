"""Regenerate E920 buck evidence in a fresh directory. No release effect."""
import concurrent.futures
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys

import inlet

PINS={
    'python3':'c6e1f1ef67ab331cbb83bfbd5bbb9b766fbb2228ce848b038141cb7d2cad3158',
    'g++':'dd91977c184e327710578363ad93ebb175c3a457b6236b874fd3911b7c055c65',
    'ngspice':'9a3a7c79eb4b839f2ca69aa5c1d2c7499b584dc671c69213eb15203aab979bc8',
}


def pins():
    for label,path in [('python3',sys.executable),('g++',os.environ.get('CXX','g++')),
                       ('ngspice',os.environ.get('NGSPICE','ngspice'))]:
        exe=shutil.which(path)
        inlet.require(exe and hashlib.sha256(Path(exe).read_bytes()).hexdigest()==PINS[label],
                      'pinned binary '+label)
    inlet.require(sys.version_info[:3]==(3,11,2),'interpreter')
    version=subprocess.check_output([os.environ.get('CXX','g++'),'-dumpfullversion'],text=True)
    inlet.require(version.strip()=='12.2.0','compiler')
    inlet.require('ngspice-39' in subprocess.check_output(
        [os.environ.get('NGSPICE','ngspice'),'--version'],text=True),'solver')


def jobs(dest):
    for name in ('run_switched','probe','lifecycle','prebias','crossed','recorder','physical',
                 'gps_path','bias','energy','extracted','forced','damping','y_route','overlap','vin_route','vin_transition','vin_resolution','collapse','alternatives','history','reproduce',
                 'installed','branch_ac','terminal_ac','envelope','loop','design','branches','sd_ramp',
                 'protection','inlet','coupled','enabled','intermediate','tolerance','dense',
                 'pull','display','ingress'):
        args=[dest,dest/(name+'-work')]
        if name in ('installed','branch_ac','terminal_ac','envelope','loop','design','branches','sd_ramp','reproduce'):
            args=[dest]
        if name=='recorder':
            args.reverse()
        yield name,args


def execute(job):
    dest,name,args=job
    print('Rebuilding',name,flush=True)
    # Limit the entire process tree, including historical nested pools.
    env=dict(os.environ,BUCK_JOBS='1',SD_JOBS='1',AC_JOBS='1',EN_JOBS='1',
             OMP_NUM_THREADS='1',PYTHONDONTWRITEBYTECODE='1')
    log=dest/(name+'.log')
    with log.open('w') as f:
        p=subprocess.run([sys.executable,'-B',inlet.HERE/(name+'.py'),*args],
                         stdout=f,stderr=subprocess.STDOUT,env=env)
    if p.returncode:
        raise ValueError((name,log.read_text()[-900:]))


def run(dest):
    dest=dest.resolve()
    dest.mkdir(parents=True,exist_ok=True)
    inlet.require(not any(dest.iterdir()),'scratch directory must be empty')
    pins()
    tasks=[(dest,name,args) for name,args in jobs(dest)]
    workers=min(5,max(1,int(os.environ.get('BUCK_WORKERS','5'))))
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
        list(pool.map(execute,tasks))


if __name__=='__main__':
    run(Path(sys.argv[1]))
