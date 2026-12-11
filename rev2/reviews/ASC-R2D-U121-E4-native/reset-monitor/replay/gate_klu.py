"""Run an existing powered gate-charge fixture under ngspice KLU and retain the complete measurement window."""
import argparse
import ctypes
import hashlib
import json
import os
import re
import shutil
from pathlib import Path
from klu import CALLBACK
from window_audit import audit

def run(a):
    src=a.source.resolve();out=a.out.resolve();out.mkdir(parents=True,exist_ok=True)
    original=(src/'trial.cir').read_text();lines=original.splitlines()
    write,=[v for v in lines if v.startswith('wrdata ')]
    deck=original[:original.index('.control')] + '.end\n'
    method='trap xmu=.49' if a.method=='damped' else a.method
    deck,count=re.subn(r'(?m)^\.options method=\w+',f'.options klu method={method}',deck)
    if count!=1:raise ValueError('missing integrator option')
    deck,count=re.subn(r'(?m)^(\.tran \S+ 420u 380u) \S+( uic)$',lambda m:m[1]+f' {a.step:g}n'+m[2],deck)
    if count!=1:raise ValueError('unexpected simulation window')
    (out/'trial.cir').write_text(deck);shutil.copyfile(src/'vendor.lib',out/'vendor.lib')
    lib=ctypes.CDLL(str(a.library.resolve()));mods=a.modules.resolve()
    diagnostics=[];used=False
    with (out/'solver.log').open('w',buffering=1) as log:
        @CALLBACK
        def emit(data,_,user):
            nonlocal used
            line=data.decode(errors='replace').strip()
            if re.search(r'timestep too small|trouble with|error:|aborted',line,re.I):diagnostics.append(line)
            if 'Using KLU as Direct Linear Solver' in line:used=True
            if 'Reference value' not in line:print(line,file=log)
            return 0
        @CALLBACK
        def quiet(data,_,user):return 0
        if lib.ngSpice_Init(emit,quiet,None,None,None,None,None):raise RuntimeError('ngspice initialization')
        lib.ngSpice_Command.argtypes=[ctypes.c_char_p]
        def cmd(s):
            if lib.ngSpice_Command(s.encode()):raise RuntimeError(s)
        os.chdir(mods)
        for name in ('analog','spice2poly','digital','xtradev','xtraevt','table'):cmd('codemodel ./'+name+'.cm')
        os.chdir(out);cmd('set ngbehavior=ps');cmd('set wr_singlescale');cmd('set wr_vecnames')
        cmd('source trial.cir');cmd('option klu');cmd('run')
        if not diagnostics:cmd(write)
    j=dict(original_sha256=hashlib.sha256(original.encode()).hexdigest(),deck_sha256=hashlib.sha256(deck.encode()).hexdigest(),model_sha256=hashlib.sha256((out/'vendor.lib').read_bytes()).hexdigest(),method=a.method,max_step_ns=a.step,KLU=used,errors=diagnostics,solve='incomplete')
    if used and not diagnostics and (out/'closed.dat').is_file():
        with (out/'closed.dat').open() as f:
            next(f);first=next(f);last=first
            for line in f:
                if line.strip():last=line
        if float(first.split()[0])<380.02e-6 and float(last.split()[0])>=419.999e-6:
            cycles=audit(out)
            if len(cycles)>10:j.update(solve='measured',cycles=len(cycles),min_rail_V=min(q[5] for q in cycles),max_rail_V=max(q[6] for q in cycles))
    (out/'result.json').write_text(json.dumps(j,indent=2)+'\n');print(out,j['solve'],j['errors'][-1:],flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('source','out','library','modules'):p.add_argument(name,type=Path)
    p.add_argument('--method',choices=['gear','trap','damped'],default='trap');p.add_argument('--step',type=float,default=1.);run(p.parse_args())
