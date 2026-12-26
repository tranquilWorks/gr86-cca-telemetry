#!/usr/bin/env python3
"""Replay the B, C or D fixture using its own copper matrices in a clean interpreter."""
from pathlib import Path
import argparse
import csv
from hashlib import sha256
import subprocess
import sys
import tempfile


def execute(family,table):
    source=Path(__file__).resolve().parent.parent/(family+'-mesh')
    sys.path.insert(0,str(source))
    import verify as m
    v=getattr(m,'solver',m)
    v.CHECK(v.HERE==source,'fixture geometry')
    import card_history as c,feed
    data=v.c.load(table)
    profiles=c.opening_commands(data)
    with tempfile.TemporaryDirectory()as tmp:
        exe=c.m.s.build(tmp,c.connected_source())
        wd=Path(tmp)
        for text in profiles(data,False):
            t=text.split()
            if not t[0].endswith(('_near','_loss')):
                continue
            v.CHECK(t[15]=='0.09','release duration')
            for i,j in ((1,.23),(2,.22793)):
                v.near(t[28+2*18+i],1.01*j)
            t[17]='0.005'
            for target in ('4.0','4.08'):
                t[32]=t[44]=target
                line=' '.join(t)
                (wd/'in').write_text(line+'\n')
                subprocess.run([exe,'in','out'],cwd=wd,check=True,timeout=180)
                raw=(wd/'out').read_bytes()
                rows=list(csv.DictReader(raw.decode().splitlines(),fieldnames=feed.FIELDS))
                v.CHECK(len(rows)==4 and rows[2]['band']=='2','feed window')
                row=rows[2]
                high=max(float(row['max_feed_mA']),-float(row['min_feed_mA']))
                yield dict(family=family,board=v.FINGER,id=row['id'],uF=2.*float(target),
                           peak_mA=high,drop_mV=float(row['gap_mV']),margin_mA=244.-high,
                           margin_mV=50.-float(row['gap_mV']),peak_at_us=float(row['max_at_us']),
                           drop_at_us=float(row['gap_at_us']),stimulus=sha256(line.encode()).hexdigest(),
                           trajectory=sha256(raw).hexdigest())


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('family',choices=('b','c','d'))
    cli.add_argument('--table',type=Path,default=Path(__file__).resolve().parent.parent)
    args=cli.parse_args()
    if not __debug__:
        cli.error('enable assertions')
    records=list(execute(args.family,args.table.resolve()))
    writer=csv.DictWriter(sys.stdout,tuple(records[0]),lineterminator='\n')
    writer.writeheader()
    writer.writerows(records)

