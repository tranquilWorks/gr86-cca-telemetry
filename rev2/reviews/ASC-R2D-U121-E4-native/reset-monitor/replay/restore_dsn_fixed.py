"""Restore original DSN fixed copper omitted from the SES, and snap exchange coordinates to native endpoints."""
import argparse
import collections
import json
import math
import re
from pathlib import Path
from combine_routes import COPPER,NET,NUM

def mm(x,y):return round(float(x)*1e6),round(float(y)*1e6)
def dsnxy(x,y):return round(float(x)*1000),-round(float(y)*1000)
def number(v):return f'{v/1e6:.6f}'.rstrip('0').rstrip('.') or '0'
def items(text):
    codes={int(k):n for k,n in NET.findall(text)}
    for match in COPPER.finditer(text):
        block=match[0];net=codes[int(NUM.search(block)[1])]
        via=match[1]=='via';layer='via' if via else re.search(r'\(layer "([^"]+)',block)[1]
        labels=('at',) if via else ('start','end')
        points=[]
        for label in labels:
            x,y=re.search(r'\('+label+r' (\S+) ([^) ]+)\)',block).groups();points.append(mm(x,y))
        yield net,layer,points,block

def run(a):
    src=a.base.read_text();imported=a.imported.read_text();dsn=a.dsn.read_text();dsn=dsn[dsn.index('(wiring'):]
    anchors=collections.defaultdict(set);original={};netcodes={n:int(k) for k,n in NET.findall(src)}
    def key(n,l,points):return (n,l,tuple(sorted(points)))
    for n,l,pts,t in items(src):
        for x,y in pts:anchors[n,x//1000,y//1000].add((x,y))
        original.setdefault(key(n,l,pts),t)
    def snap(n,pt):
        x,y=pt
        candidates=[p for i in range(x//1000-1,x//1000+2) for j in range(y//1000-1,y//1000+2) for p in anchors.get((n,i,j),()) if math.dist(pt,p)<220]
        return min(candidates,key=lambda v:(math.dist(pt,v),v)) if candidates else pt
    bynet=collections.defaultdict(list)
    for k in original:bynet[k[:2]].append(k)
    def fixed_key(n,l,points):
        k=key(n,l,points)
        if k in original:return k
        def distance(candidate):
            u=candidate[2]
            return min(max(math.dist(x,y) for x,y in zip(points,z)) for z in (u,u[::-1]))
        best=min(bynet[n,l],key=distance)
        if distance(best)>250:raise ValueError(('unmatched fixed copper',k,distance(best)))
        return best
    blocks={};count=0
    for m in re.finditer(r'\(wire\s+\(path ([^()]+?)\)\s*\(net ("[^"]+"|[^()]+)\)\s*\(type fix\)\)',dsn):
        arr=m[1].split();l=arr[0];n=m[2].strip('"');points=[snap(n,dsnxy(*arr[i:i+2])) for i in range(2,len(arr),2)]
        for a0,b0 in zip(points,points[1:]):
            k=fixed_key(n,l,(a0,b0));blocks[k]=original[k]
        count+=1
    for m in re.finditer(r'\(via "[^"]+"\s+(\S+)\s+(\S+)\s*\(net ("[^"]+"|[^()]+)\)\s*\(type fix\)\)',dsn):
        n=m[3].strip('"');k=fixed_key(n,'via',[snap(n,dsnxy(m[1],m[2]))]);blocks[k]=original[k];count+=1
    if count!=dsn.count('(type fix)'):raise ValueError(('missing fixed items',count,dsn.count('(type fix)')))
    fixed=len(blocks);dupes=0
    for n,l,pts,t in items(imported):
        points=[snap(n,p) for p in pts];k=key(n,l,points)
        if k in blocks:dupes+=1;continue
        if l!='via' and points[0]==points[-1]:continue
        if k in original:blocks[k]=original[k];continue
        for label,(x,y) in zip(('at',) if l=='via' else ('start','end'),points):
            t=re.sub(r'\('+label+r' \S+ [^) ]+\)',f'({label} {number(x)} {number(y)})',t,count=1)
        blocks[k]=NUM.sub('(net '+str(netcodes[n])+')',t)
    text=COPPER.sub('',src);k=text.index('\n\t(zone')+1
    a.out.write_text(text[:k]+''.join(blocks.values())+text[k:]);print('fixed',fixed,'duplicate exchange items',dupes,'total',len(blocks))
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('base','imported','dsn','out'):p.add_argument(n,type=Path)
    run(p.parse_args())
