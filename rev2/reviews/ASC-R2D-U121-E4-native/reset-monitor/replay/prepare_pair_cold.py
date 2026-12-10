"""Build two discharged timing decks from the issued stimuli and the fitted active MOSFET pair."""
import argparse,csv,hashlib,json,shutil
from pathlib import Path
from issued import HASHES
from native import read,verify
from pair_issued import check
from stream_cold import fitted_deck

def run(a):
    parts=read(a.xml);verify(parts,json.loads(a.contract.read_text()));check(parts)
    if hashlib.sha256(a.timing.read_bytes()).hexdigest()!=HASHES['timing']:raise ValueError('unexpected issued data')
    with a.timing.open() as source:rows=list(csv.DictReader(source))
    for key in a.rows:
        dest=a.out/str(key);dest.mkdir(parents=True,exist_ok=True)
        for name in ('controller.lib','.spiceinit'):shutil.copyfile(a.libraries/str(key)/name,dest/name)
        if hashlib.sha256((dest/'controller.lib').read_bytes()).hexdigest()!='b50172fe7075d3119edd09a43935f8a56d83e62662f4fef305be43a4d1df8daf':raise ValueError('unexpected controller model')
        deck=fitted_deck(parts,rows[key-1])
        if not all(s in deck for s in ('upper_channel SW(Ron=','lower_channel SW(Ron=','Cgh gh sw 2214p','Cgl gl ls 834p')):raise ValueError('device model mismatch')
        (dest/'cold.cir').write_text(deck)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ('xml','contract','timing','libraries','out'):p.add_argument(arg,type=Path)
    p.add_argument('--rows',nargs='+',type=int,default=[14,130])
    run(p.parse_args())
