"""Bind the E4.26 populated gate parts to the powered and discharged switching fixtures."""
import argparse,hashlib,json,re,shutil
from pathlib import Path
from native import read,value
def one(s,old,new):
    if s.count(old)!=1:raise ValueError(old)
    return s.replace(old,new)
def build(a):
    a.out.mkdir(exist_ok=True,parents=True);parts=read(a.xml)
    assert parts['C186'][2]=={'1':'5V_BST','2':'5V_SW'} and value(parts,'R186')==47
    assert value(parts,'C130')==1e-10 and value(parts,'C185')==1e-9
    assert parts['D127'][1]=='PMEG4010CEJ-QX'
    name='trial.cir' if a.warm else 'cold.cir';model='vendor.lib' if a.warm else 'controller.lib'
    parent=a.src/name;s=parent.read_text();cap=value(parts,'C186')*(1+a.cap_tol)
    if a.warm:
        s=one(s,'Csh rail za 1e-08 IC=2.5','Csh rail za 1e-10 IC=2.5')
        cold=(a.wiring/'cold.cir').read_text()
        branches=[x for x in cold.splitlines() if x.split(' ')[0] in {'Cbst_package','Rbst_trace','Lbst_loop','Cbootstrap','Rsw_trace','Lsw_loop'}]
        models=[x for x in cold.splitlines() if x.startswith(('.model D_BOOT_MEASURED ','.model VCC_QUAL '))]
        assert len(models)==2
        s=one(s,'.include vendor.lib','.include vendor.lib'+'\n'+'\n'.join(models))
        assert len(branches)>=5
        s=one(s,'Cbst bst sw 1.0000000000000001e-07 IC=6.7','\n'.join(x+(' IC=6.7' if x.startswith('C') else '') for x in branches))
        if a.clock=='high':s,n=re.subn(r'^Vsync .*$', 'Vsync sync 0 3.3',s,flags=re.M);assert n==1
        s='\n'.join(line+' v(padgate,die_cathode)' if line.startswith(('.save ','wrdata ')) else line for line in s.splitlines())+'\n'
    else:
        s,n=re.subn(r'^Dauxin vin ctlvin auxinterface\n.*?(?=^Rrise lo padgate 47$)','',s,flags=re.M|re.S);assert n==1
        s=one(s,'vcc ctlvin LM5146-Q1_TRANS','vcc vin LM5146-Q1_TRANS')
        s=one(s,'v(auxreg) i(Vconverter) i(Vboostload) ','')
        s,n=re.subn(r'(^Rboot_damp .*?\n)(^Lboot_damp .*?\n)(^Cboot_damp .*?\n)','',s,flags=re.M);assert n==1
        assert 'Cshunt rail za 1.02e-10' in s
    s=one(s,'Rcap_land padgate cap_trace 1.62','Rcap_land padgate cap_trace .12')
    s=one(s,'Drelease padgate diode_k dout',f'Drelease padgate die_cathode dout\nLdischarge die_cathode discharge_land {a.discharge_nh:g}n\nRdischarge discharge_land diode_k .07')
    s=one(s,'Rbst_trace bst bst_trace',f'Rboot_local bst cap_land .045\nLboot_local cap_land cap_term {a.nh:g}n\nCboot_local cap_term sw {cap:.12g}'+(' IC=6.7' if a.warm else '')+'\nRbst_trace bst bst_trace')
    (a.out/name).write_text(s)
    shutil.copyfile(a.src/model,a.out/model)
    if a.warm and a.wiring:
        # Bind the same finite TI bootstrap diode representation used for the corresponding cold case.
        shutil.copyfile(a.wiring/'controller.lib',a.out/model)
    (a.out/'binding.json').write_text(json.dumps(dict(fitted_reference_pF=100,lower_gate_R_ohm=47,lower_gate_C_pF=1000,auxiliary_supply=False,local_cap_F=cap,local_loop_nH=a.nh,discharge_loop_nH=a.discharge_nh,xml_sha256=hashlib.sha256(a.xml.read_bytes()).hexdigest(),parent_sha256=hashlib.sha256(parent.read_bytes()).hexdigest(),deck_sha256=hashlib.sha256(s.encode()).hexdigest(),macro_sha256=hashlib.sha256((a.out/model).read_bytes()).hexdigest()),indent=2)+'\n')
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for n in ['src','xml','out']:p.add_argument(n,type=Path)
    p.add_argument('--wiring',type=Path);p.add_argument('--warm',action='store_true');p.add_argument('--clock',choices=['locked','high'],default='locked')
    for n in ('cap-tol','nh','discharge-nh'):p.add_argument('--'+n,type=float,required=True)
    build(p.parse_args())
