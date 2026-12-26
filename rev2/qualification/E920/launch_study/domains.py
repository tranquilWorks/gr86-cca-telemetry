"""Check the two GND domains independently on native 254 and 255.

Hash the actual sparse edges after plane union, erosion, clipping, plating,
electrode rasterization and solver numbering. The positive SENSOR_REG path
is unchanged and is checked directly, including both pickup traces.
"""
from pathlib import Path
from hashlib import sha256
import json
import lzma
import tempfile

import sense
import sys
sys.path.insert(0,str(sense.BASE/'buck'))
import input_sensorac
from inlet import require

REFERENCE='bb140bcef8f30c64b0b713c52bd41eec89ac9c5779939802e54449a9c1c48e9e'


def pair():
    prev=(sense.BASE/'design/controls/254.json.xz').read_bytes()
    prior=lzma.decompress(prev)
    require(sha256(prior).hexdigest()==REFERENCE,'prior full K9 extraction')
    old=json.loads(prior)
    with tempfile.TemporaryDirectory() as work:
        new=sense.extract(Path(work))
    require(old['t']==new['t'] and old['v']==new['v'],'routing changed')
    require(set(old['fp'])==set(new['fp']) and
            {k for k in old['fp']if old['fp'][k]!=new['fp'][k]}=={'R816'},'changed component')
    require([p for p in old['p'] if p['ref']!='R816']==[p for p in new['p'] if p['ref']!='R816'],
            'non-R816 pad change')
    for board in (old,new):
        require({p['n'] for p in board['p'] if p['ref']=='R816'}=={'CARD_MON','SD_3V3'},
                'R816 pin nets')
    require([z for z in old['z']if z['n']=='SENSOR_REG']==[z for z in new['z']if z['n']=='SENSOR_REG'],
            'changed sense metal')
    return old,new


def profiles():
    for label,h,offset,width,hot in (
            ('thin',.05,.25,.80,True),('fine',.04,.50,.80,True),
            ('ordinary',.05,0.,.90,True),('cold',.04,.50,1.,False)):
        yield ('local',label,'U1401.4',sense.RETURN,h*2.5,offset,width,hot,False,
               125. if hot else -40.,(7.,17.,77.,84.))
    (net,common,pins,base),=(q for q in input_sensorac.NETWORKS if q[0]=='GND')
    for label,hot,offset,scale,width,wide,temp in (
            ('nominal',False,0.,1.,.90,False,100.),('thin',True,.25,1.,.80,False,125.),
            ('fine',True,.5,.8,.80,False,125.),('wide',False,0.,1.,.90,True,-40.),
            ('grid',False,.5,.8,.90,True,-40.)):
        yield ('outlets',label,common,pins.split(),round(base*scale,6),offset,
               width,hot,wide,temp,(2.,-9.,95.,94.))


def sparse(board,common,pins,h,offset,width,hot,wide,temp,limits):
    if wide:
        board=dict(board,t=[dict(t,w=t['w']*1.2) for t in board['t']])
    size,edges=sense.board.foil.mesh(
        board,'GND',common,pins,h=h,temp=temp,corner=hot,
        stack='7628B' if hot else 'nominal',offset=offset,
        clip=sense.board.box(*limits),track_width=width)
    return size,len(edges),sha256(edges.tobytes()).hexdigest()


def rows():
    sense.board.artwork.toolcheck()
    boards=pair()
    for domain,label,*args in profiles():
        a,b=(sparse(v,*args) for v in boards)
        common,pins,h,offset,width,hot,wide,temp,limits=args
        yield dict(domain=domain,profile=label,source=common,terminals=len(pins),
                mesh_mm=h,offset=offset,minX=limits[0],minY=limits[1],maxX=limits[2],maxY=limits[3],
                width=1.2 if wide else width if hot else 1.,temperature_C=temp,
                vertices254=a[0],vertices255=b[0],edges254=a[1],edges255=b[1],
                digest254=a[2],digest255=b[2],identical=a==b)
