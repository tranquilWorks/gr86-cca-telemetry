"""Run a discharge-from-zero fixture with ngspice's KLU solver and preserve accepted binary samples."""
import argparse,ctypes,hashlib,json,os,re,shutil
from pathlib import Path
from klu import CALLBACK
def solve(a):
    a.out.mkdir(exist_ok=True,parents=True)
    for name in ('cold.cir','controller.lib'):shutil.copyfile(a.source/name,a.out/name)
    buf=(a.source/'cold.cir').read_text()
    if a.trap or a.euler:buf=buf.replace('method=gear','method=trap')
    if a.euler:buf=buf.replace('maxord=2','maxord=1')
    if a.damped:buf=buf.replace('method=gear','method=trap xmu=.495')
    if a.observe_logic:
        buf=buf.replace('v(xmain.hiccuptimeout)\n.control','v(xmain.hiccuptimeout) v(xmain.en_vout) v(xmain.vdd) v(xmain.u3_n16772539) v(xmain.u3_n16771999) v(ss) v(comp) v(zcurrent)\n.control')
        if 'v(xmain.en_vout)' not in buf:raise ValueError('missing internal observations')
    buf=buf.replace('.options method=','.options klu method=')
    if a.max_ns!=20:buf=buf.replace('.tran 20n 8.001m 0 20n',f'.tran 20n 8.001m 0 {a.max_ns:g}n')
    if buf.count('run stream.raw')!=1:raise ValueError('expected binary accepted-sample output')
    buf=buf[:buf.index('.control')]+'.end\n'
    (a.out/'cold.cir').write_text(buf)
    lib=ctypes.CDLL(str(a.library.resolve()));mods=a.modules.resolve();dest=a.out.resolve();os.chdir(dest)
    errors=[];used=False
    with (dest/'solver.log').open('w',buffering=1) as f:
        @CALLBACK
        def emit(data,ident,user):
            nonlocal used
            line=data.decode(errors='replace').strip()
            if re.search(r'timestep too small|trouble with|Error:|aborted',line,re.I):errors.append(line)
            if 'Using KLU as Direct Linear Solver' in line:used=True
            if not re.search(r'Reference value',line,re.I):print(line,file=f)
            return 0
        @CALLBACK
        def status(data,ident,user):return 0
        if lib.ngSpice_Init(emit,status,None,None,None,None,None):raise RuntimeError('ngspice initialization failed')
        lib.ngSpice_Command.argtypes=[ctypes.c_char_p]
        def cmd(text):
            if lib.ngSpice_Command(text.encode()):raise RuntimeError(text)
        os.chdir(mods)
        for name in ('analog','spice2poly','digital','xtradev','xtraevt','table'):cmd('codemodel ./'+name+'.cm')
        os.chdir(dest);cmd('set ngbehavior=ps');cmd('source cold.cir');cmd('option klu');cmd('set filetype=binary');cmd('run stream.raw')
    result={'deck_sha256':hashlib.sha256(buf.encode()).hexdigest(),'controller_sha256':hashlib.sha256((dest/'controller.lib').read_bytes()).hexdigest(),'KLU':used,'errors':errors}
    (dest/'solve.json').write_text(json.dumps(result,indent=2)+'\n')
    if not used or errors:raise SystemExit(1)
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    for k in ('source','out','library','modules'):ap.add_argument(k,type=Path)
    ap.add_argument('--trap',action='store_true');ap.add_argument('--euler',action='store_true');ap.add_argument('--damped',action='store_true');ap.add_argument('--observe-logic',action='store_true');ap.add_argument('--max-ns',type=float,default=20);solve(ap.parse_args())
