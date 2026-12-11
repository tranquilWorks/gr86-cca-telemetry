"""Add the dual-reservoir drive and protected-input SEPIC to the routed E4.26 power schematic."""
import argparse
import json
import re
import shutil
from pathlib import Path
from sheet import children, ident, locate, q, symdef, title

def create(cad_src, source_contract, footprints, out):
    cad=out/'cad'
    shutil.copytree(cad_src,cad,dirs_exist_ok=True)
    f=cad/'Power_5V.kicad_sch'
    source=f.read_text()
    top=list(children(source))
    libblock=next(b for b in top if b.startswith('(lib_symbols'))
    defs={title(b):b for b in children(libblock) if b.startswith('(symbol ')}
    template={re.search(r'\(property "Reference" "([^"]+)"',b)[1]:b for b in top if b.startswith('(symbol ') and '(lib_id ' in b}
    contract=json.loads(source_contract.read_bytes())
    hierarchy=re.search(r'\(path "([^"]+)"',template['Q121'])[1]
    extras=[]; parts=[]
    def pins(lib):
        return {re.search(r'\(number\s+"([^"]+)"',pin)[1]:locate(pin)
                for unit in children(defs[lib]) if unit.startswith('(symbol ')
                for pin in children(unit) if pin.startswith('(pin ')}
    def endpoints(x,y,info):
        dx,dy,a=info
        ax,ay=x+dx,y-dy
        vx,vy={0:(-2.54,0),180:(2.54,0),90:(0,2.54),270:(0,-2.54)}[int(a)]
        return ax,ay,ax+vx,ay+vy
    def change(ref,k,new):
        nonlocal source
        t=template[ref];x,y,_=locate(t);lib=re.search(r'\(lib_id "([^"]+)"',t)[1]
        _,_,ex,ey=endpoints(x,y,pins(lib)[k])
        old=contract[ref]['pins'][k]
        label,=[b for b in top if b.startswith('(global_label '+q(old)+' ') and abs(locate(b)[0]-ex)<.01 and abs(locate(b)[1]-ey)<.01]
        source=source.replace(label,label.replace(q(old),q(new),1))
        contract[ref]['pins'][k]=new
    change('Q121','4','5V_HI_GATE')
    change('D127','1','5V_LO_DK')
    change('C185','1','5V_LO_CAP')
    driver='UCC27517AQDBVRQ1'
    converter='LT8364HDE'
    newdefs={driver:[(1,'VDD','power_in'),(2,'GND','power_in'),(3,'IN+','input'),(4,'IN-','input'),(5,'OUT','output')],
             converter:[(1,'NC','no_connect'),(2,'EN/UVLO','input'),(3,'VIN','power_in'),(4,'INTVCC','power_out'),(5,'BIAS','power_in'),(6,'VC','output'),(7,'FBX','input'),(8,'RT','passive'),(9,'SS','passive'),(10,'SYNC/MODE','input'),(11,'SW2','passive'),(12,'SW1','passive'),(13,'PGND/GND','power_in')]}
    local=[]
    for name,config in newdefs.items():
        item=symdef(name,config);defs['E4:'+name]=item;local.append(item)
    source=source.replace(libblock,libblock[:-1]+'\n'+'\n'.join(local)+')')
    lp=cad/'libraries/E4.kicad_sym';raw=lp.read_text().rstrip()
    lp.write_text(raw[:-1]+'\n'+'\n'.join(item.replace('"E4:','"',1) for item in local)+'\n)\n')
    dest=cad/'libraries/E4.pretty'
    df='DFN-12-1EP_3x4mm_P0.5mm_EP1.7x3.3mm'
    rf='L_Coilcraft_1008HQ_2520Metric'
    for lib,stem in [('Package_DFN_QFN',df),('Inductor_SMD',rf)]:shutil.copyfile(footprints/(lib+'.pretty')/(stem+'.kicad_mod'),dest/(stem+'.kicad_mod'))
    magnetic='L_Coilcraft_XGL6060'
    prior=footprints/'Inductor_SMD.pretty/L_Coilcraft_XAL6060-XXX.kicad_mod'
    land=prior.read_text().replace('L_Coilcraft_XAL6060-XXX',magnetic).replace('XAL6060-XXX','XGL6060-223MEC')
    land=re.sub(r'\(descr ".*?"\)','(descr "Coilcraft XGL6060, 22 uH. Verify land and package height on the assembly drawing.")',land,count=1)
    land=re.sub(r'\n\s*\(model [\s\S]*?\n\s*\)\n\)$','\n)',land)
    (dest/(magnetic+'.kicad_mod')).write_text(land)
    sw='5V_SW';lo='5V_LO';g='GND';aux='5V_AUX_GATE';drv='5V_DRV_RES';vin='5V_VIN_BLOCKED';dout='5V_DRV_OUT';clk='5V_CLK3V3';ref25='5V_IREF25';en='5V_EN'
    def add(ref,lib,val,mpn,fp,man,nets,code='',url='',sym=None):
        if ref in contract or ref in template: raise ValueError(ref)
        parts.append((ref,lib,val,mpn,fp,man,nets,code,url,sym))
    def r(ref,val,mpn,a,b,man='Vishay'):
        add(ref,'Device:R',val,mpn,'RevB:R_0603_1608Metric',man,[a,b])
    def clone(ref,old,a,b):
        orig=template[old]
        props={k:v for k,v in re.findall(r'\(property "([^"]+)" "([^"]*)"',orig)}
        add(ref,re.search(r'\(lib_id "([^"]+)"',orig)[1],props['Value'],props['MPN'],props['Footprint'],props['Manufacturer'],[a,b],props.get('LCSC',''),props.get('Datasheet',''))
    def diode(ref,k,a):clone(ref,'D127',k,a)
    add('U132','E4:'+driver,driver,driver,'E4:SOT-23-5','Texas Instruments',[drv,sw,'5V_HI_CMD',sw,dout],url='https://www.ti.com/lit/ds/symlink/ucc27517a-q1.pdf')
    r('R187','47R','CRCW060347R0FKEA','5V_HO','5V_HI_CMD')
    r('R188','3.3R','CRCW06033R30FKEA',dout,'5V_HI_GATE')
    diode('D128','5V_HI_OFF','5V_HI_GATE')
    r('R189','0.22R','ERJ-3RQFR22V','5V_HI_OFF',dout,'Panasonic')
    diode('D129','5V_DRV_DK',aux)
    r('R190','0.10R','ERJ-3RQFR10V','5V_DRV_DK',drv,'Panasonic')
    for ref in ('C187','C188','C189'):clone(ref,'C123',drv,sw)
    diode('D130','5V_CTRL_DK',aux)
    r('R191','0.22R','ERJ-3RQFR22V','5V_CTRL_DK','5V_BST','Panasonic')
    r('R192','2.2R','CRCW06032R20FKEA','5V_LO_DK',lo)
    r('R193','1.62R','CRCW06031R62FKEA','5V_LO_GATE','5V_LO_CAP')
    add('U133','E4:TLV9020QDBVRQ1','TLV9020QDBVRQ1','TLV9020QDBVRQ1','E4:SOT-23-5','Texas Instruments',['5V_AUX_OK',g,ref25,en,clk],url='https://www.ti.com/lit/ds/symlink/tlv9020-q1.pdf')
    r('R194','26.7k','TNPW060326K7BEEA',aux,'5V_AUX_OK')
    r('R195','10k','TNPW060310K0BEEA','5V_AUX_OK',g)
    r('R196','1M','TNPW06031M00BEEA',en,'5V_AUX_OK')
    mag='5V_SEPIC_SW';rect='5V_SEPIC_RECT'
    add('U134','E4:'+converter,'LT8364HDE','LT8364HDE#WTRPBF','E4:'+df,'Analog Devices',[None,vin,vin,'5V_SEPIC_INTVCC',g,'5V_SEPIC_VC','5V_SEPIC_FB','5V_SEPIC_RT','5V_SEPIC_SS',None,mag,mag,g],url='https://www.analog.com/media/en/technical-documentation/data-sheets/lt8364.pdf')
    for ref,a,b in [('L122',vin,mag),('L123',g,rect)]:
        add(ref,'Device:L','22uH','XGL6060-223MEC','E4:'+magnetic,'Coilcraft',[a,b],url='https://www.coilcraft.com/en-us/products/power/shielded-inductors/molded-inductor/xgl/xgl6060/xgl6060-223/')
    for ref in ('C190','C191'):clone(ref,'C122',mag,rect)
    add('D131','Device:D','PMEG6010CEH-Q','PMEG6010CEH-QX','E4:D_SOD-123F','Nexperia',['5V_SEPIC_DK',rect],code='C5311567',url='https://assets.nexperia.com/documents/data-sheet/PMEG6010CEH-Q.pdf')
    add('L124','Device:L','100nH','1008HQ-R10XGRC','E4:'+rf,'Coilcraft',['5V_SEPIC_DK',aux],url='https://www.coilcraft.com/getmedia/d309e334-bba7-474c-baad-e9acd748f87a/1008hq.pdf')
    r('R197','15R','CRCW060315R0FKEA','5V_SEPIC_DK',aux)
    clone('C192','C127',aux,g);clone('C193','C127',aux,g)
    clone('C194','C139','5V_SEPIC_INTVCC',g)
    r('R198','511k','TNPW0603511KBEEA',aux,'5V_SEPIC_FB')
    r('R199','100k','TNPW0603100KBEEA','5V_SEPIC_FB',g)
    r('R1901','45.3k','TNPW060345K3BEEA','5V_SEPIC_RT',g)
    r('R1902','36.5k','TNPW060336K5BEEA','5V_SEPIC_VC','5V_SEPIC_Z')
    clone('C195','C184','5V_SEPIC_Z',g)
    clone('C196','C184','5V_SEPIC_SS',g)
    for ref in ('C197','C198','C199'):clone(ref,'C121',vin,g)
    for i,(ref,lib,val,mpn,fp,mfr,nets,code,url,_) in enumerate(parts):
        x=(53+79*(i%8))*1.27;y=(344+23*(i//8))*1.27
        pinmap=pins(lib)
        if set(pinmap)!=set(map(str,range(1,len(nets)+1))):raise ValueError((ref,pinmap))
        uid=ident('floating/'+ref)
        props=dict(Reference=ref,Value=val,Footprint=fp,MPN=mpn,SupplierMPN=mpn,Manufacturer=mfr,LCSC=code,Datasheet=url)
        properties=[]
        for key,value in props.items():
            visible=key in ('Reference','Value'); xx=x+4 if len(nets)==2 else x-12.7; yy=y-(1.27 if key=='Reference' else -1.27) if len(nets)==2 else y-max(v[1] for v in pinmap.values())-(6.35 if key=='Reference' else 3.81)
            properties.append(f'(property {q(key)} {q(value)} (at {xx:.2f} {yy:.2f} 0) (effects (font (size 1 1)) (justify left)'+('' if visible else ' (hide yes)')+'))')
        ids=' '.join(f'(pin "{k}" (uuid "{ident(ref+"-fp-"+k)}"))' for k in pinmap)
        extras.append(f'(symbol (lib_id {q(lib)}) (at {x:.2f} {y:.2f} 0) (unit 1) (in_bom yes) (on_board yes) (dnp no) (uuid "{uid}") '+' '.join(properties)+f' {ids} (instances (project "GR86_Rev1" (path "{hierarchy}" (reference "{ref}") (unit 1)))))')
        for k,info in pinmap.items():
            net=nets[int(k)-1];ax,ay,ex,ey=endpoints(x,y,info)
            if net is None:
                extras.append(f'(no_connect (at {ax:.2f} {ay:.2f}) (uuid "{ident(ref+k+"-nc")}"))');continue
            extras.append(f'(wire (pts (xy {ax:.2f} {ay:.2f}) (xy {ex:.2f} {ey:.2f})) (stroke (width 0) (type default)) (uuid "{ident(ref+k+"-w")}"))')
            left=info[2]==0
            extras.append(f'(global_label {q(net)} (shape bidirectional) (at {ex:.2f} {ey:.2f} {180 if left else 0}) (effects (font (size .9 .9)) (justify {"right" if left else "left"})) (uuid "{ident(ref+k+"-n")}"))')
        contract[ref]=dict(symbol=lib,value=val,mpn=mpn,footprint=fp,pins=dict(zip(map(str,range(1,len(nets)+1)),nets)))
    # Both power pins are supplied through passive paths: the feed resistor
    # on VDD and the switched half bridge on the floating return.
    for idx,net in enumerate((drv,sw)):
        ref='#FLG427'+str(idx);x=739.14;y=431.8+idx*16.51
        flag=template['#FLG2'];ox,oy,_=locate(flag)
        flag=re.sub(r'\(at ([\d.-]+) ([\d.-]+) (\d+)\)',lambda m:f'(at {float(m[1])+x-ox:.2f} {float(m[2])+y-oy:.2f} {m[3]})',flag).replace('"#FLG2"',q(ref))
        flag=re.sub(r'\(uuid "([^"]+)"\)',lambda m:f'(uuid "{ident(ref+m[1])}")',flag)
        extras.extend([flag,f'(wire (pts (xy {x:.2f} {y:.2f}) (xy {x:.2f} {y+2.54:.2f})) (stroke (width 0) (type default)) (uuid "{ident(ref+"w")}"))',
                        f'(global_label {q(net)} (shape bidirectional) (at {x:.2f} {y+2.54:.2f} 0) (effects (font (size .9 .9)) (justify left)) (uuid "{ident(ref+"n")}"))'])
    f.write_text(source.rstrip()[:-1]+'\n'+'\n'.join(extras)+'\n)\n')
    for n in ('GR86_Rev1','Power_5V'):
        p=cad/(n+'.kicad_sch');p.write_text(p.read_text().replace('PWR-E4.26 trial','PWR-E4.27 electrical trial'))
    (out/'contract.json').write_text(json.dumps(contract,indent=2)+'\n')
    print(len(parts),'new parts')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('cad_src','source_contract','footprints','out'):p.add_argument(n,type=Path)
    create(**vars(p.parse_args()))
