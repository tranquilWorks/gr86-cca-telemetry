"""Generate the U121 engineering-trial sheet from the verified PWR-E3 schematic and its native XML."""
import hashlib
import json
from pathlib import Path
import re
import shutil
import sys
import uuid
from xml.etree import ElementTree as ET

def children(block):
    """Immediate S-expression children, preserving native text and quoted fields."""
    depth = 0
    start = 0
    for match in re.finditer(r'"(?:\\.|[^"\\])*"|[()]', block):
        token = match[0]
        if token == '(':
            if depth == 1:
                start = match.start()
            depth += 1
        elif token == ')':
            depth -= 1
            if depth == 1:
                yield block[start:match.end()]

def ident(key):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, 'gr86-r2d/pwr-e4/trial-1/' + key))

def q(s):
    return json.dumps(str(s), ensure_ascii=False)

def title(s):
    return re.match(r'\(\w+ "([^"]+)"',s)[1]

def locate(block):
    match = re.search(r'\(at\s+([-+.\d]+)\s+([-+.\d]+)(?:\s+([-+.\d]+))?', block)
    return tuple(float(i or '0') for i in match.groups())

def symdef(name, pins):
    rows=(len(pins)+1)//2
    left,right=-12.70,12.70
    height=(rows+1)*1.27
    top=height-2.54
    definitions=[]
    for i,(num,pin,kind) in enumerate(pins):
        side=i<rows; x=left-2.54 if side else right+2.54
        y=top-2.54*(i if side else i-rows)
        definitions.append(f'(pin {kind} line (at {x:.2f} {y:.2f} {0 if side else 180}) (length 2.54) (name {q(pin)} (effects (font (size 1 1)))) (number "{num}" (effects (font (size .85 .85)))))')
    prefix='R' if name=='WSK2512' else 'Q' if name.startswith(('BUK','BSP')) else 'Y' if name.startswith('SiT') else 'U'
    return f'''(symbol "E4:{name}" (pin_names (offset .6)) (in_bom yes) (on_board yes)
(property "Reference" "{prefix}" (at 0 {height+2:.2f} 0) (effects (font (size 1.27 1.27))))
(property "Value" "{name}" (at 0 {-height-2:.2f} 0) (effects (font (size 1.27 1.27))))
(symbol "{name}_0_1" (rectangle (start {left} {height:.2f}) (end {right} {-height:.2f}) (stroke (width .254) (type default)) (fill (type background))))
(symbol "{name}_1_1" {' '.join(definitions)}))'''

def component_types():
    return {
      'LM5146QRGYRQ1':[(1,'EN/UVLO','input'),(2,'RT','input'),(3,'SS/TRK','input'),(4,'COMP','output'),(5,'FB','input'),(6,'AGND','power_in'),(7,'SYNCOUT','output'),(8,'SYNCIN','input'),(9,'NC','no_connect'),(10,'PGOOD','open_collector'),(11,'ILIM','input'),(12,'PGND','power_in'),(13,'LO','output'),(14,'VCC','power_out'),(15,'EP','passive'),(16,'NC','no_connect'),(17,'BST','passive'),(18,'HO','output'),(19,'SW','passive'),(20,'VIN','power_in'),(21,'EP','passive')],
      'TPS389001QDSERQ1':[(1,'SENSE','input'),(2,'GND','power_in'),(3,'MR','input'),(4,'VDD','power_in'),(5,'CT','passive'),(6,'RESET','open_collector')],
      'WSK2512':[(1,'I+','passive'),(2,'S+','passive'),(4,'I-','passive'),(3,'S-','passive')],
      'INA240A4QPWRQ1':[(1,'NC','no_connect'),(2,'IN+','input'),(3,'IN-','input'),(4,'GND','power_in'),(5,'VS','power_in'),(6,'REF2','input'),(7,'REF1','input'),(8,'OUT','output')],
      'REF3125AQDBZRQ1':[(1,'IN','power_in'),(2,'OUT','power_out'),(3,'GND','power_in')],
      'TLV9030QDBVRQ1':[(1,'IN+','input'),(2,'V-','power_in'),(3,'IN-','input'),(4,'OUT','output'),(5,'V+','power_in')],
      'TLV9020QDBVRQ1':[(1,'IN+','input'),(2,'V-','power_in'),(3,'IN-','input'),(4,'OUT','open_collector'),(5,'V+','power_in')],
      'BSP129':[(1,'G','passive'),(2,'D / tab','passive'),(3,'S','passive')],
      'BUK9M60-100L':[(1,'S','passive'),(2,'S','passive'),(3,'S','passive'),(4,'G','input'),(5,'D','passive')],
      'TPS70933QDBVRQ1':[(1,'IN','power_in'),(2,'GND','power_in'),(3,'EN','input'),(4,'NC','no_connect'),(5,'OUT','power_out')],
      'SiT8924B':[(1,'OE','input'),(2,'GND','power_in'),(3,'OUT','output'),(4,'VDD','power_in')],
      '74VHC393FT':[(1,'1CK','input'),(2,'1CLR','input'),(3,'1QA','output'),(4,'1QB','output'),(5,'1QC','output'),(6,'1QD','output'),(7,'GND','power_in'),(8,'2QD','output'),(9,'2QC','output'),(10,'2QB','output'),(11,'2QA','output'),(12,'2CLR','input'),(13,'2CK','input'),(14,'VCC','power_in')]
    }

