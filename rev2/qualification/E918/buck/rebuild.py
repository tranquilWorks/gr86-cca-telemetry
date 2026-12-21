"""Rebuild E918 buck tables in a separate location. No release effect."""
import concurrent.futures
from pathlib import Path
import subprocess
import sys

import inlet


def run(dest):
    dest=dest.resolve()
    dest.mkdir(parents=True,exist_ok=True)
    # Separate Python processes isolate SPICE headers and reused old modules.
    tasks=[]
    for name,args in [('run_switched',[dest,dest/'model']),('design',[dest]),('loop',[dest]),
                      ('recorder',[dest/'worker',dest]),('protection',[dest,dest/'protection']),('inlet',[dest,dest/'front'])]:
        tasks.append((name,args))

    def execute(job):
        name,args=job
        print('Rebuilding',name,flush=True)
        with (dest/(name+'.log')).open('w') as f:
            p=subprocess.run([sys.executable,'-B',inlet.HERE/(name+'.py'),*args],
                             stdout=f,stderr=subprocess.STDOUT)
        if p.returncode:
            raise ValueError((name,(dest/(name+'.log')).read_text()[-900:]))

    with concurrent.futures.ThreadPoolExecutor(max_workers=len(tasks)) as pool:
        list(pool.map(execute,tasks))


if __name__=='__main__':
    run(Path(sys.argv[1]))
