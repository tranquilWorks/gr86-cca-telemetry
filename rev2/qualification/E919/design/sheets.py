"""Build the E9.19 native KiCad hierarchy from sealed E9.18. Only fresh outputs."""
from pathlib import Path

import json,re,uuid,shutil,sys

OLD=Path(__file__).resolve().parents[2]/'E918'
SRC=OLD/'cad'
OUT=Path(sys.argv[1]).resolve()
assert __debug__ and not OUT.exists(), "Use a new scratch project with assertions"
shutil.copytree(SRC,OUT)

def uid(key):
    return str(uuid.uuid5(uuid.NAMESPACE_URL,'gr86/e919/'+key))
def quote(s):return json.dumps(s,ensure_ascii=False)
parts=json.loads((OLD/'parts.json').read_text())
changed=set()
def setpart(r,value,drawing,desc,mpn=None,maker=None,code=None,url=None,copy=None,footprint=None):
    old=parts.get(r,{})
    p=parts[r]=dict(parts[copy] if copy else old)
    p.update(Reference=r,id=old.get('id',uid(r)),Description=desc,Value=value,Drawing=drawing,
             Qualification='E9.19 engineering HOLD. Verify exact grade, intake, placement, limits and first article.')
    if footprint:p['Footprint']='RevB:'+footprint
    if mpn:
        assert maker and url and code
        p.update(MPN=mpn,SupplierMPN=mpn,Manufacturer=maker,LCSC=code,Datasheet=url,
                 ProcurementRoute='JLC_LIBRARY_RECHECK',ProcurementURL='https://jlcpcb.com/partdetail/'+code)
    changed.add(r)
sei='SEI(Stackpole Elec)'
rncf='https://seielect.com/Catalog/SEI-RNCF.pdf'
def source(c):return 'https://www.lcsc.com/product-detail/'+c+'.html'
setpart('R156','2k /0.01% 2ppm','2k 0.01%','W grade lower leg in parallel with R174. Return to quiet ground at the converter.',
        'RNCF0603TKW2K00',sei,'C6408099',rncf)
setpart('R153','100mR /1% MAIN OUTPUT ISOLATION','100mR 1%','100 mOhm isolation. Bound the unload peak and the load-side minimum at full current.',
        'WSLP0603R1000FEA','Vishay','C2084234','https://www.vishay.com/docs/30122/wslp.pdf')
setpart('C170','330p /50V C0G 1%','330p 1%','Feedforward across R155. Pair with the 100 mOhm R153 and W grade R156.',
        'C0603C331F5GACAUTO','KEMET','C1865070',source('C1865070'))
for r in ['C802','C805']:
    setpart(r,'4.7n /50V C0G 5%','4n7 5%','U801 CT to VIN. Total 9.4 nF nominal. Allow at least 90 ms to first access on each attempt.',
            'GRM1885C1H472JA01D','Murata Electronics','C85980',source('C85980'))
setpart('C132','1.5n /50V C0G 1%','1n5 1%','EN filter to limit negative feedthrough. Place close to U121 pin 18.',
        'C0603C152F5GACAUTO','KEMET','C1845657',source('C1845657'))
setpart('C141','1n /50V C0G','1n C0G','Gate filter from U123 OUTA to ground. Check positive and negative EN tracking.',copy='C134')
setpart('R140','680k /1%','680k 1%','Weak VIN bias to EN. Check reverse conduction and turn-off with R126.',
        'RC0603FR-07680KL','YAGEO','C137690',source('C137690'),copy='R126')
for p in parts.values():
    for k in ('Qualification','Description'):
        if k in p:p[k]=p[k].replace('E9.18 engineering','E9.19 engineering')
lib={}
base={}
for path in SRC.glob('*.kicad_sch'):
    for line in path.read_text().splitlines():
        if line.startswith('(symbol "'):lib[line.split('"')[1]]=line
        if line.startswith('(symbol (lib_id'):
            base[re.search('Reference" "([^"]+)',line)[1]]=line
def num(x):return str(round(x,5))
def ref_of(line):return re.search('Reference" "([^"]+)',line)[1]
def xy(line):
    return [tuple(map(float,m)) for m in re.findall(r'\((?:xy|at) ([-.\d]+) ([-.\d]+)',line)]
def add(line): extra.append(line)
def wire(x,y,a,b):
    assert (x==a) != (y==b),(x,y,a,b)
    add(f'(wire (pts (xy {x} {y}) (xy {a} {b})) (stroke (width 0.23) (type default)) (uuid "{uid(sheet+str((x,y,a,b)))}"))')
def junction(x,y):
    add(f'(junction (at {x} {y}) (diameter 1.02) (color 0 0 0 0) (uuid "{uid(sheet+"junction"+str((x,y)))}"))')
def nc(x,y):add(f'(no_connect (at {x} {y}) (uuid "{uid(sheet+"nc"+str((x,y)))}"))')
def label(s,x,y,local=False,reverse=False):
    typ='label' if local else 'global_label'
    shape='' if local else ' (shape bidirectional)'
    add(f'({typ} "{s}"{shape} (at {x} {y} {180 if reverse else 0}) (effects (font (size 1.2446 1.2446)) (justify {"right" if reverse else "left"})) (uuid "{uid(sheet+s+str((x,y)))}"))')
