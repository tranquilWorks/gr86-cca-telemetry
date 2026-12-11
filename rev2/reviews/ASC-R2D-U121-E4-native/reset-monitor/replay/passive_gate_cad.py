"""Build the separately identified E4.23 gate-network schematic from the reopened E4.22 source."""
import argparse,json,re,shutil
from pathlib import Path
from sheet import children,ident,locate,q,title
from title_revision import update

def build(src,out,land):
    cad=out/'cad';shutil.copytree(src,cad,dirs_exist_ok=True)
    board=cad/'GR86_Rev1.kicad_pcb';s=board.read_text();assert s.count('GR86 R2D E4.22 TRIAL')==1
    board.write_text(s.replace('GR86 R2D E4.22 TRIAL','GR86 R2D E4.23 TRIAL'));update(cad,'E4.23')
    f=cad/'Power_5V.kicad_sch';s=f.read_text();top=list(children(s))
    libs=next(x for x in top if x.startswith('(lib_symbols'));defs={title(b):b for b in children(libs) if b.startswith('(symbol')}
    gate='5V_LO_GATE';drive='5V_LO';source='5V_LS_SENSE'
    gate_label,=[x for x in top if x.startswith('(global_label "5V_LO"') and locate(x)[:2]==(262.89,68.58)]
    s=s.replace(gate_label,gate_label.replace('"5V_LO"','"'+gate+'"'))
    contract=json.loads(Path('work/trim-e422/contract.json').read_text());assert contract['Q122']['pins']['4']==drive
    contract['Q122']['pins']['4']=gate
    add=[]
    specs=[
        ('R186','R185',317.5,'47R','RevB:R_0805_2012Metric','CRCW080547R0FKEAHP','Vishay','','https://www.vishay.com/docs/20043/crcwhpe3.pdf',[drive,gate]),
        ('C185','C184',381.,'1n','RevB:C_0402_1005Metric','C0402C102J5GACAUTO','KEMET','','https://www.digikey.com/en/products/detail/kemet/C0402C102J5GACAUTO/5762248',[gate,source]),
        ('D127','D124',448.31,'PMEG4010CEJ-Q','E4:D_SOD-323F','PMEG4010CEJ-QX','Nexperia','C7508902','https://assets.nexperia.com/documents/data-sheet/PMEG4010CEJ-Q.pdf',[drive,gate])]
    for ref,other,x,value,fp,mpn,man,code,url,nets in specs:
        assert ref not in contract
        srcsym,=[k for k in top if k.startswith('(symbol ') and f'(property "Reference" "{other}"' in k]
        lib=re.search(r'\(lib_id "([^"]+)"',srcsym)[1];y=403.86;ox,oy,_=locate(srcsym)
        sym=re.sub(r'\(at ([\d.-]+) ([\d.-]+) (\d+)\)',lambda m:f'(at {float(m[1])+x-ox:.2f} {float(m[2])+y-oy:.2f} {m[3]})',srcsym)
        props=dict(Reference=ref,Value=value,Footprint=fp,MPN=mpn,SupplierMPN=mpn,Manufacturer=man,LCSC=code,Datasheet=url)
        for k,v in props.items():
            sym,n=re.subn(r'\(property "'+k+r'" "[^"]*"',lambda m:f'(property "{k}" {q(v)}',sym);assert n==1
        sym=sym.replace(f'(reference "{other}")',f'(reference "{ref}")')
        sym=re.sub(r'\(uuid "([^"]+)"\)',lambda m:f'(uuid "{ident(ref+"/"+m[1])}")',sym);add.append(sym)
        pins={re.search(r'\(number\s+"([^"]+)"',pin)[1]:locate(pin) for u in children(defs[lib]) if u.startswith('(symbol ') for pin in children(u) if pin.startswith('(pin ')}
        assert set(pins)=={'1','2'}
        for k,(dx,dy,ang) in pins.items():
            ax,ay=x+dx,y-dy;ex,ey=ax,ay
            if ang==0:ex-=2.54
            elif ang==180:ex+=2.54
            elif ang==90:ey+=2.54
            elif ang==270:ey-=2.54
            else:raise ValueError(ang)
            label_angle=180 if ang==0 else 0
            add.append(f'(wire (pts (xy {ax:.2f} {ay:.2f}) (xy {ex:.2f} {ey:.2f})) (stroke (width 0) (type default)) (uuid "{ident(ref+"/"+k+"/wire")}"))')
            add.append(f'(global_label {q(nets[int(k)-1])} (shape bidirectional) (at {ex:.2f} {ey:.2f} {label_angle}) (effects (font (size 1 1)) (justify {"right" if label_angle else "left"})) (uuid "{ident(ref+"/"+k+"/global")}"))')
        contract[ref]=dict(symbol=lib,value=value,footprint=fp,mpn=mpn,pins={'1':nets[0],'2':nets[1]})
    f.write_text(s.rstrip()[:-1]+'\n'+'\n'.join(add)+'\n)\n');shutil.copyfile(land,cad/'libraries/E4.pretty'/land.name)
    (out/'contract.json').write_text(json.dumps(contract,indent=2)+'\n')
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('src','out','land'):p.add_argument(k,type=Path)
    build(**vars(p.parse_args()))
