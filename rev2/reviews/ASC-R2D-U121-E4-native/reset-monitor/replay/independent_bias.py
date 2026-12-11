"""Feed the floating rails separately and retain the controller's native input feedforward and internal VCC."""
import argparse,hashlib,json,re,shutil
from pathlib import Path
def bind(source,out,diode,low_r):
    old=(source/'trial.cir').read_text();deck=old
    for line in ('Dauxin vin ctlvin auxdiode','Cauxin ctlvin 0 100n IC=7','Dreverse vcc ctlvin auxdiode','Daux auxdrive vcc auxdiode','Vauxmon auxreg auxdrive 0'):
        assert deck.count(line)==1,line;deck=deck.replace(line,'')
    deck=deck.replace('vcc ctlvin LM5146-Q1_TRANS','vcc vin LM5146-Q1_TRANS').replace('v(ctlvin)','v(vin)')
    deck=deck.replace('Ducc_vcc vcc drive_diode dout','Ducc_vcc auxreg drive_diode dout')
    deck,n=re.subn(r'(?m)^Rrise lo padgate \S+',f'Rrise lo padgate {low_r:g}',deck);assert n==1
    # External bias is present only on the cathode side of the internal
    # bootstrap diode. The low-side driver remains on the IC's internal LDO.
    if diode=='buffer':
        deck,n=re.subn(r'(?m)^Dexternal_boot auxreg boot_rectified dout','Dexternal_boot drvdd boot_rectified dout',deck);assert n==1
    deck='\n'.join(row+' @dh[id] @dl[id] v(ia) v(startbias)' if row.startswith(('.save ','wrdata ')) else row for row in deck.splitlines())+'\n'
    out.mkdir(parents=True,exist_ok=True);(out/'trial.cir').write_text(deck);shutil.copyfile(source/'vendor.lib',out/'vendor.lib')
    (out/'binding.json').write_text(json.dumps(dict(parent_sha256=hashlib.sha256(old.encode()).hexdigest(),deck_sha256=hashlib.sha256(deck.encode()).hexdigest(),bootstrap_supply=diode,lower_on_resistance_ohm=low_r,controller_VIN='protected power input',controller_VCC='internal LDO'),indent=2)+'\n')
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('source',type=Path);p.add_argument('out',type=Path);p.add_argument('diode',choices=['aux','buffer']);p.add_argument('low_r',type=float);bind(**vars(p.parse_args()))
