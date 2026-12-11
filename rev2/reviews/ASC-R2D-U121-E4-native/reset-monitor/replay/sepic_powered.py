"""Apply the protected-input bias and a local bootstrap branch to each fitted, charge-calibrated powered case."""
import argparse
import hashlib
import json
import shutil
from pathlib import Path

def bind(src,aux,cold,out,target,cap_u,driver_pF):
    out.mkdir(exist_ok=True,parents=True)
    s=(src/'trial.cir').read_text()
    a=(aux/'trial.cir').read_text()
    c=(cold/'cold.cir').read_text()
    def one(text,old,new):
        if text.count(old)!=1:raise ValueError(old)
        return text.replace(old,new)
    bias=a[a.index('.model D_BOOT_REAL'):a.index('Rrise lo padgate 47')]
    bias=one(bias,'min(.065,max(0,(8.3-v(auxreg))/.8))',f'min(.12,max(0,({target:g}-v(auxreg))/.5))')
    bias=one(bias,'22u IC=8.3',f'{cap_u:g}u IC={target:g}')
    bias=one(bias,'/(.75*max(2,v(boost_in)))}','/(.65*max(3,v(boost_in)))+.0012}')
    bias=one(bias,'boost_in 0 2.2u IC=7','boost_in 0 4.7u IC=7')
    bias+='Dexternal_boot vcc bst dout\n'
    if driver_pF:bias+=f'Cdriver_lo lo 0 {driver_pF:g}p\n'
    labels=('Cbst_package','Rboot_damp','Lboot_damp','Cboot_damp','Rbst_trace','Lbst_loop','Cbootstrap','Rsw_trace','Lsw_loop')
    bootstrap=[line for line in c.splitlines() if line.split(' ',1)[0] in labels]
    for i,line in enumerate(bootstrap):
        if line.startswith(('Cbootstrap ','Cboot_damp ','Cbst_package ')):bootstrap[i]+=' IC=6.7'
    assert len(bootstrap)>=8 and any('sw_pad' in z and not z.startswith('C') for z in bootstrap),bootstrap
    s=one(s,'Cbst bst sw 1.0000000000000001e-07 IC=6.7','\n'.join(bootstrap))
    s=one(s,'vcc vin LM5146-Q1_TRANS','vcc ctlvin LM5146-Q1_TRANS')
    s=one(s,'Csh rail za 1e-08 IC=2.5','Csh rail za 1e-10 IC=2.5')
    s=one(s,'Rrise lo padgate 47',bias+'Rrise lo padgate 47')
    s='\n'.join(line+' v(auxreg) i(Vconverter) i(Vboostload) v(ctlvin)' if line.startswith(('.save ','wrdata ')) else line for line in s.splitlines())+'\n'
    (out/'trial.cir').write_text(s);shutil.copyfile(aux/'vendor.lib',out/'vendor.lib')
    files=[src/'trial.cir',aux/'trial.cir',cold/'cold.cir',aux/'vendor.lib',out/'trial.cir']
    (out/'binding.json').write_text(json.dumps(dict(target_V=target,cap_uF=cap_u,driver_pF=driver_pF,sha256={str(f):hashlib.sha256(f.read_bytes()).hexdigest() for f in files}),indent=2)+'\n')
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('src','aux','cold','out'):p.add_argument(n,type=Path)
    for n in ('target','cap-u','driver-pF'):p.add_argument('--'+n,type=float,required=True)
    bind(**vars(p.parse_args()))
