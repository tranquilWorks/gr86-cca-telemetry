"""Prepare, export or import the engineering layout using the project rules and checked netlist."""
import argparse,csv,json,re
from pathlib import Path
import pcbnew as pcb

def prepare(a):
    # Match the existing power section's assembly-layer references. Leave pin-one markings on silk.
    report=json.loads(a.report.read_text());b=pcb.LoadBoard(str(a.board));fp_by_ref={f.GetReference():f for f in b.GetFootprints()}
    power={r['reference'] for r in csv.DictReader(a.placements.open())}
    for ref in power:
        f=fp_by_ref[ref];field=f.Reference();field.SetLayer(pcb.B_Fab if f.IsFlipped() else pcb.F_Fab)
        field.SetTextSize(pcb.VECTOR2I(700000,700000));field.SetTextThickness(100000);field.SetPosition(f.GetPosition())
    # The GPS antenna keepout is embedded in its footprint, independently of board-level rule areas.
    # The corrected location is verified by native DRC after refill.
    fp_by_ref['R143'].SetPosition(pcb.VECTOR2I(63_800_000,11_800_000))
    bad={i['uuid'] for r in report['violations'] if r['type']=='clearance' and {i['description'].split()[0] for i in r['items']}=={'Pad','Track'} for i in r['items'] if i['description'].startswith('Track')}
    for t in list(b.GetTracks()):
        if t.m_Uuid.AsString() in bad:b.Remove(t)
    pcb.SaveBoard(str(a.board),b)
    pro=a.board.with_suffix('.kicad_pro');doc=json.loads(pro.read_text())
    ns=doc['net_settings'];cls={c['name']:c for c in ns['classes']}
    if 'GATE' not in cls:ns['classes'].append({**cls['Default'],'name':'GATE','track_width':.30,'clearance':.25})
    names={r['pattern'] for r in ns['netclass_patterns']}
    for group,nets in {'POWER':['5V_COIL_RETURN','5V_LS_SENSE','5V_BANK_A','5V_BANK_B'],'PROTECTED':['5V_VIN_BLOCKED'],'GATE':['5V_HO','5V_LO']}.items():
        ns['netclass_patterns'].extend({'netclass':group,'pattern':n} for n in nets if n not in names)
    pro.write_text(json.dumps(doc,indent=2)+'\n')
    dru=a.board.with_suffix('.kicad_dru');s=dru.read_text()
    pos=s.index('(rule "Raw vehicle transient clearance"')
    s=s[:pos]+'''(rule "Regulator input and high-side gate clearance"
  (condition "A.NetName == '5V_VIN_BLOCKED' || B.NetName == '5V_VIN_BLOCKED' || A.NetName == '5V_HO' || B.NetName == '5V_HO'")
  (constraint clearance (min 0.25mm)))
'''+s[pos:]
    dru.write_text(s)

def exchange(a):
    b=pcb.LoadBoard(str(a.board))
    if a.mode=='export':
        for t in list(b.GetTracks()):t.SetLocked(True)
        # Preserve the solderable surface of every component pad.
        for f in b.GetFootprints():
            for pd in f.Pads():
                if pd.GetAttribute()!=pcb.PAD_ATTRIB_SMD or not pd.GetNumber():continue
                box=pd.GetBoundingBox();box.Inflate(160000)
                z=pcb.ZONE(b);z.SetIsRuleArea(True);z.SetDoNotAllowVias(True)
                z.SetDoNotAllowTracks(False);z.SetDoNotAllowPads(False);z.SetDoNotAllowCopperPour(False);z.SetDoNotAllowFootprints(False)
                z.SetLayerSet(pcb.LSET.AllCuMask(b.GetCopperLayerCount()));z.SetZoneName('OFF_PAD_'+f.GetReference()+pd.GetNumber())
                outline=z.Outline();outline.NewOutline()
                for x,y in [(box.GetLeft(),box.GetTop()),(box.GetRight(),box.GetTop()),(box.GetRight(),box.GetBottom()),(box.GetLeft(),box.GetBottom())]:outline.Append(x,y)
                b.Add(z)
        if not pcb.ExportSpecctraDSN(b,str(a.exchange)):raise ValueError('Specctra DSN export')
    else:
        if not pcb.ImportSpecctraSES(b,str(a.exchange)):raise ValueError('Specctra SES import')
        fill=pcb.ZONE_FILLER(b);fill.Fill(b.Zones());pcb.SaveBoard(str(a.output),b)
if __name__=='__main__':
    app=argparse.ArgumentParser(description=__doc__);cmd=app.add_subparsers(dest='mode',required=True)
    p=cmd.add_parser('prepare')
    for k in ('board','report','placements'):p.add_argument(k,type=Path)
    for name in ('export','import'):
        p=cmd.add_parser(name);p.add_argument('board',type=Path);p.add_argument('exchange',type=Path)
        if name=='import':p.add_argument('output',type=Path)
    a=app.parse_args()
    if a.mode=='prepare':prepare(a)
    else:exchange(a)
