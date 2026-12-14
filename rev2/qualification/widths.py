"""Derive E8 edits from the extracted E7 PCB. No placement or net changes."""
from pathlib import Path
import math, json, sys, re
from collections import Counter
import shapely as sh

BASE=Path(__file__).resolve().parents[1]/'reviews/ASC-R2D-B3-E6-engineering'
POWER={'+3V3':.6,'+5V':1.1,'SENSOR_REG':1.1,'OIL_5V':1.1,'SD_3V3':.6,'OIL_EFUSE_OUT':.9}
FAST=('GPS','USB','CAN','SD_','5V_','3V3_','ADC','AUX','I2C','IMU','XTAL','ESP')
def clearance(net,default):
    return max(default,rules.get(net,0))

rules={}
for rule in (BASE/'cad/GR86_Rev1.kicad_dru').read_text().split('(rule ')[1:]:
    mm=re.search(r'constraint clearance \(min ([.0-9]+)mm',rule)
    if mm:
        for n in re.findall(r"NetName == '([^']+)'",rule):
            rules[n]=float(mm[1])+.015

def width_edits(b):
    old=json.loads((BASE/'evidence/board.json').read_text())
    t=b['t']
    from rails import solve
    _,active=solve(b)
    lines=[sh.LineString([q['a'],q['b']]) for q in t]
    tree=sh.STRtree(lines)
    pads=[(sh.Polygon(poly),q)for q in old['p'] for poly in q['poly'] if len(poly)>2]
    pads_index=sh.STRtree([g for g,q in pads])
    vias=sh.STRtree([sh.Point(q['xy']) for q in b['v']])
    keepouts=[sh.Polygon(poly) for z in old['z'] if z['keep'] and 'EAR_NO_COPPER' in z['name'] for poly in z['poly']]
    changes=[]
    # Size only the bottlenecks. Leave necks at package lands alone and
    # do not tighten the spacing to sensitive neighbors below 0.4 mm.
    for i in sorted(range(len(t)),key=lambda i:-lines[i].length/t[i]['w']):
        row=t[i]; n,l,w=row['n'],row['l'],row['w']
        s=lines[i]
        if n in ('USB_DP','USB_DM'):
            if l==3:
                target=.15
            elif w==.24:
                target=.21
            else:
                continue
        elif i in active and n in POWER and w<POWER[n] and s.length>=.55:
            maxw=min(.6 if n=='+5V' and w<.60 else POWER[n],*(2*(s.distance(g)-.08) for g in keepouts))
            for k in tree.query(s,'dwithin',2.0):
                q=t[k]
                if q['l']!=l or q['n']==n: continue
                margin=.41 if q['n'].startswith(FAST) else .225
                maxw=min(maxw,2*(s.distance(lines[k])-clearance(q['n'],margin))-q['w'])
            for k in vias.query(s,'dwithin',1.8):
                q=b['v'][k]
                if q['n']==n:continue
                maxw=min(maxw,2*(s.distance(sh.Point(q['xy']))-clearance(q['n'],.215))-q['w'])
            for k in pads_index.query(s,'dwithin',1.8):
                poly,q=pads[k]
                if [0,2,3,5].index(l) not in q['l']:continue
                dist=s.distance(poly)
                if q['n']==n and dist<.1:
                    maxw=min(maxw,min(q['size'])*.85)
                else:
                    maxw=min(maxw,2*(dist-clearance(q['n'],.55 if q['ref']=='J201' else .24)))
            target=math.floor(maxw*20)/20
            if target<w+.049:continue
        else:continue
        changes.append([n,l,row['a'],row['b'],w,target])
        row['w']=target
    return changes

if __name__=='__main__':
    edits=width_edits(json.loads(Path(sys.argv[1]).read_text()))
    Path(sys.argv[2]).write_text(json.dumps(edits,indent=1)+'\n')
    print(Counter(q[0] for q in edits))

