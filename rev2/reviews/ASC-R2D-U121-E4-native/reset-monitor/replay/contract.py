"""Check KiCad's native component, pin and footprint output against independent release inputs."""
import argparse,csv,gzip,hashlib,json,re
from pathlib import Path
from xml.etree.ElementTree import parse
from native import read,verify

def rows(xml):
    return {c.get('ref'):c for c in parse(xml).findall('components/comp')}
def test(oldxml,xml,contract,cad,out,rating_corrections=None):
    out.mkdir(parents=True,exist_ok=True)
    parts=read(xml);expected=json.loads(contract.read_text());verify(parts,expected)
    changed=rows(xml);old=rows(oldxml);orig=read(oldxml)
    untouched={r for r,c in old.items() if c.find('sheetpath').get('names')!='/Power_5V/'}
    if untouched!={r for r,c in changed.items() if c.find('sheetpath').get('names')!='/Power_5V/'}:raise ValueError('Outside-sheet reference change')
    corrected=set()
    replaced=set()
    if rating_corrections:
        from cap_ratings import MPN,OLD,NEW
        report=json.loads(rating_corrections.read_text())
        if (report['MPN'],report['before'],report['after'])!=(MPN,OLD,NEW):raise ValueError('rating identity')
        for sheet,refs in report['sheets'].items():
            for ref in refs:
                if ref in corrected:raise ValueError('duplicate rating correction '+ref)
                item=changed[ref]
                if item.find('sheetpath').get('names')!='/'+Path(sheet).stem+'/':raise ValueError('rating correction sheet '+ref)
                if ref=='C124' and expected[ref]['mpn']=='GCM155R71H104KE02D':
                    if (parts[ref][:2]!=(NEW,'GCM155R71H104KE02D')
                            or item.findtext('footprint')!='RevB:C_0402_1005Metric'
                            or item.findtext('fields/field[@name="SupplierMPN"]')!=parts[ref][1]
                            or item.findtext('fields/field[@name="LCSC"]')!='C85858'):
                        raise ValueError('bootstrap capacitor substitution '+ref)
                    replaced.add(ref)
                    continue
                if parts[ref][:2]!=(NEW,MPN) or item.findtext('fields/field[@name="SupplierMPN"]')!=MPN:raise ValueError('rating identity '+ref)
                if ref in untouched and orig[ref]!=(OLD,MPN,parts[ref][2]):raise ValueError('outside rating or pin change '+ref)
                corrected.add(ref)
    for r in untouched:
        if (orig[r]!=parts[r] and r not in corrected) or old[r].findtext('footprint')!=changed[r].findtext('footprint'):raise ValueError(r+' outside-sheet change')
    power={r for r in changed if r not in untouched}
    if power!={r for r in expected if not r.startswith('#')}:raise ValueError('incomplete power contract')
    with (out/'power-parts.csv').open('w') as f:
        w=csv.writer(f,lineterminator='\n');w.writerow(['Reference','Value','Manufacturer','MPN','Footprint','LCSC_from_source'])
        for r in sorted(power):
            c=changed[r];mpn=c.findtext('fields/field[@name="SupplierMPN"]')
            if (c.findtext('footprint') or '')!=expected[r]['footprint'] or mpn!=expected[r]['mpn']:raise ValueError('population '+r)
            dnp=c.find("property[@name='dnp']") is not None
            if dnp!=expected[r].get('dnp',False):raise ValueError('DNP population mismatch at '+r)
            if not r.startswith('TP') and not dnp:w.writerow([r,parts[r][0],c.findtext('fields/field[@name="Manufacturer"]'),mpn,c.findtext('footprint'),c.findtext('fields/field[@name="LCSC"]')])
            fp=c.findtext('footprint') or ''
            if fp.startswith('E4:'):
                land=(cad/'libraries/E4.pretty'/(fp[3:]+'.kicad_mod')).read_text()
                pads=set(re.findall(r'\(pad "([^"]+)"',land))
                if set(parts[r][2])!=pads:raise ValueError(f'{r}: {pads} vs {set(parts[r][2])}')
    damper=(cad/'libraries/E4.pretty/Vishay_WSL1206_6m_to_200m.kicad_mod').read_text()
    if damper.count('(size 1.65 1.93)')!=2 or any('(at '+n+'1.725 0)' not in damper for n in ('','-')):
        raise ValueError('WSL1206 land')
    force_sense={'1':'5V_COIL_RETURN','2':'5V_I_KPLUS','3':'5V_I_KMINUS','4':'5V_SOURCE'}
    if parts['R142'][2]!=force_sense or parts['R142'][1]!='WSK25125L000FEA':raise ValueError('WSK2512 sense/force mapping')
    if [parts['U126'][2][k] for k in ('2','3')]!=[force_sense['2'],force_sense['3']]:raise ValueError('sense polarity')
    shunt=(cad/'libraries/E4.pretty/R_Shunt_Vishay_WSK2512_6332Metric_T1.19mm.kicad_mod').read_text()
    if shunt.count('(size 2.29 2.03)')!=2 or shunt.count('(size 1.4 0.76)')!=2:raise ValueError('WSK2512 land dimensions')
    if parts['R150'][2]!=dict([('1','5V_SOURCE'),('2','5V_FB_FEED')]) or parts['R135'][2]['1']!='5V_FB_FEED':raise ValueError('trim wiring')
    if parts['D124'][2]!={'1':'5V_VIN_BLOCKED','2':'5V_VIN'} or parts['R125'][2]['1']!='5V_VIN':raise ValueError('input polarity')
    expected_monitor={'1':'5V_UV_SENSE','2':'GND','3':'5V_CLK3V3','4':'5V_CLK3V3','6':'5V_EN'}
    if parts['U130'][1]!='TPS389001QDSERQ1' or any(parts['U130'][2][pin]!=net for pin,net in expected_monitor.items()) or not parts['U130'][2]['5'].startswith('unconnected-'):
        raise ValueError('U130 supervisor pinout')
    for ref,pins in {'R125':('5V_VIN','5V_UV_SENSE'),'R126':('5V_UV_SENSE','GND'),'R176':('5V_EN','5V_UV_SENSE'),'R177':('5V_CLK3V3','5V_EN'),'R178':('5V_EN','GND'),'C132':('5V_EN','GND'),'C182':('5V_CLK3V3','GND'),'R182':('5V_IREF25','5V_FAST_UV_REF'),'R183':('5V_FAST_UV_REF','GND'),'C160':('5V_CLK3V3','GND')}.items():
        if tuple(parts[ref][2][k] for k in ('1','2'))!=pins:raise ValueError(ref+' supervisor wiring')
    if parts['U131'][2]!={'1':'5V_UV_SENSE','2':'GND','3':'5V_FAST_UV_REF','4':'5V_EN','5':'5V_CLK3V3'}:raise ValueError('independent fast clamp')
    if parts['U129'][2]!={'1':'5V_START_REF','2':'GND','3':'5V_SS','4':'5V_START_ALERT','5':'5V_CLK3V3'}:raise ValueError('startup comparator')
    if parts['C148'][:2]!=parts['C131'][:2] or parts['R174'][:2]!=parts['R175'][:2]:raise ValueError('reservoir polarity or population')
    for ref, pair in {'C131':('5V_BANK_A','GND'),'C148':('5V_BANK_B','GND'),'R174':('5V_SOURCE','5V_BANK_A'),'R175':('5V_SOURCE','5V_BANK_B'),'C149':('5V_SOURCE','GND'),'C150':('5V_SOURCE','GND'),'R171':('5V_SOURCE','5V_FB'),'R172':('5V_FB','GND'),'R173':('5V_FB','GND')}.items():
        if tuple(parts[ref][2][i] for i in ('1','2'))!=pair:raise ValueError('output bank or divider '+ref)
    land=(cad/'libraries/E4.pretty/ST_SMB_Flat.kicad_mod').read_text()
    if land.count('(size 1.2 2.07)')!=2 or '(at -2.32 0)' not in land or '(at 2.32 0)' not in land:raise ValueError('SMB Flat land')
    qfn=(cad/'libraries/E4.pretty/TI_RGY0020B_E_EP1.7x2.7mm.kicad_mod').read_text()
    for token,n in [('(size 0.6 0.25)',20),('(size 1.7 2.7)',1),('(size 0.75 1.21)',4)]:
        if qfn.count(token)!=n:raise ValueError('RGY0020B/E land '+token)
    regressions={}
    for ref in ('R121','L121','U125'):
        val,mpn,net=parts[ref];mutated=dict(parts)
        if ref=='U125':net=dict(net);net['4']='GND'
        else:val={'R121':'14.7k','L121':'47u'}[ref]
        mutated[ref]=(val,mpn,net)
        try:verify(mutated,expected)
        except ValueError as e:regressions[ref]=str(e)
        else:raise ValueError('mutation accepted '+ref)
    (out/'native-check.json').write_text(json.dumps(dict(outside_power_sheet_verified=len(untouched),power_sheet_references_verified=len(power),rejected_mutations=regressions,verified_printed_rating_corrections=sorted(corrected),replaced_rating_correction_parts=sorted(replaced)),indent=2)+'\n')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ['oldxml','xml','contract','cad','out']:p.add_argument(k,type=Path)
    p.add_argument('--rating-corrections',type=Path)
    a=p.parse_args();test(a.oldxml,a.xml,a.contract,a.cad,a.out,a.rating_corrections)
