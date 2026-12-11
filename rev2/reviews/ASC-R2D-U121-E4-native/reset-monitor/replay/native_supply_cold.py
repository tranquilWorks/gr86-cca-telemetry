"""Connect the discharged main controller to the rectified input and use the auxiliary output only for floating rails."""
import argparse,hashlib,json,re,shutil
from pathlib import Path
def bind(src,out,lower,method):
    orig=(src/'cold.cir').read_text();s=orig
    for line in ('Dauxin vin ctlvin auxinterface','Cauxin ctlvin 0 100n','Dreverse vcc ctlvin auxinterface','Daux auxreg vcc auxinterface'):
        assert s.count(line)==1
        s=s.replace(line,'')
    s=s.replace('vcc ctlvin LM5146-Q1_TRANS','vcc vin LM5146-Q1_TRANS')
    s=s.replace('Ducc_vcc vcc drive_diode dout','Ducc_vcc auxreg drive_diode dout')
    # Draw zero idle current while unpowered and 2.3 mA at operating bias.
    s=s.replace('Cauxreserve auxreg', 'Bic_idle vcc 0 I={.0023*max(0,min(1,v(vcc)/5))}\nCauxreserve auxreg')
    s,n=re.subn(r'(?m)^Rrise lo padgate \S+',f'Rrise lo padgate {lower:g}',s);assert n==1
    if method=='gear':s=s.replace('method=trap xmu=.49','method=gear')
    assert 'ctlvin' not in s and 'Dexternal_boot auxreg boot_rectified dout' in s
    out.mkdir(parents=True,exist_ok=True);(out/'cold.cir').write_text(s);shutil.copyfile(src/'controller.lib',out/'controller.lib')
    (out/'native-supply.json').write_text(json.dumps(dict(baseline_sha256=hashlib.sha256(orig.encode()).hexdigest(),deck_sha256=hashlib.sha256(s.encode()).hexdigest(),main_VIN='protected primary input',main_VCC='internal regulator',low_R_ohm=lower,method=method),indent=2)+'\n')
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('src','out'):p.add_argument(n,type=Path)
    p.add_argument('lower',type=float);p.add_argument('method');bind(**vars(p.parse_args()))
