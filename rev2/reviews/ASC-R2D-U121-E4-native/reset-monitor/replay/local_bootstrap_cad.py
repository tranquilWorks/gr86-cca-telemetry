"""Place a second, Murata 4.7 nF bootstrap capacitor across the controller input pins."""
import argparse,json,re,shutil
from pathlib import Path
from sheet import children,ident
from title_revision import update

PART='GCM1885C1H472JA16D'
LAND='C_0603_Murata_GCM18'
def prepare(src,contract,out):
    cad=out/'cad';shutil.copytree(src/'cad',cad,dirs_exist_ok=True)
    pcb=cad/'GR86_Rev1.kicad_pcb'
    text=pcb.read_text();assert text.count('GR86 R2D E4.25 TRIAL')==1
    pcb.write_text(text.replace('GR86 R2D E4.25 TRIAL','GR86 R2D E4.26 TRIAL'));update(cad,'E4.26')
    land=(cad/'libraries/RevB.pretty/C_0603_1608Metric.kicad_mod').read_text()
    # Murata GCM 18 reflow pattern: 0.76 mm gap, 0.60 mm long by 0.60 mm wide lands.
    # Keep 0.25 mm courtyard on each side of both pads and ceramic body.
    land=land.replace('C_0603_1608Metric',LAND,2)
    land=re.sub(r'\(descr "[^"]+"\)','(descr "Murata GCM18 reflow footprint, 0.76 mm gap and 0.60 x 0.60 mm lands")',land)
    land=land.replace('0.775 0)','0.68 0)').replace('(size 0.9 0.95)','(size 0.60 0.60)')
    land=land.replace('1.48 ','1.35 ').replace('0.73)','0.65)')
    (cad/'libraries/E4.pretty'/(LAND+'.kicad_mod')).write_text(land)
    sh=cad/'Power_5V.kicad_sch';text=sh.read_text().replace('(paper "A2")','(paper "A1")')
    items=[]
    for obj in children(text):
        symbol=obj.startswith('(symbol ') and '(property "Reference" "C185"' in obj
        known={ident(f'C185/{n}/{t}'):ident(f'C186/{n}/{t}') for n in (1,2) for t in ['global','wire']}
        if not symbol and not any(k in obj for k in known):continue
        item=obj
        if symbol:
            for old,new in [('C185','C186'),('C0402C102J5GACAUTO',PART),('RevB:C_0402_1005Metric','E4:'+LAND),('"1n"','"4.7n"'),('"KEMET"','"Murata"')]:item=item.replace(old,new)
            item=re.sub(r'\(property "Datasheet" "[^"]*"',f'(property "Datasheet" "https://www.digikey.com/en/products/detail/murata-electronics/{PART}/16707246"',item)
        elif obj.startswith('(global_label '):item=item.replace('"5V_LO_GATE"','"5V_BST"').replace('"5V_LS_SENSE"','"5V_SW"')
        item=re.sub(r'\((at|xy) ([\d.-]+) ([\d.-]+)',lambda m:f'({m[1]} {float(m[2])+124.46:.2f} {m[3]}',item)
        item=re.sub(r'\(uuid "([^"]+)"\)',lambda m:f'(uuid "{known.get(m[1],ident("C186/"+m[1]))}")',item);items.append(item)
    assert len(items)==5,len(items)
    sh.write_text(text.rstrip()[:-1]+'\n'+'\n'.join(items)+'\n)\n')
    spec=json.loads(contract.read_text());spec['C186']={**spec['C185'],'value':'4.7n','mpn':PART,'footprint':'E4:'+LAND,'pins':{'1':'5V_BST','2':'5V_SW'}}
    (out/'contract.json').write_text(json.dumps(spec,indent=2)+'\n')
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for n in ['src','contract','out']:p.add_argument(n,type=Path)
    prepare(**vars(p.parse_args()))
