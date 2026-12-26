"""Disposable matched-sheet high-frequency bypass placement trial, never a BOM alternate."""
import math
from pathlib import Path
import json
import os
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import xml.etree.ElementTree as ET

from prereg import E,digest,save

NAME='GR86_Rev1'
PART='MSAST168BB5106MTNA01'
SHEET='Sensor_Supply.kicad_sch'
CHIP='TRIAL_1608'
REFS={'C1408':(46.175,64.55,12,'+5V'), 'C1407':(46.675,70.55,8,'SENSOR_REG')}
LIMITS='bypass-0603-HOLD.json'
BRANCHES='bypass-0603-HOLD.csv'


def dummy(root):
    """Use project topology in a fresh scratch directory. Do not alter issued CAD."""
    import pcbnew as k
    cad=root/'cad'
    shutil.copytree(E/'cad',cad)
    lib=cad/'libraries/RevB.pretty'
    board=cad/(NAME+'.kicad_pcb')
    original='E920_MURATA_1608'
    land=(lib/(original+'.kicad_mod')).read_text()
    land=land[:land.index(' (model')]+')\n'
    land=land.replace(original,CHIP).replace('Murata GCM18 and GRM18 ±0.10, reflow. Confirm 2 oz process.',
           'Study only. TY 1608 reflow 0.70 gap, 0.65 length, 0.75 width.')
    assert land.count('(size 0.65 0.75)')==2
    (lib/(CHIP+'.kicad_mod')).write_text(land)
    sch=cad/SHEET
    schematic=sch.read_text()
    b=k.LoadBoard(str(board))
    def point(x,y):
        return k.VECTOR2I(round(x*1e6),round(y*1e6))
    def position(v):
        p=v.GetPosition()
        return p.x/1.e6,p.y/1.e6
    def distance(new,old):
        return math.dist(position(new),position(old))
    def pad(f,key):
        return next(p for p in f.Pads() if p.GetNumber()==str(key))
    u=b.FindFootprintByReference('U1401')
    result=[]
    for r,(x,y,pin,rail) in REFS.items():
        former=b.FindFootprintByReference(r)
        lead=pad(u,pin)
        path=former.GetPath()
        obj=k.FootprintLoad(str(lib),CHIP)
        assert lead.GetNetname()==rail
        obj.SetFPIDAsString('RevB:'+CHIP)
        obj.SetPath(path)
        obj.SetReference(r)
        params=dict(Value='10u /25V X5R 20%',MPN=PART,Manufacturer='Taiyo Yuden',SupplierMPN=PART,
          LCSC='',Datasheet='https://ds.yuden.co.jp/TYCOMPAS/or/sm/detail?pn='+PART+'&u=I',
          ProcurementURL='',Description='TI Table 6, new ordering number. Isolated 0603 control.',
          Qualification='Rejected. Outside 125 C stress.',ProcurementRoute='HOLD',Assembly='FACTORY_SMT')
        if r=='C1407':params['Height']='1.00 mm maximum'
        obj.SetValue(params['Value'])
        for name,v in params.items():
            if name=='Value':continue
            obj.SetField(name,v)
            field=obj.GetFieldByName(name)
            if field:field.SetVisible(False)
        b.Add(obj)
        obj.SetPosition(point(x,y))
        obj.SetOrientationDegrees(180.)
        for no,net in [('1',rail),('2','GND')]:
            old=pad(former,no)
            assert old.GetNetname()==net
            new=pad(obj,no)
            new.SetNet(b.FindNet(net))
            new.SetPinFunction(old.GetPinFunction())
            new.SetPinType(old.GetPinType())
        before=distance(pad(former,1),lead)
        after=distance(pad(obj,1),lead)
        assert after<before and before<2.2
        result.append(dict(ref=r,pin=pin,from_mpn=former.GetFieldByName('MPN').GetText(),
                  alternate=PART,x_mm=x,y_mm=y,original_pin_chord_mm=before,
                  alternate_pin_chord_mm=after,alternate_high_C=85,
                  component_stress_C=125,temperature_margin_K=-40,status='REJECT'))
        b.Delete(former)
        line,=[line for line in schematic.splitlines() if '(property "Reference" "'+r+'"' in line]
        updated=line
        for name,v in dict(**params,Footprint='RevB:'+CHIP).items():
            updated,n=re.subn(r'(\(property "'+name+r'" )"[^"]*"',lambda m:m.group(1)+json.dumps(v),updated)
            assert n==1,(r,name,n)
        schematic=schematic.replace(line,updated)
    sch.write_text(schematic)
    # Keep all vias, planes, return stitches, current distribution and
    # every route except the six local feeds to the two control sites.
    def ends(q):return tuple((v.x/1e6,v.y/1e6) for v in (q.GetStart(),q.GetEnd()))
    cut={(47.23,64.3),(45.33,64.3),(45.602403,71.199497)}
    removed=[]
    for t in list(b.GetTracks()):
        if t.GetLayer()!=k.F_Cu or isinstance(t,k.PCB_VIA):continue
        pair=ends(t)
        if any(q in cut for q in pair) or pair==((47.175,70.03),(47.450029,71.200029)):
            removed.append((t.GetNetname(),pair))
            b.Delete(t)
    assert len(removed)==6,removed
    def wire(n,width,*points):
        for first,last in zip(points,points[1:]):
            line=k.PCB_TRACK(b)
            line.SetStart(point(*first))
            line.SetEnd(point(*last))
            line.SetWidth(round(width*1e6))
            line.SetLayer(k.F_Cu)
            line.SetNet(b.FindNet(n))
            b.Add(line)
    wire('+5V',.40,(47.23,61.95),(47.23,63.18),(46.85,63.56),(46.85,64.55),
         (47.175,64.875),(47.175,65.649999))
    wire('GND',.35,(45.5,64.55),(45.5,65.3971),(45.5602,65.4573))
    wire('GND',.16,(45.5602,65.4573),(45.33,65.6875),(45.33,66.055))
    wire('SENSOR_REG',.58,(47.175,70.03),(47.35,70.205),(47.35,70.55),
         (47.35,71.1),(47.450029,71.200029))
    wire('GND',.16,(46.,70.55),(46.,71.597094),(47.426381,73.023475))
    k.ZONE_FILLER(b).Fill(b.Zones())
    k.SaveBoard(str(board),b)
    return result


