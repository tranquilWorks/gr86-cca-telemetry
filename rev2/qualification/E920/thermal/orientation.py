"""Frozen D1111 comparison from eight unissued geometry trials.

Export requires the original local mesh studies. Only row identity, split
coverage, temperature arithmetic and adverse evidence are certified here.
No substitution of the trial geometries for the issued native CAD is allowed.
"""
from pathlib import Path
import sys
from common import read,sha,compare,require

STATUS={164:'original',165:'rotated pilot',166:'rotated two vias',
        167:'rotated via spacing conflict',168:'rotated spacing revised',
        169:'rotated variant',170:'original expanded incomplete via',
        171:'original expanded revised via'}


def trials(geometry,records):
    for number,status in STATUS.items():
        path=geometry/f'filled{number}.json'
        table=records/f'filled{number}-lead70-HOLD.csv'
        rows=read(table)
        require(len(rows)==112,'full split study')
        digest=sha(path)
        source=sha(table)
        for r in rows:
            if r['profile']!='screen'or r['D1111_V']!='1.15':continue
            peak=max(float(r[k])for k in ('anode_max_C','cathode_max_C'))
            yield dict(trial=number,layout=status,filled_json_sha=digest,
                source_table_sha=source,cathode_x_mm=-6.55 if 165<=number<=169 else -13.35,
                line_scale=.90,film=r['h_W_m2K'],display_A=r['display_A'],drop_V=r['D1111_V'],
                power_W=r['D1111_W'],cathode_fraction=r['cathode_fraction'],
                anode_C=r['anode_max_C'],cathode_C=r['cathode_max_C'],hot_C=peak,
                lead_spare_K=r['lead_spare_K'],F1101_C=r['F1101_pad_peak_C'],
                fuse_spare_K=105.-float(r['F1101_pad_peak_C']),status='REJECTED')


def check(data):
    require(len(data)==56,'D1111 trial count')
    for n,status in STATUS.items():
        rows=[r for r in data if int(r['trial'])==n]
        require(len(rows)==7 and len(set(r['filled_json_sha']for r in rows))==1 and
              len(set(r['source_table_sha']for r in rows))==1 and
              {float(r['cathode_fraction'])for r in rows}=={0.,.25,.30,.50,.70,.75,1.},
              'D1111 trial coverage')
        for r in rows:
            x=lambda k:float(r[k])
            require(x('line_scale')==.90 and x('film')==20. and x('display_A')==.75 and
                 x('drop_V')==1.15 and x('power_W')>=.75*1.15 and r['layout']==status
                 and r['status']=='REJECTED'and x('hot_C')==max(x('anode_C'),x('cathode_C'))
                 and x('lead_spare_K')<0 and abs(x('lead_spare_K')+x('hot_C')-100.)<1.e-5
                 and abs(x('fuse_spare_K')+x('F1101_C')-105.)<1.e-5,'orientation evidence')
        thirty=next(r for r in rows if r['cathode_fraction']=='0.3')
        require((float(thirty['F1101_C'])>105.)==(165<=n<=169),'orientation sensitivity')


if __name__=='__main__':
    require(len(sys.argv)==3,'pass original trial geometry and mesh directories')
    compare('orientation-HOLD.csv',trials(Path(sys.argv[1]),Path(sys.argv[2])),True)
