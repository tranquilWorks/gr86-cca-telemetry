"""Apply the separately powered floating gate driver and bias-ready interlock to the discharged fixtures."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
from sepic_enable import bind as interlock

def build(source, warm, output, corner, target):
    interlock(source, output, corner)
    f = output/'cold.cir'
    deck = f.read_text()
    reference = (warm/'trial.cir').read_text()
    driver = reference[reference.index('Rinput_ho '):reference.index('Rsh ls 0')]
    driver = re.sub(r' IC=[0-9.]+', '', driver)
    # Quiescent current starts at zero on a discharged reservoir, reaches the screened
    # 1 mA load once powered, and always draws current from the driver supply.
    driver = driver.replace('Iucc_idle drvdd sw 1m','Bucc_idle drvdd sw I={.001*max(0,min(1,v(drvdd,sw)/4.5))}')
    deck = deck[:deck.index('Rgh ho gh ')] + driver + deck[deck.index('Dfree ls sw '):]
    low = reference[reference.index('Rrise lo padgate '):reference.index('.options ')]
    deck = deck[:deck.index('Rrise lo padgate ')] + low + deck[deck.index('Rbias_ok_top '):]
    charge = reference[reference.index('Dexternal_boot '):reference.index('Rrise lo padgate ')]
    deck = deck.replace('Dexternal_boot vcc bst dout', charge.rstrip())
    for anchor, value in [('Rbias_ok_top auxreg okin ', '26646.6' if corner=='early' else '26753.4'),
                          ('Rboot_damp bst damp_land ', '.045'),
                          ('Lboot_damp damp_land damp_cap ', '1.5n'),
                          ('Cboot_damp damp_cap sw ', '4.465n' if corner=='late' else '4.935n')]:
        deck,k=re.subn('(?m)^'+re.escape(anchor)+r'\S+$',anchor+value,deck)
        assert k==1
    deck,k=re.subn(r'\([\d.]+-v\(auxreg\)\)/\.50',f'({target:g}-v(auxreg))/.50',deck)
    assert k==1
    deck=re.sub(r'(?m)^(\.save [^\n]+)',r'\1 v(drvdd) v(gh) v(drvout) v(highgatepad) v(lo) @mupper[id] @mlower[id]',deck)
    assert 'IC=7.7' not in deck and 'Rexternal_high drvout highgatepad' in deck
    f.write_text(deck)
    (output/'floating.json').write_text(json.dumps(dict(source_sha256=hashlib.sha256((source/'cold.cir').read_bytes()).hexdigest(),
      warm_sha256=hashlib.sha256(reference.encode()).hexdigest(),deck_sha256=hashlib.sha256(deck.encode()).hexdigest(),target_V=target,
      enable_divider_nominal_top_ohm=26700,enable_divider_nominal_bottom_ohm=10000,corner=corner),indent=2)+'\n')
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('source','warm','output'):p.add_argument(n,type=Path)
    p.add_argument('corner',choices=['early','late']);p.add_argument('target',type=float);build(**vars(p.parse_args()))