def text(s,x,y,title=False,size=None):
    sz=size or (2.65 if title else 1.87)
    color='0 99 93' if title else '22 49 65'
    add(f'(text {quote(s)} (at {x} {y} 0) (effects (font (size {sz} {sz}) {"(bold yes)" if title else ""} (color {color} 1)) (justify left)) (uuid "{uid(sheet+"text"+str((x,y)))}"))')
def mark(src,ref,x,y):
    line=base[src]
    a,b=xy(line)[0]
    line=re.sub(r'\(at ([-.\d]+) ([-.\d]+) ',lambda m:f'(at {num(x+float(m[1])-a)} {num(y+float(m[2])-b)} ',line)
    line=re.sub(r'\(uuid "([^"]+)"',lambda m:'(uuid "'+uid(ref+m[1])+'"',line)
    add(line.replace('"'+src+'"','"'+ref+'"'))
def ground(n,x,y):mark(power_ref,'#PWR'+str(page)+'8'+str(n).zfill(2),x,y)
def instance(r,key,x,y,style='v',dy=0,dx=0):
    p=parts[r]
    libs.add(key)
    s=f'(symbol (lib_id "{key}") (at {x} {y} 0) (unit 1) (in_bom yes) (on_board yes) (dnp no) (uuid "{p["id"]}") '
    off,offset,align={'v':(2.65,0,'(justify left)'), 'vl':(-2.65,0,'(justify right)'), 'h':(0,-4.6,''), 'ic':(0,-90.15,''),'ldo':(0,-24.7,''),'fet':(0,-18.6,'')}[style]
    for n in ['Reference','Value','Drawing','Footprint','Datasheet','MPN','Manufacturer','Height','Assembly','SupplierMPN','LCSC','ProcurementRoute','ProcurementURL','Description','Qualification']:
        if n not in p: continue
        k='private ' if n=='Drawing' else ''
        if n in ['Reference','Drawing']:
            xp=num(x+off+dx);yp=num(y+offset+dy+(-1.66 if n=='Reference' else 1.66))
            spec='(size 1.8669 1.8669) (bold yes)' if n=='Reference' else '(size 1.59 1.59)'
            s+=f'(property {k}"{n}" {quote(p[n])} (at {xp} {yp} 0) (effects (font {spec} (color 22 49 65 1)) {align})) '
        else:s+=f'(property "{n}" {quote(p[n])} (at {x} {y} 0) (effects (font (size 1.524 1.524)) (hide yes))) '
    for i in re.findall(r'\(number "(\d+)"',lib[key]):
        s+=f'(pin "{i}" (uuid "{uid(r+"."+i)}")) '
    add(s+f'(instances (project "GR86_Rev1" (path "{path_id}" (reference "{r}") (unit 1)))))')
def trunk(x,piny,ys):
    for i,y in enumerate(ys):
        wire(x,y,piny,y)
        if i:wire(x,ys[i-1],x,y)
        if 0<i<len(ys)-1:junction(x,y)
def cap(r,x,y,style='v'):instance(r,'H2:C_c0ebb9c',x,y,style)
def res(r,x,y,style='v'):instance(r,'H2:R_e1a86e8' if style=='h' else 'H2:R_5d114dc',x,y,style)
def field(line,name,val):
    return re.sub(r'(\(property (?:private )?"'+name+r'" )"[^"]*"',lambda m:m[1]+quote(val),line)

def add_bias():
    text('Enable tracking',411.48,262.89,True)
    res('R140',416.56,281.94)
    cap('C141',459.74,281.94)
    wire(416.56,271.78,416.56,276.86); label('5V_VIN',416.56,271.78)
    wire(416.56,287.02,416.56,292.10); label('5V_EN',416.56,292.10)
    wire(459.74,271.78,459.74,276.86); label('5V_UV_RELEASE',459.74,271.78)
    wire(459.74,287.02,459.74,292.10); mark('#PWR04807','#PWR04808',459.74,292.10)
    text('Capture EN relative to AGND and VIN.',497.84,274.32)
    text('Require 0 V to VIN in service.',497.84,279.40)
    text('Check both polarities on collapse.',497.84,284.48)
    text('Include retained bias and chatter.',497.84,289.56)
def translate(line):
    line=line.replace('E9.18','E9.19')
    if line.startswith('(symbol (lib_id'):
        r=ref_of(line)
        if r in changed:
            for k,v in parts[r].items():
                if k not in ('id','dnp'):line=field(line,k,v)
    return line
for path in sorted(SRC.glob('*.kicad_sch')):
    sheet=path.stem
    lines=path.read_text().splitlines()
    if sheet=='Power_5V':
        extra=[];libs=set()
        path_id=re.search(r'\(path "([^"]+)"',next(l for l in lines if l.startswith('(symbol (lib_id')))[1]
        add_bias()
        assert lines[-1].strip()==')'
        lines[-1:]=extra+[')']
    (OUT/path.name).write_text('\n'.join(translate(l).rstrip() for l in lines)+'\n')
assert not json.loads((OUT/'GR86_Rev1.kicad_pro').read_text())['erc']['erc_exclusions']
(OUT.parent/'parts.json').write_text(json.dumps(parts,ensure_ascii=False,indent=1)+'\n')
print('E919 sheets',len(list(OUT.glob('*.kicad_sch'))),'records',len(parts),'HOLD')