def build(cad, xml, review, footprints, *, sync_ripple=False, recovery_clamp=False):
    sync_ripple = sync_ripple or recovery_clamp
    revision="E4.13" if recovery_clamp else "E4.12" if sync_ripple else "E4.11"
    root=cad/'GR86_Rev1.kicad_sch'
    root.write_text(root.read_text().replace('2026-12-08','2026-12-09').replace('R2D PWR-E3','R2D PWR-'+revision+' engineering schematic'))
    sheet=cad/'Power_5V.kicad_sch'
    native=sheet.read_text()
    if 'PWR-E3' not in native: raise ValueError('Expected the published E3 sheet')
    tokens=list(children(native))
    defs={title(x):x for x in children(next(x for x in tokens if x.startswith('(lib_symbols')))}
    inst={}
    for token in tokens:
        if token.startswith('(symbol '):
            ref=re.search(r'\(property "Reference" "([^"]+)"',token)[1]
            inst[ref]=token
    tree=ET.parse(xml); old={}
    for c in tree.findall('components/comp'):
        fields={f.get('name'):f.text or '' for f in c.findall('fields/field')}
        old[c.get('ref')]=(c.findtext('value'),c.findtext('footprint'),fields.get('MPN',''),fields.get('Manufacturer',''),fields.get('LCSC',''),c.findtext('datasheet') or '')
    basepath=re.search(r'\(path "([^"]+)"',inst['U121'])[1]
    libs=component_types()
    for name,pins in libs.items(): defs['E4:'+name]=symdef(name,pins)
    (cad/'libraries/E4.kicad_sym').write_text('(kicad_symbol_lib (version 20241209) (generator kicad_symbol_editor)\n'+'\n'.join(defs['E4:'+k].replace('"E4:'+k+'"',q(k),1) for k in libs)+'\n)\n')
    table=cad/'sym-lib-table'
    table.write_text(table.read_text().rstrip()[:-1]+' (lib (name "E4") (type "KiCad") (uri "${KIPRJMOD}/libraries/E4.kicad_sym") (options "") (descr "E4 engineering trial")) )\n')
    items=[]; used=set(); contract={}
    def add(ref,lib,pos,nets,part=None,source=None):
        definition=defs[lib];used.add(lib)
        value,fp,mpn,mfr,lcsc,url=part or old[source or ref]
        if ref in ('R121','R134'): value=value.split(' /')[0]
        x,y=pos
        prior=inst.get(ref,'')
        uid=re.search(r'\(uuid "([^"]+)"',prior)[1] if prior else ident(ref)
        pins={}
        for unit in children(definition):
            if unit.startswith('(symbol '):
                for pin in children(unit):
                    if pin.startswith('(pin '):
                        num=re.search(r'\(number\s+"([^"]+)"',pin)[1]
                        pins[num]=locate(pin)
        if set(pins)!=set(nets):raise ValueError(f'{ref} symbol {pins} vs circuit {nets}')
        contract[ref]={'symbol':lib,'value':value,'footprint':fp,'mpn':mpn,'pins':nets}
        passive=len(pins)<=2
        props=[]
        for name,val in [('Reference',ref),('Value',value),('Footprint',fp),('MPN',mpn),('SupplierMPN',mpn),('Manufacturer',mfr),('LCSC',lcsc),('Datasheet',url)]:
            visible=name in ['Reference','Value']
            if ref in ('D122','D123','D124','D125'):
                px,py=x-2.54,y+(-5.08 if name=='Reference' else -2.54)
            elif passive:
                px,py=x+3.81,y+(-1.27 if name=='Reference' else 1.27)
            else:
                px,py=x-10.16,y-max(v[1] for v in pins.values())-(6.35 if name=='Reference' else 3.81)
            props.append(f'(property {q(name)} {q(val)} (at {px:.2f} {py:.2f} 0) (effects (font (size 1 1)) (justify left)'+('' if visible else ' (hide yes)')+'))')
        pinset=' '.join(f'(pin "{k}" (uuid "{ident(ref+"/"+k)}"))' for k in pins)
        flag=ref.startswith('#'); tp=ref.startswith('TP')
        items.append(f'(symbol (lib_id {q(lib)}) (at {x:.2f} {y:.2f} 0) (unit 1) (in_bom {"no" if flag or tp else "yes"}) (on_board {"no" if flag else "yes"}) (dnp no) (uuid "{uid}") '+ ' '.join(props)+f' {pinset} (instances (project "GR86_Rev1" (path "{basepath}" (reference "{ref}") (unit 1)))))')
        for k,(dx,dy,angle) in pins.items():
            ax,ay=x+dx,y-dy
            net=nets[k]
            if net is None:
                items.append(f'(no_connect (at {ax:.2f} {ay:.2f}) (uuid "{ident(ref+"/"+k+"/nc")}"))')
                continue
            ex,ey=ax,ay
            if int(angle)==0: ex-=2.54
            elif int(angle)==180: ex+=2.54
            elif int(angle)==90: ey+=2.54
            else: ey-=2.54
            items.append(f'(wire (pts (xy {ax:.2f} {ay:.2f}) (xy {ex:.2f} {ey:.2f})) (stroke (width 0) (type default)) (uuid "{ident(ref+"/"+k+"/wire")}"))')
            left=int(angle)==0
            items.append(f'(global_label {q(net)} (shape bidirectional) (at {ex:.2f} {ey:.2f} {180 if left else 0}) (effects (font (size .95 .95)) (justify {"right" if left else "left"})) (uuid "{ident(ref+"/"+k+"/net")}"))')
    def nn(*v): return {str(i+1):x for i,x in enumerate(v)}
    g='GND'; vin='5V_VIN_BLOCKED'; out='5V_SOURCE'; sw='5V_SW'; fb='5V_FB'; en='5V_EN'; pg='CORE_RAILS_GOOD'; vcc='5V_VCC'; comp='5V_COMP'; clk='5V_CLK3V3'; ss='5V_SS'; ls='5V_LS_SENSE'; sh='5V_SHUNT_ANODE'; bst='5V_BST'; hi='5V_HO'; lo='5V_LO'; rt='5V_RT'; sync='5V_SYNC'; osc='5V_XO'; ilim='5V_ILIM'
    def special(name,val,fp,mpn,mfr,url):
        return (val,'E4:'+fp,mpn,mfr,{'INA240A4QPWRQ1':'C2058379','TPS389001QDSERQ1':'C2066939'}.get(mpn,''),url)
    def passive(ref,src,pos,n1,n2,override=None):
        lib='Device:'+('C_Polarized' if ref in ('C131','C148') else ref[0])
        add(ref,lib,pos,nn(n1,n2),override,src)
    def named(value,fp,mpn,mfr,lcsc=''):
        return (value,fp,mpn,mfr,lcsc,'')
    r0603='RevB:R_0603_1608Metric'
    c0603='RevB:C_0603_1608Metric'
    ti='https://www.ti.com/lit/ds/symlink/lm5146-q1.pdf'
    fet='https://assets.nexperia.com/documents/data-sheet/BUK9M60-100L.pdf'
    name='LM5146QRGYRQ1'
    add('U121','E4:'+name,(100.33,54.61),nn(en,rt,ss,comp,fb,g,'5V_SYNC_OUT' if sync_ripple else None,sync,None,pg,ilim,g,lo,vcc,g,None,bst,hi,sw,vin,g),special(name,name,'TI_RGY0020B_E_EP1.7x2.7mm',name,'Texas Instruments',ti))
    for ref,pos,nets in [('Q121',(245.11,43.18),nn(sw,sw,sw,hi,vin)),('Q122',(245.11,71.12),nn(ls,ls,ls,lo,sw))]:
        add(ref,'E4:BUK9M60-100L',pos,nets,special('FET','BUK9M60-100L','LFPAK33','BUK9M60-100LX','Nexperia',fet))
    add('U123','E4:TPS70933QDBVRQ1',(99.06,106.68),nn('5V_CLK_BIAS',g,None,None,clk),special('LDO','TPS70933QDBVRQ1','SOT-23-5','TPS70933QDBVRQ1','Texas Instruments','https://www.ti.com/lit/ds/symlink/tps709-q1.pdf'))
    add('Y121','E4:SiT8924B',(193.04,106.68),nn(clk,g,osc,clk),special('XO','13.56 MHz','Oscillator_SMD_SiT_PQFN-4Pin_2.5x2.0mm','SIT8924BA-11-XXE-13.560000','SiTime','https://www.sitime.com/support/resource-library/datasheets/sit8924-datasheet'))
    add('U124','E4:74VHC393FT',(298.45,106.68),nn(osc,g,None,None,None,sync,g,None,None,None,None,clk,g,clk),special('DIV','74VHC393FT','TSSOP-14_4.4x5mm_P0.65mm','74VHC393FT(BJ)','Toshiba','https://toshiba.semicon-storage.com/info/74VHC393FT_datasheet_en_20170222.pdf?did=15617'))
    add('Q123','E4:BSP129',(49.53,116.84),nn('5V_CLK_CLAMP',vin,'5V_CLK_BIAS'),special('bias','BSP129','SOT-223-3_TabPin2','BSP129H6327XTSA1','Infineon','https://www.infineon.com/part/BSP129'))
    add('D122','Device:D',(360.68,109.22),nn('5V_CLK_CLAMP',g),('8.2V','E4:D_SOD-123F','BZT52H-C8V2-QX','Nexperia','','https://www.nexperia.com/product/BZT52H-C8V2-Q'))
    add('U122','RevB:LM4030_DBV',(344.17,52.07),nn(None,None,None,out,sh))
    # Use the existing R110 part a second time in the low-side source.
    rows=[
     [('C121',None,vin,g),('C122',None,vin,g),('C129',None,vin,g),('C123',None,vin,g),('C124','C1203',bst,sw),('C133','C121',vcc,g),('C134','C121',clk,g),('C135','C1203',clk,g),('C136','C1203',clk,g)],
     [('R125',named('51.1k',r0603,'TNPW060351K1BEEA','Vishay'),'5V_VIN','5V_UV_SENSE'),('R126',named('10k',r0603,'TNPW060310K0BEEA','Vishay'),'5V_UV_SENSE',g),('C132',named('10p',c0603,'GRM1885C1H100JA01D','Murata'),en,g),('R121','R155',rt,g),('C137',named('220n','E4:C_1210_3225Metric','C1210X224J3GACAUTO','KEMET'),ss,g),('R130',named('620R',r0603,'CRCW0603620RFKEA','Vishay','C844181'),ilim,ls),('R131','R110',ls,g),('R134','R154','5V_CLK_BIAS','5V_CLK_CLAMP'),('R137',named('88.7k',r0603,'TNPW060388K7BEEA','Vishay'),clk,ss)],
     [('L121',named('22u',old['L121'][1],'SRP1265A-220M','Bourns','C2041465'),sw,'5V_COIL_RETURN'),('C127',None,out,g),('C128',None,out,g),('C131','C131','5V_BANK_A',g),('R128',None,out,'+5V'),('R129',None,out,sh),('C130',None,out,sh),('C139','C153','5V_CLK_BIAS',g),('R135','R123','5V_FB_FEED',fb)],
     [('R122',None,sh,fb),('R123',None,fb,g),('R132','R123',fb,g),('R124',named('1.8k',r0603,'CRCW06031K80FKEA','Vishay'),comp,'5V_COMP_Z'),('C125','C152','5V_COMP_Z',fb),('C126','C1211',comp,fb),('C138',named('15n','E4:C_1206_3216Metric','C1206C153J5GACAUTO','KEMET'),out,'5V_COMP_FF'),('R133',named('470R',r0603,'CRCW0603470RFKEA','Vishay'),'5V_COMP_FF',fb),('R136','R122',fb,g)]]
    for j,row in enumerate(rows):
        for i,(ref,src,n1,n2) in enumerate(row):
            passive(ref,src if isinstance(src,str) else ref,(30.48+43.18*i,149.86+27.94*j),n1,n2,src if isinstance(src,tuple) else None)
    for i,(ref,net) in enumerate([('TP121','+5V'),('TP122',out),('TP123',g),('TP124',pg)]):
        add(ref,'Connector:TestPoint',(44.45+i*66.04,256.54),nn(net))
    clamp_ref='5V_SS_LIMIT_REF'; sense='5V_COMP_MON'; pull='5V_SS_LIMIT'
    add('U125','E4:TLV9020QDBVRQ1',(474.98,55.88),nn(clamp_ref,g,sense,pull,clk),special('CLAMP','TLV9020QDBVRQ1','SOT-23-5','TLV9020QDBVRQ1','Texas Instruments','https://www.ti.com/lit/ds/symlink/tlv9020-q1.pdf'))
    for ref,val,mpn,pos,a,b in [
        ('R138','30.1k' if recovery_clamp else '36k','TNPW060330K1BEEA' if recovery_clamp else 'TNPW060336K0BEEA',(434.34,101.6),clk,clamp_ref),
        ('R139','10k','TNPW060310K0BEEA',(485.14,101.6),clamp_ref,g),
        ('R140','2.2k','CRCW06032K20FKEA',(534.67,101.6),pull,ss),
        ('R141','10k','CRCW060310K0FKEA',(434.34,139.7),comp,sense)]:
        passive(ref,ref,pos,a,b,named(val,r0603,mpn,'Vishay'))
    passive('C140','C1211',(485.14,139.7),sense,g)
    passive('C141','C1203',(534.67,139.7),clk,g)
    # Sense current before all rail capacitors; the shunt carries the winding current.
    raw='5V_IAMP'; flt='5V_I_FILTER'; ref25='5V_IREF25'; trip='5V_I_THRESHOLD'
    ia='5V_COIL_RETURN'; drive='5V_I_ALERT'; inject='5V_I_INJECT'
    kp='5V_I_KPLUS'; km='5V_I_KMINUS'
    add('R142','E4:WSK2512',(46.99,375.92),nn(ia,kp,km,out),('0.005R','E4:R_Shunt_Vishay_WSK2512_6332Metric_T1.19mm','WSK25125L000FEA','Vishay','C1517444','https://www.vishay.com/docs/30108/wsk2512.pdf'))
    add('U126','E4:INA240A4QPWRQ1',(95.25,335.28),nn(None,kp,km,g,clk,g,g,raw),special('CSA','INA240A4QPWRQ1','TSSOP-8_4.4x3mm_P0.65mm','INA240A4QPWRQ1','Texas Instruments','https://www.ti.com/lit/ds/symlink/ina240-q1.pdf'))
    add('U127','E4:TLV9030QDBVRQ1',(246.38,335.28),nn(flt,g,trip,drive,clk),special('compare','TLV9030QDBVRQ1','SOT-23-5','TLV9030QDBVRQ1','Texas Instruments','https://www.ti.com/lit/ds/symlink/tlv9030-q1.pdf'))
    add('U128','E4:REF3125AQDBZRQ1',(401.32,335.28),nn(clk,ref25,g),special('reference','REF3125AQDBZRQ1','SOT-23','REF3125AQDBZRQ1','Texas Instruments','https://www.ti.com/lit/ds/symlink/ref31-q1.pdf'))
    add('D123','Device:D',(518.16,335.28),nn(inject,drive),('BAS116H-Q','E4:D_SOD-123F','BAS116H-QX','Nexperia','','https://www.nexperia.com/product/BAS116H-Q'))
    for ref,src,a,b,x in [('R143',named('10k',r0603,'TNPW060310K0BEEA','Vishay'),ref25,trip,101.60),('R144',named('10k',r0603,'TNPW060310K0BEEA','Vishay'),trip,g,129.54),('R145',named('1k',r0603,'CRCW06031K00FKEA','Vishay'),raw,flt,180.34),('C142','C1201',flt,g,231.14),('R146',named('4.3k',r0603,'CRCW06034K30FKEA','Vishay'),inject,fb,281.94),('C143','C1203',clk,g,332.74),('C144','C1203',clk,g,383.54),('C145','C1203',clk,g,434.34),('C146','C153',ref25,g,485.14)]:
        passive(ref,src if isinstance(src,str) else ref,(x,355.60 if ref=='C146' else 375.92),a,b,None if isinstance(src,str) else src)
    startref='5V_START_REF'; startout='5V_START_ALERT'; startinj='5V_START_INJ'
    add('D124','Device:D',(48.26,284.48),nn(vin,'5V_VIN'),('STPS3H100UFY','E4:ST_SMB_Flat','STPS3H100UFY','STMicroelectronics','C2965308','https://www.st.com/resource/en/datasheet/stps3h100-y.pdf'))
    add('U129','E4:TLV9030QDBVRQ1',(149.86,284.48),nn(startref,g,ss,startout,clk),special('startup','TLV9030QDBVRQ1','SOT-23-5','TLV9030QDBVRQ1','Texas Instruments','https://www.ti.com/lit/ds/symlink/tlv9020-q1.pdf'))
    add('D125','Device:D',(248.92,284.48),nn(startinj,startout),('BAS116H-Q','E4:D_SOD-123F','BAS116H-QX','Nexperia','','https://www.nexperia.com/product/BAS116H-Q'))
    for ref,val,mpn,x,a,b in [('R147','191k','TNPW0603191KBEEA',307.34,ref25,startref),('R148','10k','TNPW060310K0BEEA',363.22,startref,g),('R149','47k','CRCW060347K0FKEA',424.18,startinj,fb)]:
        passive(ref,ref,(x,284.48),a,b,named(val,r0603,mpn,'Vishay'))
    add('U130','E4:TPS389001QDSERQ1',(471.17,248.92),nn('5V_UV_SENSE',g,clk,clk,None,en),special('monitor','TPS389001QDSERQ1','TI_DSE0006A','TPS389001QDSERQ1','Texas Instruments','https://www.ti.com/lit/ds/symlink/tps3890-q1.pdf'))
    for ref,val,mpn,x,y,n1,n2 in [
        ('R176','133k','TNPW0603133KBEEA',426.72,176.53,en,'5V_UV_SENSE'),
        ('R177','10k','TNPW060310K0BEEA',480.06,176.53,clk,en),
        ('R178','8.2k','TNPW06038K20BEEA',535.94,176.53,en,g)]:
        passive(ref,ref,(x,y),n1,n2,named(val,r0603,mpn,'Vishay'))
    add('U131','E4:TLV9020QDBVRQ1',(388.62,83.82),nn('5V_UV_SENSE',g,'5V_FAST_UV_REF',en,clk),special('cutoff','TLV9020QDBVRQ1','SOT-23-5','TLV9020QDBVRQ1','Texas Instruments','https://www.ti.com/lit/ds/symlink/tlv9020-q1.pdf'))
    passive('R182','R182',(189.23,121.92),'5V_IREF25','5V_FAST_UV_REF',named('13.3k',r0603,'TNPW060313K3BEEA','Vishay'))
    passive('R183','R183',(269.24,121.92),'5V_FAST_UV_REF',g,named('10k',r0603,'TNPW060310K0BEEA','Vishay'))
    passive('C182','C1203',(345.44,121.92),clk,g)
    passive('C160','C1203',(535.94,248.92),clk,g)
    passive('C148','C131',(535.94,203.20),'5V_BANK_B',g,old['C131'])
    passive('R150','R150',(434.34,203.20),out,'5V_FB_FEED',old['R123'])
    passive('R171','R171',(109.22,382.27),out,fb,named('63.4k',r0603,'TNPW060363K4BEEA','Vishay'))
    passive('R172','R122',(172.72,382.27),fb,g)
    passive('R173','R122',(223.52,382.27),fb,g)
    passive('R174','R174',(279.40,382.27),out,'5V_BANK_A',named('0.056R','E4:Vishay_WSL1206_6m_to_200m','WSL1206R0560FEA','Vishay'))
    passive('R175','R175',(487.68,382.27),out,'5V_BANK_B',named('0.056R','E4:Vishay_WSL1206_6m_to_200m','WSL1206R0560FEA','Vishay'))
    passive('C149','C128',(355.60,382.27),out,g)
    passive('C150','C128',(419.10,382.27),out,g)
    passive('C147','C1203',(500.38,284.48),clk,g)
    # PWR_FLAG identifies the protected 5V_VIN feed after passive R110.
    if sync_ripple:
        # Pin 7 follows the controller clock, including its RT free-running mode.
        passive('R184','R125',(55.88,403.86),'5V_SYNC_OUT','5V_RIPPLE_RAMP',named('3.3k',r0603,'CRCW06033K30FKEA','Vishay'))
        passive('C183','C1203',(119.38,403.86),'5V_RIPPLE_RAMP',g,named('3.3n',c0603,'GCM1885C1H332JA16D','Murata'))
        passive('C184','C1203',(182.88,403.86),'5V_RIPPLE_RAMP','5V_RIPPLE_AC',named('2.2n',c0603,'C0603C222J5GACAUTO','KEMET'))
        passive('R185','R125',(246.38,403.86),'5V_RIPPLE_AC',fb,named('220R',r0603,'CRCW0603220RFKEA','Vishay'))
    add('#FLG2','power:PWR_FLAG',(314.96,247.65),nn(vin),('PWR_FLAG','','','','',''))
    add('#FLG121','power:PWR_FLAG',(365.76,247.65),nn('5V_CLK_BIAS'),('PWR_FLAG','','','','',''))
    head=[s for s in tokens if s.startswith(('(version','(generator ','(uuid','(paper ','(title_block'))]
    head=[s.replace('(paper "A3")','(paper "A2")').replace('2026-12-08','2026-12-09').replace('PWR-E3','PWR-'+revision+' ENG').replace('Protected input to 5 V','Controller, switching stage and precision 5 V feedback') for s in head]
    for txt,x,y in [('LM5146-Q1 5 V engineering trial',17.78,18.0),('Restart current limiting',431.8,25.4),('Winding current monitor and feedback limiter',22.86,305.0),('R142: current pads 1 and 4. Route sense pads 2 and 3 separately to U126.',17.78,392.0),('Input reverse blocking and startup feedback',17.78,266.70),('Controller',66.04,25.4),('Synchronous switches',210.82,25.4),('Shunt reference',320.04,25.4),('Clock supply, oscillator and divide by 16',17.78,83.82),('Bypass',17.78,134.62),('Enable, soft start and valley current limit',17.78,162.56),('Output, isolation and reference bias',17.78,190.5),('Feedback and loop compensation',17.78,218.44)]:
        items.append(f'(text {q(txt)} (at {x} {y} 0) (effects (font (size 1.45 1.45)) (justify left)) (uuid "{ident(txt)}"))')
    sheet.write_text('(kicad_sch\n'+'\n'.join(head)+'\n(lib_symbols\n'+'\n'.join(defs[x] for x in sorted(used))+')\n'+'\n'.join(items)+'\n)\n')
    parts=cad/'libraries/E4.pretty';parts.mkdir(exist_ok=True)
    for src in ['Resistor_SMD.pretty/R_Shunt_Vishay_WSK2512_6332Metric_T1.19mm','Capacitor_SMD.pretty/C_1206_3216Metric','Package_TO_SOT_SMD.pretty/SOT-23','Package_SO.pretty/TSSOP-8_4.4x3mm_P0.65mm','Capacitor_SMD.pretty/C_1210_3225Metric','Package_DFN_QFN.pretty/Texas_RGY_R-PVQFN-N20_EP2.05x3.05mm','Package_TO_SOT_SMD.pretty/LFPAK33','Package_TO_SOT_SMD.pretty/SOT-23-5','Oscillator.pretty/Oscillator_SMD_SiT_PQFN-4Pin_2.5x2.0mm','Package_SO.pretty/TSSOP-14_4.4x5mm_P0.65mm','Package_TO_SOT_SMD.pretty/SOT-223-3_TabPin2','Diode_SMD.pretty/D_SOD-123F']:
        shutil.copy(footprints/(src+'.kicad_mod'),parts)
    from dse import write as write_dse_land
    write_dse_land(parts)
    shunt=parts/'R_Shunt_Vishay_WSK2512_6332Metric_T1.19mm.kicad_mod'
    copper=shunt.read_text()
    copper=re.sub(r'\(descr "[^"]*"\)','(descr "Vishay WSK2512, 5 mOhm, 1.19 mm terminals; force 1/4, sense 2/3. https://www.vishay.com/docs/30108/wsk2512.pdf")',copper,count=1)
    if '\n\t(model ' in copper:copper=copper[:copper.index('\n\t(model ')]+'\n)\n'
    shunt.write_text(copper)
    # Vishay 30100, page 2, 6 to 200 milliohm WSL1206. a and b are the
    # rectangular pad dimensions and l is the inner gap.
    wsl = (cad/'libraries/RevB.pretty/R_1206_3216Metric.kicad_mod').read_text()
    wsl = wsl[:wsl.index('  (model ')] + ')\n'
    wsl = wsl.replace('R_1206_3216Metric','Vishay_WSL1206_6m_to_200m')
    wsl = re.sub(r'\(descr "[^"]*"\)', '(descr "Vishay WSL1206, 6 to 200 milliohm, drawing 30100 page 2")', wsl, count=1)
    for pin, center in [('1', '-1.725'), ('2', '1.725')]:
        wsl, n = re.subn(r'(\(pad "'+pin+r'" smd )roundrect \(at [^)]+\) \(size [^)]+\)', lambda m:m[1]+'rect (at '+center+' 0) (size 1.65 1.93)',wsl)
        assert n==1
    wsl = re.sub(r' \(roundrect_rratio [^)]+\)','',wsl)
    wsl = wsl.replace('2.28','2.80').replace('1.12)','1.22)').replace('1.12 ','1.22 ')
    (parts/'Vishay_WSL1206_6m_to_200m.kicad_mod').write_text(wsl)
    # TI LM5146-Q1 datasheet, drawings 4222860/B and 4227134/A.
    # Perimeter terminal centers match RGY0020A. Replace pad widths, paste and EP.
    original=parts/'Texas_RGY_R-PVQFN-N20_EP2.05x3.05mm.kicad_mod'
    land=original.read_text().replace('Texas_RGY_R-PVQFN-N20_EP2.05x3.05mm','TI_RGY0020B_E_EP1.7x2.7mm',1)
    land=land.replace('RGY0020A (https://www.ti.com/lit/ds/symlink/txb0108.pdf#page=33)','RGY0020B/E (https://www.ti.com/lit/ds/symlink/lm5146-q1.pdf#page=59)')
    land=land.replace('(size 2.05 3.05)','(size 1.7 2.7)').replace('(size 0.6 0.24)','(size 0.6 0.25)').replace('0.2083333333','0.2')
    for sx in ('','-'):
        for sy in ('','-'):
            land=land.replace(f'(at {sx}0.56 {sy}0.77)',f'(at {sx}0.475 {sy}0.71)')
    land=land.replace('(size 0.92 1.33)','(size 0.75 1.21)')
    # The generic A-package STEP has a different exposed pad.
    land=land[:land.index('\n\t(model ')]+'\n)\n'
    (parts/'TI_RGY0020B_E_EP1.7x2.7mm.kicad_mod').write_text(land)
    original.unlink()
    text=(footprints/'Diode_SMD.pretty/D_SMB.kicad_mod').read_text()
    text=text.replace('"D_SMB"','"ST_SMB_Flat"',1)
    text=re.sub(r'\(descr "[^"]*"\)', '(descr "ST SMB Flat, DS11461 Rev 3 figure 11, cathode pad 1")',text,count=1)
    text=text[:text.index('\n\t(model ')]+'\n)\n'
    for n,center in [('1','-2.32'),('2','2.32')]:
        regex=r'(\(pad "'+n+r'" smd )[^\n]+\n\s*\(at [^)]+\)\n\s*\(size [^)]+\)'
        text,count=re.subn(regex,lambda m:m[1]+'rect\n\t\t(at '+center+' 0)\n\t\t(size 1.2 2.07)',text)
        assert count==1
    text=re.sub(r'\n\s*\(roundrect_rratio [^)]+\)','',text)
    (parts/'ST_SMB_Flat.kicad_mod').write_text(text)
    table=cad/'fp-lib-table'
    table.write_text(table.read_text().rstrip()[:-1]+' (lib (name "E4") (type "KiCad") (uri "${KIPRJMOD}/libraries/E4.pretty") (options "") (descr "Trial package lands")) )\n')
    review.write_text(json.dumps(contract,indent=2)+'\n')

if __name__=='__main__':
    args=sys.argv[1:];flag='--sync-ripple' in args
    build(*(Path(x) for x in args if x not in ('--sync-ripple','--recovery-clamp')),sync_ripple=flag,recovery_clamp='--recovery-clamp' in args)
