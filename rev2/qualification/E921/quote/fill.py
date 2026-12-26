"""Separate all resin-cap candidates from component drills in the delivered PTH file."""
from collections import Counter, defaultdict
import csv
from decimal import Decimal as D
from hashlib import sha256
import io
import json
from pathlib import Path
import re
import sys
import zipfile

Q=Path(__file__).resolve().parent
B=Q.parent/'case/bores-HOLD.csv'


def parse(text):
    tools={}
    holes=defaultdict(list)
    kind=None
    token=r'X(-?[\d.]+)Y(-?[\d.]+)'
    assert text.startswith('M48\n') and '\nMETRIC\n' in text and '\n%\nG90\nG05\n' in text
    for line in text.splitlines():
        if line.startswith('; #@! TA.AperFunction,Plated,PTH,'):
            kind=line.split(',')[-1]
            assert kind in ('ViaDrill','ComponentDrill')
        elif (m:=re.fullmatch(r'(T\d+)C([\d.]+)',line)):
            assert kind and m[1] not in tools
            tools[m[1]]=(kind,D(m[2]))
            kind=None
        elif line in tools:
            tool=line
        elif line.startswith('X'):
            m=re.fullmatch(token+'(?:G85'+token+')?',line)
            assert m
            holes[tool].append((D(m[1]),-D(m[2]),m[3] is not None))
        else:
            assert line.startswith(';') or line in ('M48','FMAT,2','METRIC','%','G90','G05','M30'),line
    assert len(tools)==len(holes)==7 and text.rstrip().endswith('M30')
    return tools,holes


def classify(text):
    tools,holes=parse(text)
    with B.open() as f:
        rows=list(csv.DictReader(f))
    index=defaultdict(dict)
    for r in rows:
        faces=index[D(r['x']),D(r['y'])]
        assert r['side'] not in faces
        faces[r['side']]=r
    assert len(index)==903 and len(rows)==1806
    result=[]
    for tool,(kind,drill) in tools.items():
        hits=holes[tool]
        slots=sum(k for _,_,k in hits)
        stats=Counter()
        if kind=='ViaDrill':
            assert not slots and D('.20')<=drill<=D('.40')
            for x,y,_ in hits:
                # Position file uses absolute native Y down. Excellon uses Y up and three decimals.
                matches=[p for p in index if abs(p[0]-x)<=D('.0005') and abs(p[1]-y)<=D('.0005')]
                assert len(matches)==1,(tool,x,y)
                v=index.pop(matches[0])
                assert v.keys()=={'F','B'} and v['F']['net']==v['B']['net']
                assert all(D(q['diameter'])==drill and D(q['land'])>=drill+D('.15') for q in v.values())
                stages={q['stage'] for q in v.values()}
                assert len(stages)==1
                stats[stages.pop()]+=1
                stats['near']+=min(D(q['bore_clear_mm']) for q in v.values())<=D('.35')
        else:
            assert drill>=D('.60')
        result.append(dict(tool=tool,diameter_mm=drill,kind=kind,round_hits=len(hits)-slots,slots=slots,
            minimum_caps=stats['fill and cap'],tent_or_cap=stats['confirm tent or cap'],
            via_bores_within_350um=stats['near'],requested_caps=len(hits) if kind=='ViaDrill' else 0,
            request='resin fill, planar copper caps, both faces' if kind=='ViaDrill' else 'leave open for insertion',
            status='HOLD'))
    assert not index
    for field,n in dict(round_hits=951,slots=4,requested_caps=903,minimum_caps=56,tent_or_cap=12).items():
        assert sum(r[field] for r in result)==n
    return result


def verify(write=False):
    name='GR86_Rev1-PTH.drl'
    with zipfile.ZipFile(Q/'CAM-HOLD.zip') as a:
        payload=a.read(name)
    assert sha256(payload).hexdigest()==json.loads((Q/'readback-HOLD.json').read_bytes())['films'][name]
    text=payload.decode('ascii')
    rows=classify(text)
    for original,changed in [('ViaDrill','ComponentDrill'),('ComponentDrill','ViaDrill'),
                              ('X17.4Y-23.5','X17.4Y-23.501'),('T3C0.400','T3C0.300'),
                              ('G85X15.18Y7.0',''),('T4C0.600','T4C0.300')]:
        assert original in text
        try:
            classify(text.replace(original,changed,1))
        except AssertionError:
            continue
        raise AssertionError('accepted changed drill '+original)
    s=io.StringIO()
    w=csv.DictWriter(s,fieldnames=rows[0],lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
    if write: (Q/'fill-HOLD.csv').write_text(s.getvalue())
    assert (Q/'fill-HOLD.csv').read_text()==s.getvalue()
    print(sum(x['via_bores_within_350um'] for x in rows),'via bores at most 350 um from an aperture.')
    print('903 matched POFV candidates, 52 open insertion features. Six drill mutations rejected. HOLD.')


if __name__=='__main__':
    assert __debug__ and sys.argv[1:] in ([],['--write'])
    verify(write=bool(sys.argv[1:]))
