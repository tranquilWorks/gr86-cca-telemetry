"""Build a gate-driver model from the E4.27 native netlist and a stated TI input/output corner."""
import argparse
import hashlib
import json
import re
import shutil
from pathlib import Path
from xml.etree import ElementTree as ET

def parts(tree):
    rows={c.get('ref'):{'pins':{},'value':c.findtext('value'),'mpn':c.findtext('fields/field[@name="MPN"]')} for c in tree.findall('components/comp')}
    for n in tree.findall('nets/net'):
        for p in n.findall('node'):rows[p.get('ref')]['pins'][p.get('pin')]=n.get('name')
    return rows

def connection(p,ref,ordered):
    got=[p[ref]['pins'].get(str(i)) for i in range(1,len(ordered)+1)]
    if got!=ordered:raise ValueError(f'{ref} pins {got}, expected {ordered}')

def resistance(p,ref):
    s=p[ref]['value'].lower()
    m=re.fullmatch(r'([0-9.]+)\s*(r|k|m)?',s)
    if not m:raise ValueError(ref)
    return float(m[1])*{'r':1,'k':1e3,'m':1e6,None:1}[m[2]]

def audit(p):
    v='5V_VIN_BLOCKED';a='5V_AUX_GATE';d='5V_DRV_RES';sw='5V_SW';o='5V_DRV_OUT';hg='5V_HI_GATE';lg='5V_LO_GATE';g='GND'
    paths={'U132':[d,sw,'5V_HI_CMD',sw,o], 'Q121':[sw,sw,sw,hg,v],'D128':['5V_HI_OFF',hg],'D129':['5V_DRV_DK',a],'D130':['5V_CTRL_DK',a],'R187':['5V_HO','5V_HI_CMD'],'R188':[o,hg],'R189':['5V_HI_OFF',o],'R190':['5V_DRV_DK',d],'R191':['5V_CTRL_DK','5V_BST'],'R192':['5V_LO_DK','5V_LO'],'R193':[lg,'5V_LO_CAP'],'D127':['5V_LO_DK',lg],'C185':['5V_LO_CAP','5V_LS_SENSE'],'U133':['5V_AUX_OK',g,'5V_IREF25','5V_EN','5V_CLK3V3'],'D131':['5V_SEPIC_DK','5V_SEPIC_RECT'],'L124':['5V_SEPIC_DK',a],'R197':['5V_SEPIC_DK',a],'R198':[a,'5V_SEPIC_FB'],'R199':['5V_SEPIC_FB',g]}
    for n in ('C187','C188','C189'):paths[n]=[d,sw]
    for n,seq in paths.items():connection(p,n,seq)
    if p['U121']['pins']['20']!=v or p['U121']['pins']['14']!='5V_VCC':raise ValueError('U121 VIN/VCC')
    for n in ('D127','D128','D129','D130'):
        if p[n]['mpn']!='PMEG4010CEJ-QX':raise ValueError(n+' diode model')
    if p['U132']['mpn']!='UCC27517AQDBVRQ1' or p['U134']['mpn']!='LT8364HDE#WTRPBF':raise ValueError('unsupported driver or regulator')
    total=0.
    for n in ('C187','C188','C189'):
        if p[n]['mpn']!='CGA4J2X7R2A104KT0Y0U':raise ValueError(n+' dielectric')
        total+=float(re.match(r'([0-9.]+)n',p[n]['value'])[1])
    return total

def bind(src,xml,out,cap_scale,delay,pullup,pulldown,method):
    net=parts(ET.parse(xml));cnom=audit(net)
    filename='cold.cir' if (src/'cold.cir').is_file() else 'trial.cir'
    old=(src/filename).read_text();s=old
    def line(pattern,to):
        nonlocal s
        s,c=re.subn(pattern,to,s,flags=re.M)
        if c!=1:raise ValueError(pattern)
    for name,ref in [('Rinput_ho','R187'),('Rexternal_high','R188'),('Rhigh_off','R189'),('Rcharge_ucc','R190'),('Rexternal_boot','R191'),('Rdischarge','R192'),('Rcap_land','R193'),('Rrise','R186')]:
        line(r'^('+name+r' \S+ \S+ )\S+',lambda m:m[1]+f'{resistance(net,ref):g}')
    line(r'^(Cgate_reserve cpin sw )\S+',lambda m:m[1]+f'{cnom*cap_scale:g}n')
    line(r'^Bureq initial_ctl 0 V=.+$', 'Vucc_logic ucc_logic 0 1\nSucc_input ucc_logic initial_ctl ucc_in sw ucc_schmitt\nRucc_input initial_ctl 0 1k\n.model ucc_schmitt SW(Ron=.01 Roff=1e10 Vt=1.7 Vh=.7)')
    line(r'^Ctg ctl_slew 0 \S+',f'Ctg ctl_slew 0 {delay/.69314718:g}p')
    line(r'(?i)^(Bdrv_src drvdd drvout I=\{.+/)([0-9.]+)(\})$',lambda m:m[1]+f'{pullup:g}'+m[3])
    line(r'(?i)^(Bdrv_snk drvout sw I=\{.+/)([0-9.]+)(\})$',lambda m:m[1]+f'{pulldown:g}'+m[3])
    if filename=='cold.cir':
        if s.count('Bic_idle'):raise ValueError('duplicated idle in cold deck')
        s=re.sub(r'(?m)^\.options (?:klu )?method=(?:gear|trap)(?: xmu=.[0-9]+)?', '.options klu method='+('gear' if method=='gear' else 'trap xmu=.49'),s)
    out.mkdir(parents=True,exist_ok=True);(out/filename).write_text(s)
    model='controller.lib' if filename=='cold.cir' else 'vendor.lib'
    shutil.copyfile(src/model,out/model)
    (out/'native-bind.json').write_text(json.dumps(dict(schematic_xml_sha256=hashlib.sha256(xml.read_bytes()).hexdigest(),source_sha256=hashlib.sha256(old.encode()).hexdigest(),deck_sha256=hashlib.sha256(s.encode()).hexdigest(),capacitor_nominal_nF=cnom,effective_nF=cnom*cap_scale,delay_ns=delay,source_ohm=pullup,sink_ohm=pulldown,input_high_V=2.4,input_low_V=1.0),indent=2)+'\n')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('src','xml','out'):p.add_argument(k,type=Path)
    for k in ('cap_scale','delay','pullup','pulldown'):p.add_argument(k,type=float)
    p.add_argument('method',choices=('gear','damped'));bind(**vars(p.parse_args()))
