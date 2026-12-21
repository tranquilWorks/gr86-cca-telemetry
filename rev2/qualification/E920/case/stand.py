"""Shared bookkeeping for optional, removable case analyses. No issue authority."""
import csv
import hashlib
import io
import json
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent
E = HERE.parent
BOARD = E/'cad/GR86_Rev1.kicad_pcb'
T = E/'thermal'
KIT = E.parents[1]/'reviews/ASC-R2D-B3-E6-engineering/tools'


def require(condition,detail):
    if not condition:
        raise ValueError(detail)


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def inputs():
    require(digest(KIT/'extract.py')=='7948bd41d594c1e1b0537e7908734516e46ba32c4980dbd4b5937bdd7d3c8af9',
            'extraction script')
    require(digest(KIT/'cam_geometry.py')=='80f939ca1a865404aad2a3e16e45f1a321e4490e9ae607d24f36920db70dd980',
            'Gerber parser')
    geom,=read(T/'geometry-HOLD.csv')
    require(digest(BOARD)==geom['pcb_sha256']=='0f3bb50bfd050eca80fc35454d09e192c7d3ddb82fc44edd05978269dc381d2a',
            'native copper')
    parts=json.loads((E/'parts.json').read_text())
    require(parts['U201']['MPN']=='ESP32-S3-WROOM-1-N8R2' and parts['D1111']['MPN']=='S5JHE3_A/H',
            'contact packages')
    return geom


def read(path):
    with Path(path).open() as f:
        rows=list(csv.DictReader(f))
    require(rows and all(None not in r and None not in r.values() for r in rows), str(path))
    return rows


def name(tag):
    return HERE/(tag+'-HOLD.csv')


def write(dst,tag,rows):
    items=list(rows)
    stream=io.StringIO()
    w=csv.DictWriter(stream,fieldnames=list(items[0]),lineterminator='\n')
    w.writeheader()
    for row in items:
        values={}
        for k,v in row.items():
            require(v is not None and (not isinstance(v,float) or math.isfinite(v)),(tag,k,v))
            values[k]=format(v,'.10g') if isinstance(v,float) else v
        w.writerow(values)
    path=dst/name(tag).name
    path.write_text(stream.getvalue())
    print(tag,len(items),flush=True)
    return path


def sites():
    """Thermal model centers and faces. F and B use native top-view coordinates."""
    areas={}
    for group,key in [('contacts','P'),('extra-contact','A')]:
        for i,row in enumerate(read(T/(group+'-HOLD.csv')),1):
            x,y,w,h=(float(row[k+'_mm']) for k in ('x','y','width','height'))
            areas[key+str(i)]=(row['near'],row['face'][0],x+w/2,y+h/2,w,h)
    cover,=read(T/'canopy-HOLD.csv')
    diode,=read(T/'window-HOLD.csv')
    require((float(cover['x1']),float(cover['x2']),float(cover['y1']),float(cover['y2']))==
            (70.5,72.5,17.,29.) and float(diode['x'])==-9.95 and float(diode['y'])==43.45,'cover')
    areas['U201']=('U201','F',71.5,23.,2.,12.)
    areas['D1111']=('D1111','F',-9.95,43.45,2.,4.)
    return areas
