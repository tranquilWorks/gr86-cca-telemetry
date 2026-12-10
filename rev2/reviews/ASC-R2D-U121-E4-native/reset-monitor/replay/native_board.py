"""Load each project land using the target KiCad build and refill a candidate board."""
import argparse,csv,json,math
from pathlib import Path
import pcbnew as pcb

def package(cad,contract,out):
    frozen=cad/'libraries';data=json.loads(contract.read_text());verified=[]
    for id in sorted(set(r['footprint'] for r in data.values() if r['footprint'])):
        lib,land=id.split(':');fp=pcb.FootprintLoad(str((frozen/(lib+'.pretty')).resolve()),land)
        if not fp:raise ValueError('KiCad '+pcb.Version()+' cannot load '+id)
        pads=[p for p in fp.Pads() if p.GetNumber()];ns=sorted({p.GetNumber() for p in pads})
        for ref,spec in data.items():
            if spec['footprint']==id and set(ns)!=set(spec['pins']):raise ValueError(ref+' library pads')
        if land=='TI_DSE0006A':
            for p in pads:
                n=int(p.GetNumber());x,y=[v/1e6 for v in p.GetPosition()];w,h=[v/1e6 for v in p.GetSize()]
                exp={1:(-.6,-.5,.9,.35),2:(-.6,0,.8,.35),3:(-.6,.5,.8,.35),4:(.6,.5,.7,.25),5:(.6,0,.7,.25),6:(.6,-.5,.7,.25)}
                if any(abs(a-b)>1e-5 for a,b in zip((x,y,w,h),exp[n])):raise ValueError('DSE0006A pad '+str(n))
        verified.append((id,' '.join(ns)))
    with out.open('w') as f:
        writer=csv.writer(f,lineterminator='\n');writer.writerow(['KiCad_'+pcb.Version()+'_footprint','numbered_pads']);writer.writerows(verified)

if __name__=='__main__':
    app=argparse.ArgumentParser(description=__doc__);cmd=app.add_subparsers(dest='mode',required=True)
    a=cmd.add_parser('lands');a.add_argument('cad',type=Path);a.add_argument('contract',type=Path);a.add_argument('out',type=Path)
    a=cmd.add_parser('fill');a.add_argument('board',type=Path);a.add_argument('out',type=Path)
    v=app.parse_args()
    if v.mode=='lands':package(v.cad,v.contract,v.out)
    else:
        b=pcb.LoadBoard(str(v.board));filler=pcb.ZONE_FILLER(b);filler.Fill(b.Zones());pcb.SaveBoard(str(v.out),b)
