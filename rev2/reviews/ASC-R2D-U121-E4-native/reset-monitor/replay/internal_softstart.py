"""Build discharged switching trials using the controller's internal soft-start current."""
import argparse
import hashlib
import json
import re
import shutil
from pathlib import Path

def prepare(base, dest, capacitor_nf, divider_kohm):
    original = (base / 'cold.cir').read_text()
    def change(deck, pattern, update):
        result, count = re.subn(pattern, update, deck, flags=re.M)
        if count != 1:
            raise ValueError(pattern)
        return result
    deck = change(original, r'^Rassist clock ss [^\n]+\n', '')
    def capacitor(match):
        return 'Css ss 0 ' + str(float(match[1]) * capacitor_nf / 220)
    deck = change(deck, r'^Css ss 0 (\S+)$', capacitor)
    def divider(match):
        return 'Rtriphi clock level ' + str(float(match[1]) * divider_kohm / 30.1)
    deck = change(deck, r'^Rtriphi clock level (\S+)$', divider)
    dest.mkdir(exist_ok=True, parents=True)
    for name in ('.spiceinit', 'controller.lib'):
        shutil.copyfile(base / name, dest / name)
    (dest / 'cold.cir').write_text(deck)
    (dest / 'trial.json').write_text(json.dumps(dict(source_deck_sha256=hashlib.sha256(original.encode()).hexdigest(),input_row=base.name,R137_fitted=False,C137_nF=capacitor_nf,R138_kohm=divider_kohm,other_external_components_unchanged=True),indent=2)+'\n')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('source',type=Path);p.add_argument('dest',type=Path)
    p.add_argument('--cap-nf',required=True,type=float);p.add_argument('--divider-kohm',default=30.1,type=float)
    a=p.parse_args();prepare(a.source,a.dest,a.cap_nf,a.divider_kohm)