def compare(root):
    reports=[]
    cad=root/'cad'
    for v in ('9','10'):
        cli=os.environ['K'+v]
        version=subprocess.check_output([cli,'version'],text=True).strip()
        assert version=={'9':'9.0.9','10':'10.0.6'}[v]
        report=root/('drc'+v+'.json')
        args=[cli,'pcb','drc','--severity-all','--schematic-parity','--all-track-errors',
              '--format','json','-o',report,cad/(NAME+'.kicad_pcb')]
        if v=='10':args.insert(3,'--refill-zones')
        subprocess.run(args,cwd=root,check=True)
        r=json.loads(report.read_text())
        for key in ('violations','schematic_parity','unconnected_items'):
            assert r[key]==[],(key,r[key][:4])
        reports.append(dict(version=version,drc=0,parity=0,opens=0))
    xml=root/'trial.xml'
    subprocess.run([os.environ['K9'],'sch','export','netlist','--format','kicadxml',
                    '-o',xml,cad/(NAME+'.kicad_sch')],check=True)
    def read(path):
        d=ET.parse(path)
        return ({(x.get('ref'),x.get('pin')):n.get('name') for n in d.findall('nets/net') for x in n},
                {x.get('ref'):x.findtext('fields/field[@name="MPN"]') for x in d.findall('components/comp')})
    pins,parts=read(E/'checks/native.xml')
    current,fitted=read(xml)
    assert current==pins and len(pins)==1390
    assert fitted==dict(parts,**dict.fromkeys(REFS,PART))
    return reports


def main():
    assert __debug__ and sys.argv[1:] in ([],['--write'])
    mode='--write' in sys.argv
    before={p:digest(p)for p in ('parts.json','checks/native.xml','cad/'+SHEET,'cad/'+NAME+'.kicad_pcb',
            'cad/libraries/RevB.pretty/E920_MURATA_1608.kicad_mod','design/hf_trial.py')}
    with TemporaryDirectory() as tmp:
        result=dummy(Path(tmp))
        reports=compare(Path(tmp))
    assert all(digest(k)==s for k,s in before.items())
    save(BRANCHES,result,mode)
    save(LIMITS,dict(engines=reports,sha256=before,ports=list(REFS),
         trial_sha256=digest('checks/'+BRANCHES),clearance_um=160,
         reason='85 C grade on both sites. Preserve 125 C stress.',status='REJECT'),mode)
    print('C1408 and C1407 alternate. Rejected despite reduced pad-center chord.')


if __name__=='__main__':
    main()
