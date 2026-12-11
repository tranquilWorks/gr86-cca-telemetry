"""Bind a bootstrap startup fixture to the feedback resistance in its verified issued row."""
import argparse
import csv
import hashlib
import json
import re
import shutil
from pathlib import Path


def bind(template,before,after,out,index):
    def issued(root):
        with (root/'issued.csv').open() as f:
            row,=[r for r in csv.DictReader(f) if r['source']=='timing' and r['source_row']==str(index)]
        buf=(root/row['deck_sha256']/'board.cir').read_bytes()
        assert hashlib.sha256(buf).hexdigest()==row['deck_sha256']
        return row,re.findall(r'(?m)^Rauxupper rail fb \S+$',buf.decode()).pop()
    old,old_line=issued(before);new,new_line=issued(after)
    assert old['deck_sha256']==new['previous_hash'] and old_line!=new_line
    deck=(template/'cold.cir').read_text();assert deck.count(old_line+'\n')==1
    out.mkdir(parents=True,exist_ok=True)
    (out/'cold.cir').write_text(deck.replace(old_line+'\n',new_line+'\n'))
    shutil.copyfile(template/'controller.lib',out/'controller.lib')
    details=json.loads((template/'bounds.json').read_text())
    details.update(timing_row=index,old_issued_sha256=old['deck_sha256'],new_issued_sha256=new['deck_sha256'],
                   original_feedback=old_line,revised_feedback=new_line,original_fixture_sha256=hashlib.sha256(deck.encode()).hexdigest())
    (out/'bounds.json').write_text(json.dumps(details,indent=2)+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('template','before','after','out'):p.add_argument(key,type=Path)
    p.add_argument('index',type=int)
    a=p.parse_args();bind(**vars(a))
